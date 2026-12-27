using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

internal static class TacticsCraterProbe
{
    internal static void Check()
    {
        var cells = new float[7, 7];
        cells[1, 0] = 4;
        cells[0, 1] = 6;
        cells[1, 1] = 8;
        if (TacticsLand.Sample(cells, .5f / 6, .25f / 6) != 3 || TacticsLand.Sample(cells, .25f / 6, .5f / 6) != 3.5f)
            throw new InvalidDataException("A blast hollow followed a different triangle from its surface.");
        var craters = new TacticsCraters();
        TacticsTile tile = new(default, new TacticsPicture(1, 1, [65, 51, 40, 255]));
        TacticsPlacement centre = new(1, 0, new(21, 99, 21), new(39, 100, 39), 0);
        TacticsPlacement edge = new(2, 0, new(35, 101, 25), new(39, 102, 39), 0);
        craters.Add(edge, TacticsCraterPart.Rim, tile);
        craters.Add(centre, TacticsCraterPart.Base, tile);
        craters.Assemble(3);
        float Height(int dx)
        {
            var ground = new TacticsLandJoint(99, 99, new((30 + dx) * .25f, 24.75f, -7.5f), default);
            return craters.Sculpt((30 + dx) / 3, 10, ground, true).Place.Y;
        }
        if (craters.Count != 1 || Height(7) < Height(0) + .2f || Height(-7) != 24.75f || Height(11) != 24.75f)
            throw new InvalidDataException("Crater lost a rim, filled a missing sector, or changed the surrounding ground.");
        craters.Finish();
        if (!craters.Has(centre) || !craters.Has(edge) || craters.Pending.Any())
            throw new InvalidDataException("A crater lost its source tiles.");
    }

    internal static void Owned(string root, string plan, string[] files)
    {
        Check();
        using var install = new TacticsInstall(root);
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(plan));
        int levels = 0, total = 0, bowls = 0, pending = 0, rays = 0, failures = 0;
        int cliffs = 0, cliffMisses = 0;
        float peak = 0;
        foreach (var name in install.Files(".mis").Order(StringComparer.OrdinalIgnoreCase))
        {
            if (files.Length > 0 && !files.Any(id => name.EndsWith(id, StringComparison.OrdinalIgnoreCase))) continue;
            var map = TacticsMission.Read(install.Read(name), name).Map;
            var rows = map.Names.Select(table.Of).ToArray();
            var site = new TacticsGround(map);
            if (!rows.OfType<TacticsCraterRow>().Any()) continue;
            var images = new Dictionary<int, TacticsTile>();
            var land = new TacticsLand(table, images);
            foreach (var tile in map.Placements)
            {
                if (tile.Traits.HasFlag(TacticsTraits.Invisible)) continue;
                var row = TacticsSceneryTable.Surface(site, tile, rows[tile.Tile]);
                if (row is not TacticsGroundRow and not TacticsCraterRow) continue;
                var file = map.Names[tile.Tile];
                if (!images.TryGetValue(tile.Tile, out var data))
                    images.Add(tile.Tile, data = TacticsTile.Read(install.Read(file), file));
                if (row is TacticsGroundRow ground) land.Add(tile, ground);
                else if (row is TacticsCraterRow crater) land.Craters.Add(tile, crater.Part, data);
            }
            if (land.Craters.Pieces == 0) continue;
            land.Build(map.From.Y);
            levels++;
            bowls += land.Craters.Count;
            total += land.Craters.Pieces;
            foreach (var left in land.Craters.Pending)
            {
                pending++;
                Console.WriteLine($"NO_CRATER {name} {left.From} {map.Names[left.Tile]}");
            }
            int misses = 0, tests = 0;
            var half = .75f;
            foreach (var piece in land.Fabrics)
                for (int at = 0; at < piece.Triangles; ++at)
                {
                    var a = piece.Corner(3 * at);
                    var b = piece.Corner(3 * at + 1);
                    var c = piece.Corner(3 * at + 2);
                    var point = (a + b + c) / 3;
                    if (!land.Craters.Near(Mathf.FloorToInt(point.X / half), Mathf.FloorToInt(-point.Z / half))) continue;
                    var elevation = land.Height(point);
                    var error = Math.Abs((elevation ?? float.PositiveInfinity) - point.Y);
                    if (piece.IsCliff(at))
                    {
                        if (!point.IsFinite() || (b - a).Cross(c - a).LengthSquared() < 1e-14f)
                            throw new InvalidDataException("Degenerate cliff face.");
                        cliffs++;
                        if (error > .0005f) cliffMisses++;
                        continue;
                    }
                    tests++;
                    if (error > .0005f && misses < 3) Console.WriteLine($"GRID_DISAGREEMENT {name} {point} surface={elevation}");
                    peak = Math.Max(error, peak);
                    if (!point.IsFinite() || !float.IsFinite(error) || error > .0005f) misses++;
                }
            failures += misses;
            rays += tests;
            Console.WriteLine($"CRATER_MAP {name} bowls={land.Craters.Count} parts={land.Craters.Pieces} rays={tests} failures={misses}");
        }
        Console.WriteLine($"CRATER_SURVEY maps={levels} bowls={bowls} parts={total} pending={pending} rays={rays} misses={failures} cliffSides={cliffs} sidesOffFloor={cliffMisses} peakMm={peak * 1000:F4}");
        if (rays == 0 || failures + pending > 0) throw new InvalidDataException("Check the unaccounted crater surfaces.");
    }
}
