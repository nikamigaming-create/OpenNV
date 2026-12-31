using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

internal static class TacticsPowerProbe
{
    internal static void Check()
    {
        foreach (var alongZ in new[] { true, false })
        {
            var pixels = new byte[4 * 32 * 4];
            var size = new TacticsPoint(1, 3, 1);
            for (var i = 0; i < 3; i++)
            {
                int y = (int)Math.Round(31.5f - 4.8f - (i + 1) * TacticsCamera.Up);
                pixels[(y * 4 + 2) * 4 + 2] = 255;
                pixels[(y * 4 + 2) * 4 + 3] = (byte)(90 - i * 10);
            }
            var tile = new TacticsTile(new(size, 2, 32, 4, 32, TacticsTileKind.Object, TacticsMatter.Metal, 0), new(4, 32, pixels));
            var lines = new TacticsPowerLines();
            var step = alongZ ? new TacticsPoint(0, 0, 1) : new TacticsPoint(1, 0, 0);
            var row = new TacticsPowerRow([], alongZ);
            lines.Add(new(1, 0, default, size, 0), row, tile);
            lines.Add(new(1, 0, step, new(1 + step.X, 3 + step.Y, 1 + step.Z), 0), row, tile);
            var fabric = lines.Parts.Single().Value;
            CheckFaces(fabric);
            var joints = new Dictionary<Vector3, int>();
            for (var j = 0; j < fabric.CornerCount; j++)
            {
                var p = fabric.Position(j);
                if ((alongZ ? -p.Z : p.X) == TacticsPoint.Metres)
                    joints[p] = joints.GetValueOrDefault(p) + 1;
            }
            if (joints.Count != 48 || joints.Values.Any(n => n != 6))
                throw new InvalidDataException("Disjoint electrical sections.");
            Array.Clear(pixels);
            try { TacticsPowerLines.Profile(tile, alongZ); }
            catch (InvalidDataException) { continue; }
            throw new InvalidDataException("Empty electrical discharge.");
        }
        Console.WriteLine("OPENNV_TACTICS_POWER_PASS dim=true joints=96 empty=false");
    }

    private static void CheckFaces(TacticsFabric fabric)
    {
        for (int i = 0; i < fabric.CornerCount; i += 3)
        {
            var start = fabric.Position(i);
            var area = (fabric.Position(i + 2) - start).Cross(fabric.Position(i + 1) - start);
            if (!area.IsFinite() || area.Dot(fabric.Normal(i)) <= 0)
                throw new InvalidDataException("Invalid surface or winding in electrical discharge.");
        }
    }

    internal static void Owned(string root, string plan)
    {
        Check();
        using var install = new TacticsInstall(root);
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(plan));
        var tiles = new Dictionary<string, TacticsTile>(StringComparer.OrdinalIgnoreCase);
        int count = 0, triangles = 0;
        foreach (var name in install.Files(".mis").Order(StringComparer.OrdinalIgnoreCase))
        {
            var map = TacticsMission.Read(install.Read(name), name).Map;
            var rows = map.Names.Select(table.Of).ToArray();
            var power = new TacticsPowerLines();
            foreach (var placed in map.Placements)
            {
                if (placed.Traits.HasFlag(TacticsTraits.Invisible) || rows[placed.Tile] is not TacticsPowerRow row) continue;
                var file = map.Names[placed.Tile];
                if (!tiles.TryGetValue(file, out var tile))
                    tiles[file] = tile = TacticsTile.Read(install.Read(file), file);
                power.Add(placed, row, tile);
            }
            if (power.Sections == 0) continue;
            foreach (var fabric in power.Parts.Values)
            {
                CheckFaces(fabric);
                triangles += fabric.CornerCount / 3;
            }
            Console.WriteLine($"POWER_LINES {name} sections={power.Sections} pieces={power.Parts.Count}");
            count += power.Sections;
        }
        if (count == 0 || triangles != count * 96) throw new InvalidDataException("Electrical geometry missing.");
        Console.WriteLine($"POWER_TOTAL tiles={tiles.Count} sections={count} triangles={triangles}");
    }
}
