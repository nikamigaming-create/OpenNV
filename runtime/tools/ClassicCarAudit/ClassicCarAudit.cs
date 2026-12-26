using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Continues a copy of a Fallout 2 campaign whose player owns the car, walks up to it, gets in, picks a town on the
/// world map and arrives with the car parked there. Everything is done with mouse clicks and key presses.
/// Arguments: install, New Vegas data or "-", save, name of the town to drive to.
/// </summary>
public sealed partial class ClassicCarAudit : Node
{
    private const int CarPid = 0x020003f1;

    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-classic-car-" + Guid.NewGuid().ToString("N"));
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 4) throw new ArgumentException("Provide install, New Vegas Data or -, save and town.");
            Directory.CreateDirectory(temporary);
            var save = Path.Combine(temporary, "campaign.json");
            File.Copy(args[2], save);
            var browser = new ClassicWorldBrowser { ShowsFilms = false };
            AddChild(browser);
            browser.Configure(Fo2NativeOwnedSource.LoadInstall(args[0]), save, args[1] == "-" ? null : args[1], "fallout-2");
            async Task Frames(int frames)
            {
                for (var frame = 0; frame < frames; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            async Task Until(Func<bool> done, int frames, string what)
            {
                for (var frame = 0; frame < frames; frame++)
                {
                    if (done()) return;
                    await Frames(1);
                }
                throw new InvalidOperationException(what);
            }
            void Press(Key key)
            {
                foreach (var pressed in new[] { true, false })
                    GetViewport().PushInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
            }
            void Click(Vector2 at)
            {
                GetViewport().PushInput(new InputEventMouseMotion { Position = at, GlobalPosition = at }, true);
                foreach (var pressed in new[] { true, false })
                    GetViewport().PushInput(new InputEventMouseButton { Position = at, GlobalPosition = at, ButtonIndex = MouseButton.Left, Pressed = pressed }, true);
            }
            await Frames(6);
            if (browser.PlayerController is null)
            {
                var resume = FindChild("ClassicContinue", true, false) as Button ?? throw new InvalidOperationException("Continue is absent.");
                if (resume.Disabled) throw new InvalidOperationException("The save cannot be continued.");
                resume.EmitSignal(BaseButton.SignalName.Pressed);
            }
            await Frames(60);
            var controller = browser.PlayerController ?? throw new InvalidOperationException("The saved campaign did not open.");
            var player = controller.Player;
            ClassicWorldPreview World() => FindChildren("*", "", true, false).OfType<ClassicWorldPreview>().Single(row => !row.IsQueuedForDeletion());
            OpenNV.Runtime.Content.Fallout1NativeMapObject Car() => player.Level.Objects.TopLevelObjects.FirstOrDefault(row => row.Pid == CarPid && row.Elevation == player.Elevation && (row.Flags & 1) == 0)
                ?? throw new InvalidOperationException($"No car stands on {player.MapPath}.");
            Vector2? Aim(int serial)
            {
                var world = World();
                var centre = world.Camera.UnprojectPosition(world.Relief.Foot(OpenNV.Runtime.Campaigns.Fallout1.Fo1HexMath.Center(player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial).Tile)));
                foreach (var reach in Enumerable.Range(0, 14))
                    foreach (var turn in Enumerable.Range(0, 12))
                    {
                        var point = centre + Vector2.FromAngle(turn * Mathf.Tau / 12) * reach * 16;
                        if (GetViewport().GetVisibleRect().HasPoint(point) && ClassicWorldPicking.Item(world, player, point)?.Serial == serial) return point;
                    }
                return null;
            }
            // Walks up to a hex the way a player does: one click after another on the ground that is in view.
            async Task WalkTo(int goal)
            {
                for (var leg = 0; leg < 40 && Distance(player.Tile, goal) > 6; leg++)
                {
                    var world = World();
                    var path = OpenNV.Runtime.Campaigns.Classic.ClassicHexGrid.Neighbors(goal).Concat(Enumerable.Range(0, 40000).Where(tile => Distance(tile, goal) is 2 or 3 or 4)).Where(player.Walkable.Contains)
                        .Select(tile => OpenNV.Runtime.Campaigns.Classic.ClassicHexGrid.Path(player.Tile, tile, player.Walkable)).Where(row => row.Length > 0).MinBy(row => row.Length)
                        ?? throw new InvalidOperationException($"No way on foot from {player.Tile} to {goal}.");
                    var step = path.Reverse().Select(tile => (Tile: tile, Point: world.Camera.UnprojectPosition(world.Relief.Foot(OpenNV.Runtime.Campaigns.Fallout1.Fo1HexMath.Center(tile)))))
                        .FirstOrDefault(row => new Rect2(80, 50, 1120, 480).HasPoint(row.Point) && ClassicWorldPicking.Item(world, player, row.Point) is null && ClassicWorldPicking.Actor(world, player, row.Point) is null &&
                            world.Relief.Pick(world.Camera.ProjectRayOrigin(row.Point), world.Camera.ProjectRayNormal(row.Point)) == row.Tile);
                    if (step.Point == Vector2.Zero) throw new InvalidOperationException($"No ground to click between {player.Tile} and {goal}.");
                    Click(step.Point);
                    await Frames(8);
                    for (var frame = 0; frame < 1200 && player.Moving; frame++) await Frames(1);
                    await Frames(6);
                }
            }
            static int Distance(int from, int to) => OpenNV.Runtime.Campaigns.Classic.ClassicHexGrid.Distance(from, to);
            // The car may be parked a floor away: take the nearest stairs or ladder first.
            for (var climb = 0; climb < 3 && !player.Level.Objects.TopLevelObjects.Any(row => row.Pid == CarPid && row.Elevation == player.Elevation); climb++)
            {
                var floor = player.Elevation;
                // Whatever is shut between here and there gets opened by hand.
                foreach (var door in player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == floor && ClassicDoorWorld.IsDoor(row))
                    .OrderBy(row => OpenNV.Runtime.Campaigns.Classic.ClassicHexGrid.Distance(player.Tile, row.Tile)).Take(6).ToArray())
                {
                    World().Camera.FocusHex(World().Relief.Foot(OpenNV.Runtime.Campaigns.Fallout1.Fo1HexMath.Center(door.Tile)));
                    await Frames(30);
                    var handle = Aim(door.Serial);
                    if (handle is { } knob)
                    {
                        Click(knob);
                        await Frames(30);
                        for (var frame = 0; frame < 600 && player.Moving; frame++) await Frames(1);
                        await Frames(45);
                    }
                    GD.Print($"OPENNV_CLASSIC_CAR_DOOR serial={door.Serial} tile={door.Tile} click={handle} player={player.Tile} blocks={player.Doors.Blocks(door)}");
                }
                var ways = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == floor && row.Prototype is { ObjectType: 2, Subtype: 1 or 3 or 4 })
                    .OrderBy(row => OpenNV.Runtime.Campaigns.Classic.ClassicHexGrid.Distance(player.Tile, row.Tile)).ToArray();
                foreach (var way in ways)
                {
                    World().Camera.FocusHex(World().Relief.Foot(OpenNV.Runtime.Campaigns.Fallout1.Fo1HexMath.Center(way.Tile)));
                    await Frames(40);
                    var at = Aim(way.Serial);
                    GD.Print($"OPENNV_CLASSIC_CAR_WAY serial={way.Serial} pid={way.Pid:x} tile={way.Tile} player={player.Tile} models={World().ShowModels} click={at} view={GetViewport().GetVisibleRect().Size}");
                    if (at is not { } spot) continue;
                    Click(spot);
                    for (var frame = 0; frame < 900 && player.Elevation == floor && (frame < 60 || player.Moving); frame++) await Frames(1);
                    await Frames(30);
                    if (player.Elevation != floor) break;
                }
                if (player.Elevation == floor) throw new InvalidOperationException($"No way off floor {floor} among {ways.Length}: {player.Status}");
            }
            var from = player.MapPath;
            var car = Car();
            GD.Print($"OPENNV_CLASSIC_CAR map={from} serial={car.Serial} tile={car.Tile} player={player.Tile} car={string.Join('/', player.Progress.Car ?? [])}");
            Press(Key.Home);
            await Frames(60);
            await WalkTo(car.Tile);
            await Frames(30);
            Click(Aim(car.Serial) ?? throw new InvalidOperationException("The car cannot be clicked."));
            ClassicWorldTravelScreen? Chart() => FindChildren("*", "", true, false).OfType<ClassicWorldTravelScreen>().SingleOrDefault(row => !row.IsQueuedForDeletion());
            await Until(() => Chart() is not null, 1800, $"Using the car did not open the world map: {player.Status}");
            if (!player.Progress.Driving) throw new InvalidOperationException("The world map opened without the car.");
            var fuel = player.Progress.Car![1];
            var clock = player.Doors.CurrentGameTime ?? 0;
            await Frames(45);
            var stops = player.WorldDestinations();
            var wanted = Array.FindIndex(stops, row => row.Area.Contains(args[3], StringComparison.OrdinalIgnoreCase));
            if (wanted < 0) throw new InvalidOperationException($"{args[3]} is not among {string.Join(", ", stops.Select(row => row.Area).Distinct())}.");
            for (var step = 0; step < wanted; step++)
            {
                Press(Key.Down);
                await Frames(14);
            }
            await Frames(45);
            Press(Key.Enter);
            await Until(() => FindChildren("*", "", true, false).OfType<ClassicWorldDrive>().Any(), 6000, "The drive across the world map was not shown.");
            await Until(() => player.MapPath != from && browser.PlayerController is not null, 20000, "The car did not arrive.");
            controller = browser.PlayerController!;
            player = controller.Player;
            await Frames(60);
            if (player.Progress.Driving || player.Progress.Car is not [_, var left, _] || left >= fuel)
                throw new InvalidOperationException($"The car did not park or burned no fuel: {player.Progress.Driving} {string.Join('/', player.Progress.Car ?? [])}.");
            var parked = Car();
            await WalkTo(parked.Tile);
            await Frames(90);
            GD.Print($"OPENNV_CLASSIC_CAR_PASS from={from} to={player.MapPath} fuel={fuel}->{left} hours={((player.Doors.CurrentGameTime ?? 0) - clock) / 36000} clickable={Aim(parked.Serial) is not null}");
            await Frames(60);
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
        finally
        {
            if (Directory.Exists(temporary)) Directory.Delete(temporary, true);
        }
    }
}
