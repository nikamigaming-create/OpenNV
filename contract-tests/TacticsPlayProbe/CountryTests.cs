using System.Buffers.Binary;
using System.Numerics;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Indexed colours, row padding, reversed rows, mission coordinates and continuous sampling.</summary>
internal static class CountryTests
{
    internal static void Run()
    {
        static void Put(byte[] a, int offset, int n) => BinaryPrimitives.WriteInt32LittleEndian(a.AsSpan(offset), n);
        byte[] bytes = new byte[70];
        bytes[0] = (byte)'B';
        bytes[1] = (byte)'M';
        Put(bytes, 2, bytes.Length);
        Put(bytes, 10, 62);
        Put(bytes, 14, 40);
        Put(bytes, 18, 3);
        Put(bytes, 22, 2);
        Put(bytes, 26, 8 << 16 | 1);
        Put(bytes, 46, 2);
        bytes[54] = bytes[55] = bytes[56] = 255;
        bytes[58] = 7;
        bytes[62] = bytes[64] = bytes[67] = 1;
        bytes[65] = 252; // row padding, not a palette index
        TacticsCampaignMask Decode() => TacticsCampaignMask.Read(new(bytes, "example"));
        var data = Decode();
        Require(data.Indices.SequenceEqual(new byte[] { 0, 1, 0, 1, 0, 1 }) && data.At(0, 0) > .999 && data.At(0, 1) < .003, "palette and scan lines");
        Put(bytes, 22, -2);
        Require(Decode().Indices.SequenceEqual(new byte[] { 1, 0, 1, 0, 1, 0 }), "top-down ground");
        bytes[62] = 2;
        Reject(() => Decode());
        bytes[62] = 1;
        Put(bytes, 18, int.MaxValue);
        Reject(() => Decode());

        TacticsSquare sample = new([], [], [5], 0);
        TacticsDistrictKind kind = new(.4f, .2f, .1f, .6f);
        var node = new TacticsNode("A", "A.mis", new(38, 40), 2, null, false, false, []);
        var field = new TacticsDistrict(node, TacticsProvince.Project(node.Place!.Value), new(21, 30), new(10, 32, -12), new("A", node.Place.Value, 168, 240, 128, true, (1, 1, 1, 1), (0, 0), [new(TacticsSide.West, 40, 128, false)]), 0);
        TacticsProvince Map(TacticsSquare row, TacticsDistrict[] places) => new(data, 2, 1, 75, [sample, row], [kind], places);
        var terrain = Map(new([], [], [0], 0), [field]);
        Require(terrain.Unweighted == 1 && terrain.Width == 450 && terrain.Depth == 225, "ground dimensions");
        var placed = terrain.Places.Single();
        var point = new Vector3(3, 3, -5);
        Require(placed.Local(placed.World(point)) == point, "round trip of a 3D placement");
        Require(terrain.Sample(placed.Centre + TacticsProvince.ToMap(placed.Half)).Height == placed.Level && TacticsProvince.Locate(placed.Centre) == node.Place, "level occupied area");
        Require(MathF.Abs(terrain.Sample(new(225.0001f, 46)).Height - terrain.Sample(new(224.9999f, 46)).Height) < .01f, "continuous country");
        Require(!terrain.Contains(new(float.NaN, 2)), "NaN point rejected");
        Reject(() => Map(sample with { Landscapes = [] }, [field]));
        Reject(() => Map(sample, [field, field]));
    }

    private static void Reject(Action action)
    {
        try { action(); }
        catch (InvalidDataException) { return; }
        throw new InvalidOperationException("Invalid terrain data was accepted.");
    }

    private static void Require(bool ok, string why)
    {
        if (!ok) throw new InvalidDataException("Tactics country test failed: " + why);
    }

    private static void TestTravel(TacticsContent content, TacticsRoads roads)
    {
        TacticsJourney NewJourney() => new(content.Campaign, new(content));
        var driving = NewJourney();
        var initial = driving.Save();
        // Exercise every road without depending on which campaign missions a particular
        // save has already unlocked. Unmodified play still checks the real open set.
        var trial = initial with { Known = initial.Known.ToDictionary(x => x.Key, _ => TacticsKnown.Uncovered) };
        driving.Restore(trial);
        var targets = driving.Open.OrderByDescending(node => Vector2.Distance(TacticsProvince.Project(driving.Place), TacticsProvince.Project(node.Place!.Value))).ToArray();
        Require(targets.Length > 1, "no map destinations");
        driving.BeginTrip(roads, targets[0]);
        Require(driving.AdvanceTrip(57.315) is null, "first bend reached the far end");
        var saved = driving.Save();
        var bytes = JsonSerializer.SerializeToUtf8Bytes(saved, TacticsSave.Options);
        var again = NewJourney();
        again.Restore(JsonSerializer.Deserialize<TacticsSavedJourney>(bytes, TacticsSave.Options)!);
        again.CheckTrip(roads);
        Require(again.Place == driving.Place && again.HeadingFor == driving.HeadingFor && again.Ahead.SequenceEqual(driving.Ahead), "trip changed in the save");
        Require(driving.AdvanceTrip(1000000) == targets[0] && driving.AdvanceTrip(0) is null, "missing or repeated arrival");
        int frames = 0;
        while (again.AdvanceTrip(3.693) is null)
            if (++frames >= 100000) throw new InvalidDataException("The trip did not finish.");
        Require(again.Place == driving.Place && again.HeadingFor is null && again.Seen.SetEquals(driving.Seen), "discovery or position depends on time step");
        again.Restore(saved);
        again.BeginTrip(roads, targets[^1]);
        again.CheckTrip(roads);
        Require(again.AdvanceTrip(1000000) == targets[^1] && again.Place == targets[^1].Place, "redirected trip arrived at old destination");
        var bad = saved.Trip! with { Along = 1000000 };
        again.Restore(saved with { Trip = bad });
        Reject(() => again.CheckTrip(roads));
        again.Restore(initial);
        Require(again.HeadingFor == null && again.Ahead.IsEmpty, "old save inherited the new course");
        Console.WriteLine($"OPENNV_TACTICS_JOURNEY open={initial.Known.Count(x => x.Value != TacticsKnown.Covered)} destinations={targets.Length} frames={frames} crossed={driving.Seen.Count} save=ok redirect=ok");
    }

    internal static void Inspect(string installPath, string? folder)
    {
        using var install = new TacticsInstall(installPath);
        var content = new TacticsContent(install);
        var chart = content.Campaign;
        var world = TacticsProvince.Read(install, chart);
        var source = chart.File;
        var textName = "locale/game/generic_mission.txt";
        var text = TacticsTexts.Read(install.Read(textName), textName);
        const int Step = TacticsProvince.Scale;
        int width = world.Width / Step + 1, depth = world.Depth / Step + 1;
        var slots = world.Places.Select(place =>
        {
            var centre = place.Node.Place!.Value;
            Require(TacticsProvince.Locate(place.Centre) == centre, place.Node.File);
            Require(world.Sample(place.Centre).Height == place.Level, "mission centre");
            if (!place.IsBeneath)
            {
                foreach (var off in new Vector2[] { new(-1, -1), new(-1, 1), new(1, -1), new(1, 1) })
                    Require(world.Sample(place.Centre + TacticsProvince.ToMap(place.Half * off)).Height == place.Level, place.Node.File);
            }
            var local = new Vector3(13, 12, 151);
            Require(Vector3.Distance(place.Local(place.World(local)), local) <= .002f, "mission coordinates");
            return new
            {
                place.Node.File,
                place.Node.Name,
                place.Node.IsBunker,
                Title = place.Node.Name is { } k ? text[k] : null,
                place.Level,
                place.IsBeneath,
                Centre = new[] { place.Centre.X, place.Centre.Y },
                Half = new[] { place.Half.X, place.Half.Y },
                Datum = new[] { place.Datum.X, place.Datum.Y, place.Datum.Z },
            };
        }).ToArray();
        Require(slots.Length == chart.Nodes.Count(n => n.Place is not null), "missing mission");
        int seams = 0;
        for (int row = 0; row < source.Rows; row++)
            for (int col = 0; col < source.Columns; col++)
            {
                int x = col * source.SquareSide, y = row * source.SquareSide;
                for (int i = 0; i <= source.SquareSide; i++)
                {
                    if (col > 0) Test(new(x, y + i), new(x - source.SquareSide, y + i), new(source.SquareSide, 0));
                    if (row > 0) Test(new(x + i, y), new(x + i, y - source.SquareSide), new(0, source.SquareSide));
                }
            }
        void Test(Vector2 a, Vector2 b, Vector2 delta)
        {
            Require(world.Sample(a * Step) == world.Sample(b * Step + delta * Step), "difference at common edge");
            seams++;
        }
        Console.WriteLine($"OPENNV_TACTICS_GROUND metres={world.Width}x{world.Depth} places={slots.Length} beneath={slots.Count(n => n.IsBeneath)} squares={world.Squares} unweighted={world.Unweighted} edges={seams}");
        var roads = new TacticsRoads(world);
        var links = roads.Links.Select(r => new { r.A, r.B, r.Metres, r.Grade, Course = r.Course.Select(point => new[] { point.X, point.Y }).ToArray() }).ToArray();
        foreach (var target in world.Places)
        {
            var path = roads.From(source.Start.Squad, target.Node);
            Require(path[^1] == target.Node.Place, "the route ended outside the destination");
            var start = source.Start.Squad;
            foreach (var point in path)
            {
                Require(roads.Clear(TacticsProvince.Project(start), TacticsProvince.Project(point), out _), "interrupted trail");
                start = point;
            }
        }
        int pairs = 0;
        HashSet<(TacticsPlaceOnMap, TacticsPlaceOnMap)> tested = [];
        foreach (var origin in world.Places)
            foreach (var target in world.Places)
            {
                var at = origin.Node.Place!.Value;
                var course = roads.From(at, target.Node);
                Require(course[^1] == target.Node.Place, "trip does not lead to destination");
                foreach (var waypoint in course)
                {
                    if (tested.Add((at, waypoint)))
                        Require(roads.Clear(TacticsProvince.Project(at), TacticsProvince.Project(waypoint), out _), "disconnected direction");
                    at = waypoint;
                }
                pairs++;
            }
        Console.WriteLine($"OPENNV_TACTICS_ROADS pairs={pairs} segments={tested.Count} links={links.Length} metres={links.Sum(r => r.Metres):f1} steepest={links.Max(r => r.Grade):f3}");
        LayoutTests.Check(roads, chart.Nodes.Where(node => node.Place is not null).Select(node => node.File));
        TestTravel(content, roads);
        if (folder is null) return;
        Directory.CreateDirectory(folder);
        var bin = Path.Combine(folder, "terrain.bin");
        var doc = Path.Combine(folder, "terrain.json");
        static byte Byte(float v) => checked((byte)MathF.Round(Math.Clamp(v, 0, 1) * 255));
        try
        {
            using (var file = File.Create(bin + ".writing"))
            {
                const int Chunk = 32;
                for (int first = 0; first < depth; first += Chunk)
                {
                    int last = Math.Min(depth, first + Chunk);
                    byte[] rows = new byte[(last - first) * width * 8];
                    Parallel.For(first, last, new ParallelOptions { MaxDegreeOfParallelism = 5 }, y =>
                    {
                        int offset = (y - first) * width * 8;
                        for (int x = 0; x < width; x++, offset += 8)
                        {
                            var s = world.Sample(new(x * Step, y * Step));
                            if (!float.IsFinite(s.Height)) throw new InvalidDataException("Invalid ground elevation");
                            BinaryPrimitives.WriteSingleLittleEndian(rows.AsSpan(offset), s.Height);
                            rows[offset + 4] = Byte(s.Rough);
                            rows[offset + 5] = Byte(s.Snow);
                            rows[offset + 6] = Byte(s.Paved);
                            rows[offset + 7] = Byte(s.Cover);
                        }
                    });
                    file.Write(rows);
                }
                Require(file.Length == width * depth * 8L, "missing sample");
            }
            var report = new { Schema = "opennv-tactics-country/v1", source.Columns, source.Rows, source.SquareSide, Width = width, Depth = depth, Step, Places = slots, Roads = links, WaysOut = roads.WaysOut.Select(way => new { way.Name, Course = way.Course.Select(point => new[] { point.X, point.Y }) }) };
            File.WriteAllText(doc + ".writing", JsonSerializer.Serialize(report));
            File.Move(bin + ".writing", bin, true);
            File.Move(doc + ".writing", doc, true);
            Console.WriteLine($"OPENNV_TACTICS_RASTER samples={width * depth} file={bin}");
        }
        finally
        {
            File.Delete(bin + ".writing");
            File.Delete(doc + ".writing");
        }
    }
}
