using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

// World exits and local map grids are separate requests. Only the session
// may turn an offered destination into a map transition at a live exit.
internal sealed record ClassicTravelStop(string Area, string Name, string MapPath, int Elevation = -1,
    int Tile = -1, int Rotation = -1, int? X = null, int? Y = null)
{
    internal ClassicMapExit Resolve(ClassicMapCatalog catalog)
    {
        var level = catalog.Load(MapPath);
        var map = level.Map;
        var elevation = Elevation == -1 ? map.EnteringElevation : Elevation;
        var tile = Tile == -1 ? map.EnteringTile : Tile;
        var rotation = Rotation == -1 ? map.EnteringRotation : Rotation;
        if (!map.Elevations.ContainsKey(elevation) || tile is < 0 or >= ClassicHexGrid.Count || rotation is < 0 or >= 6)
            throw new InvalidDataException("Invalid entrance in the installed map tables.");
        // Dynamic residents, doors and scripts are checked again by ChangeLevel.
        return new(level.Path, elevation, tile, rotation);
    }
}

internal sealed record ClassicWorldTiles(int Columns, string[] Paths);

internal sealed partial class ClassicMapCatalog
{
    private ClassicTravelStop[]? _destinations;
    internal IReadOnlyList<ClassicTravelStop> Destinations => _destinations ??= Campaign == "fallout-2"
        ? ReadCities(Read("data/city.txt", out _), ResolveLookup)
        : FindGateways();

    private string ResolveLookup(string name)
    {
        var matches = _mapDescriptions.Where(row => string.Equals(row.Value, name, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (matches.Length != 1) throw new InvalidDataException($"World entrance '{name}' resolves to {matches.Length} maps.");
        return ResolveMap(matches[0].Key);
    }

    private static int Number(string text) => int.Parse(text, NumberStyles.Integer, CultureInfo.InvariantCulture);
    private static bool Enabled(string text) => text.ToLowerInvariant() switch
    {
        "on" => true,
        "off" => false,
        _ => throw new InvalidDataException($"Unrecognized world state '{text}'.")
    };

    private static SortedDictionary<int, Dictionary<string, string>> Sections(byte[] bytes, string group)
    {
        var rows = new SortedDictionary<int, Dictionary<string, string>>();
        Dictionary<string, string>? active = null;
        foreach (var raw in Encoding.Latin1.GetString(bytes).Split('\n'))
        {
            var line = raw.Split(';', 2)[0].Trim();
            if (line.Length == 0) continue;
            if (line.StartsWith('['))
            {
                active = null;
                if (!line.EndsWith(']')) throw new InvalidDataException("Truncated world table section.");
                var header = line[1..^1].Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
                if (header.Length == 2 && header[0].Equals(group, StringComparison.OrdinalIgnoreCase) &&
                    int.TryParse(header[1], NumberStyles.None, CultureInfo.InvariantCulture, out var id))
                {
                    active = new(StringComparer.OrdinalIgnoreCase);
                    if (!rows.TryAdd(id, active)) throw new InvalidDataException($"Duplicate world section {line}.");
                }
                continue;
            }
            if (active is null) continue;
            var field = line.Split('=', 2, StringSplitOptions.TrimEntries);
            if (field.Length != 2 || !active.TryAdd(field[0], field[1]))
                throw new InvalidDataException($"Invalid or duplicate {group} field '{line}'.");
        }
        return rows;
    }

    internal static ClassicTravelStop[] ReadCities(byte[] bytes, Func<string, string> resolve)
    {
        var stops = new List<ClassicTravelStop>();
        foreach (var (id, fields) in Sections(bytes, "Area"))
        {
            if (!fields.TryGetValue("start_state", out var enabled))
                throw new InvalidDataException($"Unknown initial state for area {id}.");
            if (!Enabled(enabled)) continue;
            if (!fields.TryGetValue("area_name", out var name) || string.IsNullOrWhiteSpace(name) ||
                !fields.TryGetValue("world_pos", out var position) || position.Split(',') is not [var rawX, var rawY])
                throw new InvalidDataException($"Missing name or position for area {id}.");
            var x = Number(rawX);
            var y = Number(rawY);
            if (x < 0 || y < 0) throw new InvalidDataException($"Invalid position for area {id}.");
            foreach (var field in fields.Where(row => row.Key.StartsWith("entrance_", StringComparison.OrdinalIgnoreCase))
                .OrderBy(row => Number(row.Key[9..])))
            {
                var parts = field.Value.Split(',', StringSplitOptions.TrimEntries);
                if (parts.Length != 7) throw new InvalidDataException($"Malformed entrance in area {id}.");
                if (!Enabled(parts[0])) continue;
                var elevation = Number(parts[4]); var tile = Number(parts[5]); var direction = Number(parts[6]);
                if (parts[3].Length == 0 || elevation is < -1 or > 2 || tile is < -1 or >= ClassicHexGrid.Count ||
                    direction is < -1 or >= 6)
                    throw new InvalidDataException($"Invalid entrance in area {id}.");
                stops.Add(new(name, parts[3], resolve(parts[3]), elevation, tile, direction, x, y));
            }
        }
        return stops.Count > 0 ? stops.ToArray() : throw new InvalidDataException("No open world entrances.");
    }

    // The first game has no city.txt. Its MAP.MSG separates named settlements
    // from terrain encounters. Require a visible outbound world grid on the
    // entering level before listing a named gateway. There are no fabricated
    // overland coordinates or entrances to interior floors.
    private ClassicTravelStop[] FindGateways()
    {
        var messages = Encoding.Latin1.GetString(Read("text/english/game/worldmap.msg", out _));
        var excluded = Regex.Matches(messages, @"^\s*\{(?:100[0-4]|501)\}\{[^}]*\}\{([^}]*)\}", RegexOptions.Multiline)
            .Select(match => match.Groups[1].Value.Trim()).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var result = new List<ClassicTravelStop>();
        foreach (var (index, path) in _mapIndices.OrderBy(row => row.Key))
        {
            if (!_mapDescriptions.TryGetValue(index, out var name) || excluded.Contains(name) ||
                result.Any(stop => string.Equals(stop.Area, name, StringComparison.OrdinalIgnoreCase)) ||
                !Maps.Contains(path) || !Enumerable.Range(0, 3).Any(e => !string.IsNullOrEmpty(_messages.GetValueOrDefault(200 + 3 * index + e)))) continue;
            var level = Load(path);
            var elevation = level.Map.EnteringElevation;
            if (!_messages.TryGetValue(200 + 3 * index + elevation, out var label) || label.Length == 0 ||
                excluded.Contains(label) || !level.Objects.TopLevelObjects.Any(row => row.Elevation == elevation &&
                    (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) &&
                    row.InstanceValues is [WorldExitIndex, _, _, _])) continue;
            result.Add(new(name, label, path));
        }
        return result.Count > 0 ? result.ToArray() : throw new InvalidDataException("No named world gateways.");
    }

    internal const int WorldExitIndex = -2;
    internal ClassicWorldTiles TravelArt()
    {
        if (Campaign == "fallout-1") return new(1, ["art/intrface/worldmap.frm"]);
        var bytes = Read("data/worldmap.txt", out _);
        var header = Regex.Match(Encoding.Latin1.GetString(bytes), @"^\s*num_horizontal_tiles\s*=\s*(\d+)", RegexOptions.IgnoreCase | RegexOptions.Multiline);
        var tiles = Sections(bytes, "Tile");
        if (!header.Success || Number(header.Groups[1].Value) is not (> 0 and var columns) || tiles.Count == 0 ||
            tiles.Count % columns != 0 || !tiles.Keys.SequenceEqual(Enumerable.Range(0, tiles.Count)))
            throw new InvalidDataException("Incomplete overland terrain art grid.");
        var names = Encoding.Latin1.GetString(Read("art/intrface/intrface.lst", out _)).Split('\n');
        return new(columns, tiles.Values.Select(fields =>
        {
            if (!fields.TryGetValue("art_idx", out var entry) || Number(entry) is not (>= 0 and var id) || id >= names.Length)
                throw new InvalidDataException("Missing world art index.");
            var file = names[id].Split(';', 2)[0].Trim();
            if (file.Length == 0 || !file.EndsWith(".frm", StringComparison.OrdinalIgnoreCase) || file.IndexOfAny(['/', '\\', ':']) >= 0)
                throw new InvalidDataException("Invalid world map tile.");
            return "art/intrface/" + file;
        }).ToArray());
    }
}
