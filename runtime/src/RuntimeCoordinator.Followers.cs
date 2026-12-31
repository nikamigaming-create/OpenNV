using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private sealed record TravelFollower(FalloutFormKey Reference, FalloutReferencePlacement Placement,
        FalloutActorPackageMotion? Motion, FalloutActorEngagement? Engagement, FalloutActorHitReaction? HitReaction);

    /// <summary>The people and animals drawn below a place, by who they are.</summary>
    private static IEnumerable<(FalloutFormKey Reference, INativeActorPortal Body, bool Following)> DrawnActors(Node3D root)
    {
        foreach (var node in root.FindChildren("*", "", true, false))
            if (node is RuntimeNativeNpc { Appearance.Reference: { } person } npc) yield return (person, npc, npc.FollowingPlayer);
            else if (node is RuntimeNativeCreature { Appearance.Reference: { } animal } creature) yield return (animal, creature, creature.FollowingPlayer);
    }

    /// <summary>
    /// Whoever follows the player sets out with them, and so do companions out of sight who have been told to come along. Somebody who cannot
    /// leave stays where they are; the player goes all the same.
    /// </summary>
    private IReadOnlyList<TravelFollower> BeginFollowerTransfer(Node3D current, FalloutReferencePlacement entry)
    {
        var world = _nativeReferences!;
        var party = DrawnActors(current).Where(actor => world.AbleToTravel(actor.Reference) &&
                (actor.Following || world.Get(actor.Reference).PlayerTeammate && world.ToldToFollowPlayer(actor.Reference))).Select(actor => actor.Reference)
            .Concat(world.CompanionsLeftBehind()).Distinct().ToArray();
        var followers = new List<TravelFollower>();
        foreach (var key in party)
        {
            try
            {
                var state = world.Get(key);
                var follower = new TravelFollower(key, world.Placement(key), state.PackageMotion, state.Engagement, state.HitReaction);
                world.BringAlong(key, new(entry.Cell, (float[])entry.Position.Clone(), (float[])entry.RotationRadians.Clone()));
                followers.Add(follower);
            }
            catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error))
            { GD.PushWarning($"OPENNV_FOLLOWER_STAYS reference={key}: {error.Message}"); }
        }
        return followers;
    }

    private void RollbackFollowerTransfer(IReadOnlyList<TravelFollower> followers)
    {
        foreach (var follower in followers)
        {
            _nativeReferences!.SetPlacement(follower.Reference, follower.Placement);
            var state = _nativeReferences.Get(follower.Reference);
            state.PackageMotion = follower.Motion;
            state.RestoreEngagement(follower.Engagement);
            state.HitReaction = follower.HitReaction;
        }
    }

    private async Task MoveNativePlayerWithFollowers(FalloutReferencePlacement placement, Transform3D transform)
    {
        var root = _nativeCurrentCellRoot!;
        var active = _nativeActiveCell!;
        var mode = root.ProcessMode;
        var cells = active.Cell.Worldspace is { } world ? ResolveExterior(world, placement.Position).Cells : null;
        var actors = DrawnActors(root).ToDictionary(actor => actor.Reference,
            actor => (Actor: actor.Body.PortalBody, Transform: actor.Body.PortalBody.GlobalTransform, actor.Body.PortalBody.Velocity));
        var followers = BeginFollowerTransfer(root, placement);
        (CollisionObject3D Body, CollisionObject3D.DisableModeEnum Mode)[] collision = [];
        try
        {
            collision = await PrepareFollowerArrival(root, root, active, cells, placement, transform, followers);
            _nativePlayer!.Teleport(transform);
        }
        catch
        {
            RollbackFollowerTransfer(followers);
            foreach (var follower in followers)
            {
                if (!actors.TryGetValue(follower.Reference, out var drawn)) continue;
                var (actor, previous, velocity) = drawn;
                actor.GlobalTransform = previous;
                actor.Velocity = velocity;
            }
            throw;
        }
        finally
        {
            foreach (var (body, previous) in collision) body.DisableMode = previous;
            root.ProcessMode = mode;
        }
    }

    private async Task<(CollisionObject3D Body, CollisionObject3D.DisableModeEnum Mode)[]> PrepareFollowerArrival(
        Node3D current, Node3D root, FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells,
        FalloutReferencePlacement entry, Transform3D transform, IReadOnlyList<TravelFollower> followers)
    {
        if (followers.Count == 0) return [];
        current.ProcessMode = ProcessModeEnum.Disabled;
        var references = followers.Select(follower => follower.Reference).ToHashSet();
        foreach (var (reference, actor, _) in DrawnActors(root).ToArray())
            if (references.Contains(reference)) _ = ArrivalRadius(reference, actor);
        // Keep destination collision in physics while gameplay remains stopped.
        var collision = root.FindChildren("*", "", true, false).OfType<CollisionObject3D>()
            .Select(body => (Body: body, Mode: body.DisableMode)).ToArray();
        foreach (var (body, _) in collision) body.DisableMode = CollisionObject3D.DisableModeEnum.KeepActive;
        try
        {
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
            PlaceTravelFollowers(root, scene, cells, entry, transform, followers);
            return collision;
        }
        catch
        {
            foreach (var (body, mode) in collision) body.DisableMode = mode;
            throw;
        }
    }

    // Somebody whose movements cannot be read still arrives; they only take up as much room as anybody.
    private static float ArrivalRadius(FalloutFormKey reference, INativeActorPortal actor)
    {
        const float ordinary = .35f;
        try { return actor.PortalCombat is { } combat ? combat.PreparePortalArrival() : ordinary; }
        catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error))
        {
            GD.PushWarning($"OPENNV_FOLLOWER_MOVEMENT_UNREAD reference={reference}: {error.Message}");
            return ordinary;
        }
    }

    private void PlaceTravelFollowers(Node3D root, FalloutCellScene scene, IReadOnlyList<FalloutCellDefinition>? cells,
        FalloutReferencePlacement entry, Transform3D transform, IReadOnlyList<TravelFollower> followers)
    {
        CellNavigationGraph? graph = null;
        try { graph = CellNavigationGraph.LoadOwned(_nativePluginStack!, (cells?.Select(cell => cell.FormKey) ?? [scene.Cell.FormKey]).ToHashSet()); }
        catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error))
        {
            GD.PushWarning($"OPENNV_FOLLOWER_ARRIVAL_NAVIGATION_ABSENT cell={scene.Cell.FormKey}: {error.Message}");
        }
        var units = _configuration.World.GameUnitsToMeters;
        Vector3 Source(Vector3 point) => new Vector3(point.X, -point.Z, point.Y) / units;
        Vector3 World(Vector3 point) => new Vector3(point.X, point.Z, -point.Y) * units;
        var origin = transform.Origin;
        var forward = -transform.Basis.Z;
        var reserved = new List<(Vector3 Point, float Radius)> { (origin, _nativePlayer!.CombatRadius) };
        var actors = DrawnActors(root).ToDictionary(actor => actor.Reference, actor => actor.Body);
        var around = NativeFollowerArrival.Around(forward).Select(offset => origin + offset).ToArray();
        var spots = graph is null ? around : [.. around.Select(point => World(graph.FindNearestPoint(Source(point))))
            .Concat(graph.CandidatePoints.Select(World)).Where(point => point.DistanceTo(origin) <= NativeFollowerArrival.Reach)
            .Distinct().OrderBy(point => NativeFollowerArrival.Rank(point - origin, forward))];
        foreach (var follower in followers)
        {
            var body = actors.GetValueOrDefault(follower.Reference);
            var radius = body is null ? .35f : ArrivalRadius(follower.Reference, body);
            Vector3? selected = null;
            bool Free(Vector3 point, float margin) => reserved.All(item => new Vector2(point.X - item.Point.X, point.Z - item.Point.Z).Length() >= radius + item.Radius + margin);
            if (body is null) selected = spots.Where(point => Free(point, 0)).Cast<Vector3?>().FirstOrDefault();
            else
            {
                using var clearance = new NativeCapsulePlacementQuery(body.PortalBody);
                foreach (var point in spots)
                {
                    if (!Free(point, body.PortalBody.SafeMargin * 4) || !clearance.CanStand(point)) continue;
                    try
                    {
                        if (graph is not null && graph.FindPath(Source(origin), Source(point), portal => clearance.CanStand(World(portal))).Count == 0) continue;
                    }
                    catch (InvalidOperationException) { continue; }
                    selected = point;
                    break;
                }
            }
            var arrival = selected ?? BehindPlayer(body?.PortalBody, origin, forward, radius);
            var stands = arrival + Vector3.Up * (body?.PortalBody.SafeMargin ?? 0) * 4;
            if (body is not null)
            {
                body.PortalBody.GlobalPosition = stands;
                body.PortalBody.Velocity = Vector3.Zero;
            }
            var source = Source(stands);
            _nativeReferences!.SetPlacement(follower.Reference, new(scene.Cell.FormKey, [source.X, source.Y, source.Z], (float[])entry.RotationRadians.Clone()));
            reserved.Add((arrival, radius));
            GD.Print($"OPENNV_FOLLOWER_ARRIVAL reference={follower.Reference} cell={scene.Cell.FormKey} place={(selected is null ? "right-behind-the-player" : "beside-the-player")} " +
                $"drawn={body is not null} away={arrival.DistanceTo(origin):f2} position={stands}");
        }
    }

    // Where there is no room to stand they come out of the door on the player's heels, as far back as the wall allows.
    private Vector3 BehindPlayer(CharacterBody3D? body, Vector3 origin, Vector3 forward, float radius)
    {
        var back = new Vector3(-forward.X, 0, -forward.Z).Normalized();
        var away = radius + _nativePlayer!.CombatRadius + .1f;
        if (body is null || !body.IsInsideTree()) return origin + back * away;
        using var ray = NativeRays.Between(origin + Vector3.Up * .9f, origin + Vector3.Up * .9f + back * (away + radius), body.CollisionMask,
            [body.GetRid(), _nativePlayer.GetRid()]);
        using var wall = body.GetWorld3D().DirectSpaceState.IntersectRay(ray);
        return origin + back * (wall.Count == 0 ? away : Mathf.Clamp(wall["position"].AsVector3().DistanceTo(origin + Vector3.Up * .9f) - radius, 0, away));
    }
}
