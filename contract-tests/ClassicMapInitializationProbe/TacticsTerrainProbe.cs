using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

internal static class TacticsTerrainProbe
{
    private static void Ground()
    {
        static TacticsPlacement Panel(int x, int z, int y) => new(0, 0, new(x, y - 1, z), new(x + 6, y, z + 6), 0);
        TacticsTileShape flat = new(new(6, 1, 6), 0, 0, 1, 1, TacticsTileKind.Floor, TacticsMatter.Stone, 0);
        TacticsPlacement[] panels =
        [
            Panel(0, 0, 80), Panel(0, 6, 80), Panel(6, 0, 80), Panel(6, 6, 80),
            Panel(0, 0, 93), Panel(0, 6, 67), Panel(7, 6, 80),
        ];
        TacticsMap map = new(default, new(12, 100, 12), ["flat"], [flat], new(12, 100, 12), panels, default);
        TacticsGround site = new(map);
        TacticsSolidRow concrete = new(["flat"], "concrete", Ground: ["pavement"]);
        if (!site.UnderSky || !site.AtGrade(panels[0]) || site.AtGrade(panels[1]) || !site.AtGrade(panels[2]) ||
            site.AtGrade(panels[4]) || site.AtGrade(panels[5]) || site.AtGrade(panels[6]) ||
            TacticsSceneryTable.Surface(site, panels[2], concrete) is not TacticsGroundRow { Stuffs: ["pavement"] } ||
            !ReferenceEquals(TacticsSceneryTable.Surface(site, panels[4], concrete), concrete) ||
            new TacticsGround(map with { To = new(36, 100, 36) }).AtGrade(panels[0]))
            throw new InvalidDataException("A ground pour lost its grade or swallowed a raised or offset panel.");
        TacticsPlacement[] shifted = [Panel(4, 0, 80), Panel(4, 6, 80), Panel(10, 0, 80), Panel(10, 6, 80)];
        if (!shifted.All(new TacticsGround(map with { To = new(16, 100, 12), Placements = shifted }).AtGrade))
            throw new InvalidDataException("A yard laid off the cells is no ground.");
    }

    // The first two stuffs are paved. Of two corners side by side, how much of the first one's own stuff stays there.
    private static float Kept(int one, int other)
    {
        static TacticsLandJoint Corner(int x, int stuff) => new(80, 80, new(x, 20, 0), TacticsSoil.Of(stuff, Vector3.One));
        Dictionary<(int X, int Z), TacticsLandJoint[]> corners = new() { [(0, 0)] = [Corner(0, one)], [(1, 0)] = [Corner(1, other)] };
        return new TacticsLandForm(corners, [true, true, false, false], step: 2, half: 3).Made()[(0, 0)][0].Soil.Share(one);
    }

    private static void Edges()
    {
        if (Kept(0, 1) != 1 || Kept(0, 2) != 1 || Kept(2, 0) != 1) throw new InvalidDataException("A road bled into the pavement or the ground beside it.");
        if (Kept(2, 3) == 1) throw new InvalidDataException("Two kinds of open ground no longer run into each other.");
    }

    // Snow on a roof ends where the roof begins, however deep the rooms below it are.
    private static void Roofs(TacticsSceneryTable table)
    {
        static TacticsPlacement Panel(int x, int y) => new(0, 0, new(x, y - 1, 6), new(x + 6, y, 12), 0);
        float Lowest(params TacticsPlacement[] roof)
        {
            TacticsTile tile = new(new(new(6, 1, 6), 0, 0, 0, 0, TacticsTileKind.Floor, TacticsMatter.Stone, 0), new(0, 0, []));
            var land = new TacticsLand(table, new Dictionary<int, TacticsTile> { [0] = tile });
            var snow = new TacticsGroundRow([], ["snow"]);
            foreach (var x in new[] { 0, 6, 12 }) land.Add(Panel(x, 40), snow);
            land.Add(Panel(6, 80), snow);
            foreach (var floor in roof) land.Meet(floor);
            land.Build(0);
            // Half way down there is nothing but what fell from the roof.
            return land.Fabrics.SelectMany(fabric => fabric.Vertices.ToArray()).Select(place => place.Y / TacticsPoint.Metres).Where(height => height > 50).Min();
        }
        if (Lowest() > 60 || Lowest(Panel(0, 80), Panel(12, 80)) < 79) throw new InvalidDataException("The ground on a roof falls through the building.");
    }

    internal static void Check()
    {
        Ground();
        Edges();
        var sheet = new TacticsLandFabric();
        foreach (var p in new[] { Vector3.Zero, Vector3.Right, Vector3.Right + Vector3.Back, Vector3.Back, Vector3.Up })
            sheet.Point(p, TacticsSoil.Of(0, Vector3.One));
        sheet.Square(0, 1, 2, 3);
        sheet.Square(2, 3, 0, 1);
        sheet.Square(0, 1, 2, 4, cliff: true);
        sheet.Square(0, 3, 2, 1);
        sheet.JoinFaces();
        sheet.JoinFaces();
        ReadOnlySpan<int> expected = [0, 1, 2, 0, 2, 3, 0, 2, 4, 0, 3, 2, 0, 2, 1];
        if (sheet.SharedTriangles != 3 || !sheet.Indices.SequenceEqual(expected) || !sheet.IsCliff(0) ||
            sheet.IsCliff(1) || !sheet.IsCliff(2) || sheet.IsCliff(3) || sheet.IsCliff(4))
            throw new InvalidDataException("A coincident floor lost a cliff edge, opposite side, or distinct triangle.");
        if (TacticsSoil.Most != 16) throw new InvalidDataException("Check the four terrain shader attributes.");
        for (var i = 0; i < TacticsSoil.Most; i++)
        {
            var one = TacticsSoil.Of(i, Vector3.Right);
            var other = TacticsSoil.Of((i + 1) % TacticsSoil.Most, Vector3.Up);
            var soil = TacticsSoil.Mixed(one, other, .25f);
            if (soil.Colour != new Vector3(.75f, .25f, 0) || soil.Share(i) != .75f || soil.Share((i + 1) % TacticsSoil.Most) != .25f ||
                Enumerable.Range(0, TacticsSoil.Most).Sum(soil.Share) != 1)
                throw new InvalidDataException("Terrain channels mixed at a material boundary.");
        }
        Console.WriteLine("OPENNV_TACTICS_TERRAIN_PASS weights=16 boundaries=16 edges=4");
    }

    internal static void Owned(string root, string plan, string[] files)
    {
        Check();
        using var install = new TacticsInstall(root);
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(plan));
        Roofs(table);
        var maps = 0;
        var most = 0;
        var over = 0;
        var largest = 0;
        long faces = 0, shared = 0;
        long points = 0, later = 0, pours = 0, retained = 0;
        foreach (var name in install.Files(".mis").Order(StringComparer.OrdinalIgnoreCase))
        {
            if (files.Length > 0 && !files.Any(id => name.EndsWith(id, StringComparison.OrdinalIgnoreCase))) continue;
            var map = TacticsMission.Read(install.Read(name), name).Map;
            var rows = map.Names.Select(table.Of).ToArray();
            var solid = rows.OfType<TacticsSolidRow>().SelectMany(row => new[] { row.Face, row.Core ?? row.Face }).Union([table.Rows.Rooms.Ceiling, table.Rows.Rooms.Beam]).Count();
            if (solid > TacticsStuffs.Most) throw new InvalidDataException($"{name} is built of {solid} stuffs.");
            most = Math.Max(most, solid);
            var site = new TacticsGround(map);
            var images = new Dictionary<int, TacticsTile>();
            var land = new TacticsLand(table, images);
            var required = new HashSet<string>(StringComparer.Ordinal);
            foreach (var placed in map.Placements)
            {
                if (placed.Traits.HasFlag(TacticsTraits.Invisible)) continue;
                var row = TacticsSceneryTable.Surface(site, placed, rows[placed.Tile]);
                if (rows[placed.Tile] is TacticsSolidRow { Ground: not null })
                {
                    if (row is TacticsGroundRow) pours++;
                    else retained++;
                }
                if (row is TacticsSolidRow && map.Shapes[placed.Tile].Kind == TacticsTileKind.Floor) land.Meet(placed);
                if (row is not TacticsGroundRow and not TacticsCraterRow) continue;
                var file = map.Names[placed.Tile];
                if (!images.TryGetValue(placed.Tile, out var data))
                    images.Add(placed.Tile, data = TacticsTile.Read(install.Read(file), file));
                if (row is TacticsGroundRow ground)
                {
                    land.Add(placed, ground);
                    required.UnionWith(ground.Stuffs);
                }
                else if (row is TacticsCraterRow crater) land.Craters.Add(placed, crater.Part, data);
            }
            land.Build(map.From.Y);
            var layers = land.Stuffs.Count;
            var missing = required.Where(stuff => !land.Stuffs.Exists(known => table.Rows.Stuffs[known].IsLike(table.Rows.Stuffs[stuff]))).ToArray();
            if (missing.Length != 0 || layers != land.Stuffs.Distinct().Count())
                throw new InvalidDataException($"Lost material assignment on {name}: {string.Join(",", missing)}");
            var count = 0;
            var after = 0;
            foreach (var fabric in land.Fabrics)
                for (var index = 0; index < fabric.Count; index++)
                {
                    var soil = fabric.Soil(index);
                    float sum = 0, last = 0;
                    for (var channel = 0; channel < TacticsSoil.Most; channel++)
                    {
                        var value = soil.Share(channel);
                        if (!float.IsFinite(value) || value is < 0 or > 1.0001f || channel >= layers && value > 0)
                            throw new InvalidDataException($"Unaddressable terrain on {name}");
                        sum += value;
                        if (channel >= 8) last += value;
                    }
                    if (Math.Abs(sum - 1) > .0001f) throw new InvalidDataException($"Terrain weights total {sum} on {name}.");
                    if (last > .004f) after++;
                    count++;
                }
            foreach (var fabric in land.Fabrics)
            {
                var seen = new HashSet<(int, int, int)>();
                var ids = fabric.Indices;
                for (var i = 0; i < ids.Length; i += 3)
                {
                    var (a, b, c) = (ids[i], ids[i + 1], ids[i + 2]);
                    if (a == b || b == c || c == a ||
                        !seen.Add((a, b, c)) || seen.Contains((b, c, a)) || seen.Contains((c, a, b)))
                        throw new InvalidDataException($"Collapsed or repeated terrain triangle on {name}.");
                }
                faces += fabric.Triangles;
                shared += fabric.SharedTriangles;
            }
            maps++;
            if (layers > 8) over++;
            largest = Math.Max(largest, layers);
            points += count;
            later += after;
            Console.WriteLine($"TERRAIN {name} layers={layers} points={count} later={after} names={string.Join(",", land.Stuffs)}");
        }
        if (maps == 0 || points == 0) throw new InvalidDataException("No terrain to verify.");
        Console.WriteLine($"OPENNV_TACTICS_TERRAIN_OWNED maps={maps} overEight={over} peak={largest} solid={most} points={points} later={later} pours={pours} retained={retained} faces={faces} shared={shared}");
    }
}
