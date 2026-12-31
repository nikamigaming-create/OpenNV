using Godot;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class CellNavigationGraph
{
    // Source destination radius is a region on the reachable authored floor.
    // Native support is still mandatory; this predicate cannot create it.
    private HashSet<NavigationNode> Reach(NavigationNode first, Func<NavigationNode, bool> within)
    {
        var reached = new HashSet<NavigationNode> { first };
        var queue = new Queue<NavigationNode>();
        queue.Enqueue(first);
        while (queue.TryDequeue(out var current))
            foreach (var neighbor in Neighbors(current)) if (!reached.Contains(neighbor) && within(neighbor))
            {
                reached.Add(neighbor);
                queue.Enqueue(neighbor);
            }
        return reached;
    }

    internal Func<Vector3, bool> ArrivalRegion(Vector3 start, Vector3 requested, Vector3 selected,
        float radius, float horizontalTolerance, float heightTolerance, bool actorHeightProjection = false,
        Func<Vector3, bool>? reachableFloor = null)
        => ArrivalRegion(start, requested, selected, radius, horizontalTolerance, heightTolerance, out _, actorHeightProjection, reachableFloor);

    internal Func<Vector3, bool> ArrivalRegion(Vector3 start, Vector3 requested, Vector3 selected,
        float radius, float horizontalTolerance, float heightTolerance, out Func<Vector3, bool> sourceFloor,
        bool actorHeightProjection = false, Func<Vector3, bool>? reachableFloor = null)
    {
        if (!start.IsFinite() || !requested.IsFinite() || !selected.IsFinite() ||
            !float.IsFinite(radius) || radius <= 0 || !float.IsFinite(horizontalTolerance) || horizontalTolerance < 0 ||
            !float.IsFinite(heightTolerance) || heightTolerance <= 0)
            throw new InvalidDataException("Source arrival region requires finite source floor/radius ownership.");
        // Native callers reuse the exact source-path floor predicate already
        // captured by FindPath, including its start, directed edges and portal
        // scope. Do not expand the same component again for arrival. Standalone
        // callers retain the independent full source reachability contract.
        HashSet<NavigationNode>? reached = null;
        if (reachableFloor is null)
        {
            // The ground of a whole country hangs together. A short walk asks about the ground around itself first, and about all
            // of it only where the way there goes further round than that.
            var first = (actorHeightProjection ? NearestActorNode(start) : NearestNode(start)).Node;
            var goal = (actorHeightProjection ? NearestActorNode(selected) : NearestNode(selected)).Node;
            var near = new Vector2(start.X - requested.X, start.Y - requested.Y).Length() + radius + 1024;
            reached = Reach(first, node =>
            {
                var at = node.NavMesh.ClosestPoint(node.TriangleIndex, requested);
                return new Vector2(at.X - requested.X, at.Y - requested.Y).LengthSquared() <= near * near;
            });
            if (!reached.Contains(goal)) reached = Reach(first, _ => true);
        }
        var selectedFloor = actorHeightProjection ? NearestActorNode(selected) : NearestNode(selected);
        var offset = selected - requested;
        var selectedDistance = actorHeightProjection ? new Vector2(offset.X, offset.Y).LengthSquared() : offset.LengthSquared();
        if (!(reachableFloor?.Invoke(selected) ?? reached!.Contains(selectedFloor.Node)) || selectedDistance > radius * radius ||
            actorHeightProjection && !NativeActorNavigationHeight.Admits(requested.Z, selected.Z))
            throw new InvalidDataException("Selected source endpoint lies outside its reachable requested region.");
        bool SameFloor(Vector3 point)
        {
            if (!point.IsFinite()) return false;
            var floor = actorHeightProjection ? NearestActorNode(point) : NearestNode(point);
            // Controller roots are above the source surface by their native
            // support margin. A perpendicular closest-point query on a slope
            // moves sideways and falsely looks outside the source floor.
            var plane = floor.Node.NavMesh.VerticalPlanePoint(floor.Node.TriangleIndex, point);
            var selectedPlane = selectedFloor.Node.NavMesh.VerticalPlanePoint(selectedFloor.Node.TriangleIndex, point);
            if (plane is null || selectedPlane is null) return false;
            var projected = floor.Node.NavMesh.ClosestPoint(floor.Node.TriangleIndex, plane.Value);
            var horizontal = new Vector2(point.X - projected.X, point.Y - projected.Y);
            return (reachableFloor?.Invoke(point) ?? reached!.Contains(floor.Node)) &&
                horizontal.LengthSquared() <= horizontalTolerance * horizontalTolerance &&
                (actorHeightProjection ? NativeActorNavigationHeight.Admits(point.Z, projected.Z) :
                    MathF.Abs(point.Z - projected.Z) < heightTolerance) &&
                MathF.Abs(projected.Z - selectedPlane.Value.Z) < heightTolerance;
        }
        sourceFloor = SameFloor;
        return point => point.DistanceSquaredTo(requested) <= radius * radius && SameFloor(point);
    }
}
