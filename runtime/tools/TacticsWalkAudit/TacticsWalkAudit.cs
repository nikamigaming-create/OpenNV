using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.InputSystem;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Walks through a mission of an owned Fallout Tactics with the keys a player has, in eight directions from where the mission begins.
/// Fails when the ground does not carry, when nothing can be walked, or when somebody ends up below the world.
/// With a renderer and a folder it leaves one picture for each direction. 
/// With a list of views it only takes a picture from each: x, y, z, turn and tilt in degrees, one view after another behind semicolons.
/// Arguments: install folder, mission, folder, New Vegas data folder, views.
/// </summary>
public sealed partial class TacticsWalkAudit : Node3D
{
    private const int Ways = 8, StepsEachWay = 240, Met = 4;

    private string _forward = "";

    public override async void _Ready()
    {
        try
        {
            var arguments = OS.GetCmdlineUserArgs();
            await Walk(arguments[0], arguments[1], arguments.ElementAtOrDefault(2), arguments.ElementAtOrDefault(3), arguments.ElementAtOrDefault(4));
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"TACTICS_WALK_FAILED {error}");
            GetTree().Quit(1);
        }
    }

    private async Task Walk(string installRoot, string mission, string? pictures, string? newVegasRoot, string? views)
    {
        var keys = RuntimeConfiguration.Load().Player.DesktopInput;
        DesktopInputMap.Configure(keys);
        _forward = keys.MoveForward.Action;
        var clock = Stopwatch.StartNew();
        using var install = new TacticsInstall(installRoot);
        var prepared = TacticsWorld.Prepare(install, mission, newVegasRoot);
        var read = clock.ElapsedMilliseconds;
        var world = new TacticsWorld(prepared, newVegasRoot);
        AddChild(world);
        var walker = new TacticsWalker(keys, world);
        AddChild(walker);
        GD.Print($"TACTICS_WALK_WORLD read={read}ms built={clock.ElapsedMilliseconds - read}ms pieces={prepared.Shape.Surfaces.Count} sheets={prepared.Sheets.Count} figures={prepared.Figures.Count} bodies={prepared.Bodies.Count} sky={prepared.UnderSky} ladders={world.Ladders.Count} start={world.Start}");
        if (views is not null)
        {
            await Look(views, pictures);
            return;
        }
        await Steps(60);
        if (!walker.IsOnFloor()) throw new InvalidOperationException($"Nothing carries the player where the mission begins: {walker.Position}.");
        var farthest = 0f;
        for (var way = 0; way < Ways; way++)
        {
            (walker.Position, walker.Velocity) = (world.Start, Vector3.Zero);
            await Steps(30);
            await Picture(pictures, way);
            Input.ActionPress(keys.MoveForward.Action);
            await Steps(StepsEachWay);
            Input.ActionRelease(keys.MoveForward.Action);
            var gone = walker.Position - world.Start;
            GD.Print($"TACTICS_WALK_WAY {way} gone={new Vector2(gone.X, gone.Z).Length():f1}m up={gone.Y:f2}m floor={walker.IsOnFloor()}");
            if (walker.Position.Y < 0) throw new InvalidOperationException($"The player fell out of the world at {walker.Position}.");
            farthest = Math.Max(farthest, gone.Length());
            walker.Look(new(Mathf.Tau / Ways, 0));
        }
        if (farthest < 5) throw new InvalidOperationException("There is no way to go from where the mission begins.");
        await Meet([.. prepared.Bodies.Select(body => TacticsFigure.PlaceOf(body.Entity)), .. prepared.Figures.Where(figure => figure.IsActor).Select(figure => figure.Place)], walker, world.Start, pictures);
        await GoThroughDoor(prepared, world.Start, walker, pictures);
        GD.Print($"TACTICS_WALK_PASS farthest={farthest:f1}m");
    }

    private async Task Look(string views, string? pictures)
    {
        var camera = new Camera3D { Near = .05f, Far = 4000, Fov = 75 };
        AddChild(camera);
        camera.MakeCurrent();
        var number = 0;
        foreach (var view in views.Split(';', StringSplitOptions.RemoveEmptyEntries))
        {
            var part = view.Split(',').Select(text => float.Parse(text, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
            camera.Position = new(part[0], part[1], part[2]);
            camera.RotationDegrees = new(part[4], part[3], 0);
            await Steps(6);
            await Picture(pictures, number++);
        }
    }

    /// <summary>Goes to the nearest people and looks at each from another side.</summary>
    private async Task Meet(Vector3[] people, TacticsWalker walker, Vector3 start, string? pictures)
    {
        var turned = 0f;
        var nearest = people.OrderBy(place => place.DistanceSquaredTo(start)).Take(Met).ToArray();
        for (var number = 0; number < nearest.Length; number++)
        {
            var turn = Mathf.Tau / Met * number;
            // Whoever is not turned at all looks along the negative Z axis.
            var side = new Vector3(Mathf.Sin(turn), 0, Mathf.Cos(turn));
            (walker.Position, walker.Velocity) = (nearest[number] + side * 3 + Vector3.Up * .1f, Vector3.Zero);
            walker.Look(new(turned - turn, 0));
            turned = turn;
            await Steps(4);
            await Picture(pictures, Ways + number);
        }
    }

    /// <summary>Opens the nearest door that is not locked and walks through its frame.</summary>
    private async Task GoThroughDoor(TacticsWorld.Prepared prepared, Vector3 start, TacticsWalker walker, string? pictures)
    {
        var doorway = prepared.Doorways.Where(doorway => !doorway.Locked && !doorway.Open).OrderBy(doorway => doorway.Place.DistanceSquaredTo(start)).FirstOrDefault();
        if (doorway is null) return;
        var middle = doorway.Place;
        (walker.Position, walker.Velocity) = (middle + doorway.Ahead * 1.6f + Vector3.Up * .1f, Vector3.Zero);
        walker.LookAt(walker.Position - doorway.Ahead);
        await Steps(20);
        await Picture(pictures, Ways + Met);
        // A gate may end below the eyes.
        var down = new Vector2(0, Mathf.Atan2(1.68f - doorway.Panel.Shape.Size.Y * TacticsPoint.Metres / 2, 1.6f));
        walker.Look(down);
        walker.Use();
        walker.Look(-down);
        await Steps(60);
        await Picture(pictures, Ways + Met + 1);
        Input.ActionPress(_forward);
        await Steps(90);
        Input.ActionRelease(_forward);
        var through = (middle - walker.Position).Dot(doorway.Ahead);
        GD.Print($"TACTICS_WALK_DOOR slides={doorway.Slides} through={through:f2}m doors={prepared.Doorways.Count}");
        if (through < .5f) throw new InvalidOperationException("An open door does not let the player through.");
    }

    private async Task Steps(int count)
    {
        for (var step = 0; step < count; step++) await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
    }

    private async Task Picture(string? folder, int way)
    {
        if (folder is null || DisplayServer.GetName() == "headless") return;
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var picture = GetViewport().GetTexture().GetImage();
        if (picture.SaveJpg(Path.Combine(folder, $"way-{way}.jpg"), .85f) != Error.Ok) throw new IOException("The picture could not be written.");
    }
}
