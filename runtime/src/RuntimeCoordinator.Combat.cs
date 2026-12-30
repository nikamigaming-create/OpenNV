using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private NativeActorCombatContext? _nativeCombatContext;
    private NativeActorCombatContext NativeCombatContext => _nativeCombatContext ??= new(
        () => _nativeDoorLoading || _nativeOpeningStageDriver is null ? null : _nativePlayer,
        () => _nativeOpeningStageDriver!.Vitals,
        (damage, part) => _nativeOpeningStageDriver!.DamagePlayer(damage, part),
        (from, to) => FindNativeNavigationRoute(new(from.X, from.Y, from.Z), new(to.X, to.Y, to.Z), false)
            .Select(point => new Vector3(point.X, point.Y, point.Z)).ToArray(),
        NativeCollisionResident, () => _nativeOpeningStageDriver?.PlayerLevel ?? _nativeOpeningRestore?.State.Vitals?.Level ?? 1, _nativeGlobals!,
        _configuration.Player.StepHeightMeters, _configuration.Simulation.GravityMetersPerSecondSquared,
        (actor, name) =>
        {
            if (_nativeReferenceEvents?.DispatchActorEvent(actor, name) != true)
                throw new InvalidOperationException($"Actor event {actor}/{name} has no resident owner.");
        }, () => _nativeActiveCell?.Cell.FormKey, _configuration.Player.MaximumWalkableSlopeDegrees,
        (actor, collider, activate) => _nativeReferenceEvents?.RouteDoor(actor, collider, activate) ??
            new(null, Error: "NPC route door has no resident activation owner."),
        collider => _nativeReferenceEvents?.CollisionReference(collider),
        (actor, door) => (_nativeReferenceEvents ?? throw new NotSupportedException("NPC portal has no resident event owner."))
            .RequestNpcPortal(actor, door), _configuration.Player.ActivationDistanceMeters,
        FindNativeActorNavigationRoute,
        actor => (_nativeOpeningStageDriver ?? throw new NotSupportedException("Actor dialogue has no gameplay owner.")).IsDialogueBusy(actor),
        (actor, target) => (_nativeOpeningStageDriver ?? throw new NotSupportedException("Ambient dialogue has no gameplay owner."))
            .TryAmbientConversation(actor, target),
        (actor, thing) => (_nativeReferenceEvents ?? throw new NotSupportedException("Using a thing has no resident event owner.")).ScriptActivate(thing, actor, true),
        volley => FireNativeVolley(volley), () => _nativeOpeningStageDriver is null ? null : _nativePlayer);

    // From the body of whoever shoots to the mark, wherever both are when each shot goes off.
    private void FireNativeVolley(NativeActorVolley volley)
    {
        if (!NativeScriptSceneHolds(volley.Shooter)) return;
        NativeScriptShots.Fire(volley.Weapon, volley.Shooter, volley.Shots, () =>
        {
            var aim = NativeScriptAim(volley.Shooter);
            if (volley.Mark is not { } mark) return aim;
            var body = NativeScriptActor(volley.Shooter)?.BodyPoint ?? aim.From;
            var way = NativeScriptPoint(mark) - body;
            return way.LengthSquared() < .01f ? aim : (body + way.Normalized() * .6f, way.Normalized());
        }, volley.AlwaysHits ? volley.Mark : null, volley.NoDamage);
    }

    private NativeActorNavigationRoute FindNativeActorNavigationRoute(Vector3 from, Vector3 to, float radius)
    {
        EnsureNativeBotNavigation();
        return FindActorRoute(_botNavigation!, _configuration.World.GameUnitsToMeters, from, to, radius);
    }

    internal static NativeActorNavigationRoute FindActorRoute(CellNavigationGraph graph, float units, Vector3 from, Vector3 to, float radius)
    {
        Vector3 Source(Vector3 point) => new Vector3(point.X, -point.Z, point.Y) / units;
        Vector3 World(Vector3 point) => new Vector3(point.X, point.Z, -point.Y) * units;
        var path = graph.FindPath(Source(from), Source(to), out var prefixRegion, out var corridorFloor,
            destinationRadiusGameUnits: radius / units, actorHeightProjection: true);
        var points = path.Select(World).ToArray();
        Func<Vector3, bool> Prefix(Vector3 target, int resume)
        {
            var source = prefixRegion(Source(target), resume, .01f / units, NativeCapsuleNavigation.SourceHeightTolerance / units);
            return point => source(Source(point));
        }
        var terminalFloor = NativeActorNavigationRoute.ReadTerminalFloor(points, Prefix);
        var corridor = corridorFloor(.01f / units, NativeCapsuleNavigation.SourceHeightTolerance / units);
        bool OnCorridorFloor(Vector3 point) => corridor(Source(point));
        var sourceHash = graph.SourceSha256;
        // Keep source triangle identity at the original NAVM endpoint. The
        // ground mover must approach the actual target's physical altitude.
        var selectedSourcePoint = points[^1];
        points[^1] = new(points[^1].X, to.Y, points[^1].Z);
        if (radius <= 0) return new(points, PrefixArrival: Prefix,
            SourceSha256: sourceHash, TerminalFloor: terminalFloor, CorridorFloor: OnCorridorFloor);
        var region = graph.ArrivalRegion(Source(from), Source(to), Source(selectedSourcePoint), radius / units,
            .01f / units, NativeCapsuleNavigation.SourceHeightTolerance / units, actorHeightProjection: true,
            reachableFloor: corridor);
        points = NativeCapsuleNavigation.TerminalRegionCorridor(points, point => region(Source(point)));
        return new(points, new(to, points[^1], radius), point => region(Source(point)), Prefix,
            sourceHash, terminalFloor, OnCorridorFloor);
    }
}
