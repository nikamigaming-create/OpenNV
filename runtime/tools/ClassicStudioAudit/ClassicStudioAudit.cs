using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Campaigns.Fallout2.CharacterStart;
using OpenNV.Runtime.Campaigns.NewVegas.Opening;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.CharacterCreation;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicStudioAudit : Node
{
    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-classic-studio-" + Guid.NewGuid().ToString("N"));
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length is not (4 or 5) || args.Length == 5 && args[4] is not ("--walk" or "--views" or "--talk" or "--encounter" or "--interior" or "--control" or "--lift" or "--journey"))
                throw new ArgumentException("Provide classic install, New Vegas Data, campaign, private output directory and optional --walk, --views, --talk, --interior, --control, --lift, --journey or --encounter.");
            var campaign = args[2];
            var save = Path.Combine(temporary, "campaign.json");
            var studio = args.Last() == "--talk" ? Presentation.Speech.RuntimeVoiceStudio.Start(this) : null;
            if (campaign == "fallout-1")
            {
                var browser = new ClassicWorldBrowser { ShowsFilms = false };
                AddChild(browser);
                browser.Configure(Fallout1OwnedContentSource.LoadInstall(args[0]), save, args[1]);
            }
            else if (campaign == "fallout-2")
            {
                var host = new Fo2CharacterStartHost();
                host.Configure(args[0], save, args[1]);
                AddChild(host);
            }
            else throw new ArgumentException("Studio audit campaign must be classic Fallout.");
            async Task Settle()
            {
                for (var frame = 0; frame < 6; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            }
            void Click(Control control)
            {
                var point = control.GetGlobalRect().GetCenter();
                GetViewport().PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
                foreach (var pressed in new[] { true, false })
                    GetViewport().PushInput(new InputEventMouseButton
                    {
                        Position = point,
                        GlobalPosition = point,
                        ButtonIndex = MouseButton.Left,
                        Pressed = pressed
                    }, true);
            }
            void Key(Godot.Key key)
            {
                foreach (var pressed in new[] { true, false })
                    GetViewport().PushInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
            }
            await Settle();
            if (args.Length == 5)
            {
                var choose = FindChild("ClassicCharacterSelection", true, false) as Button
                    ?? throw new InvalidOperationException("Source character selection is absent.");
                Click(choose);
                await Settle();
                var selection = FindChild("SaveCharacterChoice", true, false) as Button
                    ?? throw new InvalidOperationException("Source premade acceptance is absent.");
                Click(selection);
                await Settle();
                var begin = FindChild("ClassicEnterWorld", true, false) as Button
                    ?? throw new InvalidOperationException("Native campaign entry is absent.");
                if (begin.Disabled) throw new InvalidOperationException("Source character was not accepted.");
                var preview = FindChildren("*", "", true, false).OfType<ClassicWorldPreview>().Single();
                Click(begin);
                await Settle();
                var controller = FindChildren("*", "", true, false).OfType<ClassicPlayerController>().Single();
                var player = controller.Player;
                var world = controller.GetParent<ClassicWorldPreview>();
                if (preview.SourceSha256 == player.Level.Sha256 &&
                    preview.GetMeta("source_elevation").AsInt32() == player.Elevation && !ReferenceEquals(preview, world))
                    throw new InvalidOperationException("Begin duplicated its matching source preview world.");
                if (args[4] == "--journey")
                {
                    await CheckJourney(controller, Key, Settle, Click);
                    GetTree().Quit();
                    return;
                }
                if (args[4] == "--views")
                {
                    await CheckViews(controller, Key, Settle);
                    GetTree().Quit();
                    return;
                }
                var origin = player.Tile;
                var blocked = world.Navigation.Blocked.Order().ToArray();
                var candidates = ClassicHexGrid.Neighbors(origin).Where(player.Walkable.Contains)
                    .Select(tile => new { Tile = tile, Point = world.Camera.UnprojectPosition(world.Relief.Foot(Fo1HexMath.Center(tile))) })
                    .Where(row => GetViewport().GetVisibleRect().Grow(-16).HasPoint(row.Point) &&
                        row.Point.Y < GetViewport().GetVisibleRect().Size.Y - controller.Hud.Size.Y * controller.Hud.Scale.Y &&
                        ClassicWorldPicking.Item(world, player, row.Point) is null).ToArray();
                if (candidates.Length == 0) throw new InvalidOperationException("No visible unobstructed adjacent source floor for ordinary pointer movement.");
                var destination = candidates[0];
                GetViewport().PushInput(new InputEventMouseMotion { Position = destination.Point, GlobalPosition = destination.Point }, true);
                foreach (var pressed in new[] { true, false })
                    GetViewport().PushInput(new InputEventMouseButton
                    {
                        Position = destination.Point,
                        GlobalPosition = destination.Point,
                        ButtonIndex = MouseButton.Left,
                        Pressed = pressed
                    }, true);
                var until = Time.GetTicksMsec() + 8000;
                while (player.Tile != destination.Tile || player.Moving)
                {
                    if (Time.GetTicksMsec() >= until) throw new InvalidOperationException("Ordinary floor click did not complete its source hex movement: " + player.Status);
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                }
                if (!blocked.SequenceEqual(world.Navigation.Blocked.Order()) || player.CompletedSteps == 0)
                    throw new InvalidOperationException("Movement changed the source blocking field or skipped the native step owner.");
                await Settle();
                if (args[3] != "-")
                {
                    Directory.CreateDirectory(args[3]);
                    using var image = GetViewport().GetTexture().GetImage();
                    if (image.SavePng(Path.Combine(args[3], campaign + "-walk.png")) != Error.Ok)
                        throw new IOException("Native walk image could not be saved.");
                }
                GD.Print($"OPENNV_CLASSIC_NATIVE_WALK_PASS campaign={campaign} sourceStart=true sourcePremade=true pointer=true from={origin} to={player.Tile} steps={player.CompletedSteps} blocking=unchanged presentationFailures={world.Unresolved.Count} campaignComplete=false");
                if (args[4] == "--talk" && campaign == "fallout-2")
                {
                    await CheckConversation(controller, args[3], studio, Settle, Key);
                    GetTree().Quit();
                    return;
                }
                if (args[4] is "--encounter" or "--interior" or "--control" or "--lift" or "--talk")
                {
                    async Task MoveTo(int tile, bool expectExit = false)
                    {
                        var active = GetTree().Root.FindChild("ClassicPlayerController", true, false) as ClassicPlayerController
                            ?? throw new InvalidOperationException("Native player controller disappeared.");
                        var scene = active.GetParent() as ClassicWorldPreview
                            ?? throw new InvalidOperationException("Native controller has no source world.");
                        var foot = scene.Relief.Foot(Fo1HexMath.Center(tile));
                        scene.Camera.StopShot();
                        scene.Camera.Focus = foot + Vector3.Up * .7f;
                        await Settle();
                        var point = scene.Camera.UnprojectPosition(foot);
                        if (scene.Relief.Pick(scene.Camera.ProjectRayOrigin(point), scene.Camera.ProjectRayNormal(point)) != tile)
                            throw new InvalidDataException("Projected floor does not round-trip to the requested source tile.");
                        foreach (var pressed in new[] { true, false }) GetViewport().PushInput(new InputEventMouseButton
                        { Position = point, GlobalPosition = point, ButtonIndex = MouseButton.Left, Pressed = pressed }, true);
                        var deadline = Time.GetTicksMsec() + 90000;
                        var peak = active.PlayerPosition.Y;
                        while (IsInstanceValid(active) && active.IsInsideTree() && (active.Player.Tile != tile || active.Player.Moving))
                        {
                            if (Time.GetTicksMsec() >= deadline) throw new InvalidOperationException("Ordinary source approach timed out: " + active.Player.Status);
                            peak = Math.Max(peak, active.PlayerPosition.Y);
                            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                        }
                        if (expectExit)
                        {
                            if (peak + .01f < foot.Y) throw new InvalidOperationException("The player crossed below the visible landing.");
                            GD.Print($"OPENNV_CLASSIC_EXIT_WALK tile={tile} rise={foot.Y} peak={peak} pointer=true");
                            for (var frame = 0; frame < 12; frame++) await Settle();
                        }
                    }
                    if (args[4] is "--control" or "--lift" or "--talk")
                    {
                        var control = player.Level.Objects.TopLevelObjects.Where(row => player.Animations.Interactive(row.Serial))
                            .OrderBy(row => ClassicHexGrid.Distance(player.Tile, row.Tile)).First();
                        var root = world.GetChildren().OfType<Node3D>().Single(item => item.HasMeta("source_serial") &&
                            item.GetMeta("source_serial").AsInt32() == control.Serial && item is not Sprite3D);
                        var extent = ClassicSceneryPlacement.Bounds(root);
                        async Task Trigger(bool examine)
                        {
                            world.Camera.StopShot();
                            world.Camera.Focus = extent.GetCenter();
                            foreach (var rotation in new[] { -.45f, .97f, -1.45f, 2.25f, -2.8f })
                            {
                                world.Camera.InspectOrbit(rotation, .89f);
                                await Settle();
                                foreach (var fraction in new[] { .55f, .24f, .73f })
                                {
                                    var at = extent.GetCenter();
                                    at.Y = extent.Position.Y + extent.Size.Y * fraction;
                                    var point = world.Camera.UnprojectPosition(at);
                                    if (ClassicWorldPicking.Item(world, player, point)?.Serial != control.Serial) continue;
                                    var previous = player.Animations.Save().Entries.Single(e => e.Map == player.MapPath && e.Serial == control.Serial).ConsumedEvents.Length;
                                    foreach (var pressed in new[] { true, false })
                                        GetViewport().PushInput(new InputEventMouseButton
                                        {
                                            Position = point,
                                            GlobalPosition = point,
                                            ButtonIndex = MouseButton.Left,
                                            Pressed = pressed,
                                            ShiftPressed = examine
                                        }, true);
                                    await Settle();
                                    var until = Time.GetTicksMsec() + 30000;
                                    while (player.Moving && Time.GetTicksMsec() < until) await Settle();
                                    if (player.Moving) throw new InvalidDataException("The scripted control was unreachable.");
                                    var entry = player.Animations.Save().Entries.Single(e => e.Map == player.MapPath && e.Serial == control.Serial);
                                    var last = entry.ConsumedEvents.LastOrDefault();
                                    if (last?.Action != (examine ? 3 : 6) || entry.ConsumedEvents.Length != previous + 1)
                                        throw new InvalidDataException($"The pointer did not dispatch control {control.Serial} examine={examine} last={last?.Action} tile={player.Tile} status={player.Status}. {entry.Failure}");
                                    return;
                                }
                            }
                            throw new InvalidDataException("The active control has no unobstructed mesh pick.");
                        }
                        void Report(string phase)
                        {
                            var state = player.Animations.Save().Entries.Single(e => e.Map == player.MapPath && e.Serial == control.Serial);
                            var elapsed = player.Doors.CurrentGameTime;
                            GD.Print($"OPENNV_CONTROL_PICK_{phase} clock={elapsed} localKeys={state.ScriptState?.ScriptLocalVariables.Count} " +
                                $"effects={player.Sounds.ActiveCount} floating={controller.Hud.FloatingCount} doors=" +
                                string.Join(",", player.Doors.Serials.Select(s => $"{s}={player.Doors.Pose(s).Open}/{player.Doors.Pose(s).Direction}")) +
                                $" failed={string.Join(", ", player.Doors.Failures.Take(2))} scripted={string.Join(", ", player.Actors.Failures.Take(1))}");
                        }
                        var before = player.Doors.Serials.ToDictionary(serial => serial, player.Doors.Pose);
                        Report("BEFORE");
                        await Trigger(true);
                        await Trigger(false);
                        Report("EARLY");
                        if (ClassicHexGrid.Distance(player.Tile, control.Tile) > 1 || before.Any(pair => player.Doors.Pose(pair.Key) != pair.Value))
                            throw new InvalidDataException("The initial control transaction was not gated by game time.");
                        // Test the second mouse transaction with an elapsed-time
                        // fixture. Shift pending timers by the same interval, so the
                        // next actor callback still runs after the original delay.
                        // ClassicInteractionProbe exercises every individual tick.
                        const int day = 864000;
                        var saved = player.Doors.Save();
                        var clock = saved.Clock ?? throw new InvalidDataException("No active game clock.");
                        if (clock.Failure is not null || player.Actors.Failures.Any())
                            throw new InvalidDataException("Ambient scripts stopped before the interaction.");
                        player.Doors.Restore(saved with
                        {
                            Clock = clock with
                            {
                                Timers = clock.Timers with
                                {
                                    CurrentTick = checked(clock.Timers.CurrentTick + day),
                                    Pending = clock.Timers.Pending.Select(timer => timer with { DueTick = checked(timer.DueTick + day) }).ToArray()
                                }
                            }
                        });
                        Report("TOMORROW");
                        await Trigger(false);
                        Report("LATE");
                        var opened = before.Keys.Single(serial => !before[serial].Open && player.Doors.Pose(serial).Open);
                        var doorDeadline = Time.GetTicksMsec() + 12000;
                        while (player.Doors.Pose(opened).Direction != 0 && Time.GetTicksMsec() < doorDeadline)
                            await Settle();
                        if (player.Doors.Pose(opened).Direction != 0 || !player.Walkable.Contains(player.Doors.Definition(opened).Object.Tile))
                            throw new InvalidDataException("Target door did not reach its passable final pose.");
                        GD.Print($"OPENNV_CONTROL_PICK_PASS serial={control.Serial} door={opened} firstRefused=true elapsedDayFixture=true player={player.Tile} " +
                            $"frames={player.Doors.Definition(opened).Frames} errors={world.Unresolved.Count}");
                    }
                    var exits = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == player.Elevation &&
                        Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) && row.InstanceValues.Count == 4 && row.InstanceValues[0] > 0)
                        .Where(row => player.Walkable.Contains(row.Tile))
                        .Select(row => (Object: row, Path: ClassicHexGrid.Path(player.Tile, row.Tile, player.Walkable),
                            Destination: player.Catalog.Load(player.Catalog.ResolveMap(row.InstanceValues[0]))))
                        .Where(row => row.Path.Length > 0 && (args[4] != "--encounter" || row.Destination.Objects.TopLevelObjects.Any(actor =>
                            actor.Prototype.ObjectType == 1 && actor.Inventory.Count == 0 && actor.InstanceValues.Count == 11 && !ClassicCritterInstance.Read(actor).Dead)))
                        .OrderBy(row => row.Path.Length).ToArray();
                    if (exits.Length == 0) throw new NotSupportedException("No ordinary walkable exit reaches a destination matching the test.");
                    var next = exits[0];
                    await MoveTo(next.Object.Tile, expectExit: true);
                    var live = GetTree().Root.FindChild("ClassicPlayerController", true, false) as ClassicPlayerController
                        ?? throw new InvalidOperationException("Source exit did not publish its next player controller.");
                    if (live.Player.MapPath != next.Destination.Path) throw new InvalidOperationException("Source exit did not reach its authored destination.");
                    var combatWorld = (ClassicWorldPreview)live.GetParent();
                    if (args[4] is "--interior" or "--control" or "--lift" or "--talk")
                    {
                        var arrivedAt = live.Player.Tile;
                        foreach (var mode in new[] { "hex", "eye" })
                        {
                            await Settle();
                            if (combatWorld.Camera.FirstPerson != (mode == "eye") || live.Player.Tile != arrivedAt)
                                throw new InvalidDataException("Camera change affected the active player.");
                            if (args[3] != "-")
                            {
                                using var frame = GetViewport().GetTexture().GetImage();
                                if (frame.SavePng(Path.Combine(args[3], campaign + "-" + mode + ".png")) != Error.Ok)
                                    throw new IOException("Cannot capture the requested interior view.");
                            }
                            Key(Godot.Key.V);
                        }
                        await Settle();
                        if (args[4] is "--lift" or "--talk")
                        {
                            await CheckLift(live, args[3], Settle, Key, Click);
                            if (args[4] == "--talk")
                                await CheckConversation((ClassicPlayerController)GetTree().Root.FindChild("ClassicPlayerController", true, false),
                                    args[3], studio, Settle, Key);
                            GetTree().Quit();
                            return;
                        }
                        if (combatWorld.Camera.FirstPerson) throw new InvalidDataException("V did not restore overhead view.");
                        GD.Print($"OPENNV_CLASSIC_INTERIOR_PASS map={live.Player.MapPath} tile={arrivedAt} modelsMissing={combatWorld.MissingModels} errors={combatWorld.Unresolved.Count} cameras=hex,eye,hex first={combatWorld.Unresolved.FirstOrDefault()}");
                        GetTree().Quit();
                        return;
                    }
                    using var combatExcerpt = PlayExcerpt.Begin(this);
                    var targets = live.Player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 &&
                        row.Elevation == live.Player.Elevation && row.Inventory.Count == 0 && row.InstanceValues.Count == 11 && !ClassicCritterInstance.Read(row).Dead)
                        .Select(row => (Source: row, Actor: (Tile: live.Player.ActorMotion.CurrentTile(row), Rotation: live.Player.ActorMotion.Rotation(live.Player.MapPath, row))))
                        .Select(row => (row.Source, Front: ClassicHexGrid.Neighbor(row.Actor.Tile, row.Actor.Rotation)))
                        .Where(row => live.Player.Walkable.Contains(row.Front))
                        .Select(row => (row.Source, row.Front, Path: ClassicHexGrid.Path(live.Player.Tile, row.Front, live.Player.Walkable)))
                        .Where(row => row.Path.Length > 0).OrderBy(row => row.Path.Length).ToArray();
                    if (targets.Length == 0) throw new NotSupportedException("No source target has an ordinary reachable frontal hex.");
                    var chosen = targets[0];
                    await ApproachOnFoot(live, chosen.Front, Key, Settle);
                    // A timed source walk can finish while the player approaches.
                    // Follow the live actor using the same ordinary click path.
                    for (var approach = 0; approach < 3; approach++)
                    {
                        var untilStill = Time.GetTicksMsec() + 8000;
                        while (live.Player.ActorMotion.Moving(chosen.Source.Serial) && Time.GetTicksMsec() < untilStill)
                            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                        var now = (chosen.Source.Serial, Tile: live.Player.ActorMotion.CurrentTile(chosen.Source), Rotation: live.Player.ActorMotion.Rotation(live.Player.MapPath, chosen.Source));
                        var front = ClassicHexGrid.Neighbor(now.Tile, now.Rotation);
                        GD.Print($"OPENNV_ENCOUNTER_APPROACH actor={now.Serial} location={now.Tile} front={front} player={live.Player.Tile} " +
                            $"moving={live.Player.ActorMotion.Moving(now.Serial)} failures={string.Join(" | ", live.Player.Actors.Failures.Distinct().Take(3))}");
                        if (live.Player.Tile == front) break;
                        if (!live.Player.Walkable.Contains(front)) throw new NotSupportedException("Live actor has turned to a blocked frontal hex.");
                        await ApproachOnFoot(live, front, Key, Settle);
                    }
                    var actorRoot = combatWorld.GetChildren().OfType<Node3D>().First(row => row.HasMeta("source_serial") &&
                        row.GetMeta("source_serial").AsInt32() == chosen.Source.Serial && row is not Sprite3D);
                    Aabb? posed = null;
                    foreach (var mesh in actorRoot.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
                    {
                        if (!mesh.IsVisibleInTree() || mesh.Skin is null) continue;
                        using var baked = mesh.BakeMeshFromCurrentSkeletonPose();
                        var box = mesh.GlobalTransform * baked.GetAabb();
                        posed = posed?.Merge(box) ?? box;
                    }
                    var bounds = posed ?? ClassicSceneryPlacement.Bounds(actorRoot);
                    var aim = combatWorld.Camera.UnprojectPosition(bounds.GetCenter());
                    var picked = ClassicWorldPicking.Actor(combatWorld, live.Player, aim);
                    // Players can orbit around pillars. Keep the real camera,
                    // skeleton bake and full occlusion check for every angle.
                    foreach (var heading in new[] { -.45f, .97f, -1.45f, 2.25f, -2.8f })
                    {
                        if (picked?.Serial == chosen.Source.Serial) break;
                        combatWorld.Camera.InspectOrbit(heading, 1.1f);
                        await Settle();
                        aim = combatWorld.Camera.UnprojectPosition(bounds.GetCenter());
                        picked = ClassicWorldPicking.Actor(combatWorld, live.Player, aim);
                    }
                    if (picked?.Serial != chosen.Source.Serial)
                        throw new NotSupportedException($"The source target is not visible through the geometry pick. Expected {chosen.Source.Serial}, hit {picked?.Serial}, visible={actorRoot.IsVisibleInTree()}, center={bounds.GetCenter()}, screen={aim}.");
                    foreach (var pressed in new[] { true, false }) GetViewport().PushInput(new InputEventMouseButton
                    { Position = aim, GlobalPosition = aim, ButtonIndex = MouseButton.Left, Pressed = pressed, CtrlPressed = true }, true);
                    await Settle();
                    var deadline = Time.GetTicksMsec() + 20000;
                    while (live.Player.Combat.Phase == ClassicCombatPhase.AttackPending && Time.GetTicksMsec() < deadline)
                        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    if (live.Player.Combat.Phase == ClassicCombatPhase.PlayerTurn)
                    {
                        Key(Godot.Key.Space);
                        await Settle();
                    }
                    deadline = Time.GetTicksMsec() + 20000;
                    while (live.Player.Combat.Phase is ClassicCombatPhase.AttackPending or ClassicCombatPhase.ActorTurn && Time.GetTicksMsec() < deadline)
                        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    if (combatExcerpt is not null)
                    {
                        var linger = Time.GetTicksMsec() + 1500;
                        while (Time.GetTicksMsec() < linger)
                            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    }
                    var encounter = live.Player.Combat.Save();
                    GD.Print("OPENNV_CLASSIC_NATIVE_ENCOUNTER_CHECKPOINT " + JsonSerializer.Serialize(new
                    {
                        live.Player.MapPath,
                        target = chosen.Source.Serial,
                        live.Player.HitPoints,
                        clock = live.Player.Doors.CurrentGameTime,
                        light = live.Player.CampaignEvents.AmbientPercent,
                        mapFailures = live.Player.CampaignEvents.Failures,
                        timerFailures = live.Player.Doors.Failures.Take(3),
                        phase = encounter.Phase.ToString(),
                        sourceActorFailures = live.Player.Actors.Failures.ToArray(),
                        actorWalks = live.Player.ActorMotion.Save().Length,
                        activeFloors = live.Player.ActorMotion.Save().Select(row => row.Elevation).Distinct().ToArray(),
                        round = encounter.Round,
                        kills = encounter.Kills,
                        live.Player.Experience
                    }));
                    GetTree().Quit(encounter.Phase == ClassicCombatPhase.Exploration && encounter.Kills > 0 ? 0 : 2);
                    return;
                }
                GetTree().Quit();
                return;
            }
            var open = FindChild("ClassicCharacterStudio", true, false) as Button ?? throw new InvalidOperationException("World appearance button is missing.");
            Click(open);
            await Settle();
            var entry = GetTree().Root.FindChild("NativeRaceSexEntry", true, false) as RuntimeNativeRaceSexEntry
                ?? throw new InvalidOperationException("World input did not open the shared creator.");
            if (entry.Error is not null) throw new InvalidOperationException(entry.Error);
            var expectedMode = campaign == "fallout-1" ? ClassicPortraitMode.Illustrated : ClassicPortraitMode.Live3D;
            if (entry.PortraitMode != expectedMode || !GetTree().Paused)
                throw new InvalidOperationException("Classic creator style or pause ownership is wrong.");
            entry.SelectPage(12);
            Key(Godot.Key.Left);
            await Settle();
            var selected = JsonSerializer.Serialize(entry.Creation.Selection);
            Directory.CreateDirectory(args[3]);
            using (var image = GetViewport().GetTexture().GetImage())
                if (image.SavePng(Path.Combine(args[3], campaign + "-studio.png")) != Error.Ok) throw new IOException("Studio capture failed.");
            entry.SelectPage(3);
            var done = entry.FindChild("RSM_next_button", true, false) as BaseButton ?? throw new InvalidOperationException("Done is missing.");
            done.GrabFocus();
            Key(Godot.Key.Enter);
            await Settle();
            var confirmation = entry.GetChildren().OfType<NativeOwnedMessageMenu>().Single();
            // The source Yes choice is the second original confirmation button.
            var choices = confirmation.GetChildren().OfType<NativeBitmapMenuButton>().ToArray();
            if (choices.Length != 2) throw new InvalidOperationException("Character confirmation is incomplete.");
            choices[1].GrabFocus();
            Key(Godot.Key.Enter);
            await Settle();
            if (GetTree().Paused || File.Exists(save)) throw new InvalidOperationException("Appearance acceptance changed campaign progression or left it paused.");
            if (!File.Exists(save + ".appearance.json")) throw new InvalidOperationException("Appearance acceptance did not save the draft.");
            Click(open);
            await Settle();
            var reopened = GetTree().Root.FindChild("NativeRaceSexEntry", true, false) as RuntimeNativeRaceSexEntry
                ?? throw new InvalidOperationException("The saved creator did not reopen.");
            if (reopened.Error is not null || JsonSerializer.Serialize(reopened.Creation.Selection) != selected || reopened.PortraitMode != expectedMode)
                throw new InvalidOperationException("Reopening changed the chosen classic character or its campaign's default presentation.");
            var back = reopened.FindChild("AppearanceBack", true, false) as Button ?? throw new InvalidOperationException("Back is missing.");
            Click(back);
            await Settle();
            if (GetTree().Paused) throw new InvalidOperationException("Returning to the world did not release the creator pause.");
            GD.Print($"OPENNV_CLASSIC_STUDIO_AUDIT_PASS campaign={campaign} worldButtonMouse=true sourceEditKeyboard=true sourceAcceptKeyboard=true appearanceSaved=true reopenedIdentical=true backMouse=true gameplaySaveWrites=0 likeness=unverified");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
        finally
        {
            var parent = Path.GetFullPath(Path.GetTempPath()).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
            if (!Path.GetFullPath(temporary).StartsWith(parent, StringComparison.OrdinalIgnoreCase))
                throw new IOException("Studio test cleanup escaped the temporary directory.");
            if (Directory.Exists(temporary)) Directory.Delete(temporary, recursive: true);
        }
    }
}
