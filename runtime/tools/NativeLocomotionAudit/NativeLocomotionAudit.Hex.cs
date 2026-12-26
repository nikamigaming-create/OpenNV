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
        var actors = new List<CharacterBody3D>();
        var player = new RuntimeNativePlayer { HexPresentation = true, HexActors = () => actors };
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
            CheckSharedEdges(1);
            CheckSharedEdges(.4f);
            var floor = new NativeHexFloor();
            foreach (var y in new[] { 0f, 4f })
            {
                floor.AddTriangle(new(-6, y, -6), new(6, y, -6), new(6, y, 6), .8f);
                floor.AddTriangle(new(-6, y, -6), new(-6, y, 6), new(6, y, 6), .8f);
            }
            if (floor.Count != floor.Columns * 2 || floor.Columns < 150 ||
                floor.Tiles.Any(t => NativeHexFloor.Nearest(t.Center) != t.Address))
                throw new InvalidOperationException("Overlapping floors lost height or axial identity.");
            // Surveyed terrain slopes through a coarse AI plane. It may
            // supply real ground in its columns, never a new map, and never
            // replace a legitimate bridge over the pass.
            var ravine = new NativeHexFloor();
            for (var i = 0; i < 6; ++i)
            {
                var at = new Vector2I(0, i);
                ravine.AddFloor(at, ravine.Ground(at) + Vector3.Up * .85f, Vector3.Up);
                ravine.AddFloor(at, ravine.Ground(at) + Vector3.Up * 4, Vector3.Up);
            }
            Vector3[] terrain = [new(-2, 0, -1), new(2, 0, -1), new(2, .4f, 6), new(-2, 0, -1), new(-2, .4f, 6), new(2, .4f, 6)];
            ravine.RefineTerrain(terrain, .8f, default);
            ravine.RefineTerrain(terrain, .8f, default);
            if (ravine.Columns != 6 || ravine.Count != 18 || ravine.Column(new(1, 0)).Count != 0 ||
                ravine.Route(ravine.Near(Vector3.Zero, .25f)!, ravine.Near(new(0, .34f, 5), .25f)!, .4f, _ => false,
                    new HashSet<(NativeHexFloor.Tile, NativeHexFloor.Tile)>()) is not { Length: 5 })
                throw new InvalidOperationException("Terrain refinement added a route through a missing column or lost the sloped pass.");
            GD.Print($"OPENNV_HEX_TERRAIN_PASS campaign={campaign} columns={ravine.Columns} steps=5 bridge=true border=true");
            var flight = new NativeHexFloor();
            for (var i = 0; i < 8; ++i)
            {
                var address = new Vector2I(0, i);
                flight.AddFloor(address, flight.Ground(address) + Vector3.Down * .7f * i, new Vector3(0, 1, .7f).Normalized());
                flight.AddFloor(address, flight.Ground(address) + Vector3.Down * 8, Vector3.Up);
            }
            flight.AddFloor(new(3, 4), flight.Ground(new(3, 4)) + Vector3.Down * 3, Vector3.Up);
            var surface = new List<NativeHexFloor.Tile>();
            var columns = new Dictionary<Vector2I, NativeHexFloor.Tile>();
            flight.SelectSurface(Vector3.Zero, 9, .8f, columns, surface);
            if (surface.Count != 8 || columns.Count != 8 || surface.Any(t => t.Center.Y <= -5 || t.Address.X != 0))
                throw new InvalidOperationException("Descending surface lost a tread or crossed onto a separate deck.");
            flight.SelectSurface(Vector3.Zero, 9, .6f, columns, surface);
            if (surface.Count != 3 || columns.Count != 3)
                throw new InvalidOperationException("Surface selection reused an earlier descent or crossed an excessive drop.");
            var lowerEnd = Vector3.Down * 4.9f + Vector3.Back * 7;
            flight.SelectSurface(lowerEnd, 9, .8f, columns, surface);
            if (surface.Count != 8 || surface.Any(t => t.Center.Y < -5 || t.Address.X != 0))
                throw new InvalidOperationException("A valid ascent was lost below a second deck.");
            flight.SelectSurface(lowerEnd, 9, .8f, columns, surface, lowerEnd.Y + 1.94f);
            if (surface.Count != 3 || surface.Any(t => t.Center.Y > lowerEnd.Y + 1.94f))
                throw new InvalidOperationException("The ascent selected an invisible floor above the cut plane.");
            // The nearest height is a closed-cover candidate. When it
            // stops supporting a body, both directions must use the tread.
            var overlap = new NativeHexFloor();
            var upper = overlap.AddFloor(new(0, 0), Vector3.Zero, Vector3.Up)!;
            var cover = overlap.AddFloor(new(0, 1), Vector3.Back, Vector3.Up)!;
            var treadUnderCover = overlap.AddFloor(new(0, 1), Vector3.Back + Vector3.Down * .88f, Vector3.Up)!;
            var lower = overlap.AddFloor(new(0, 2), 2 * Vector3.Back + Vector3.Down * 1.76f, Vector3.Up)!;
            var rejected = new HashSet<(NativeHexFloor.Tile, NativeHexFloor.Tile)>();
            var descending = overlap.Route(upper, lower, 1, tile => tile == cover, rejected);
            var ascending = overlap.Route(lower, upper, 1, tile => tile == cover, rejected);
            if (descending is not [var down, _] || ascending is not [var up, _] ||
                down != treadUnderCover || up != treadUnderCover ||
                overlap.Route(upper, lower, .75f, _ => false, rejected) is not null ||
                overlap.Route(upper, lower, 1, t => t == treadUnderCover, rejected) is not null)
                throw new InvalidOperationException("Layered stair routing crossed a blocked cover or lost a valid tread.");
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
            void Click(Vector3 ground, MouseButton button = MouseButton.Left)
            {
                var position = GetViewport().GetCamera3D().UnprojectPosition(ground);
                foreach (var pressed in new[] { true, false })
                {
                    using var click = new InputEventMouseButton
                    {
                        Position = position,
                        GlobalPosition = position,
                        ButtonIndex = button,
                        Pressed = pressed
                    };
                    GetViewport().PushInput(click, true);
                }
            }
            var start = player.GlobalPosition;
            var observer = GetViewport().GetCamera3D().GlobalBasis;
            Click(start + Vector3.Right * 2, MouseButton.Right);
            await Tick(3);
            if (player.GlobalPosition.DistanceTo(start) > .01f || player.Camera.Transform != eye ||
                (-player.GlobalBasis.Z).Dot(Vector3.Right) < .999f ||
                !GetViewport().GetCamera3D().GlobalBasis.IsEqualApprox(observer))
                throw new InvalidOperationException("Facing a landmark moved the player, pitched the eye or turned the board.");
            var diagonal = start + Vector3.Forward.Rotated(Vector3.Up, Mathf.Tau / 6);
            Click(diagonal);
            await Tick(90);
            if (player.GlobalPosition.DistanceTo(diagonal) > 0.02f)
                throw new InvalidOperationException($"Clicked neighbour missed: {player.GlobalPosition} expected {diagonal}.");
            Click(start);
            await Tick(90);
            Click(start + Vector3.Back * 2);
            await Tick(90);
            if (player.GlobalPosition.DistanceTo(start + Vector3.Back * 2) > .02f ||
                player.HexBoard!.VisibleTiles is < 7 or > 19 || player.HexBoard.Floor.Columns < 150)
                throw new InvalidOperationException($"Board survey or two-ring projection failed: {player.GlobalPosition}, visible={player.HexBoard?.VisibleTiles}.");
            var compact = player.HexBoard.VisibleTiles;
            player.TacticalCommand(TacticalAction.Grid);
            await Tick(3);
            if (player.HexGridVisible || player.HexBoard.VisibleTiles != 0 || !player.HexViewActive)
                throw new InvalidOperationException("Hiding the hex surface changed the play mode or retained drawn tiles.");
            Click(start + Vector3.Back);
            await Tick(70);
            if (player.GlobalPosition.DistanceTo(start + Vector3.Back) > .025f)
                throw new InvalidOperationException("Hidden board did not preserve real click movement.");
            player.TacticalCommand(TacticalAction.Grid);
            await Tick(280);
            var full = player.HexBoard.VisibleTiles;
            if (full < 100 || full <= compact || player.HexBoard.Offered(floor.At(new(0, -2), 0, .2f)!))
                throw new InvalidOperationException($"Full projection failed the physical component check. full={full} reached={player.HexBoard.ReachedTiles} compact={compact}.");
            // Two bodies compete for one landing. Neither can use the
            // player's hex or a nearer point through the partition.
            CharacterBody3D Mob(Vector3 at)
            {
                var actor = new CharacterBody3D { Position = at, CollisionLayer = 0, CollisionMask = player.CollisionMask };
                actor.AddChild(new CollisionShape3D
                {
                    Shape = new CapsuleShape3D { Height = .8f, Radius = .16f },
                    Position = new(0, .4f, 0)
                });
                scene.AddChild(actor);
                actors.Add(actor);
                return actor;
            }
            var one = Mob(new(-.11f, .002f, -.93f));
            var two = Mob(new(.29f, .002f, -.84f));
            var separatedMob = Mob(new(0, .002f, -3));
            await Tick(4);
            using (var edgeA = new NativeCapsuleNavigation.EdgeQuery(one, player.PhysicalStepHeight, .2f, _ => true))
            using (var edgeB = new NativeCapsuleNavigation.EdgeQuery(two, player.PhysicalStepHeight, .2f, _ => true))
            using (var edgeC = new NativeCapsuleNavigation.EdgeQuery(separatedMob, player.PhysicalStepHeight, .2f, _ => true))
            {
                var blocked = player.HexBoard.ClaimActorPad(separatedMob, 0, edgeC,
                    p => Math.Abs(p.X) < .1f && Math.Abs(p.Z + 1) < .1f);
                if (blocked is not null) throw new InvalidOperationException("Mob reserved a pad through a wall.");
                var a = player.HexBoard.ClaimActorPad(one, 0, edgeA);
                var b = player.HexBoard.ClaimActorPad(two, 0, edgeB);
                if (a is not { } padA || b is not { } padB || padA.DistanceTo(Vector3.Forward) > .03f ||
                    padA.DistanceTo(padB) < .95f || padB.DistanceTo(player.GlobalPosition) < .98f ||
                    player.HexBoard.ClaimActorPad(one, 0, edgeA) != padA)
                    throw new InvalidOperationException($"Mob pad choice or reservation was unstable. a={a} b={b}");
                for (var tick = 0; tick < 28; ++tick)
                {
                    await Tick(1);
                    one.MoveAndCollide((padA - one.GlobalPosition).LimitLength(.035f));
                    two.MoveAndCollide((padB - two.GlobalPosition).LimitLength(.035f));
                }
                if (one.GlobalPosition.DistanceTo(padA) > .04f || two.GlobalPosition.DistanceTo(padB) > .04f)
                    throw new InvalidOperationException("The reserved pads could not be physically reached.");
                GD.Print($"OPENNV_HEX_MOB_PASS campaign={campaign} first={padA} second={padB} exclusive=true throughWall=false");
            }
            foreach (var actor in actors) actor.QueueFree();
            actors.Clear();
            player.TacticalCommand(TacticalAction.Grid);
            player.GridDisplay.Resize(-1);
            await Tick(35);
            if (player.HexBoard.VisibleTiles is < 2 or > 7) throw new InvalidOperationException("One-ring display spilled outside legal neighbors.");
            player.GridDisplay.Resize(1);
            GD.Print($"OPENNV_HEX_COMPONENT_PASS campaign={campaign} compact={compact} full={full} columns={floor.Columns} hiddenWalk=true wall=true radius=true");
            Click(start);
            await Tick(90);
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
            var heading = player.GlobalBasis;
            Mouse(MouseButton.Right, new(0, 82));
            await Tick(2);
            if (!player.GlobalBasis.IsEqualApprox(heading)) throw new InvalidOperationException("Orbit drag also turned the actor.");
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
            Click(start);
            await Tick(300);
            if (player.GlobalPosition.DistanceTo(start) > .02f)
                throw new InvalidOperationException($"Return trip missed: {player.GlobalPosition}.");
            Input.ActionPress(forward);
            await Tick(1);
            Input.ActionRelease(forward);
            await Tick(90);
            if (Math.Abs(player.GlobalPosition.Z + 1) > 0.02f || Math.Abs(player.GlobalPosition.X) > 0.01f ||
                !player.Camera.Transform.IsEqualApprox(eye))
                throw new InvalidOperationException($"Single press changed eye or missed first hex: {player.GlobalPosition}.");
            Input.ActionPress(forward);
            await Tick(60);
            Input.ActionRelease(forward);
            await Tick(40);
            if (Math.Abs(player.GlobalPosition.Z + 1) > .02f ||
                Math.Abs(player.Velocity.Z) > 0.01f)
                throw new InvalidOperationException($"Blocked hex did not stop at wall: {player.GlobalPosition}.");
            player.ApplySourceCamera(eye);
            await Tick(1);
            if (!player.Camera.Current) throw new InvalidOperationException("Scripted camera lost ownership.");
            player.ReleaseSourceCamera();
            await Tick(1);
            if (player.Camera.Current) throw new InvalidOperationException("Hex camera did not resume.");
            var beforeMenu = player.GlobalPosition;
            var boardCamera = GetViewport().GetCamera3D();
            player.SetModalInput(true);
            Click(start);
            await Tick(3);
            if (!player.HexWorldView || player.HexViewActive || !player.ModalInput ||
                boardCamera != GetViewport().GetCamera3D() || player.GlobalPosition.DistanceTo(beforeMenu) > .01f)
                throw new InvalidOperationException("Modal input changed the hex projection or admitted a step.");
            player.SetModalInput(false);
            await Tick(3);
            if (!player.HexViewActive || boardCamera != GetViewport().GetCamera3D() ||
                player.GlobalPosition.DistanceTo(beforeMenu) > .01f || player.HexBoard.Remaining != 0)
                throw new InvalidOperationException("Closing the menu lost hex control or replayed a blocked click.");
            // A wall just inside the nominal hex centerline leaves enough
            // clearance for a full capsule slightly to one side of center.
            await CheckHexLoot(player, Tick, Click);
            var reused = player.HexBoard!.ReusedSweeps;
            var visible = player.HexBoard.VisibleTiles;
            // A knockback can land on real collision just beyond a surveyed
            // patch. Exercise a return click, held movement and a wall between
            // the stranded player and the nearest tile, with the same camera.
            var edge = new NativeHexFloor();
            for (int z = -1; z <= 1; z++) edge.AddFloor(new(0, z), new(0, 0, z), Vector3.Up);
            player.SetHexFloor(edge);
            player.GlobalPosition = new(0, start.Y, 2.65f);
            await Tick(5);
            if (!player.HexBoard!.OffGrid) throw new InvalidOperationException("Off-grid landing was snapped to a tile.");
            Click(beforeMenu);
            await Tick(100);
            if (player.HexBoard.OffGrid || player.GlobalPosition.DistanceTo(beforeMenu) > .03f)
                throw new InvalidOperationException($"Return from an unsupported column failed at {player.GlobalPosition}.");
            player.GlobalPosition = new(0, start.Y, 3.5f);
            await Tick(4);
            Input.ActionPress(forward);
            await Tick(75);
            Input.ActionRelease(forward);
            await Tick(40);
            if (player.HexBoard.OffGrid || player.GlobalPosition.DistanceTo(beforeMenu) > .03f)
                throw new InvalidOperationException($"Held input did not rejoin the board at {player.GlobalPosition}.");
            var separated = new NativeHexFloor();
            separated.AddFloor(new(0, -3), new(0, 0, -3), Vector3.Up);
            player.SetHexFloor(separated);
            await Tick(6);
            Click(new(0, 0, -3));
            await Tick(45);
            if (!player.HexBoard!.OffGrid || player.HexBoard.Remaining != 0 ||
                player.GlobalPosition.DistanceTo(beforeMenu) > .03f)
                throw new InvalidOperationException("A board reentry crossed a wall or moved without a verified edge.");
            GD.Print($"OPENNV_HEX_REENTRY_PASS campaign={campaign} click=true held=true wall=true");
            var corridor = new NativeHexFloor();
            for (var z = -1; z <= 3; z++) corridor.AddFloor(new(0, z), new(0, 0, z), Vector3.Up);
            var radius = player.PhysicalRadius * player.PhysicalShapeScale;
            Box(new(radius + .025f, 1.3f, 1), new(.1f, 2.6f, .84f));
            Box(new(-radius - .24f, 1.3f, 1), new(.1f, 2.6f, .84f));
            // Keep the landing pad clear of the end wall. The interior
            // transit tile deliberately clips both sides of the passage.
            Box(new(0, 1.3f, 2.67f), new(2, 2.6f, .12f));
            player.SetHexFloor(corridor);
            var threshold = new Area3D { Position = new(0, .06f, 2), CollisionLayer = player.CollisionMask };
            threshold.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new(.9f, .12f, .65f) } });
            scene.AddChild(threshold);
            bool opened = false;
            player.HexAction = collider => collider == threshold
                ? new(threshold, new(opened ? "Close" : "Open", "Test", null), false, opened) : null;
            await Tick(12);
            var overThreshold = GetViewport().GetCamera3D().UnprojectPosition(new(0, 0, 2));
            GetViewport().PushInput(new InputEventMouseMotion { Position = overThreshold, GlobalPosition = overThreshold }, true);
            await Tick(4);
            if (player.HexBoard.PointedAction?.Root != threshold)
                throw new InvalidOperationException("Closed door lost its activation target.");
            opened = true;
            if (player.HexBoard.Offered(corridor.At(new(0, 1), 0, .2f)!))
                throw new InvalidOperationException("A partial tile against a wall was offered as a free pad.");
            Click(new(0, 0, 1));
            await Tick(35);
            if (player.GlobalPosition.DistanceTo(beforeMenu) > .025f)
                throw new InvalidOperationException("A wall-clipped pad admitted a destination click.");
            player.TacticalCommand(TacticalAction.Grid);
            await Tick(3);
            Click(new(0, 0, 1));
            await Tick(35);
            if (player.HexGridVisible || player.GlobalPosition.DistanceTo(beforeMenu) > .025f || player.HexBoard.Remaining != 0)
                throw new InvalidOperationException("Hiding the board admitted a wall-clipped landing.");
            player.TacticalCommand(TacticalAction.Grid);
            player.TacticalCommand(TacticalAction.Grid);
            await Tick(8);
            Click(new(0, 0, 2));
            var inset = 0f;
            for (int frame = 0; frame < 110; ++frame)
            {
                await Tick(1);
                var pose = player.GlobalPosition;
                if (pose.Z is < .6f or > 1.4f) continue;
                inset = Math.Max(inset, -pose.X);
                if (pose.X > -.02f || pose.X < -.195f)
                    throw new InvalidOperationException($"Hex motion penetrated a corridor wall at {pose}.");
            }
            if (inset < .02f || player.GlobalPosition.DistanceTo(new(0, start.Y, 2)) > .025f)
                throw new InvalidOperationException($"Capsule caught the side wall at {player.GlobalPosition}, inset={inset}, reason={player.HexBoard!.Rejection}.");
            Click(new(0, 0, 3));
            await Tick(65);
            if (player.GlobalPosition.Z > 2.03f || player.HexBoard!.Remaining != 0)
                throw new InvalidOperationException("A full-height end wall admitted a blocked click.");
            Click(beforeMenu);
            await Tick(120);
            if (player.GlobalPosition.DistanceTo(beforeMenu) > .025f)
                throw new InvalidOperationException($"Side clearance failed on return at {player.GlobalPosition}.");
            player.HexAction = null;
            GD.Print($"OPENNV_HEX_SIDE_PASS campaign={campaign} inset={inset} return=true endWall=true threshold=true");
            // Two risers fit within a single inclined tile. The interpolated
            // destination can be higher than the tread under the capsule.
            var tread = player.PhysicalStepHeight * .76f;
            for (int step = 0; step < 4; step++)
            {
                var height = (step + 1) * tread;
                Box(new(4, height / 2, 3.08f - .5f * step), new(2, height, .5f));
            }
            await Tick(3);
            using var stairs = new NativeCapsuleNavigation.EdgeQuery(player, player.PhysicalStepHeight, .2f, _ => true);
            var foot = new Vector3(4, start.Y, 4);
            var top = foot + Vector3.Forward * 2.55f + Vector3.Up * (4 * tread);
            if (!stairs.ValidateDirectSegment(foot, top, out var high, out var ascent) || high.DistanceTo(top) > .025f)
                throw new InvalidOperationException($"Stair ascent stopped at {high} ({ascent}): {stairs.RejectedContact}");
            if (!stairs.ValidateDirectSegment(high, foot, out var low, out var descent) || low.DistanceTo(foot) > .025f)
                throw new InvalidOperationException($"Stair descent stopped at {low} ({descent}): {stairs.RejectedContact}");
            // A vertical normal describes each tread, including a point
            // too close to the next riser for a player at exact tile center.
            Box(new(4, 2 * tread, .83f), new(2, 4 * tread, 1));
            var steps = new NativeHexFloor();
            var heights = new[] { 4 * tread, 3 * tread, tread, 0 };
            for (int z = 1; z <= 4; z++)
            {
                var address = new Vector2I(4, z - 2);
                steps.AddFloor(address, steps.Ground(address) + Vector3.Up * heights[z - 1], Vector3.Up);
            }
            var first = steps.Ground(new(4, 2));
            var last = steps.Ground(new(4, -1)) + Vector3.Up * heights[0];
            player.GlobalPosition = first;
            player.SetHexFloor(steps);
            await Tick(12);
            // The first landing has a clear centre but its outer corner
            // at x=2.887 hangs off the x=3 edge. It cannot be a destination.
            Click(last);
            await Tick(40);
            if (player.GlobalPosition.DistanceTo(first) > .04f || player.HexBoard!.Remaining != 0)
                throw new InvalidOperationException("The board offered a stair landing with an unsupported outer corner.");
            Box(new(2.82f, 2 * tread, 1.08f), new(.36f, 4 * tread, 1.5f));
            await Tick(4);
            Click(last);
            await Tick(120);
            if (player.GlobalPosition.DistanceTo(last) > .04f || player.HexBoard!.Remaining != 0)
                throw new InvalidOperationException($"Stair click stopped at {player.GlobalPosition}: {player.HexBoard!.Status} {player.HexBoard.Rejection}.");
            var lip = new Vector2I(4, 1);
            var falseCover = steps.AddFloor(lip, steps.Ground(lip) + Vector3.Up * heights[0], Vector3.Up)!;
            player.SetHexFloor(steps);
            await Tick(15);
            if (player.HexBoard!.VisibleAt(lip) is not { } exposed || exposed == falseCover ||
                Math.Abs(exposed.Center.Y - tread) > .01f)
                throw new InvalidOperationException("A missing upper surface hid the physically supported step.");
            Click(first);
            await Tick(120);
            if (player.GlobalPosition.DistanceTo(first) > .04f || player.HexBoard!.Remaining != 0)
                throw new InvalidOperationException($"Return click stopped at {player.GlobalPosition}: {player.HexBoard!.Status} {player.HexBoard.Rejection}.");
            GD.Print($"OPENNV_HEX_COVER_PASS campaign={campaign} uniqueColumn=true exposedTread=true blockedRejected=true");
            GD.Print($"OPENNV_HEX_STAIRS_PASS campaign={campaign} rise={high.Y - low.Y} return=true clicked=true");
            GD.Print($"OPENNV_OWNED_HEX_PASS campaign={campaign} step=1 clickReturn=true floor={floor.Count} visible={visible} reusedSweeps={reused} detour={maxX} zoom=true pan=true wallStop={beforeMenu.Z} cameraRestore=true modalPreservesBoard=true level=synthetic");
        }
        finally
        {
            Input.ActionRelease(forward);
            RemoveChild(scene);
            scene.Free();
        }
    }
}
