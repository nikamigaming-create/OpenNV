using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

// Diagnose the boundary between the country and a MAP independently of the rendered road.
// Keep the MAP's entry, objects and passage flags authoritative.
internal static class ClassicApproachProbe
{
    internal static void Run(string[] args)
    {
        if (args.Length < 3 || args[1] is not ("1" or "2")) throw new ArgumentException("Expected a campaign number, install folder and optional map/tile selections.");
        using var catalog = new ClassicMapCatalog(args[1] == "1" ? Fallout1OwnedContentSource.LoadInstall(args[2]) : Fo2NativeOwnedSource.LoadInstall(args[2]), "fallout-" + args[1]);
        var requests = args.Skip(3).Select(s => s.Split(':')).ToArray();
        var visited = new HashSet<(string, int, int)>();
        foreach (var stop in catalog.Destinations.Where(s => s.X.HasValue && s.Y.HasValue))
        {
            var name = Path.GetFileNameWithoutExtension(stop.MapPath);
            var options = requests.Where(p => p[0].Equals(name, StringComparison.OrdinalIgnoreCase)).ToList();
            if (requests.Length != 0 && options.Count == 0) continue;
            var at = stop.Resolve(catalog);
            if (!visited.Add((stop.MapPath, at.Elevation, at.Tile))) continue;
            var level = catalog.Load(stop.MapPath);
            var objects = level.Objects.TopLevelObjects.Where(o => o.Elevation == at.Elevation).ToLookup(o => o.Tile);
            var nav = new ClassicMapNavigation(level.Map, level.Objects, at.Elevation, row =>
                row.Prototype.ObjectType == 1 || ClassicDoorWorld.IsDoor(row) ? false : null);
            var backs = ClassicOpenBacks.Of(level.Map, level.Objects, at.Elevation);
            var hall = ClassicFinishedHall.Of(level.Map.Name, at.Elevation);
            var seen = new HashSet<int>();
            var pending = new Queue<int>();
            if (!nav.Blocked.Contains(at.Tile)) pending.Enqueue(at.Tile);
            while (pending.TryDequeue(out var next))
            {
                if (!seen.Add(next)) continue;
                foreach (var other in ClassicHexGrid.Neighbors(next))
                    if (!seen.Contains(other) && !nav.Blocked.Contains(other)) pending.Enqueue(other);
            }
            var boundary = seen.SelectMany(ClassicHexGrid.Neighbors).Where(nav.Blocked.Contains).ToHashSet();
            var outside = seen.Count(ClassicHexGrid.Outermost);
            var floor = new HashSet<int>();
            if (nav.Walkable.Contains(at.Tile)) pending.Enqueue(at.Tile);
            while (pending.TryDequeue(out var floorHex))
                if (floor.Add(floorHex))
                    foreach (var n in ClassicHexGrid.Neighbors(floorHex))
                        if (nav.Walkable.Contains(n) && !floor.Contains(n)) pending.Enqueue(n);
            var portals = ClassicCountryBoundary.Find(catalog, level, at.Elevation, nav, floor);
            if (portals.Any(tile => !nav.Blocked.Contains(tile) || seen.Contains(tile)))
                throw new InvalidDataException("An approach changed the MAP collision graph.");
            if (portals.Count > 0)
            {
                var approach = new HashSet<int>(floor);
                foreach (var tile in portals) pending.Enqueue(tile);
                while (pending.TryDequeue(out var p))
                    if (approach.Add(p))
                        foreach (var other in ClassicHexGrid.Neighbors(p))
                            if (!approach.Contains(other) && !nav.Blocked.Contains(other)) pending.Enqueue(other);
                if (!approach.Any(ClassicHexGrid.Outermost))
                    throw new InvalidDataException("An overland opening does not lead to the exterior.");
            }
            Console.WriteLine($"MAP_APPROACH map={name} area={stop.Area} level={at.Elevation} entry={at.Tile} reaches={seen.Count} outside={outside} edge={boundary.Count} portals={portals.Count} back={boundary.Count(backs.Hexes.Contains)}");
            var gates = level.Objects.TopLevelObjects.Where(o => o.Elevation == at.Elevation && (o.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(o.Prototype)).ToArray();
            var names = new Dictionary<int, IReadOnlyList<string>>();
            string Label(Fallout1NativeMapObject o)
            {
                var type = (int)((o.Fid >> 24) & 15);
                var folder = type switch { 3 => "walls", 2 => "scenery", _ => "" };
                if (folder.Length == 0) return $"type-{type}";
                if (!names.TryGetValue(type, out var list))
                    names[type] = list = Fallout1NativeLists.Read(catalog.Read($"art/{folder}/{folder}.lst", out _));
                var i = (int)(o.Fid & 0xfff);
                return i < list.Count ? list[i] : $"missing-{i}";
            }
            if (outside == 0 || options.Count != 0)
            {
                Console.WriteLine("EXIT " + string.Join(" ", gates.GroupBy(o => o.InstanceValues.FirstOrDefault()).Select(g =>
                    $"{g.Key}={g.Count(o => seen.Contains(o.Tile))}/{g.Count()}@{g.First().Tile}")));
                Console.WriteLine("WALL " + string.Join(" ", boundary.SelectMany(t => objects[t]).GroupBy(Label)
                    .OrderByDescending(g => g.Count()).Take(10).Select(g => $"{g.Key}={g.Count()}@{g.First().Tile}")));
            }
            if (options.Count == 0) continue;
            char Key(int tile)
            {
                if (tile is < 0 or >= ClassicHexGrid.Count) return ' ';
                if (tile == at.Tile) return '@';
                if (backs.Hexes.Contains(tile)) return 'B';
                if (objects[tile].Any(o => Fallout1NativeObjectGraphReader.IsExitGrid(o.Prototype))) return 'E';
                if (hall?.Shut(ClassicHexGrid.FloorIndex(tile)) == true) return 'H';
                if (objects[tile].Any(ClassicDoorWorld.IsDoor)) return 'D';
                if (nav.Blocked.Contains(tile)) return objects[tile].Any(o => o.Prototype.ObjectType == 3) ? '#' : 'X';
                if (seen.Contains(tile)) return nav.FloorBacked.Contains(tile) ? '.' : '+';
                return nav.FloorBacked.Contains(tile) ? ',' : ' ';
            }
            foreach (var request in options)
            {
                var middle = request.Length == 1 ? at.Tile : int.Parse(request[1]);
                var radius = request.Length <= 2 ? 3 : int.Parse(request[2]);
                if (middle is < 0 or >= ClassicHexGrid.Count || radius is < 0 or > ClassicHexGrid.Width) throw new ArgumentException("Invalid map window.");
                var fresh = new ClassicMapNavigation(level.Map, level.Objects, at.Elevation);
                var entrances = ClassicHexGrid.Neighbors(middle).Where(i => !fresh.Blocked.Contains(i)).ToArray();
                if (fresh.Blocked.Contains(middle) && !nav.Blocked.Contains(middle))
                {
                    foreach (var first in entrances)
                    {
                        var span = new Dictionary<int, int> { [first] = 0 };
                        var queue = new Queue<int>();
                        queue.Enqueue(first);
                        while (queue.TryDequeue(out var here))
                        {
                            foreach (var tile in ClassicHexGrid.Neighbors(here))
                                if (!fresh.Blocked.Contains(tile) && span.TryAdd(tile, span[here] + 1)) queue.Enqueue(tile);
                        }
                        Console.WriteLine($"PASSAGE {first} reachable={span.Count} other={string.Join(',', entrances.Where(t => t != first).Select(t => $"{t}:{span.GetValueOrDefault(t, -1)}"))}");
                    }
                }
                for (var row = -radius; row <= radius; row++)
                {
                    var left = middle + row * ClassicHexGrid.Width - radius;
                    if (left + radius is < 0 or >= ClassicHexGrid.Count) continue;
                    var tiles = Enumerable.Range(left, 1 + 2 * radius).Reverse().ToArray();
                    Console.WriteLine($"{left + 2 * radius,5} {string.Concat(tiles.Select(Key))} {left,5}");
                }
                foreach (var tile in ClassicHexGrid.Neighbors(middle).Append(middle))
                    Console.WriteLine($"HEX {tile} {Key(tile)} {string.Join(" ", objects[tile].Select(o => $"{o.Serial}/{o.Prototype.ObjectType}-{o.Prototype.Subtype}/{o.Flags:X}/{Label(o)}"))}");
            }
        }
        if (visited.Count == 0) throw new InvalidDataException("No selected entrances on the installed maps.");
        Console.WriteLine($"OPENNV_CLASSIC_APPROACH_AUDIT entrances={visited.Count}");
    }
}
