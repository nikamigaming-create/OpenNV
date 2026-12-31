using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

public partial class NativeActorPerformanceAudit
{
    /// <summary>
    /// Who stands a few centimetres from a seat's entry or a patrol point, turned away from it, still turns the way it asks for. So does who
    /// walks up to it from further off, whose last stride must not carry them out on the other side.
    /// </summary>
    private async Task SpotFacing(string root, string actorId, string packageId)
    {
        const float reach = .08f, slack = .02f;
        var game = File.Exists(Path.Combine(root, "FalloutNV.exe")) ? RuntimeLiveContentSource.FalloutNewVegasGame : RuntimeLiveContentSource.Fallout3Game;
        RuntimeLiveContentSource.Configure(root, game,
            activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(root), includeImplicitPlugins: false);
        var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        using var world = new FalloutReferenceWorld(records);
        var key = FalloutDialogueTopic.Find(records, "ACHR", actorId).FormKey;
        var package = FalloutDialogueTopic.Find(records, "PACK", packageId);
        var globals = FalloutGlobalState.Read(records);
        world.Get(world.Get(key).EnableParent?.Reference ?? key).Enabled = true;
        var cell = FalloutCellSceneReader.Read(records, world.Get(key).Cell);
        world.LoadCell(cell);
        var placed = cell.References.Single(value => value.FormKey == key);
        var actor = RuntimeNativeNpc.Create(records, content, placed, RuntimeConfiguration.Load().World.GameUnitsToMeters,
            (_, _, _, _) => new StandardMaterial3D(), world.EquippedArmor(key, 1), world.InitializeActorTemplates(key, 1));
        using var lifetime = new PackageFixtureLifetime(actor);
        AddChild(actor);
        actor.SetProcess(false);
        actor.SetPhysicsProcess(false);
        var skeleton = actor.Appearance.SkeletonPath;
        var standing = skeleton[..skeleton.LastIndexOf('/')] + "/locomotion/mtidle.kf";
        if (!content.TryRead(standing, null, out var bytes, out _)) throw new FileNotFoundException("The owned standing pose is absent.");
        var pose = FalloutNifFile.Read(bytes);
        actor.PlayBaseSequence(pose, pose.Roots.Select(pose.ReadControllerSequence).Single(), standing);
        var floor = new StaticBody3D { Position = new(0, -.25f, 0) };
        floor.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new(12, .5f, 12) } });
        AddChild(floor);
        try
        {
            var context = new NativeActorCombatContext(() => null, () => new(1, 200, 200, 70, 70, 0, 100),
                (_, _) => throw new InvalidOperationException("Somebody on the way to a spot attacked."),
                (_, to) => [to], _ => true, () => 1, globals, .4f, 9.81f, RouteRegion: (_, to, _) => new([to], CorridorFloor: _ => true));
            var combat = actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath,
                world, world.Get(key), records, content, 2, 3, context);
            combat.SetPhysicsProcess(false);
            actor.GlobalPosition = Vector3.Up * .01f;
            for (var frame = 0; frame < 10; frame++)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                combat.AdvancePackageMotion(package, actor.GlobalPosition, 1, false, 1d / 60);
            }
            if (!actor.IsOnFloor()) throw new InvalidDataException($"The fixture's floor carries nobody: ready={combat.PackageMovementReady} {combat.Gait}");
            // The spot lies to the right and behind, and its own direction is to the left: the two turns go opposite ways.
            var ahead = -actor.GlobalBasis.Orthonormalized().Z;
            var beside = await Arrive("next to a spot", (reach + slack / 2) * ahead.Rotated(Vector3.Up, Mathf.DegToRad(-120)),
                ahead.Rotated(Vector3.Up, Mathf.DegToRad(80)));
            ahead = -actor.GlobalBasis.Orthonormalized().Z;
            var walked = await Arrive("who walked up to a spot", 1.5f * ahead, ahead.Rotated(Vector3.Up, Mathf.DegToRad(170)));
            GD.Print($"OPENNV_NATIVE_SPOT_FACING_PASS actor={key} package={package.FormKey} frames={beside} walkedUpFrames={walked}");
        }
        finally
        {
            floor.Free();
        }

        async Task<int> Arrive(string who, Vector3 way, Vector3 direction)
        {
            var combat = actor.Combat!;
            var spot = actor.GlobalPosition + way;
            for (var frame = 1; frame <= 60 * 20; frame++)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
                if (!combat.WalkToSpot(package, spot, reach, slack, running: false, 1d / 60, weaponDrawn: false)) continue;
                combat.FacePackageDirection(direction, 1d / 60);
                if ((-actor.GlobalBasis.Orthonormalized().Z).AngleTo(direction) <= .04f) return frame;
            }
            throw new InvalidDataException($"Somebody {who} never turned the way it asks for: {actor.GlobalPosition.DistanceTo(spot):f3} m and " +
                $"{Mathf.RadToDeg((-actor.GlobalBasis.Orthonormalized().Z).AngleTo(direction)):f1} degrees are left after 20 seconds.");
        }
    }
}
