using System.Text.Json;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>
/// Reconcile every visible tile with the scenery table, enumerate its complete horizontal footprint, then
/// ask the actual board about every distinct floor position in every layer of every occupied 24 m sector.
/// The stand test measures the static map. People, doors, route availability and the rendered scene need separate checks.
/// </summary>
internal static class OwnedSectors
{
    private const int Side = (int)(24 / TacticsPoint.Metres);
    private const int Room = 8;
    private static int Index(int coordinate) => (int)Math.Floor((double)coordinate / Side);

    private sealed class Sector(int x, int z)
    {
        public int X { get; } = x;
        public int Z { get; } = z;
        public int Tiles { get; set; }
        public int Touching { get; set; }
        public int Missing { get; set; }
        public int Unknown { get; set; }
        public int Unfinished { get; set; }
        public int Hidden { get; set; }
        public int ExitTiles { get; set; }
        public int Feet { get; set; }
        public int Stand { get; set; }
        public int Exact { get; set; }
        public int[]? First { get; set; }
        public int[] Seams { get; } = new int[4];
        public int[] Layers { get; set; } = [];
        internal List<TacticsPlacement> Floors { get; } = [];

        internal void Measure(TacticsBoard board)
        {
            var cornerX = X * Side;
            var cornerZ = Z * Side;
            var seen = new HashSet<TacticsPoint>();
            var levels = new HashSet<int>();
            foreach (var floor in Floors)
                for (var x = Math.Max(floor.From.X, cornerX); x < Math.Min(floor.To.X, cornerX + Side); x++)
                    for (var z = Math.Max(floor.From.Z, cornerZ); z < Math.Min(floor.To.Z, cornerZ + Side); z++)
                    {
                        var at = new TacticsPoint(x, floor.To.Y, z);
                        if (!seen.Add(at)) continue;
                        Feet++;
                        if (!board.TryStand(x, z, at.Y, Room, out var foot)) continue;
                        Stand++;
                        if (foot.Y == at.Y) Exact++;
                        First ??= [x, foot.Y, z];
                        levels.Add(foot.Y);
                        // Test both directions. A one-way drop is not a return crossing.
                        if (x == cornerX) Across(0, x - 1, z, foot);
                        if (z == cornerZ) Across(1, x, z - 1, foot);
                        if (x + 1 == cornerX + Side) Across(2, x + 1, z, foot);
                        if (z + 1 == cornerZ + Side) Across(3, x, z + 1, foot);
                    }
            Layers = [.. levels.Order()];
            Floors.Clear();

            void Across(int edge, int x, int z, TacticsFoothold from)
            {
                if (board.TryStand(x, z, from.Y, Room, out var other) &&
                    board.TryStand(from.X, from.Z, other.Y, Room, out var back) && back == from)
                    Seams[edge]++;
            }
        }
    }

    internal static void Run(string root, string recipe, string output, string[] filter)
    {
        if (Index(-1) != -1 || Index(-Side) != -1 || Index(0) != 0 || Index(Side - 1) != 0 || Index(Side) != 1)
            throw new InvalidDataException("Sector indexing crossed a boundary.");
        using var install = new TacticsInstall(root);
        var table = TacticsSceneryTable.Read(File.ReadAllBytes(recipe));
        var cache = new Dictionary<string, object?>(StringComparer.OrdinalIgnoreCase);
        var list = install.Files(".mis").Where(name => filter.Length == 0 || filter.Any(id => name.EndsWith(id, StringComparison.OrdinalIgnoreCase)))
            .Order(StringComparer.OrdinalIgnoreCase).ToArray();
        if (list.Length == 0) throw new ArgumentException("No missions match this selection.");
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(output))!);
        using var writer = new StreamWriter(output, false) { AutoFlush = true };
        int total = 0, totalSectors = 0, totalMissing = 0, totalUnknown = 0;
        long tested = 0;
        foreach (var name in list)
        {
            var map = TacticsMission.Read(install.Read(name), name).Map;
            var board = new TacticsBoard(map, []);
            var sectors = new Dictionary<(int, int), Sector>();
            var pending = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
            int visible = 0, zeroArea = 0, missing = 0, unknown = 0;
            foreach (var tile in map.Placements)
            {
                if (tile.Traits.HasFlag(TacticsTraits.Invisible)) continue;
                visible++;
                var path = map.Names[tile.Tile];
                if (!cache.TryGetValue(path, out var row)) cache[path] = row = table.Of(path);
                if (row is null or TacticsMissingRow || row is TacticsThingRow { Remaining: not null })
                    pending[path] = pending.GetValueOrDefault(path) + 1;
                if (row is null) unknown++;
                if (row is TacticsMissingRow) missing++;
                var shape = map.Shapes[tile.Tile];
                var floor = shape.Kind == TacticsTileKind.Floor && !shape.Traits.HasFlag(TacticsTraits.Nothing) &&
                    !tile.Traits.HasFlag(TacticsTraits.Ethereal);
                var left = Index(tile.From.X);
                var top = Index(tile.From.Z);
                if (tile.To.X <= tile.From.X || tile.To.Z <= tile.From.Z) zeroArea++;
                for (var x = left; x <= Math.Max(left, Index(tile.To.X - 1)); x++)
                    for (var z = top; z <= Math.Max(top, Index(tile.To.Z - 1)); z++)
                    {
                        if (!sectors.TryGetValue((x, z), out var part)) sectors[(x, z)] = part = new(x, z);
                        if (x == left && z == top) part.Tiles++;
                        part.Touching++;
                        if (tile.Traits.HasFlag(TacticsTraits.Exit)) part.ExitTiles++;
                        if (row is null) part.Unknown++;
                        if (row is TacticsMissingRow) part.Missing++;
                        if (row is TacticsThingRow { Remaining: not null }) part.Unfinished++;
                        if (row == TacticsSceneryTable.Hidden) part.Hidden++;
                        if (floor) part.Floors.Add(tile);
                    }
            }
            var parts = sectors.Values.OrderBy(part => part.Z).ThenBy(part => part.X).ToArray();
            if (parts.Sum(part => part.Tiles) != visible) throw new InvalidDataException($"Sector count mismatch in {name}");
            foreach (var part in parts) part.Measure(board);
            writer.WriteLine(JsonSerializer.Serialize(new
            {
                Mission = name.Replace('\\', '/'),
                Visible = visible,
                Invisible = map.Placements.Count - visible,
                ZeroArea = zeroArea,
                Missing = missing,
                Unknown = unknown,
                Pending = pending,
                Sectors = parts,
            }));
            tested += parts.Sum(part => (long)part.Feet);
            totalSectors += parts.Length;
            total += visible;
            totalMissing += missing;
            totalUnknown += unknown;
            Console.WriteLine($"TACTICS_GRID_FILE {name} sectors={parts.Length} visible={visible} missing={missing} unknown={unknown} tested={tested}");
        }
        Console.WriteLine($"TACTICS_GRID_SUMMARY missions={list.Length} sectors={totalSectors} visible={total} missing={totalMissing} unknown={totalUnknown} tested={tested}");
    }
}
