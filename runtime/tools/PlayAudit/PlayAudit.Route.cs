using System.Globalization;
using Godot;
using OpenNV.Runtime.InputSystem;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Tools;

public sealed partial class PlayAudit
{
    private readonly Queue<string> _route = new();
    private ulong _routeAt;
    private bool _walking;
    private Vector3 _lastPosition;

    private void BeginRoute()
    {
        var commands = OS.GetEnvironment("OPENNV_PLAY_INPUTS");
        if (commands.Length > 2048) throw new ArgumentOutOfRangeException(nameof(commands));
        foreach (var step in commands.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
            _route.Enqueue(step);
    }

    private void FollowRoute(ulong now, double elapsed)
    {
        var player = _player!;
        if (_route.Count == 0 || now < _routeAt) return;
        if (!_walking)
        {
            if (player.HexViewActive)
            {
                _routeAt = now + 500;
                GD.Print($"OPENNV_WALK_CHECK grounded={player.IsOnFloor()} camera={GetViewport().GetCamera3D()?.Name} scale={player.Scale} " +
                    $"eyeHeight={player.Camera.GlobalPosition.Y - player.GlobalPosition.Y} shape={player.PhysicalHeight} fatigueDisabled={player.FatigueKnockoutActive} floor={player.HexBoard?.Floor.Count}");
            }
            if (!player.HexViewActive || !player.IsOnFloor() || GetViewport().GetCamera3D()?.Name != "HexCamera" ||
                player.HexBoard is null) return;
            _walking = true;
            _lastPosition = player.GlobalPosition;
            _routeAt = now + 1000;
            GD.Print($"OPENNV_WALK_START t={elapsed:F2} at={player.GlobalPosition} forward={-player.Camera.GlobalBasis.Z}");
            foreach (var model in FindChildren("*", "", true, false).OfType<Node3D>().Where(n => n.HasMeta("opennv_source_model")))
            {
                var path = model.GetMeta("opennv_source_model").AsString();
                if (!path.Contains("tester", StringComparison.OrdinalIgnoreCase) &&
                    !path.Contains("playpen", StringComparison.OrdinalIgnoreCase) &&
                    !path.Contains("specialbook", StringComparison.OrdinalIgnoreCase)) continue;
                GD.Print($"OPENNV_WALK_TARGET at={model.GlobalPosition} ref={model.GetMeta("opennv_reference_form_key", "").AsString()} model={path}");
            }
            return;
        }
        if (GetTree().Paused || player.ModalInput) return;
        string command = _route.Dequeue();
        var delta = player.GlobalPosition - _lastPosition;
        _lastPosition = player.GlobalPosition;
        GD.Print($"OPENNV_WALK t={elapsed:F2} stage={_opening!.Stage} input={command} at={player.GlobalPosition} " +
            $"delta={delta} forward={-player.Camera.GlobalBasis.Z} hex={player.HexViewActive} grounded={player.IsOnFloor()} " +
            $"tiles={player.HexBoard?.VisibleTiles} people={player.HexBoard?.Occupants} left={player.HexBoard?.Remaining} status={player.HexBoard?.Status} rejected={player.HexBoard?.Rejection}");
        var parts = command.Split(':');
        _routeAt = now + 900;
        float Number(int i) => float.Parse(parts[i], CultureInfo.InvariantCulture);
        int Integer(int i) => int.Parse(parts[i], CultureInfo.InvariantCulture);
        var center = GetViewport().GetVisibleRect().GetCenter();
        void Gesture(MouseButton button, Vector2 move)
        {
            GetViewport().PushInput(new InputEventMouseButton { Position = center, ButtonIndex = button, Pressed = true }, true);
            if (move != Vector2.Zero)
                GetViewport().PushInput(new InputEventMouseMotion { Position = center + move, Relative = move, ScreenRelative = move }, true);
            GetViewport().PushInput(new InputEventMouseButton { Position = center + move, ButtonIndex = button, Pressed = false }, true);
        }
        switch (parts[0])
        {
            case "pause": _routeAt = now + uint.Parse(parts[1], CultureInfo.InvariantCulture); break;
            case "save": ControlKey(25); break;
            case "load": ControlKey(26); break;
            case "pov": ControlKey(13); break;
            case "use": ControlKey(5); break;
            case "aim":
                var scale = player.FlatMouseLookScale;
                var motion = new Vector2(Mathf.DegToRad(float.Parse(parts[1], CultureInfo.InvariantCulture)) / scale.Horizontal,
                    Mathf.DegToRad(float.Parse(parts[2], CultureInfo.InvariantCulture)) / scale.Vertical);
                if (!motion.IsFinite()) throw new InvalidOperationException("No mouse look scale.");
                GetViewport().PushInput(new InputEventMouseMotion { Relative = motion, ScreenRelative = motion }, true);
                break;
            case "key": KeyPress(Enum.Parse<Key>(parts[1], true)); break;
            case "control": ControlKey(Integer(1)); break;
            case "home": KeyPress(Key.Home); break;
            case "pan": Gesture(MouseButton.Middle, new(Number(1), Number(2))); break;
            case "orbit": Gesture(MouseButton.Right, new(Number(1), Number(2))); break;
            case "zoom":
                for (int i = 0; i < Math.Abs(Integer(1)); i++)
                    Gesture(Integer(1) > 0 ? MouseButton.WheelDown : MouseButton.WheelUp, Vector2.Zero);
                break;
            case "click": ClickAt(new(Number(1), Number(2))); break;
            case "audio":
                foreach (var source in GetTree().Root.FindChildren("*", "AudioStreamPlayer", true, false)
                    .Concat(GetTree().Root.FindChildren("*", "AudioStreamPlayer3D", true, false)))
                {
                    if (source is AudioStreamPlayer { Playing: true } voice)
                        GD.Print($"OPENNV_WALK_AUDIO {voice.Name} gain={voice.VolumeDb} at={voice.GetPlaybackPosition():F1} stream={voice.Stream?.GetMeta("opennv_owned_media_path", "").AsString()} owner={voice.GetParent()?.Name}");
                    if (source is AudioStreamPlayer3D { Playing: true } live)
                        GD.Print($"OPENNV_WALK_AUDIO {live.Name} gain={live.VolumeDb} at={live.GetPlaybackPosition():F1} stream={live.Stream?.GetMeta("opennv_owned_media_path", "").AsString()} distance={player.GlobalPosition.DistanceTo(live.GlobalPosition):F1} owner={live.GetParent()?.Name}");
                }
                break;
            case "survey":
                if (player.HexBoard is { } survey)
                {
                    foreach (var column in survey.Floor.Around(player.GlobalPosition, Number(1)).GroupBy(t => t.Address.X).OrderBy(t => t.Key))
                        GD.Print($"OPENNV_WALK_COLUMN q={column.Key} x={column.First().Center.X:F2} " +
                            string.Join(" ", column.OrderBy(t => t.Center.Z).Select(t => $"{t.Center.Z:F1}={survey.Describe(t)}")));
                }
                break;
            case "step" or "to" or "tile" or "hover":
                var camera = GetViewport().GetCamera3D();
                if (!player.HexViewActive || camera?.Name != "HexCamera" || player.HexBoard is not { } board)
                    throw new InvalidOperationException("No active grid.");
                var origin = board.Floor.Near(player.GlobalPosition, 1.05f);
                Vector2I address;
                if (parts[0] == "step")
                {
                    var side = parts[1] == "ahead"
                        ? NativeHexFloor.Sides.MaxBy(s => NativeHexFloor.Center(s).Dot(-camera.GlobalBasis.Z))
                        : NativeHexFloor.Sides[Integer(1) - 1];
                    address = (origin?.Address ?? NativeHexFloor.Nearest(player.GlobalPosition)) + side;
                }
                else if (parts[0] == "tile") address = new(Integer(1), Integer(2));
                else address = NativeHexFloor.Nearest(new(Number(1), 0, Number(2)));
                var tile = board.Floor.At(address, player.GlobalPosition.Y, 1.65f);
                var target = tile?.Center ?? NativeHexFloor.Center(address) + Vector3.Up * player.GlobalPosition.Y;
                var point = camera.UnprojectPosition(target);
                if (camera.IsPositionBehind(target) || !GetViewport().GetVisibleRect().HasPoint(point))
                    throw new InvalidOperationException($"Requested hex is not visible on screen at {point}.");
                GD.Print($"OPENNV_WALK_CLICK target={target} screen={point} tile={address} supported={tile is not null} origin={origin?.Address}");
                if (parts[0] == "hover")
                    GetViewport().PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
                else ClickAt(point);
                break;
            default: throw new ArgumentException($"Unknown route input {command}.");
        }
    }

    private void ControlKey(int index)
    {
        var action = RuntimeNativeInputControls.Action(index);
        var key = InputMap.ActionGetEvents(action).OfType<InputEventKey>().First();
        KeyPress(key.PhysicalKeycode != Key.None ? key.PhysicalKeycode : key.Keycode);
    }

    private void ClickAt(Vector2 point)
    {
        GetViewport().PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
        foreach (var pressed in new[] { true, false })
            GetViewport().PushInput(new InputEventMouseButton
            { Position = point, GlobalPosition = point, ButtonIndex = MouseButton.Left, Pressed = pressed }, true);
    }
}
