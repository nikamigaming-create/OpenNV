using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

internal static class TacticsFittingProbe
{
    internal static void Check()
    {
        foreach (var shape in Enum.GetValues<TacticsShape>())
        {
            var row = new TacticsSolidRow([], "steel", Shape: shape);
            if (!row.Fitted) continue;
            TacticsPoint size = shape switch
            {
                TacticsShape.RotaryVent => new(6, 7, 6),
                TacticsShape.Hood => new(8, 10, 8),
                TacticsShape.Breather => new(3, 3, 3),
                TacticsShape.Grille => new(8, 1, 6),
                TacticsShape.Blower => new(6, 4, 4),
                TacticsShape.MeshScreen => new(1, 9, 4),
                TacticsShape.ElectricCorner => new(2, 12, 2),
                TacticsShape.ElectricTower => new(6, 17, 6),
                TacticsShape.ElectricFence or TacticsShape.ElectricPost => new(6, 12, 2),
                _ => throw new InvalidDataException($"No test for {shape}."),
            };
            float reference = 0;
            for (int i = 0; i < 4; i++)
            {
                var box = (i & 1) == 0 ? size : new TacticsPoint(size.Z, size.Y, size.X);
                var made = Make(row with { Quarter = i }, box, default);
                var volume = Validate(made, shape.ToString());
                if (i == 0) reference = volume;
                if (Math.Abs(volume - reference) > reference * .0001f)
                    throw new InvalidDataException($"Rotation changed the volume of {shape}.");
            }
        }
        Console.WriteLine("OPENNV_TACTICS_FITTINGS_PASS quarters=4 orientation=true");
    }

    private static TacticsFabric Make(TacticsSolidRow body, TacticsPoint size, TacticsSheetPlace picture)
    {
        var fabric = new TacticsFabric();
        new TacticsFitting(body, size).Build(fabric, new(1, 0, default, size, 0), picture, 0);
        return fabric;
    }

    private static float Validate(TacticsFabric fabric, string name)
    {
        double volume = 0;
        var edges = new Dictionary<(Vector3 From, Vector3 To), int>();
        void Edge(Vector3 a, Vector3 b)
        {
            var direction = a < b ? 1 : -1;
            var key = direction == 1 ? (a, b) : (b, a);
            edges[key] = edges.GetValueOrDefault(key) + direction;
        }
        for (int i = 0; i < fabric.CornerCount; i += 3)
        {
            var a = fabric.Position(i);
            var b = fabric.Position(i + 1);
            var c = fabric.Position(i + 2);
            var area = (c - a).Cross(b - a);
            Edge(a, b);
            Edge(b, c);
            Edge(c, a);
            volume += area.Dot(a) / 6;
            for (int j = 0; j < 3; ++j)
            {
                var n = fabric.Normal(i + j);
                if (!area.IsFinite() || !n.IsNormalized() || area.Dot(n) <= 0)
                    throw new InvalidDataException($"Bad winding in {name} triangle {i / 3}, normal {n} area {area}.");
            }
        }
        if (volume <= 0 || edges.Values.Any(balance => balance != 0))
            throw new InvalidDataException($"Unclosed or inverted {name}, volume {volume}.");
        return (float)volume;
    }

    // Rasterize every physical triangle before shading. Count both missing
    // foreground and geometry projecting beyond the original image border.
    private static (int Both, int Union) Silhouette(TacticsTile tile, TacticsFabric fabric)
    {
        var coverage = new HashSet<(int X, int Y)>();
        Vector2 Dot(int i)
        {
            var p = fabric.Position(i) / TacticsPoint.Metres;
            return TacticsGuess.Dot(tile, new(p.X, p.Y, -p.Z));
        }
        for (int i = 0; i < fabric.CornerCount; i += 3)
        {
            var a = Dot(i);
            var b = Dot(i + 1);
            var c = Dot(i + 2);
            var ab = b - a;
            var ac = c - a;
            var cross = ab.Cross(ac);
            if (Math.Abs(cross) < 1e-6f) continue;
            var lo = a.Min(b).Min(c);
            var hi = a.Max(b).Max(c);
            for (int y = (int)Math.Floor(lo.Y); y <= hi.Y; y++)
                for (int x = (int)Math.Floor(lo.X); x <= hi.X; x++)
                {
                    var offset = new Vector2(x + .5f, y + .5f) - a;
                    var u = offset.Cross(ac) / cross;
                    var v = ab.Cross(offset) / cross;
                    if (u >= -1e-5f && v >= -1e-5f && u + v <= 1.00001f) coverage.Add((x, y));
                }
        }
        int match = 0, union = coverage.Count;
        for (int y = 0; y < tile.Picture.Height; y++)
            for (int x = 0; x < tile.Picture.Width; x++)
            {
                if (tile.Picture.Rgba[(y * tile.Picture.Width + x) * 4 + 3] < 128) continue;
                if (coverage.Contains((x, y))) match++;
                else union++;
            }
        return (match, union);
    }

    // Optional local inspection. Use the same sections and winding as the
    // runtime. Only positions from the procedural form are returned.
    internal static void Inspect(string plan)
    {
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(plan));
        while (Console.ReadLine() is { } line)
        {
            var words = line.Split(' ', 4);
            var size = new TacticsPoint(int.Parse(words[0]), int.Parse(words[1]), int.Parse(words[2]));
            if (table.Of(words[3]) is not TacticsSolidRow { Fitted: true } row)
                throw new InvalidDataException("No physical sections for this tile.");
            var fabric = Make(row, size, default);
            Validate(fabric, words[3]);
            var data = new float[fabric.CornerCount * 3];
            for (int i = 0; i < fabric.CornerCount; i++)
            {
                var p = fabric.Position(i) / TacticsPoint.Metres;
                data[3 * i] = p.X;
                data[3 * i + 1] = p.Y;
                data[3 * i + 2] = -p.Z;
            }
            Console.WriteLine("MESH " + Convert.ToBase64String(System.Runtime.InteropServices.MemoryMarshal.AsBytes(data.AsSpan())));
        }
    }

    internal static void Owned(string root, string plan)
    {
        Check();
        using var install = new TacticsInstall(root);
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(plan));
        var placed = new Dictionary<string, (int Count, TacticsPoint Size, TacticsSolidRow Row)>(StringComparer.OrdinalIgnoreCase);
        foreach (var path in install.Files(".mis"))
        {
            var map = TacticsMission.Read(install.Read(path), path).Map;
            var rows = map.Names.Select(table.Of).ToArray();
            foreach (var t in map.Placements)
            {
                if (t.Traits.HasFlag(TacticsTraits.Invisible) || rows[t.Tile] is not TacticsSolidRow { Fitted: true } row) continue;
                var key = map.Names[t.Tile];
                var old = placed.GetValueOrDefault(key);
                if (old.Count != 0 && old.Size != t.To - t.From) throw new InvalidDataException($"Multiple spans for {key}.");
                placed[key] = (old.Count + 1, t.To - t.From, row);
            }
        }
        int total = 0, triangles = 0;
        foreach (var (name, (count, size, row)) in placed.OrderBy(v => v.Key))
        {
            var tile = TacticsTile.Read(install.Read(name), name);
            if (size != tile.Shape.Size) throw new InvalidDataException($"Size mismatch in {name}.");
            var fabric = Make(row, size, new(0, new(tile.Shape.Left, tile.Shape.Top), new(0, 0, tile.Picture.Width, tile.Picture.Height)));
            Validate(fabric, name);
            var (both, union) = Silhouette(tile, fabric);
            if (both == 0) throw new InvalidDataException($"No overlapping pixels in {name}.");
            total += count;
            triangles += count * fabric.CornerCount / 3;
            Console.WriteLine($"FITTING {row.Shape} {row.Quarter} {count} {fabric.CornerCount / 3} {both} {union} {Path.GetFileName(name)}");
        }
        if (total == 0) throw new InvalidDataException("No fitted scenery in this installation.");
        Console.WriteLine($"FITTING_TOTAL sections={total} tiles={placed.Count} triangles={triangles}");
    }
}
