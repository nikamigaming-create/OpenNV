using Godot;

namespace OpenNV.Runtime.World.Cells;

internal static partial class NativeCapsuleNavigation
{
    private const int DescentDirections = 16;
    private const float DescentReach = 3, DescentStride = .25f;
    // A place that leads nowhere is seldom alone. A few are asked about, not every spot around a table.
    private const int DescentsAskedAbout = 8;

    /// <summary>
    /// Where somebody who stands on a counter, a table or a ledge can get down: over its edge with the whole body clear, onto a floor that
    /// holds them, with room to stand there and a way on. The shortest way round to the target comes first. Nothing where there is none.
    /// </summary>
    internal static Vector3? FindDescent(CharacterBody3D body, Vector3 target, float stepHeight, float maximumDrop,
        Func<Vector3, bool> resident, Func<Vector3, bool> leadsOn)
    {
        if (!body.IsInsideTree() || !target.IsFinite() || !float.IsFinite(stepHeight) || stepHeight <= 0 ||
            !float.IsFinite(maximumDrop) || maximumDrop <= stepHeight)
            throw new ArgumentOutOfRangeException(nameof(maximumDrop), "A descent needs a resident body, a finite target and a drop deeper than a step.");
        using var clearance = new NativeCapsulePlacementQuery(body);
        using var parameters = new PhysicsTestMotionParameters3D { Margin = body.SafeMargin, MaxCollisions = 4 };
        using var result = new PhysicsTestMotionResult3D();
        var start = body.GlobalPosition;
        var basis = body.GlobalBasis;
        var floorCosine = MathF.Cos(body.FloorMaxAngle);
        bool Meets(Vector3 from, Vector3 motion)
        {
            parameters.From = new(basis, from);
            parameters.Motion = motion;
            return PhysicsServer3D.BodyTestMotion(body.GetRid(), parameters, result);
        }
        Vector3? Landing(Vector3 over)
        {
            if (!Meets(over, Vector3.Down * maximumDrop)) return null;
            var landing = over + result.GetTravel();
            var held = Enumerable.Range(0, result.GetCollisionCount()).Any(index => result.GetCollisionNormal(index).Dot(Vector3.Up) >= floorCosine);
            return held && start.Y - landing.Y > stepHeight && resident(landing) && clearance.CanStand(landing) ? landing : null;
        }
        var landings = new List<Vector3>();
        for (var direction = 0; direction < DescentDirections; direction++)
        {
            var angle = direction * MathF.Tau / DescentDirections;
            var outward = new Vector3(MathF.Cos(angle), 0, MathF.Sin(angle));
            for (var away = DescentStride; away <= DescentReach; away += DescentStride)
            {
                var over = start + outward * away;
                // What stands in the way here stands in the way of everything behind it.
                if (!resident(over) || Meets(start, outward * away)) break;
                if (Landing(over) is not { } landing) continue;
                landings.Add(landing);
                break;
            }
        }
        foreach (var landing in landings.OrderBy(point => point.DistanceTo(start) + point.DistanceTo(target)).Take(DescentsAskedAbout))
            if (leadsOn(landing)) return landing;
        return null;
    }
}
