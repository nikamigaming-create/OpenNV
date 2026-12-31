using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

internal static class TacticsWallProbe
{
    internal static void Owned(string root, string plan, string[] files)
    {
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(plan));
        var surfaces = table.Rows.Stuffs.Keys.Select((key, i) => (key, i)).ToDictionary(t => t.key, t => t.i);
        using var install = new TacticsInstall(root);
        int walls = 0, drawn = 0, lost = 0, levels = 0, faces = 0;
        foreach (var name in install.Files(".mis").Order(StringComparer.OrdinalIgnoreCase))
        {
            if (files.Length > 0 && !files.Any(id => name.EndsWith(id, StringComparison.OrdinalIgnoreCase))) continue;
            var map = TacticsMission.Read(install.Read(name), name).Map;
            var rows = map.Names.Select(table.Of).ToArray();
            var site = new TacticsGround(map);
            if (!rows.OfType<TacticsWallPaintRow>().Any()) continue;
            var made = new TacticsMasonry(map.Size, surfaces);
            var images = new Dictionary<int, TacticsTile>();
            foreach (var tile in map.Placements)
            {
                if (tile.Traits.HasFlag(TacticsTraits.Invisible)) continue;
                var row = TacticsSceneryTable.Surface(site, tile, rows[tile.Tile]);
                if (row is not TacticsSolidRow and not TacticsWallPaintRow) continue;
                var file = map.Names[tile.Tile];
                if (!images.TryGetValue(tile.Tile, out var data))
                    images.Add(tile.Tile, data = TacticsTile.Read(install.Read(file), file));
                TacticsSheetPlace at = new(1, new(10 + data.Shape.Left, 10 + data.Shape.Top),
                    new Rect2(10, 10, data.Picture.Width, data.Picture.Height));
                if (row is TacticsSolidRow wall)
                {
                    made.Add(tile, wall, data, at);
                    walls++;
                }
                else made.Paint.Add(tile, at);
            }
            made.Build();
            levels++;
            foreach (var mark in made.Paint.Marks)
            {
                var surface = mark.Surface;
                if (surface.Corners.Count != surface.Dots.Count || surface.Normals.Count != surface.Dots.Count ||
                    surface.Corners.Count % 3 != 0 || surface.Corners.Any(point => !point.IsFinite()) || surface.Dots.Any(point => !point.IsFinite()))
                    throw new InvalidDataException("Inconsistent wall paint.");
                if (surface.Corners.Count != 0)
                {
                    drawn++;
                    faces += surface.Corners.Count / 3;
                    continue;
                }
                var tile = mark.Placed;
                Console.WriteLine($"NO_SUPPORT {name} {tile.From} {tile.To} {map.Names[tile.Tile]}");
                lost++;
            }
            Console.WriteLine($"TACTICS_WALL_MAP {name} marks={made.Paint.Marks.Count()}");
        }
        if (levels == 0 || walls == 0 || drawn == 0) throw new InvalidDataException("No painted wall measured.");
        Console.WriteLine($"TACTICS_WALL_SURVEY levels={levels} walls={walls} attached={drawn} triangles={faces} unsupported={lost}");
    }
}
