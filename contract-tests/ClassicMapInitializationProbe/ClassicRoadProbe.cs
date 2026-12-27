using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Tools;
using Godot;

internal static class ClassicRoadProbe
{
    private static void WallContinuity()
    {
        var crossing = ClassicWallClosure.Span(14101, new HashSet<int> { 14301 }).ToArray();
        if (!crossing.SequenceEqual([14501]) ||
            ClassicWallClosure.Span(14101, new HashSet<int>()).Any() ||
            ClassicWallClosure.Span(39999, new HashSet<int> { 39998 }).Any())
            throw new InvalidDataException("Wall span crossed an empty hex, wrapped at the edge or lost a marker.");
        var thin = new ClassicWallClosure.Leg(null!, true, 0, .61f, 0, .01f, false, 2.72f);
        var next = thin with { From = .646f, To = 1.23f, Across = .135f };
        var join = ClassicWallClosure.Join(thin, next).ToArray();
        if (join.Length != 2 || join[0].Turned != null || join[1].Turned == null || join[1].From > 0 || join[1].To < next.Across ||
            join.Any(item => item.From >= item.To) || !ClassicWallClosure.Join(next, thin).SequenceEqual(join) ||
            ClassicWallClosure.Join(thin, next with { From = 0, To = .6f }).Any() ||
            ClassicWallClosure.Join(thin, next with { From = 4, To = 5 }).Any())
            throw new InvalidDataException("Wrong return between offset panels.");
        var corner = thin with { AlongX = false, From = .67f, To = 1.65f, Across = .45f, Half = .065f };
        var fill = ClassicWallClosure.Join(thin, corner).Single();
        if (fill.Leg != corner || fill.To != corner.From || fill.From > thin.Across)
            throw new InvalidDataException("An open corner missed its return.");
        Console.WriteLine("OPENNV_CLASSIC_WALL_CONTINUITY_PASS marker=true empty=false long=false offset=true corner=true");
    }

    private static void Towns()
    {
        ClassicCountryPlace[] places = [new(1, "A", new(200, 200), [null!, null!]),
            new(2, "B", new(230, 160), []), new(3, "C", new(200, 100), [null!]),
            new(4, "D", new(700, 440), [])];
        var original = places.Select(p => p.At).ToArray();
        var reversed = places.Reverse().ToArray();
        ClassicCountryPlots.Separate(places, 1000, 800);
        ClassicCountryPlots.Separate(reversed, 1000, 800);
        // Shifting just the middle town by (18, -3) works. Sharing the move
        // between two plots can keep the total squared displacement lower.
        if (!places.Select(p => p.Address).SequenceEqual(original) || places[3].At != original[3] ||
            !places.Select(p => p.At).SequenceEqual(reversed.Reverse().Select(p => p.At)) ||
            places.Sum(p => p.Address.DistanceSquaredTo(p.At)) > 18 * 18 + 3 * 3)
            throw new InvalidDataException("Separating physical plots changed the logical itinerary.");
        foreach (var a in places)
            foreach (var b in places.Where(b => a != b))
            {
                var gap = (ClassicCountryMap.Ground(a.At) - ClassicCountryMap.Ground(b.At)).Abs() - a.Half - b.Half;
                if (Math.Max(gap.X, gap.Y) < 14) throw new InvalidDataException("Overlapping physical plots.");
            }
    }

    private static void Paving()
    {
        const string road = "landscape/roads/wastelandroadstraightlong";
        ClassicCountrySite site = new(new("Test", "", [road + " -14.2,0,0,-0.4", road + " 0,0,0,-0.4",
            road + " 14.9,0,0,-0.4", road + " 35,0,0,-0.4"]), new(25, 25), .6f, 0);
        var aabb = new Aabb(new(-7.315f, -.35f, -4), new(14.63f, .5f, 8));
        var ends = ClassicSitePaving.Join(site, site.Things[1], aabb);
        if (Math.Abs(ends.From + 7.1f) > .0001f || Math.Abs(ends.To - 7.45f) > .0001f ||
            ClassicSitePaving.Join(site, site.Things[3], aabb) != (aabb.Position.X, aabb.End.X) ||
            !ClassicSitePaving.IsCourse(site.Things[1]) ||
            !ClassicSitePaving.IsCourse(ClassicSiteThing.Read("landscape/roads/wastelandroadendcapl")) ||
            new[] { road + " 4,4,0,0,1,0,8", road + " 4,4,0,0,1,12", road + "+p", "landscape/roads/roadchunk",
                "landscape/roads/overpass", "landscape/roads/guardrail" }.Any(s => ClassicSitePaving.IsCourse(ClassicSiteThing.Read(s))))
            throw new InvalidDataException("Paving broke a joint, filled a missing section or affected a rigid object.");

        const string cap = "landscape/roads/wastelandroadendcapl";
        var end = new Aabb(new(-4, -.35f, -1.8f), new(8, .5f, 3.6f));
        foreach (int direction in new[] { -1, 1 })
        {
            var run = new ClassicCountrySite(new("Test", "", [cap + $" {direction * 10},0,0,-0.4", road + " 0,0,0,-0.4"]),
                new(22, 30), .74f, 0);
            var (spot, angle) = ClassicSitePaving.Align(run, run.Things[0], end, _ => aabb);
            var edge = spot + Vector2.Down.Rotated(-angle) * end.End.Z;
            var seam = run.Spot(run.Things[1]).Ground + Vector2.Right.Rotated(-run.Yaw) * aabb.End.X * direction;
            if (edge.DistanceTo(seam) > .0001f) throw new InvalidDataException("Paving end was crosswise or left a hole.");
        }
        var plan = site.Things[0].Model;
        var graded = site.Measure(new Dictionary<string, ClassicFoundation> { [plan] = new(14.63f, 9) });
        var mark = site.Spot(site.Things[1]).Ground;
        Vector2 Along(float dx, float dz = 0) => mark + new Vector2(dx, dz).Rotated(-site.Yaw);
        if (graded.Length > 0 || !site.Paved(Along(7.45f), .14f, site.Things[1]) || !site.Paved(Along(6, 3.9f), 0) ||
            site.Paved(Along(-22), .1f) || site.Paved(Along(5, 5.5f), .1f) || site.Paved(Along(25), 0))
            throw new InvalidDataException("A carriageway flattened the whole site, accepted growth or covered a gap.");
        const int side = 51;
        var painted = new byte[side * side * 4];
        var opposite = new byte[painted.Length];
        ClassicSitePaving.Shoulders(painted, side, side, site.Paving);
        ClassicSitePaving.Shoulders(opposite, side, side, site.Paving.Reverse());
        if (!painted.SequenceEqual(opposite) || painted[(25 * side + 25) * 4 + 2] != 255 ||
            painted.Where((value, i) => i % 4 != 2).Any(value => value != 0) ||
            !painted.Any(value => value is > 0 and < 255) || painted[2] != 0)
            throw new InvalidDataException("Pavement shoulders leaked, lost the road or changed with piece order.");
        var breakage = Enumerable.Range(0, 47).Select(i => ClassicSitePaving.Erosion(Along(-22, i * .173f), .8f)).ToArray();
        if (breakage.Max() - breakage.Min() < .08f || ClassicSitePaving.Erosion(mark, 0) < .2f || ClassicSitePaving.Erosion(mark, 3.41f) != 0)
            throw new InvalidDataException("A broken edge was flat or disturbed a whole section.");

        static float Surface(int x, int y) => x * y + y * y - x;
        static float Level(Vector2 spot)
        {
            int x = Mathf.FloorToInt(spot.X), y = Mathf.FloorToInt(spot.Y);
            float u = spot.X - x, v = spot.Y - y;
            float sw = Surface(x, y + 1), ne = Surface(x + 1, y);
            return u + v <= 1 ? (1 - u - v) * Surface(x, y) + u * ne + v * sw :
                (u + v - 1) * Surface(x + 1, y + 1) + (1 - u) * sw + (1 - v) * ne;
        }
        foreach (var (a, b, c) in new (Vector2, Vector2, Vector2)[] {
            (new(.3f, .7f), new(2, 0), new(1, 3)), (new(1, 0), new(0, 1), new(1, 1)),
            (new(-1.2f, -2.4f), new(-2, 1.4f), new(2.6f, 1)) })
        {
            var area = 0f;
            foreach (var polygon in ClassicSitePaving.Divide(a, b, c))
            {
                var centre = Vector2.Zero;
                foreach (var (cell, w) in polygon)
                {
                    if (Math.Abs(w.X + w.Y + w.Z - 1) > 1e-5f || (w.X * a + w.Y * b + w.Z * c).DistanceTo(cell) > 1e-5f)
                        throw new InvalidDataException("Road split altered UV interpolation.");
                    centre += cell;
                }
                centre /= polygon.Length;
                var slope = ClassicSitePaving.Slope(centre, Surface);
                for (int i = 0; i < polygon.Length; i++)
                {
                    var point = polygon[i].Cell;
                    var step = ClassicCountryMap.Ground(point) - ClassicCountryMap.Ground(centre);
                    if (Math.Abs(Level(point) - Level(centre) - slope.Dot(new Vector3(step.X, 0, step.Y))) > 2e-5f)
                        throw new InvalidDataException("A road facet ran through a terrain triangle.");
                    area += (point - centre).Cross(polygon[(i + 1) % polygon.Length].Cell - centre);
                }
            }
            if (Math.Abs((b - a).Cross(c - a) - area) > 1e-5f)
                throw new InvalidDataException("Paving split changed winding or lost area.");
        }
    }

    internal static void Run()
    {
        if (ClassicSurfaceDetail.StoneLevel(new(.09f, .01f, .08f)) != "grain" ||
            ClassicSurfaceDetail.StoneLevel(new(.01f, .26f, .12f)) != "chip" ||
            ClassicSurfaceDetail.StoneLevel(new(.01f, .12f, .261f)) != "fragment" ||
            ClassicSurfaceDetail.StoneLevel(new(.01f, .12f, .83f)) != "shard")
            throw new InvalidDataException("Gravel must use the shell for its largest physical radius.");
        try
        {
            ClassicSurfaceDetail.StoneLevel(new(float.NaN, 1f, 1f));
            throw new InvalidOperationException("Invalid fragment radius accepted.");
        }
        catch (InvalidDataException) { }
        Console.WriteLine("OPENNV_CLASSIC_GRAVEL_PASS axis=xyz invalid=rejected");
        WallContinuity();
        Paving();
        Towns();
        var pad = new ClassicFoundation(4, 7, 1, -1).Put(new(20, 50), .63f, 1.1f);
        var diagonal = pad.Across + pad.Along;
        if (!ClassicStreetLots.Crosses(pad, pad.Centre - diagonal * 30, pad.Centre + diagonal * 30) ||
            ClassicStreetLots.Crosses(pad, pad.Centre + pad.Along * 15, pad.Centre - pad.Across * 10 + pad.Along * 16))
            throw new InvalidDataException("A diagonal route missed a rotated foundation or a parallel street was blocked.");
        var lots = new ClassicStreetLots(60, 60, [new("row", "row", ["=own:row 0,0"], At: [9.5f, 9.5f], Turn: 45)],
            new Dictionary<string, ClassicFoundation> { ["=own:row"] = new(.5f, .5f) });
        if (!lots.Shut(13, 1, 1) || !lots.Shut(26, -1, -1) || lots.Shut(13, -1, 0) ||
            lots.Clear([new(7, 7), new(12, 12)]) || !lots.Clear([new(3, 3), new(5, 3)]))
            throw new InvalidDataException("A street crosses a foundation between its sample points.");
        Console.WriteLine("OPENNV_CLASSIC_STREET_LOTS_PASS diagonal=true rotated=true bothDirections=true");
        var path = Enumerable.Range(0, 25).Select(i => new Vector2(i * .4f, 0)).ToArray();
        static bool Open(Vector2 a, Vector2 b)
        {
            var near = new Vector2(4.8f, 0);
            var segment = b - a;
            var fraction = Math.Clamp((near - a).Dot(segment) / Math.Max(.0001f, segment.LengthSquared()), 0, 1);
            return near.DistanceTo(a + fraction * segment) >= 1.5f;
        }
        // The square boundary splits a single wreck. Looking for a path
        // from the cut itself would start inside the obstacle on either side.
        bool Blocked(int i) => !Open(path[i - 1], path[i]);
        var left = LandBypass.Interruptions(path.Length, Blocked, i => i <= 12).Single();
        var right = LandBypass.Interruptions(path.Length, Blocked, i => i > 12).Single();
        if (left.First > 12 || right.First <= 12 || left.Before != right.Before || left.After != right.After ||
            !LandBypass.Find(path[left.Before..(left.After + 1)], 3.2f, Open).Connected ||
            LandBypass.Interruptions(path.Length, Blocked, i => i <= 2).Any() ||
            LandBypass.Find(path[..13], 3.2f, Open).Connected ||
            LandBypass.Find(path[12..], 3.2f, Open).Connected ||
            LandBypass.Find(path, 3.2f, (a, b) => Math.Max(a.X, b.X) < 4 || Math.Min(a.X, b.X) > 5).Connected)
            throw new InvalidDataException("A grid edge severed a walk, invented a crossing or duplicated a remote hazard.");
        Console.WriteLine("OPENNV_CLASSIC_ROUTE_EDGE_PASS bothSides=true countRemote=false blockedEnd=false wall=false");
        var around = LandBypass.Find(path, 3.2f, Open);
        if (!around.Connected || around.Distance <= 9.6f || around.Offset < 1.5f ||
            LandBypass.Find(path, 1f, Open).Connected)
            throw new InvalidDataException("An obstruction had no local detour or allowed a shortcut through the middle.");

        // Two opposite openings, each passable in isolation, with a wall between them.
        static bool Split(Vector2 a, Vector2 b)
        {
            static bool Closed(Vector2 p) => (p.X >= 4 && p.X < 4.7f && p.Y < 1) ||
                (p.X >= 4.7f && p.X < 5.4f && p.Y > -1) || (p.X is > 3 and < 6 && Math.Abs(p.Y) < .32f);
            return !Closed(a) && !Closed(b) && !Closed((a + b) / 2);
        }
        if (LandBypass.Find(path, 3.2f, Split).Connected)
            throw new InvalidDataException("Separate side openings were taken for a connected walk.");
        Console.WriteLine("OPENNV_CLASSIC_ROUTE_PASS detour=true narrow=false split=false");
        const int width = 25;
        var heights = new float[width * width];
        var road = new float[heights.Length];
        var keep = new bool[heights.Length];
        for (var index = 0; index < heights.Length; index++)
        {
            int x = index % width, y = index / width;
            road[index] = Math.Min(Math.Abs(x - 12), Math.Abs(y - 12));
            heights[index] = x == 12 && y == 12 ? 11 : x == 12 && y == 10 ? -5 : 2;
            keep[index] = x == 16 && y == 12;
        }
        heights[12 * width + 16] = 3;
        heights[0] = 44;
        ClassicRoadProfile.Grade(width, 3, heights, road, keep);
        if (heights[0] != 44 || heights[12 * width + 16] != 3)
            throw new InvalidDataException("Road moved a distant cliff or a fixed foundation.");
        for (var index = 0; index < heights.Length; index++)
        {
            if (road[index] > 2) continue;
            foreach (var neighbor in new[] { index + 1, index + width, index - 1, index - width })
            {
                if ((uint)neighbor >= heights.Length ||
                    Math.Abs(index % width - neighbor % width) > 1) continue;
                if (!float.IsFinite(heights[index]) || Math.Abs(heights[index] - heights[neighbor]) > .812f)
                    throw new InvalidDataException("Road left a step on the carriageway.");
            }
        }
        try { ClassicRoadProfile.Grade(width, 3, heights, [], keep); }
        catch (ArgumentException)
        {
            Console.WriteLine("OPENNV_CLASSIC_ROAD_PASS cut=true fill=true protected=true malformed=refused");
            return;
        }
        throw new InvalidDataException("Road accepted mismatched height data.");
    }
}
