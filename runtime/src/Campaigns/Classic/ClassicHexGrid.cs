using System.Buffers;

namespace OpenNV.Runtime.Campaigns.Classic;

/// <summary>Classic MAP coordinates and shortest legal hex paths, independent of the renderer.</summary>
internal static class ClassicHexGrid
{
    internal const int Width = 200, Count = Width * Width;

    internal static bool Outermost(int tile) => tile % Width is 0 or Width - 1 || tile / Width is 0 or Width - 1;

    internal static int Neighbor(int tile, int rotation)
    {
        if (tile is < 0 or >= Count || rotation is < 0 or >= 6) throw new ArgumentOutOfRangeException(nameof(tile));
        var x = tile % Width;
        var y = tile / Width;
        var odd = (x & 1) != 0;
        var (dx, dy) = rotation switch
        {
            0 => (-1, odd ? -1 : 0),
            1 => (-1, odd ? 0 : 1),
            2 => (0, 1),
            3 => (1, odd ? 0 : 1),
            4 => (1, odd ? -1 : 0),
            _ => (0, -1),
        };
        x += dx;
        y += dy;
        return x is < 0 or >= Width || y is < 0 or >= Width ? -1 : y * Width + x;
    }

    internal static IEnumerable<int> Neighbors(int tile) => Enumerable.Range(0, 6).Select(rotation => Neighbor(tile, rotation)).Where(value => value >= 0);
    /// <summary>The hexes that lie exactly so many steps from one.</summary>
    internal static IEnumerable<int> Ring(int tile, int steps)
    {
        IEnumerable<int> ring = [tile];
        for (var step = 1; step <= steps; step++)
        {
            var away = step;
            ring = ring.SelectMany(Neighbors).Where(next => Distance(tile, next) == away).Distinct();
        }
        return ring;
    }

    internal static int Rotation(int from, int to) => Enumerable.Range(0, 6).Single(rotation => Neighbor(from, rotation) == to);
    internal static int FloorIndex(int tile) => (tile / Width / 2) * 100 + tile % Width / 2;

    // Flood once per passage revision. Closed doors split components, but a
    // moving creature should not make the floor behind it blink out of view.
    internal static HashSet<int> ConnectedFloor(int entry, IReadOnlySet<int> passages, int radius = int.MaxValue)
    {
        if (entry is < 0 or >= Count) throw new ArgumentOutOfRangeException(nameof(entry));
        var reached = new HashSet<int>();
        var frontier = new Queue<int>();
        if (passages.Contains(entry)) reached.Add(entry);
        frontier.Enqueue(entry);
        while (frontier.TryDequeue(out var current))
            for (var direction = 0; direction < 6; direction++)
            {
                var next = Neighbor(current, direction);
                if (next >= 0 && (radius == int.MaxValue || Distance(entry, next) <= radius) &&
                    passages.Contains(next) && reached.Add(next)) frontier.Enqueue(next);
            }
        return reached;
    }

    internal static int Distance(int first, int second)
    {
        static (int Q, int R) Axial(int tile)
        {
            var x = tile % Width;
            return (x, tile / Width - (x + (x & 1)) / 2);
        }
        var a = Axial(first);
        var b = Axial(second);
        var q = a.Q - b.Q;
        var r = a.R - b.R;
        return Math.Max(Math.Abs(q), Math.Max(Math.Abs(r), Math.Abs(q + r)));
    }

    // Results exclude the occupied start and include the destination. Equal-cost
    // ties preserve source rotation order, so save/replay never depends on hashes.
    internal static int[] Path(int start, int destination, IReadOnlySet<int> walkable) =>
        Path(start, destination, walkable.Contains);

    internal static int[] Path(int start, int destination, Func<int, bool> canEnter)
    {
        if (!canEnter(start) || !canEnter(destination) || start == destination) return [];
        var queue = new PriorityQueue<int, (int Score, int Order)>();
        var order = 0;
        // One floor's worth of steps, reused from walk to walk. Zero is a hex nobody has reached.
        var previous = ArrayPool<int>.Shared.Rent(Count);
        var costs = ArrayPool<int>.Shared.Rent(Count);
        try
        {
            Array.Clear(costs, 0, Count);
            costs[start] = 1;
            queue.Enqueue(start, (Distance(start, destination), order++));
            while (queue.TryDequeue(out var current, out _))
            {
                if (current == destination)
                {
                    var path = new List<int>();
                    while (current != start)
                    {
                        path.Add(current);
                        current = previous[current];
                    }
                    path.Reverse();
                    return path.ToArray();
                }
                foreach (var next in Neighbors(current))
                {
                    var cost = costs[current] + 1;
                    if (costs[next] != 0 && costs[next] <= cost || !canEnter(next)) continue;
                    costs[next] = cost;
                    previous[next] = current;
                    queue.Enqueue(next, (cost - 1 + Distance(next, destination), order++));
                }
            }
            return [];
        }
        finally
        {
            ArrayPool<int>.Shared.Return(previous);
            ArrayPool<int>.Shared.Return(costs);
        }
    }
}
