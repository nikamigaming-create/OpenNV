using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    // How long after the player the first of them comes in, how fast the others make up their way, and how far apart two come. All in seconds and metres, and our own.
    private const double PursuerDelay = 1.7, PursuerSpacing = .6;
    private const float PursuerSpeed = 5, PursuerRoom = .45f, PursuerHeight = 1.7f;
    private readonly List<(FalloutFormKey Who, FalloutFormKey Door, double Seconds)> _nativePursuers = [];

    /// <summary>Whoever is after the player and sees them go through a door comes after them.</summary>
    private void RememberNativePursuers(FalloutPlacedReference door)
    {
        _nativePursuers.Clear();
        if (door.Teleport is null || _nativePlayer is not { } player || _nativeReferences is not { } world || _nativeCurrentCellRoot is not { } root) return;
        var place = world.Placement(door.FormKey).Position;
        var at = root.ToGlobal(new Vector3(place[0], place[2], -place[1]) * _configuration.World.GameUnitsToMeters);
        foreach (var (who, away) in RuntimeNativeActorCombat.PlayerMeleeTargets(player).Select(actor => (actor.Who, actor.ChasesThrough(door.FormKey, at))).ToArray())
            if (away is { } metres) _nativePursuers.Add((who, door.FormKey, PursuerDelay + Math.Max(0, metres - 2) / PursuerSpeed));
        _nativePursuers.Sort((one, other) => one.Seconds.CompareTo(other.Seconds));
        for (var index = 1; index < _nativePursuers.Count; index++)
            _nativePursuers[index] = _nativePursuers[index] with { Seconds = Math.Max(_nativePursuers[index].Seconds, _nativePursuers[index - 1].Seconds + PursuerSpacing) };
    }

    private void AdvanceNativePursuers(double delta)
    {
        if (_nativePursuers.Count == 0 || _nativeDoorLoading) return;
        for (var index = _nativePursuers.Count - 1; index >= 0; index--) _nativePursuers[index] = _nativePursuers[index] with { Seconds = _nativePursuers[index].Seconds - delta };
        if (_nativePursuers[0].Seconds > 0) return;
        var (who, door, _) = _nativePursuers[0];
        _nativePursuers.RemoveAt(0);
        try
        {
            var world = _nativeReferences!;
            var state = world.Get(who);
            var player = _nativePlayer!;
            var arrival = world.TravelPortalArrival(door, out _);
            if (_nativeActiveCell is not { } here || !world.SameTravelRegion(here.Cell.FormKey, arrival.Cell) || world.SameTravelRegion(world.Placement(who).Cell, arrival.Cell) ||
                world.IsDead(who) || !world.IsEnabled(who) || state.Engagement is not { } fight || fight.Target != _nativePluginStack!.RuntimeFormKey(0x14)) return;
            if (NativePursuerSpot(world, player, arrival) is not { } spot)
            {
                GD.Print($"OPENNV_PURSUER_NO_ROOM reference={who} door={door}");
                return;
            }
            world.SetPlacement(who, spot);
            state.RestoreEngagement(fight.Transition("pursue") with { Position = null, Rotation = null, Search = new(Found: true) });
            GD.Print($"OPENNV_PURSUER_ARRIVES reference={who} door={door} cell={spot.Cell}");
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or KeyNotFoundException)
        {
            GD.PushError($"OPENNV_PURSUER_UNBOUND reference={who} door={door} {error.Message}");
        }
    }

    // At the door itself when nobody stands there, or else on the floor next to it.
    private FalloutReferencePlacement? NativePursuerSpot(FalloutReferenceWorld world, RuntimeNativePlayer player, FalloutReferencePlacement arrival)
    {
        var units = _configuration.World.GameUnitsToMeters;
        var root = _nativeCurrentCellRoot!;
        var graph = world.TravelNavigation(arrival.Cell);
        Vector3 At(IReadOnlyList<float> point) => root.ToGlobal(new Vector3(point[0], point[2], -point[1]) * units);
        var center = At(arrival.Position);
        var others = RuntimeNativeActorCombat.PlayerMeleeTargets(player).Select(actor => actor.Stands).Append(player.GlobalPosition).ToArray();
        var spots = Enumerable.Range(1, 3).SelectMany(ring => Enumerable.Range(0, 8).Select(index =>
        {
            var turn = index * MathF.Tau / 8;
            var way = new Vector2(MathF.Cos(turn), MathF.Sin(turn)) * (1.1f * ring / units);
            var point = graph.FindNearestPoint(new Vector3(arrival.Position[0] + way.X, arrival.Position[1] + way.Y, arrival.Position[2]));
            return new[] { point.X, point.Y, point.Z };
        })).Prepend(arrival.Position);
        using var body = new CapsuleShape3D { Radius = PursuerRoom, Height = PursuerHeight };
        foreach (var spot in spots)
        {
            var at = At(spot);
            if (at.DistanceTo(center) > 5 || others.Any(other => other.DistanceTo(at) < PursuerRoom * 2.2f)) continue;
            using var query = new PhysicsShapeQueryParameters3D { Shape = body, Transform = new(Basis.Identity, at + Vector3.Up * (PursuerHeight / 2 + .25f)), CollisionMask = player.CollisionMask, Exclude = NativeHold.Keep(new Godot.Collections.Array<Rid>(player.CombatCollisionRids)) };
            if (player.GetWorld3D().DirectSpaceState.IntersectShape(query, 1).Count == 0) return new(arrival.Cell, [spot[0], spot[1], spot[2]], (float[])arrival.RotationRadians.Clone());
        }
        return null;
    }
}
