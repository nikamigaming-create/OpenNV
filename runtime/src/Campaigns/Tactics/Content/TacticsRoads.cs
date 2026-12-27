using System.Numerics;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>One two-way route in the continuous country, from a door of one place to one of another. Course is in metres east and south.</summary>
internal sealed record TacticsRoad(int A, int B, Vector2[] Course, float Metres, float Grade);

/// <summary>A road that leaves the land. The country between the lands begins where it ends.</summary>
/// <param name="From">The place it is the road out of. It branches off where that is shorter than a road of its own all the way.</param>
internal sealed record TacticsWayOut(string Name, int From, Vector2[] Course);

/// <summary>
/// Build a connected network over the campaign's physical relief. The game paints no roads on its map,
/// only where they run off the maps of its missions, and there the roads of the land go on. All
/// districts grow outwards at the same time. The cheapest meeting of two frontiers defines a possible
/// crossing. Only routes which can be followed on dry ground in both directions survive. This is the
/// route network of the 3D adaptation, not an interpretation of campaign encounter probabilities as roads.
/// </summary>
internal sealed class TacticsRoads
{
    internal const float GradeLimit = .59f, WaterMargin = .55f;
    // A road rather starts where the game painted one, even if that is so many metres longer.
    private const float Unpaved = 60;
    // Roads out of the land end within so many metres of where they are headed.
    private const float Astray = 450;
    // Going along a road that is there already costs that much of what a new one does.
    private const float AlongRoad = .8f;
    // St. Louis lies on the great road through the continent. The first mission has a way out of its own, so that nobody has to
    // cross half the land for one, and so has the last town before the mountains.
    private static readonly (string Name, string From, Vector2 Way)[] Out =
    [
        ("West", "mission09", new(-1, 1)),
        ("East", "mission09", new(1, 0)),
        ("Northeast", "mission01", new(1, 0)),
        ("Mountains", "mission22", new(-1, 0)),
    ];

    private readonly TacticsProvince _country;
    internal TacticsProvince Country => _country;
    internal TacticsRoad[] Links { get; }
    /// <summary>The roads on which one leaves for the other lands of the continent.</summary>
    internal TacticsWayOut[] WaysOut { get; }

    internal TacticsRoads(TacticsProvince country)
    {
        _country = country;
        var field = new TacticsRoadField(country);
        Links = Build(field);
        if (Links.Length == 0 && country.Places.Length > 1) throw new InvalidDataException("The campaign has no connected roads.");
        for (int n = 1; n < country.Places.Length; n++)
            if (float.IsInfinity(Cost(0, n, Links))) throw new InvalidDataException($"Unreachable campaign location {country.Places[n].Node.File}.");
        WaysOut = [.. Out.Select(way => Leave(field, way.Name, Array.FindIndex(country.Places, place => place.Survey.Mission == way.From), way.Way)).OfType<TacticsWayOut>()];
    }

    private TacticsRoad[] Build(TacticsRoadField field)
    {
        if (_country.Places.Length < 2) return [];
        var cost = new float[field.Size];
        int[] owner = new int[field.Size], parent = new int[field.Size];
        Array.Fill(cost, float.PositiveInfinity);
        Array.Fill(parent, -1);
        Array.Fill(owner, -1);
        var doors = new Dictionary<int, Vector2>();
        var waiting = new PriorityQueue<int, (float, int)>();
        for (int place = 0; place < _country.Places.Length; place++)
            foreach (var (tile, door, dearer) in Beginnings(field, place))
            {
                if (owner[tile] != -1) continue;
                cost[tile] = Vector2.Distance(door, field.Point(tile)) + dearer;
                owner[tile] = place;
                doors[tile] = door;
                waiting.Enqueue(tile, (cost[tile], tile));
            }
        bool[] settled = new bool[field.Size];
        var meet = new Dictionary<(int A, int B), (float Cost, int Left, int Right)>();
        while (waiting.TryDequeue(out int tile, out _))
        {
            if (settled[tile]) continue;
            settled[tile] = true;
            foreach (var (next, added) in field.Around(tile))
            {
                if (settled[next] && owner[tile] == owner[next]) continue;
                float travel = cost[tile] + added;
                // Refine the edges we actually need. A high or flooded point
                // between two grid vertices must not be stepped across.
                if (settled[next])
                {
                    int a = tile, b = next;
                    if (owner[a] > owner[b]) (a, b) = (b, a);
                    var key = (owner[a], owner[b]);
                    float joined = travel + cost[next];
                    if ((!meet.TryGetValue(key, out var old) || joined < old.Cost) && _country.IsPassable(field.Point(a), field.Point(b)))
                        meet[key] = (joined, a, b);
                }
                else if (travel < cost[next] && _country.IsPassable(field.Point(tile), field.Point(next)))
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
            var line = Simplify([.. Trace(field, parent, doors, hit.Left), .. Trace(field, parent, doors, hit.Right).AsEnumerable().Reverse()]);
            float length = 0, steepest = 0;
            for (int i = 1; i < line.Length; i++)
            {
                if (!_country.IsPassable(line[i - 1], line[i], out float grade)) throw new InvalidDataException("Route changed during validation.");
                length += Vector2.Distance(line[i - 1], line[i]);
                steepest = MathF.Max(steepest, grade);
            }
            // Keep a second way through when the existing detour costs at least a third more.
            if (Cost(pair.A, pair.B, kept) > length * 1.33f) kept.Add(new(pair.A, pair.B, line, length, steepest));
        }
        return [.. kept];
    }

    /// <summary>The points of the net before the doors of a place, and how much dearer it is to begin there.</summary>
    private IEnumerable<(int Tile, Vector2 Door, float Dearer)> Beginnings(TacticsRoadField field, int number)
    {
        var place = _country.Places[number];
        var found = place.Doors.Select((door, way) => (Tile: field.Before(door, place.Outward(way)), Door: door, Dearer: place.IsBeneath || place.Survey.Ways[way].Paved ? 0 : Unpaved))
            .Where(door => door.Tile is not null).Select(door => (door.Tile!.Value, door.Door, door.Dearer)).ToArray();
        return found.Length > 0 ? found : throw new InvalidDataException($"No road can begin at {place.Node.File}.");
    }

    private static List<Vector2> Trace(TacticsRoadField field, int[] parent, Dictionary<int, Vector2> begins, int end)
    {
        var chain = new List<Vector2>();
        int tile = end;
        for (; parent[tile] >= 0; tile = parent[tile]) chain.Add(field.Point(tile));
        chain.Add(field.Point(tile));
        if (begins[tile] != field.Point(tile)) chain.Add(begins[tile]);
        chain.Reverse();
        return chain;
    }

    /// <summary>The road out of a place and the land, headed one way. It begins at a door on that side, or branches off a road that does.</summary>
    private TacticsWayOut? Leave(TacticsRoadField field, string name, int from, Vector2 way)
    {
        if (from < 0) return null;
        var place = _country.Places[from];
        var room = (way.X < 0 ? place.Centre.X : _country.Width - place.Centre.X, way.Y < 0 ? place.Centre.Y : _country.Depth - place.Centre.Y);
        var goal = place.Centre + way * Math.Min(way.X == 0 ? float.PositiveInfinity : room.Item1 / MathF.Abs(way.X), way.Y == 0 ? float.PositiveInfinity : room.Item2 / MathF.Abs(way.Y));

        var cost = Enumerable.Repeat(float.PositiveInfinity, field.Size).ToArray();
        var parent = Enumerable.Repeat(-1, field.Size).ToArray();
        var begins = new Dictionary<int, Vector2>();
        var waiting = new PriorityQueue<int, (float, int)>();
        void Begin(int tile, Vector2 at, float before)
        {
            if (before >= cost[tile]) return;
            cost[tile] = before;
            begins[tile] = at;
            waiting.Enqueue(tile, (before, tile));
        }
        var facing = place.Doors.Where((_, door) => Vector2.Dot(place.Outward(door), way) > 0).ToHashSet();
        foreach (var (tile, door, dearer) in Beginnings(field, from))
            if (facing.Contains(door)) Begin(tile, door, dearer);
        foreach (var link in Links.Where(link => link.A == from || link.B == from))
        {
            var course = link.A == from ? link.Course : [.. link.Course.Reverse()];
            if (!facing.Contains(course[0])) continue;
            float along = 0;
            for (int i = 1; i < course.Length; i++)
            {
                along += Vector2.Distance(course[i - 1], course[i]);
                if (field.Before(course[i], Vector2.Zero) is { } tile) Begin(tile, course[i], AlongRoad * along);
            }
        }
        bool[] settled = new bool[field.Size];
        while (waiting.TryDequeue(out int tile, out _))
        {
            if (settled[tile]) continue;
            settled[tile] = true;
            if (field.IsBorder(tile) && Vector2.Distance(field.Point(tile), goal) < Astray) return new(name, from, Simplify(Trace(field, parent, begins, tile)));
            foreach (var (next, added) in field.Around(tile))
            {
                if (settled[next] || cost[tile] + added >= cost[next] || !_country.IsPassable(field.Point(tile), field.Point(next))) continue;
                cost[next] = cost[tile] + added;
                parent[next] = tile;
                waiting.Enqueue(next, (cost[next], next));
            }
        }
        throw new InvalidDataException($"No road leads out of the land to the {name}.");
    }

    private Vector2[] Simplify(List<Vector2> points)
    {
        List<Vector2> result = [points[0]];
        int start = 0;
        while (start < points.Count - 1)
        {
            int last = Math.Min(start + 10, points.Count - 1);
            while (last > start + 1 && (!_country.IsPassable(points[start], points[last], out var grade) || grade > .25f)) last--;
            if (points[last] != result[^1]) result.Add(points[last]);
            start = last;
        }
        return [.. result];
    }

    /// <summary>Whether a squad gets straight from one point to another, also right through the grounds of a place.</summary>
    internal bool Clear(Vector2 from, Vector2 to, out float steepest) => _country.IsClear(from, to, throughPlaces: true, out steepest);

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
                back.AddRange(at == link.A ? link.Course : link.Course.Reverse());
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
            if (!float.IsFinite(Cost(here, end, Links, path)) || path.Count == 0) throw new InvalidOperationException("Unreachable destination.");
            return Located(path, goal);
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
        if (route.Count == 0) throw new InvalidOperationException("The squad cannot reach the road from here.");
        return Located(route, goal);
    }

    /// <summary>A course on the map, from the last door on into the middle of the place.</summary>
    private static TacticsPlaceOnMap[] Located(List<Vector2> course, Vector2 goal)
    {
        var located = new List<TacticsPlaceOnMap>();
        foreach (var point in course.Append(goal).Select(TacticsProvince.Locate))
            if (located.Count == 0 || located[^1] != point) located.Add(point);
        return [.. located];
    }
}
