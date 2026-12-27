using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>Join the clear approach to the clear departure by actual reversible steps.
/// Side openings at consecutive samples can be on opposite sides of a solid wall.</summary>
internal static class LandBypass
{
    internal readonly record struct Result(bool Connected, float Distance, float Offset, int Visited);
    private const float Step = .4f;
    private static readonly Vector2I[] Directions =
    [
        new(-1, 0), new(1, 0), new(0, -1), new(0, 1),
        new(-1, -1), new(-1, 1), new(1, -1), new(1, 1),
    ];

    /// <summary>Group interruptions close enough that a single walk must clear
    /// them together. Steps in the adjoining square establish the approaches,
    /// but never start a report unless a blocked step belongs to this square.
    /// Index zero is the first point, all other indices describe incoming steps.</summary>
    internal static IEnumerable<(int First, int Before, int After)> Interruptions(
        int points, Func<int, bool> blocked, Func<int, bool> here)
    {
        for (var first = 1; first < points; first++)
        {
            if (!blocked(first)) continue;
            var last = first;
            var local = here(first) ? first : -1;
            for (var i = first + 1; i < points && i - last <= 16; i++)
            {
                if (!blocked(i)) continue;
                if (local < 0 && here(i)) local = i;
                last = i;
            }
            if (local >= 0) yield return (local, Math.Max(0, first - 7), Math.Min(points - 1, last + 7));
            first = last;
        }
    }

    /// <param name="line">The actual course of the road in metres, including both clear endpoints.</param>
    /// <param name="radius">Maximum distance in metres from any segment of the course.</param>
    /// <param name="clear">Whether the entire segment is passable in both directions.</param>
    internal static Result Find(IReadOnlyList<Vector2> line, float radius, Func<Vector2, Vector2, bool> clear)
    {
        if (line.Count < 2 || radius < 0 || !float.IsFinite(radius)) throw new ArgumentException("A bounded course is required.");
        var start = line[0];
        var goal = line[^1];
        if (!clear(start, start) || !clear(goal, goal)) return default;
        var cost = new Dictionary<Vector2I, float> { [Vector2I.Zero] = 0 };
        var width = new Dictionary<Vector2I, float> { [Vector2I.Zero] = 0 };
        var tested = new Dictionary<Vector2I, float>();
        var closed = new HashSet<Vector2I>();
        var frontier = new PriorityQueue<Vector2I, (float Cost, int Order)>();
        var order = 0;
        frontier.Enqueue(Vector2I.Zero, (start.DistanceTo(goal), order++));
        while (frontier.TryDequeue(out var tile, out _))
        {
            if (!closed.Add(tile)) continue;
            var here = start + (Vector2)tile * Step;
            var remaining = here.DistanceTo(goal);
            if (remaining < Step * 1.42f && clear(here, goal))
                return new(true, cost[tile] + remaining, width[tile], closed.Count);
            foreach (var direction in Directions)
            {
                var next = tile + direction;
                if (closed.Contains(next)) continue;
                var value = cost[tile] + (direction.X * direction.Y == 0 ? Step : Step * 1.41421356f);
                if (cost.TryGetValue(next, out var old) && old <= value) continue;
                var spot = start + (Vector2)next * Step;
                if (!tested.TryGetValue(next, out var offset))
                {
                    offset = Distance(spot, line);
                    tested.Add(next, offset);
                }
                if (offset > radius || !clear(here, spot)) continue;
                width[next] = Math.Max(width[tile], offset);
                cost[next] = value;
                frontier.Enqueue(next, (value + spot.DistanceTo(goal), order++));
            }
        }
        return new(false, 0, 0, closed.Count);
    }

    private static float Distance(Vector2 point, IReadOnlyList<Vector2> line)
    {
        var best = float.PositiveInfinity;
        for (var i = 1; i < line.Count; i++)
        {
            var ab = line[i] - line[i - 1];
            var at = (point - line[i - 1]).Dot(ab) / Math.Max(ab.LengthSquared(), .000001f);
            best = Math.Min(best, point.DistanceSquaredTo(line[i - 1] + ab * Math.Clamp(at, 0, 1)));
        }
        return MathF.Sqrt(best);
    }
}
