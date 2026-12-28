using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeActorCombatAudit
{
    /// <summary>
    /// A follower who starts on a counter, where the walking map has nothing, gets down with their own movement and reaches the leader.
    /// The records and clips are the owned ones; the counter, the floor and the leader are laid out here.
    /// </summary>
    private async Task ExerciseRaisedFollow(FalloutPluginStack records, RuntimeLiveContentSource content,
        FalloutGlobalState globals, string referenceHex, string packageHex)
    {
        const float units = .0142875f, counterHeight = 1.1f;
        var key = records.RuntimeFormKey(Convert.ToUInt32(referenceHex, 16));
        var package = records.GetEffective(records.RuntimeFormKey(Convert.ToUInt32(packageHex, 16)));
        var stop = FalloutFollowPackage.Read(package).Distance * units;
        var cell = FalloutCellSceneReader.Read(records, FalloutCellSceneReader.ParentCell(records.GetEffective(key))!.Value);
        using var world = new FalloutReferenceWorld(records);
        world.LoadCell(cell);
        world.InitializeActorTemplates(key, 1, globals);
        var state = world.Get(key);
        SwitchOn(world, state);
        var scene = new Node3D();
        AddChild(scene);
        void Box(Vector3 position, Vector3 size)
        {
            var body = new StaticBody3D { Position = position };
            body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
            scene.AddChild(body);
        }
        Box(new(0, -.5f, 0), new(40, 1, 40));
        Box(new(0, counterHeight / 2, 0), new(4, counterHeight, 1.2f));
        var actor = RuntimeNativeCreature.Create(records, content, cell.References.Single(value => value.FormKey == key), state, units);
        actor.Transform = new(Basis.Identity, new(0, counterHeight + .2f, 0));
        scene.AddChild(actor);
        actor.SetPhysicsProcess(false);
        var player = new RuntimeNativePlayer { Position = new(0, 0, 9) };
        scene.AddChild(player);
        player.SetProcess(false);
        player.SetPhysicsProcess(false);
        player.SetProcessUnhandledInput(false);
        // The walking map knows the floor only, as the one of a room does.
        Vector3[] Route(Vector3 from, Vector3 to) => from.Y > .92f
            ? throw new InvalidOperationException("Actor start has no source vertical navigation projection.") : [new(to.X, 0, to.Z)];
        NativeActorNavigationRoute Region(Vector3 from, Vector3 to, float radius) => new(Route(from, to), CorridorFloor: point => Math.Abs(point.Y) < .3f);
        var context = new NativeActorCombatContext(() => player, () => new(1, 200, 200, 70, 70, 0, 100),
            (_, _) => throw new InvalidOperationException("Follow fixture attacked its target."),
            Route, _ => true, () => 1, globals, .4f, 9.81f, RouteRegion: Region);
        try
        {
            actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath,
                world, state, records, content, 2, 3, context);
            actor.Combat.SetPhysicsProcess(false);
            async Task Advance(int frames, Func<bool> done)
            {
                for (var frame = 0; frame < frames && !done(); frame++)
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                    actor.Combat.AdvancePackageMotion(package, player.GlobalPosition, stop, true, 1d / 60);
                }
            }
            await Advance(90, () => actor.IsOnFloor());
            var start = actor.GlobalPosition;
            if (!actor.IsOnFloor() || Math.Abs(start.Y - counterHeight) > .1f)
                throw new InvalidOperationException($"The follower does not start on the counter: {start}.");
            await Advance(1200, () => actor.IsOnFloor() && actor.GlobalPosition.DistanceTo(player.GlobalPosition) <= stop);
            if (!actor.IsOnFloor() || Math.Abs(actor.GlobalPosition.Y) > .1f || actor.GlobalPosition.DistanceTo(player.GlobalPosition) > stop + .15f)
            {
                GD.Print(JsonSerializer.Serialize(actor.Combat.Observation));
                throw new InvalidOperationException($"The follower did not get down and reach the leader: start={start} now={actor.GlobalPosition} stop={stop}.");
            }
            GD.Print($"OPENNV_NATIVE_RAISED_FOLLOW_PASS reference={key} package={package.FormKey} from={start} to={actor.GlobalPosition} stop={stop:R} fixture=synthetic-counter");
        }
        finally { scene.Free(); }
    }
}
