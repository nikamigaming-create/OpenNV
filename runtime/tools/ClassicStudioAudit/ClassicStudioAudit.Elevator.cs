using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicStudioAudit
{
    private async Task CheckLift(ClassicPlayerController live, string output, Func<Task> settle, Action<Key> key, Action<Control> click)
    {
        var session = live.Player;
        var world = live.GetParent<ClassicWorldPreview>();
        var site = session.Spatial.Current.Single(site => site.Elevation == session.Elevation && site.Radius == 0 &&
            session.Spatial.Current.Count(other => other.Slot.ScriptProgramIndex == site.Slot.ScriptProgramIndex) == 3);
        var navigation = new ClassicMapNavigation(session.Level.Map, session.Level.Objects, session.Elevation, row =>
            ClassicDoorWorld.IsDoor(row) && session.Doors.Definition(row.Serial).CanUse ? false : null);
        var path = ClassicHexGrid.Path(session.Tile, site.Tile, navigation.Walkable);
        if (path.Length == 0) throw new InvalidDataException("No route to the MAP cabin trigger.");
        void Press(Vector2 point)
        {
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
        async Task Await(Func<bool> ready, string step)
        {
            var until = Time.GetTicksMsec() + 30000;
            do
            {
                await settle();
                if (ready()) return;
            } while (Time.GetTicksMsec() < until);
            throw new InvalidDataException($"Cabin {step} failed. tile={session.Tile} status={session.Status} " +
                $"issues={string.Join(", ", session.Spatial.Failures.Concat(session.Doors.Failures).Take(2))}");
        }
        void Capture(string name)
        {
            if (output == "-") return;
            using var image = GetViewport().GetTexture().GetImage();
            if (image.SavePng(Path.Combine(output, name + ".png")) != Error.Ok)
                throw new IOException("Cannot export requested elevator diagnostic.");
        }
        var doors = path.Where(tile => !session.Walkable.Contains(tile))
            .Select(tile => session.Doors.Serials.Single(id => session.Doors.Definition(id).Object.Tile == tile)).ToArray();
        var first = true;
        foreach (var door in doors)
        {
            var source = session.Doors.Definition(door).Object;
            var at = Fo1HexMath.Center(source.Tile);
            if (first)
            {
                key(Key.V);
                await settle();
                if (!world.Camera.FirstPerson) throw new InvalidDataException("The entrance was not in eye view.");
            }
            else
            {
                world.Camera.Focus = at + Vector3.Up;
                world.Camera.InspectOrbit(.25f, .81f);
                await settle();
            }
            var point = world.Camera.UnprojectPosition(at + Vector3.Up * (first ? 1.62f : 1.1f));
            if (ClassicWorldPicking.Item(world, session, point)?.Serial != door)
                throw new InvalidDataException($"Cannot pick door {door} at {point} eye={world.Camera.FirstPerson}.");
            Press(point);
            await Await(() => !session.Moving && session.Doors.Pose(door) is { Open: true, Direction: 0 }, $"door {door}");
            if (first)
            {
                Capture("vault-open-eye");
                key(Key.V);
                await settle();
                first = false;
            }
            GD.Print($"OPENNV_LIFT_APPROACH door={door} player={session.Tile} walkable={session.Walkable.Contains(source.Tile)}");
        }
        var center = Fo1HexMath.Center(site.Tile);
        world.Camera.Focus = center;
        world.Camera.InspectOrbit(0, 1.34f);
        await settle();
        Press(world.Camera.UnprojectPosition(center));
        await Await(() => session.Spatial.Elevator is not null && GetTree().Paused, "trigger");
        var lift = session.Spatial.Elevator!;
        var target = lift.Stops[^1];
        var button = GetTree().Root.FindChild($"Floor{lift.Stops.Length}", true, false) as TextureButton
            ?? throw new InvalidDataException("Source elevator buttons are absent.");
        Capture("vault-lift");
        click(button);
        await Await(() => !GetTree().Paused && session.Elevation == target.Elevation && !IsInstanceValid(live), "selection");
        var newController = GetTree().Root.FindChild("ClassicPlayerController", true, false) as ClassicPlayerController
            ?? throw new InvalidDataException("Destination controller disappeared.");
        var active = newController.GetParent<ClassicWorldPreview>();
        if (newController.Player != session || session.Tile != target.Tile || session.Spatial.Elevator is not null ||
            active.Unresolved.Count != 0 || active.MissingModels != 0)
            throw new InvalidOperationException($"Lift destination failed. missing={active.MissingModels} unresolved={string.Join(", ", active.Unresolved.Take(2))}");
        await settle();
        var feet = newController.PlayerPosition;
        var projected = active.Camera.UnprojectPosition(feet) / GetViewport().GetVisibleRect().Size;
        if (!Mathf.IsEqualApprox(active.Camera.Distance, active.Policy.CameraDistance) ||
            !active.Camera.IsPositionInFrustum(feet) || projected.X is < .45f or > .55f || projected.Y is < .4f or > .65f)
            throw new InvalidDataException($"Unplayable arrival framing distance={active.Camera.Distance} feet={projected}.");
        Capture("vault-upper-hex");
        var residents = session.Level.Residents.Where(row => row.Object.Elevation == session.Elevation).ToArray();
        foreach (var row in residents)
        {
            var model = active.GetChildren().OfType<ClassicPlayerBody>().Single(node =>
                node.HasMeta("source_serial") && node.GetMeta("source_serial").AsInt32() == row.Object.Serial);
            if (!model.IsVisibleInTree() || model.Position.DistanceTo(Fo1HexMath.Center(row.Object.Tile)) > .1f)
                throw new InvalidDataException("Source-created resident body has the wrong pose.");
            active.Camera.Focus = model.Position + Vector3.Up * .94f;
            active.Camera.Distance = 5;
            active.Camera.InspectOrbit(-.6f, .54f);
            await settle();
            Capture("vault-resident");
        }
        GD.Print($"OPENNV_LIFT_PASS family={lift.Type} meters=source tile={session.Tile} elevation={session.Elevation} residents={residents.Length} click=true");
    }
}
