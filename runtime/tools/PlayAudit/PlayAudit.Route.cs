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
    private Key? _held;
    private void ReleaseHeld()
    {
        if (_held is not { } key) return;
        _held = null;
        Input.ParseInputEvent(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = false });
    }
    private Vector3 _lastPosition;

    private void BeginRoute() => EnqueueGestures(OS.GetEnvironment("OPENNV_PLAY_INPUTS"));

    private void EnqueueGestures(string commands)
    {
        if (commands.Length > 2048) throw new ArgumentOutOfRangeException(nameof(commands));
        foreach (var step in commands.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
            _route.Enqueue(step);
    }

    private void ClickOfferedChoice(string kind, int row, ulong now)
    {
        var choices = GetTree().Root.FindChildren("*", "BaseButton", true, false).OfType<BaseButton>()
            .Where(b => b.IsVisibleInTree() && !b.Disabled && !b.IsQueuedForDeletion() &&
                b.GetGlobalRect().HasArea() && b.HasMeta("opennv_source_choice_kind") &&
                b.GetMeta("opennv_source_choice_kind").AsString() == kind)
            .OrderBy(b => b.GetGlobalRect().Position.Y).ToArray();
        if (choices.Length == 0) return;
        if (row < 1 || row > choices.Length)
            throw new InvalidOperationException("Choice outside the visible list.");
        var cursor = choices[row - 1].GetGlobalRect().GetCenter();
        if (!GetViewport().GetVisibleRect().HasPoint(cursor))
            throw new InvalidOperationException("Choice is off-screen.");
        GD.Print($"OPENNV_WALK_CHOICE kind={kind} row={row} offered={choices.Length} at={cursor}");
        _route.Dequeue();
        ClickAt(cursor);
        _routeAt = now + 1200;
    }

    private void FollowRoute(ulong now, double elapsed)
    {
        var player = _player!;
        if (now < _routeAt) return;
        ReleaseHeld();
        if (_route.Count == 0) return;
        if (!_walking)
        {
            if (player.HexViewActive)
            {
                _routeAt = now + 500;
                GD.Print($"OPENNV_WALK_CHECK grounded={player.IsOnFloor()} camera={GetViewport().GetCamera3D()?.Name} scale={player.Scale} " +
                    $"eyeHeight={player.Camera.GlobalPosition.Y - player.GlobalPosition.Y} shape={player.PhysicalHeight} fatigueDisabled={player.FatigueKnockoutActive} floor={player.HexBoard?.Floor.Count}");
            }
            // Saved games can resume directly in the ordinary ground camera.
            // Wait for its live movement owner instead of requesting a view change.
            var firstPerson = _resume && !player.HexPresentation && player.Camera.Current &&
                player.SourceControls.Movement && !player.ModalInput && !GetTree().Paused;
            if (!player.IsOnFloor() || !firstPerson && (!player.HexViewActive ||
                GetViewport().GetCamera3D()?.Name != "HexCamera" || player.HexBoard is null)) return;
            _walking = true;
            _lastPosition = player.GlobalPosition;
            _routeAt = now + (firstPerson ? 100u : 1000u);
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
        var request = _route.Peek();
        if (request == "frame")
        {
            var output = OS.GetEnvironment("OPENNV_INSPECT_DIRECTORY");
            if (_journal is null || !Path.IsPathFullyQualified(output) || !Directory.Exists(output))
                throw new InvalidOperationException("A selected visual check needs a private scratch directory.");
            // One on-demand viewport for reviewing a click or occlusion.
            // The caller removes this directory in its termination path.
            _route.Dequeue();
            using var image = GetViewport().GetTexture().GetImage();
            var width = Math.Min(image.GetWidth(), 960);
            if (image.GetWidth() != width)
                image.Resize(width, image.GetHeight() * width / image.GetWidth(), Image.Interpolation.Bilinear);
            var result = image.SavePng(Path.Combine(output, "inspect.png"));
            if (result != Error.Ok) throw new IOException($"Viewport readback failed: {result}.");
            GD.Print($"OPENNV_WALK_FRAME t={elapsed:F2} size={image.GetSize()} dialogue={System.Text.Json.JsonSerializer.Serialize(player.DialogueViewState)}");
            _routeAt = now + 200;
            return;
        }
        if (request == "pads")
        {
            _route.Dequeue();
            if (player.HexViewActive && player.HexBoard is { } grid && GetViewport().GetCamera3D() is { } eye)
            {
                var visible = GetViewport().GetVisibleRect();
                var pads = grid.Floor.Around(player.GlobalPosition, 18).Where(grid.Offered)
                    .Where(tile => !eye.IsPositionBehind(tile.Center) && visible.HasPoint(eye.UnprojectPosition(tile.Center)));
                foreach (var part in pads.Chunk(10))
                    GD.Print("OPENNV_WALK_PADS " + string.Join(' ', part.Select(t => $"{t.Center.X:F2},{t.Center.Y:F2},{t.Center.Z:F1}")));
                GD.Print($"OPENNV_WALK_SURVEY mode={player.GridDisplay.Label} shown={grid.VisibleTiles} reached={grid.ReachedTiles}");
            }
            _routeAt = now + 200;
            return;
        }
        if (request.StartsWith("button:", StringComparison.Ordinal) || request == "tags")
        {
            var selector = request == "tags" ? "CGM_DoneButton" : request[7..];
            var buttons = GetTree().Root.FindChildren("*", "BaseButton", true, false)
                .OfType<BaseButton>().Where(b => b.IsVisibleInTree() && !b.Disabled && !b.IsQueuedForDeletion() &&
                    b.GetGlobalRect().HasArea()).ToArray();
            var target = buttons.FirstOrDefault(b => b.Name == selector);
            if (target is null && request == "tags")
                target = buttons.FirstOrDefault(b => b.HasMeta("opennv_source_choice_kind") &&
                    b.GetMeta("opennv_source_choice_kind").AsString() == "chargen" && b.Name.ToString().StartsWith("Skill_", StringComparison.Ordinal));
            if (target is null) return;
            if (target.Name == selector) _route.Dequeue();
            var where = target.GetGlobalRect().GetCenter();
            GD.Print($"OPENNV_WALK_BUTTON requested={request} hit={target.Name} at={where} t={elapsed:F2}");
            _routeAt = now + 840;
            ClickAt(where);
            return;
        }
        if (request == "book")
        {
            if (GetTree().Root.FindChild("SPECIALBookMenu", true, false) is not Presentation.Ui.NativeOwnedSpecialBookMenu book ||
                !book.IsVisibleInTree() || !book.DisplayedValues.Ready) return;
            var panel = book.DisplayedValues;
            var submit = panel.Review && panel.Left == 0;
            var key = submit ? Key.Enter : panel.Left > 0 && panel.Attribute >= 0 && panel.Value < 6 ? Key.Right :
                panel.Review ? Key.Pageup : Key.Pagedown;
            GD.Print($"OPENNV_WALK_BOOK page={panel.Page} points={panel.Left} value={panel.Value} key={key}");
            if (submit) _route.Dequeue();
            KeyPress(key);
            _routeAt = now + 750;
            return;
        }
        if (request == "vigor")
        {
            if (!IsInstanceValid(_tester) || !_tester!.IsVisibleInTree()) return;
            var panel = _tester.DisplayedValues;
            if (!panel.Ready) return;
            var key = panel.Left > 0 && panel.Attribute >= 0 && panel.Value < 6 ? Key.Up : Key.Right;
            if (panel is { Left: 0, Attribute: < 0, Page: > 0 }) _route.Dequeue();
            GD.Print($"OPENNV_WALK_TESTER page={panel.Page} points={panel.Left} value={panel.Value} key={key}");
            KeyPress(key);
            _routeAt = now + 730;
            return;
        }
        if (request.StartsWith("reply:", StringComparison.Ordinal) || request.StartsWith("ifreply:", StringComparison.Ordinal))
        {
            if (request.StartsWith("ifreply:", StringComparison.Ordinal) && !player.ModalInput && !GetTree().Paused)
            {
                _route.Dequeue();
                return;
            }
            var row = int.Parse(request[(request.IndexOf(':') + 1)..], CultureInfo.InvariantCulture);
            if (!player.HexWorldView)
            {
                ClickOfferedChoice("dialogue", row, now);
                return;
            }
            var conversation = GetTree().Root.FindChild("HexDialogue", true, false) as Control;
            if (conversation?.IsVisibleInTree() != true || !conversation.HasMeta("opennv_reply_count") ||
                conversation.GetMeta("opennv_reply_count").AsInt32() < 1) return;
            if (row < 1 || row > 9 || row > conversation.GetMeta("opennv_reply_count").AsInt32())
                throw new InvalidOperationException("Reply outside the visible list.");
            GD.Print($"OPENNV_WALK_REPLY option={row} hex={player.HexWorldView} camera={GetViewport().GetCamera3D()?.Name}");
            if (!player.HexWorldView) throw new InvalidOperationException("Hex conversation left the board.");
            _route.Dequeue();
            KeyPress(Key.Key1 + row - 1);
            _routeAt = now + 1200;
            return;
        }
        if (request is "takeall" or "container-close")
        {
            if (GetTree().Root.FindChild("OwnedContainerMenu", true, false) is not Presentation.Ui.NativeOwnedContainerMenu menu ||
                !menu.IsVisibleInTree() || menu.IsQueuedForDeletion()) return;
            if (menu.TransferError is { } error)
                throw new InvalidOperationException("Container refused the last transfer: " + error);
            var key = _route.Dequeue() == "takeall" ? Key.A : Key.Escape;
            GD.Print($"OPENNV_WALK_CONTAINER key={key}");
            KeyPress(key);
            _routeAt = now + 850;
            return;
        }
        if (request.StartsWith("terminal:", StringComparison.Ordinal))
        {
            if (request == "terminal:back") ClickOfferedChoice("terminal-back", 1, now);
            else ClickOfferedChoice("terminal", int.Parse(request[9..], CultureInfo.InvariantCulture), now);
            return;
        }
        if (request.StartsWith("pipitem:", StringComparison.Ordinal))
        {
            if (GetTree().Root.FindChild("OwnedPipBoy", true, false) is not Presentation.Ui.NativeOwnedPipBoy { InputReady: true } device ||
                !device.IsVisibleInTree()) return;
            ClickInventoryRow(device, int.Parse(_route.Dequeue()[8..], CultureInfo.InvariantCulture));
            _routeAt = now + 850;
            return;
        }
        if (request.StartsWith("pip:", StringComparison.Ordinal))
        {
            if (GetTree().Root.FindChild("OwnedPipBoy", true, false) is not Control { Visible: true } pip ||
                !pip.IsVisibleInTree()) return;
            var selection = Enum.Parse<Key>(_route.Dequeue()[4..], true);
            GD.Print($"OPENNV_WALK_PIP key={selection}");
            KeyPress(selection);
            _routeAt = now + 850;
            return;
        }
        if (request.StartsWith("vats:", StringComparison.Ordinal))
        {
            if (!player.VatsMenuActive || player.VatsExecuting) return;
            var selection = Enum.Parse<Key>(_route.Dequeue()[5..], true);
            GD.Print($"OPENNV_WALK_VATS key={selection}");
            KeyPress(selection);
            _routeAt = now + 1000;
            return;
        }
        if ((GetTree().Paused || player.ModalInput) && !request.StartsWith("pause:", StringComparison.Ordinal) &&
            !(_journal is not null && request == "key:Escape")) return;
        string command = _route.Dequeue();
        var delta = player.GlobalPosition - _lastPosition;
        _lastPosition = player.GlobalPosition;
        GD.Print($"OPENNV_WALK t={elapsed:F2} stage={_opening!.Stage} input={command} at={player.GlobalPosition} " +
            $"delta={delta} forward={-player.Camera.GlobalBasis.Z} hex={player.HexWorldView} canWalk={player.HexViewActive} fight={player.SourceControls.Fighting} drawn={player.WeaponDrawn} grounded={player.IsOnFloor()} " +
            $"grid={player.GridDisplay.Label} tiles={player.HexBoard?.VisibleTiles} reached={player.HexBoard?.ReachedTiles} people={player.HexBoard?.Occupants} left={player.HexBoard?.Remaining} status={player.HexBoard?.Status} rejected={player.HexBoard?.Rejection}");
        var parts = command.Split(':');
        _routeAt = now + 900;
        float Number(int i) => float.Parse(parts[i], CultureInfo.InvariantCulture);
        int Integer(int i) => int.Parse(parts[i], CultureInfo.InvariantCulture);
        var center = GetViewport().GetVisibleRect().GetCenter();
        void Gesture(MouseButton button, Vector2 move)
        {
            PushPointer(new InputEventMouseButton { Position = center, ButtonIndex = button, Pressed = true });
            if (move != Vector2.Zero)
                PushPointer(new InputEventMouseMotion { Position = center + move, Relative = move, ScreenRelative = move });
            PushPointer(new InputEventMouseButton { Position = center + move, ButtonIndex = button, Pressed = false });
        }
        switch (parts[0])
        {
            case "pause":
                _routeAt = now + uint.Parse(parts[1], CultureInfo.InvariantCulture);
                break;
            case "save":
                ControlKey(25);
                break;
            case "load":
                ControlKey(26);
                break;
            case "pov":
                ControlKey(13);
                break;
            case "switch":
                SwitchView(player);
                break;
            case "bodies":
                InspectBodies(player, Number(1));
                break;
            case "use":
                ControlKey(5);
                break;
            case "hold":
                var held = Enum.Parse<Key>(parts[1], true);
                var ms = uint.Parse(parts[2], CultureInfo.InvariantCulture);
                if (ms is 0 or > 30000) throw new InvalidOperationException("Invalid hold duration.");
                _held = held;
                _routeAt = now + ms;
                Input.ParseInputEvent(new InputEventKey { Keycode = held, PhysicalKeycode = held, Pressed = true });
                break;
            case "aim":
                var scale = player.FlatMouseLookScale;
                var motion = new Vector2(Mathf.DegToRad(float.Parse(parts[1], CultureInfo.InvariantCulture)) / scale.Horizontal,
                    Mathf.DegToRad(float.Parse(parts[2], CultureInfo.InvariantCulture)) / scale.Vertical);
                if (!motion.IsFinite()) throw new InvalidOperationException("No mouse look scale.");
                PushPointer(new InputEventMouseMotion { Relative = motion, ScreenRelative = motion });
                if (parts.Length == 4) _routeAt = now + Math.Clamp(uint.Parse(parts[3], CultureInfo.InvariantCulture), 16u, 30000u);
                break;
            case "key":
                KeyPress(Enum.Parse<Key>(parts[1], true));
                break;
            case "control":
                ControlKey(Integer(1));
                break;
            case "home":
                KeyPress(Key.Home);
                break;
            case "pan":
                Gesture(MouseButton.Middle, new(Number(1), Number(2)));
                break;
            case "orbit":
                Gesture(MouseButton.Right, new(Number(1), Number(2)));
                break;
            case "zoom":
                for (int i = 0; i < Math.Abs(Integer(1)); i++)
                    Gesture(Integer(1) > 0 ? MouseButton.WheelDown : MouseButton.WheelUp, Vector2.Zero);
                break;
            case "actor" or "lookactor":
                var worldCamera = GetViewport().GetCamera3D() ?? throw new InvalidOperationException("No world camera.");
                var people = (player.HexActors?.Invoke() ?? []).Where(actor => !worldCamera.IsPositionBehind(actor.GlobalPosition))
                    .OrderBy(actor => actor.GlobalPosition.DistanceSquaredTo(player.GlobalPosition)).ToArray();
                var person = people[parts.Length > 1 ? Integer(1) : 0];
                var chest = person.GlobalPosition + Vector3.Up * (parts.Length > 2 ? Number(2) : 1.1f);
                var cursor = worldCamera.UnprojectPosition(chest);
                GD.Print($"OPENNV_WALK_SPEAKER screen={cursor} actor={person.Name} point={chest}");
                if (!GetViewport().GetVisibleRect().HasPoint(cursor)) throw new InvalidOperationException("Speaker is off-screen.");
                if (parts[0] == "actor") ClickAt(cursor);
                else PushPointer(new InputEventMouseMotion { Position = cursor, GlobalPosition = cursor });
                break;
            case "firebody":
                TryAimAtBody(player, parts[1]);
                break;
            case "point" or "fireat" or "face":
                var scene = GetViewport().GetCamera3D() ?? throw new InvalidOperationException("No world camera.");
                var pos = new Vector3(Number(1), Number(2), Number(3));
                var pointer = scene.UnprojectPosition(pos);
                if (scene.IsPositionBehind(pos) || !GetViewport().GetVisibleRect().HasPoint(pointer))
                    throw new InvalidOperationException("Point is off-screen.");
                GD.Print($"OPENNV_WALK_POINT at={pos} screen={pointer}");
                if (parts[0] == "face")
                    foreach (var pressed in new[] { true, false })
                        PushPointer(new InputEventMouseButton
                        { Position = pointer, GlobalPosition = pointer, ButtonIndex = MouseButton.Right, Pressed = pressed });
                else ClickAt(pointer, parts[0] == "fireat");
                break;
            case "stack":
                var choice = Integer(1) - 1;
                var fan = player.StackPicker;
                if (fan?.ChoicePoint(choice) is not { } centerOfChoice)
                    throw new InvalidOperationException("Requested stack choice is not on the visible page.");
                GD.Print($"OPENNV_WALK_STACK row={choice + 1} total={fan.Choices} at={centerOfChoice}");
                ClickAt(fan.GetGlobalTransformWithCanvas() * centerOfChoice);
                break;
            case "click":
                ClickAt(new(Number(1), Number(2)));
                break;
            case "audio":
                foreach (var source in GetTree().Root.FindChildren("*", "AudioStreamPlayer", true, false)
                    .Concat(GetTree().Root.FindChildren("*", "AudioStreamPlayer3D", true, false)))
                {
                    if (source is AudioStreamPlayer { Playing: true } voice)
                        GD.Print($"OPENNV_WALK_AUDIO {voice.Name} gain={voice.VolumeDb} at={voice.GetPlaybackPosition():F1} stream={voice.Stream?.GetMeta("opennv_owned_media_path", "").AsString()} owner={voice.GetPath()}");
                    if (source is AudioStreamPlayer3D { Playing: true } live)
                        GD.Print($"OPENNV_WALK_AUDIO {live.Name} gain={live.VolumeDb} at={live.GetPlaybackPosition():F1} stream={live.Stream?.GetMeta("opennv_owned_media_path", "").AsString()} distance={player.GlobalPosition.DistanceTo(live.GlobalPosition):F1} owner={live.GetParent()?.Name}");
                }
                break;
            case "trace":
                if (player.HexBoard is { } preview)
                {
                    var end = new Vector3(Number(1), Number(2), Number(3));
                    foreach (var terrain in new[] { true, false })
                    {
                        var path = preview.PreviewRoute(end, terrain);
                        GD.Print($"OPENNV_WALK_PREVIEW static={terrain} from={player.GlobalPosition} to={end} steps={path?.Length} actual=false");
                        if (path is null) continue;
                        foreach (var part in path.Chunk(10))
                            GD.Print($"OPENNV_WALK_LEG static={terrain} " + string.Join(' ', part.Select(t =>
                                $"{t.Center.X:F1},{t.Center.Y:F1},{t.Center.Z:F1}")));
                    }
                }
                break;
            case "survey":
                if (player.HexBoard is { } survey)
                {
                    foreach (var column in survey.Floor.Around(player.GlobalPosition, Number(1)).GroupBy(t => t.Address.X).OrderBy(t => t.Key))
                        GD.Print($"OPENNV_WALK_COLUMN q={column.Key} x={column.First().Center.X:F2} " +
                            string.Join(" ", column.OrderBy(t => t.Center.Z).Select(t => $"{t.Center.Z:F1}@{t.Center.Y:F2}={survey.Describe(t)}")));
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
                    address = (origin?.Address ?? board.Floor.AddressFor(player.GlobalPosition)) + side;
                }
                else if (parts[0] == "tile") address = new(Integer(1), Integer(2));
                else address = board.Floor.AddressFor(new(Number(1), 0, Number(2)));
                var tile = board.VisibleAt(address);
                var target = tile is null ? board.Floor.Ground(address) + Vector3.Up * player.GlobalPosition.Y : board.StandAt(tile);
                var point = camera.UnprojectPosition(target);
                if (camera.IsPositionBehind(target) || !GetViewport().GetVisibleRect().HasPoint(point))
                {
                    if (_journal is null) throw new InvalidOperationException($"Requested hex is not visible on screen at {point}.");
                    _route.Clear();
                    GD.Print($"OPENNV_WALK_OFFSCREEN tile={address} point={point} sent=false remaining=cancelled");
                    break;
                }
                GD.Print($"OPENNV_WALK_CLICK target={target} screen={point} tile={address} supported={tile is not null} offered={tile is not null && board.Offered(tile)} origin={origin?.Address}");
                if (parts[0] == "hover")
                    PushPointer(new InputEventMouseMotion { Position = point, GlobalPosition = point });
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

    private bool _routingPointer;

    // A scripted play check shares a desktop with the operator. Keep stray
    // hardware motion and clicks out of the replay while preserving all the
    // game's input dispatch, mouse look, GUI focus and weapon handling.
    public override void _Input(InputEvent input)
    {
        if (_walking && !_routingPointer && input is InputEventMouse)
            GetViewport().SetInputAsHandled();
    }

    private void PushPointer(InputEventMouse input)
    {
        _routingPointer = true;
        try { GetViewport().PushInput(input, true); }
        finally { _routingPointer = false; }
    }

    private void ClickAt(Vector2 point, bool shift = false)
    {
        PushPointer(new InputEventMouseMotion { Position = point, GlobalPosition = point });
        foreach (var pressed in new[] { true, false })
            PushPointer(new InputEventMouseButton
            { Position = point, GlobalPosition = point, ButtonIndex = MouseButton.Left, Pressed = pressed, ShiftPressed = shift });
    }
}
