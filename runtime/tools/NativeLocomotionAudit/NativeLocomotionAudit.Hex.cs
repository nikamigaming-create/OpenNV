using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.InputSystem;
using OpenNV.Runtime.World.Cells;

public partial class NativeLocomotionAudit
{
    // Synthetic level, healthy test player, real movement settings and native controller.
    // No claim about collision coverage in either campaign.
    private async Task CheckOwnedHex(string root, string campaign)
    {
        RuntimeLiveContentSource.Configure(root, campaign,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var configuration = RuntimeConfiguration.Load();
        DesktopInputMap.Configure(configuration.Player.DesktopInput);
        var scene = new Node3D();
        AddChild(scene);
        void Box(Vector3 position, Vector3 size)
        {
            var body = new StaticBody3D { Position = position };
            body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
            scene.AddChild(body);
        }
        Box(new(0, -0.5f, 0), new(12, 1, 12));
        Box(new(0, 1.5f, -2), new(6, 3, 0.2f));
        var player = new RuntimeNativePlayer { HexPresentation = true };
        var forward = configuration.Player.DesktopInput.MoveForward.Action;
        try
        {
            scene.AddChild(player);
            player.Configure(configuration, Transform3D.Identity);
            player.ConfigureLocomotion(records, () => new GameplayVitals(1, 100, 100, 60, 60, 0, 200));
            // Exercise the camera and physics independently of an NPC outfit.
            player.SetProcess(false);
            player.ConfigurePresentation(records, new FalloutPlayerInventory(),
                () => throw new InvalidOperationException("Unexpected appearance request."), () => Colors.White);
            player.ConfigureCombat(records, new FalloutGlobalState(records.EffectiveRecords("GLOB").Select(FalloutGlobal.Read)),
                () => 1, id => id switch { 13 => 150, 21 => 100, 46 or 72 => 0, _ => throw new NotSupportedException($"Actor value {id}") },
                () => [], _ => throw new InvalidOperationException("Unexpected perk condition."),
                (_, _) => throw new InvalidOperationException("Unexpected player damage."));
            async Task Tick(int count)
            {
                for (var i = 0; i < count; i++)
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                    player.UpdateHexView();
                }
            }
            var floor = new NativeHexFloor();
            foreach (var y in new[] { 0f, 4f })
            {
                floor.AddTriangle(new(-6, y, -6), new(6, y, -6), new(6, y, 6), .8f);
                floor.AddTriangle(new(-6, y, -6), new(-6, y, 6), new(6, y, 6), .8f);
            }
            if (floor.Count != floor.Columns * 2 || floor.Columns < 150 ||
                floor.Tiles.Any(t => NativeHexFloor.Nearest(t.Center) != t.Address))
                throw new InvalidOperationException("Overlapping floors lost height or axial identity.");
            var shortStride = new NativeHexFloor(.4f);
            shortStride.AddTriangle(new(-42, 1, 74), new(-32, 1, 74), new(-37, 1, 88), .8f);
            var middle = new Vector3(-37, 1, 79);
            var local = shortStride.Around(middle, 1.33f).ToHashSet();
            if (shortStride.Count < 450 || local.Count < 40 ||
                shortStride.Tiles.Any(t => shortStride.AddressFor(t.Center) != t.Address ||
                    shortStride.Near(t.Center, .1f) != t ||
                    local.Contains(t) != (Math.Abs(t.Center.X - middle.X) < 1.33f && Math.Abs(t.Center.Z - middle.Z) < 1.33f)))
                throw new InvalidOperationException("Short-stride floor diverged between projection, support and picking.");
            player.SetHexFloor(floor);
            await Tick(10);
            if (!player.IsOnFloor() || GetViewport().GetCamera3D()?.Name != "HexCamera")
                throw new InvalidOperationException($"Hex view did not acquire a grounded player at {player.GlobalPosition}.");
            var eye = player.Camera.Transform;
            if (player.PredictMovementSpeedMeters(true) <= 0)
                throw new InvalidOperationException("Owned player speed is not positive.");
            void Click(Vector3 ground)
            {
                var position = GetViewport().GetCamera3D().UnprojectPosition(ground);
                foreach (var pressed in new[] { true, false })
                {
                    using var click = new InputEventMouseButton
                    {
                        Position = position,
                        GlobalPosition = position,
                        ButtonIndex = MouseButton.Left,
                        Pressed = pressed
                    };
                    GetViewport().PushInput(click, true);
                }
            }
            var start = player.GlobalPosition;
            var diagonal = start + Vector3.Forward.Rotated(Vector3.Up, Mathf.Tau / 6);
            Click(diagonal);
            await Tick(90);
            if (player.GlobalPosition.DistanceTo(diagonal) > 0.02f)
                throw new InvalidOperationException($"Clicked neighbour missed: {player.GlobalPosition} expected {diagonal}.");
            Click(start); await Tick(90);
            Click(start + Vector3.Back * 2); await Tick(90);
            if (player.GlobalPosition.DistanceTo(start + Vector3.Back * 2) > .02f || player.HexBoard!.VisibleTiles < 100)
                throw new InvalidOperationException($"Distant click missed on surveyed floor: {player.GlobalPosition}, visible={player.HexBoard?.VisibleTiles}.");
            Click(start); await Tick(90);
            void Mouse(MouseButton button, Vector2 relative)
            {
                GetViewport().PushInput(new InputEventMouseButton { ButtonIndex = button, Pressed = true }, true);
                GetViewport().PushInput(new InputEventMouseMotion { Relative = relative, ScreenRelative = relative }, true);
                GetViewport().PushInput(new InputEventMouseButton { ButtonIndex = button, Pressed = false }, true);
            }
            Mouse(MouseButton.WheelDown, Vector2.Zero);
            Mouse(MouseButton.Middle, new(150, 11));
            await Tick(2);
            if (player.HexDistance <= 8 || player.HexFocus.DistanceTo(start) < .1f)
                throw new InvalidOperationException("Hex camera failed to pan and zoom.");
            GetViewport().PushInput(new InputEventKey { PhysicalKeycode = Key.Home, Pressed = true }, true);
            Mouse(MouseButton.Right, new(0, 82));
            await Tick(2);
            if (player.HexFocus.DistanceTo(start) > .02f) throw new InvalidOperationException("Recenter lost the player.");
            // Keep the target in view above the wall at this pitch.
            var far = start + Vector3.Forward * 4;
            Click(far);
            float maxX = 0;
            for (var frame = 0; frame < 300; frame++)
            {
                await Tick(1);
                maxX = Math.Max(maxX, Math.Abs(player.GlobalPosition.X));
            }
            if (maxX < 3f || player.GlobalPosition.DistanceTo(far) > .02f)
                throw new InvalidOperationException($"Route did not go around wall: {player.GlobalPosition} maxX={maxX} status={player.HexBoard.Status} reason={player.HexBoard.Rejection}.");
            Click(start); await Tick(300);
            if (player.GlobalPosition.DistanceTo(start) > .02f)
                throw new InvalidOperationException($"Return trip missed: {player.GlobalPosition}.");
            Input.ActionPress(forward); await Tick(1); Input.ActionRelease(forward); await Tick(90);
            if (Math.Abs(player.GlobalPosition.Z + 1) > 0.02f || Math.Abs(player.GlobalPosition.X) > 0.01f ||
                !player.Camera.Transform.IsEqualApprox(eye))
                throw new InvalidOperationException($"Single press changed eye or missed first hex: {player.GlobalPosition}.");
            Input.ActionPress(forward); await Tick(60); Input.ActionRelease(forward); await Tick(40);
            if (Math.Abs(player.GlobalPosition.Z + 1) > .02f ||
                Math.Abs(player.Velocity.Z) > 0.01f)
                throw new InvalidOperationException($"Blocked hex did not stop at wall: {player.GlobalPosition}.");
            player.ApplySourceCamera(eye); await Tick(1);
            if (!player.Camera.Current) throw new InvalidOperationException("Scripted camera lost ownership.");
            player.ReleaseSourceCamera(); await Tick(1);
            if (player.Camera.Current) throw new InvalidOperationException("Hex camera did not resume.");
            player.SetModalInput(true); await Tick(1);
            if (!player.Camera.Current) throw new InvalidOperationException("Modal camera lost ownership.");
            GD.Print($"OPENNV_OWNED_HEX_PASS campaign={campaign} step=1 clickReturn=true floor={floor.Count} visible={player.HexBoard.VisibleTiles} detour={maxX} zoom=true pan=true wallStop={player.GlobalPosition.Z} cameraRestore=true level=synthetic");
        }
        finally
        {
            Input.ActionRelease(forward);
            RemoveChild(scene); scene.Free();
        }
    }
}
