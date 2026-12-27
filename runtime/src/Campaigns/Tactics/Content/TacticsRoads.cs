using System.Numerics;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>One two-way route in the continuous country. Course is in metres east and south.</summary>
internal sealed record TacticsRoad(int A, int B, Vector2[] Course, float Metres, float Grade);

/// <summary>
/// Build a connected network over the campaign's physical relief. All districts grow outwards at
/// the same time. The cheapest meeting of two frontiers defines a possible crossing. Only routes
/// which can be followed on dry ground in both directions survive. This is the route network of
/// the 3D adaptation, not an interpretation of campaign encounter probabilities as roads.
/// </summary>
internal sealed class TacticsRoads
{
    internal const float GradeLimit = .59f, WaterMargin = .55f;
    private const int Step = 3 * TacticsProvince.Scale;
    private readonly TacticsProvince _country;
    internal TacticsProvince Country => _country;
    internal TacticsRoad[] Links { get; }

    internal TacticsRoads(TacticsProvince country)
    {
        _country = country;
        Links = Build();
        if (Links.Length == 0 && country.Places.Length > 1) throw new InvalidDataException("The campaign has no connected roads.");
        for (int n = 1; n < country.Places.Length; n++)
            if (float.IsInfinity(Cost(0, n, Links))) throw new InvalidDataException($"Unreachable campaign location {country.Places[n].Node.File}.");
    }

    private TacticsRoad[] Build()
    {
        if (_country.Places.Length < 2) return [];
        int width = _country.Width / Step + 1, depth = _country.Depth / Step + 1, size = checked(width * depth);
        int Number(Vector2 p) => Math.Min(depth - 1, (int)MathF.Round(p.Y / Step)) * width + Math.Min(width - 1, (int)MathF.Round(p.X / Step));
        Vector2 Point(int i) => new(i % width * Step, i / width * Step);
        float[] elevation = new float[size], cost = new float[size];
        int[] owner = new int[size], parent = new int[size];
        Array.Fill(cost, float.PositiveInfinity);
        Array.Fill(parent, -1);
        Array.Fill(owner, -1);
        Parallel.For(0, depth, new ParallelOptions { MaxDegreeOfParallelism = 4 }, y =>
        {
            for (int x = 0; x < width; x++) elevation[y * width + x] = _country.Sample(new(x * Step, y * Step)).Height;
        });
        var waiting = new PriorityQueue<int, (float, int)>();
        for (int place = 0; place < _country.Places.Length; place++)
        {
            int tile = Number(_country.Places[place].Centre);
            if (owner[tile] != -1 || elevation[tile] < WaterMargin) throw new InvalidDataException("Invalid starting point of a road");
            cost[tile] = 0;
            owner[tile] = place;
            waiting.Enqueue(tile, (0, tile));
        }
        bool[] settled = new bool[size];
        var meet = new Dictionary<(int A, int B), (float Cost, int Left, int Right)>();
        while (waiting.TryDequeue(out int tile, out _))
        {
            if (settled[tile]) continue;
            settled[tile] = true;
            int x = tile % width, y = tile / width;
            for (int dy = -1; dy <= 1; dy++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    if (dx == 0 && dy == 0 || (uint)(x + dx) >= width || (uint)(y + dy) >= depth) continue;
                    int next = tile + dx + dy * width;
                    if (elevation[next] < WaterMargin || settled[next] && owner[tile] == owner[next]) continue;
                    bool diagonal = dx != 0 && dy != 0;
                    if (diagonal && (elevation[tile + dx] < WaterMargin || elevation[tile + dy * width] < WaterMargin)) continue;
                    float run = diagonal ? Step * 1.41421356f : Step;
                    float grade = MathF.Abs(elevation[next] - elevation[tile]) / run;
                    if (grade > GradeLimit) continue;
                    float added = run * (1 + 24 * grade * grade);
                    float travel = cost[tile] + added;
                    // Refine the edges we actually need. A high or flooded point
                    // between two grid vertices must not be stepped across.
                    if (settled[next])
                    {
                        int a = tile, b = next;
                        if (owner[a] > owner[b]) (a, b) = (b, a);
                        var key = (owner[a], owner[b]);
                        float joined = travel + cost[next];
                        if ((!meet.TryGetValue(key, out var old) || joined < old.Cost) && Clear(Point(a), Point(b), out _))
                            meet[key] = (joined, a, b);
                    }
                    else if (travel < cost[next] && Clear(Point(tile), Point(next), out _))
                    {
                        cost[next] = travel;
                        parent[next] = tile;
                        owner[next] = owner[tile];
                        waiting.Enqueue(next, (travel, next));
                    }
                }
        }
        List<TacticsRoad> kept = [];
        foreach (var (pair, hit) in meet.OrderBy(entry => entry.Value.Cost).ThenBy(entry => entry.Key))
        {
            var chain = new List<Vector2>();
            for (int i = hit.Left; i >= 0; i = parent[i]) chain.Add(Point(i));
            chain.Add(_country.Places[pair.A].Centre);
            chain.Reverse();
            for (int i = hit.Right; i >= 0; i = parent[i]) chain.Add(Point(i));
            chain.Add(_country.Places[pair.B].Centre);
            var line = Simplify(chain);
            float length = 0, steepest = 0;
            for (int i = 1; i < line.Length; i++)
            {
                if (!Clear(line[i - 1], line[i], out float grade)) throw new InvalidDataException("Route changed during validation.");
                length += Vector2.Distance(line[i - 1], line[i]);
                steepest = MathF.Max(steepest, grade);
            }
            // Keep a second way through when the existing detour costs at least a third more.
            if (Cost(pair.A, pair.B, kept) > length * 1.33f) kept.Add(new(pair.A, pair.B, line, length, steepest));
        }
        return [.. kept];
    }

    private Vector2[] Simplify(List<Vector2> points)
    {
        List<Vector2> result = [points[0]];
        int start = 0;
        while (start < points.Count - 1)
        {
            int last = Math.Min(start + 10, points.Count - 1);
            while (last > start + 1 && (!Clear(points[start], points[last], out var grade) || grade > .25f)) last--;
            if (points[last] != result[^1]) result.Add(points[last]);
            start = last;
        }
        return [.. result];
    }

    internal bool Clear(Vector2 from, Vector2 to, out float steepest)
    {
        steepest = 0;
        if (!_country.Contains(from) || !_country.Contains(to)) return false;
        float run = Vector2.Distance(from, to);
        int slices = Math.Max(1, (int)MathF.Ceiling(run / 2.5f));
        float last = _country.Sample(from).Height;
        if (last < WaterMargin) return false;
        for (int i = 1; i <= slices; i++)
        {
            float height = _country.Sample(Vector2.Lerp(from, to, (float)i / slices)).Height;
            steepest = MathF.Max(steepest, MathF.Abs(height - last) * slices / MathF.Max(run, .001f));
            if (height < WaterMargin || steepest > GradeLimit) return false;
            last = height;
        }
        return true;
    }

    private float Cost(int start, int finish, IReadOnlyList<TacticsRoad> roads, List<Vector2>? course = null)
    {
        var costs = Enumerable.Repeat(float.PositiveInfinity, _country.Places.Length).ToArray();
        var via = new TacticsRoad?[costs.Length];
        var open = new PriorityQueue<int, float>();
        costs[start] = 0;
        open.Enqueue(start, 0);
        while (open.TryDequeue(out var here, out float distance))
        {
            if (distance > costs[here]) continue;
            if (here == finish) break;
            foreach (var link in roads)
            {
                if (link.A != here && link.B != here) continue;
                int next = link.A == here ? link.B : link.A;
                float option = distance + link.Metres;
                if (option >= costs[next]) continue;
                via[next] = link;
                costs[next] = option;
                open.Enqueue(next, option);
            }
        }
        if (course is not null && float.IsFinite(costs[finish]))
        {
            var back = new List<Vector2>();
            for (int at = finish; at != start;)
            {
                var link = via[at]!;
                if (at == link.A) back.AddRange(link.Course.SkipLast(1));
                else back.AddRange(link.Course.Reverse().SkipLast(1));
                at = at == link.A ? link.B : link.A;
            }
            course.AddRange(back.AsEnumerable().Reverse());
        }
        return costs[finish];
    }

    /// <summary>Resume even from a save between waypoints. Join a visible point on a surveyed
    /// route before following the graph. Never silently move a squad onto dry land.</summary>
    internal TacticsPlaceOnMap[] From(TacticsPlaceOnMap position, TacticsNode destination)
    {
        var from = TacticsProvince.Project(position);
        int end = Array.FindIndex(_country.Places, node => node.Node.File.Equals(destination.File, StringComparison.OrdinalIgnoreCase));
        if (end < 0 || !_country.Contains(from)) throw new ArgumentException("Unknown point on the campaign map");
        var goal = _country.Places[end].Centre;
        if (from == goal) return [TacticsProvince.Locate(goal)];
        int here = Array.FindIndex(_country.Places, place => place.Centre == from);
        if (here >= 0)
        {
            var path = new List<Vector2>();
            if (!float.IsFinite(Cost(here, end, Links, path)) || path.Count == 0 || path[^1] != goal)
                throw new InvalidOperationException("Unreachable destination.");
            return [.. path.Select(TacticsProvince.Locate)];
        }
        var best = float.PositiveInfinity;
        var route = new List<Vector2>();
        // A legacy game can resume far from the roads. In that case look for the
        // nearest accessible waypoint first. Do not head straight for the far city.
        float nearest = Links.SelectMany(road => road.Course).Select(point => Vector2.Distance(from, point))
            .DefaultIfEmpty(float.PositiveInfinity).Min();
        float radius = MathF.Max(215, nearest + 30);
        foreach (var link in Links)
        {
            var toA = Cost(link.A, end, Links);
            var toB = Cost(link.B, end, Links);
            float along = 0;
            for (int i = 0; i < link.Course.Length; i++)
            {
                var point = link.Course[i];
                if (i > 0) along += Vector2.Distance(link.Course[i - 1], point);
                float distance = Vector2.Distance(from, point);
                bool start = along + toA <= link.Metres - along + toB;
                float option = distance * 1.8f + (start ? along + toA : link.Metres - along + toB);
                if (option >= best || distance > radius || !Clear(from, point, out _)) continue;
                best = option;
                route.Clear();
                route.AddRange(start ? link.Course.Take(i + 1).Reverse() : link.Course.Skip(i));
                Cost(start ? link.A : link.B, end, Links, route);
            }
        }
        if (route.Count == 0 || route[^1] != goal) throw new InvalidOperationException("The squad cannot reach the road from here.");
        return [.. route.Select(TacticsProvince.Locate)];
    }
}
