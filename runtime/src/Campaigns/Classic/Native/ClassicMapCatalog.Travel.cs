using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

// World exits and local map grids are separate requests. Only the session
// may turn an offered destination into a map transition at a live exit.
internal sealed record ClassicTravelStop(string Area, string Name, string MapPath, int Elevation = -1,
    int Tile = -1, int Rotation = -1, int? X = null, int? Y = null, int AreaId = -1, bool Known = true, bool Open = true,
    int Entry = 0, int KnownBy = 0, int OpenBy = 0)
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

internal sealed record ClassicTownArea(int Id, bool Open, string[] Maps, int X, int Y);
internal sealed record ClassicWorldTiles(int Columns, string[] Paths);

internal sealed partial class ClassicMapCatalog
{
    private ClassicTravelStop[]? _destinations;
    internal IReadOnlyList<ClassicTravelStop> Destinations => _destinations ??= Campaign == "fallout-2"
        ? ReadCities(Read("data/city.txt", out _), ResolveLookup, hidden: true)
        : FirstTowns();

    private ClassicTownArea[]? _areas;
    /// <summary>Every town in the world table, open or not, with the maps its entrances name.</summary>
    internal IReadOnlyList<ClassicTownArea> Areas => _areas ??= Campaign != "fallout-2" ? FirstAreas() : Sections(Read("data/city.txt", out _), "Area").Select(row =>
        new ClassicTownArea(row.Key, row.Value.TryGetValue("start_state", out var state) && Enabled(state), row.Value.Where(entrance =>
            entrance.Key.StartsWith("entrance_", StringComparison.OrdinalIgnoreCase)).Select(entrance => entrance.Value.Split(',', StringSplitOptions.TrimEntries))
            .Where(parts => parts.Length == 7).Select(parts => parts[3]).ToArray(),
            Coordinate(row.Value, 0), Coordinate(row.Value, 1))).ToArray();
    private static int Coordinate(Dictionary<string, string> area, int axis) =>
        area.TryGetValue("world_pos", out var at) && at.Split(',') is { Length: 2 } parts ? Number(parts[axis]) : 0;

    /// <summary>The town a map belongs to: the one with an entrance to it, or to a map of the same named place.</summary>
    internal int? AreaOf(string path)
    {
        if (Campaign == "fallout-1" && Destinations.FirstOrDefault(stop => stop.MapPath == path) is { } way) return way.AreaId;
        var stem = _mapDescriptions.Where(row => _mapIndices.TryGetValue(row.Key, out var map) && map == path).Select(row => row.Value).FirstOrDefault();
        if (stem is null) return null;
        var exact = Areas.FirstOrDefault(area => area.Maps.Contains(stem, StringComparer.OrdinalIgnoreCase));
        if (exact is not null || Campaign == "fallout-1") return exact?.Id;
        static string Place(string name) => name.Split(' ', 2)[0];
        return Areas.FirstOrDefault(area => area.Maps.Any(map => Place(map).Equals(Place(stem), StringComparison.OrdinalIgnoreCase)))?.Id;
    }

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

    private static SortedDictionary<int, Dictionary<string, string>> Sections(byte[] bytes, string group, bool passOverMistakes = false)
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
            {
                if (passOverMistakes) continue;
                throw new InvalidDataException($"Invalid or duplicate {group} field '{line}'.");
            }
        }
        return rows;
    }

    /// <summary>Every entrance in the world table. Hidden ones, which a script or a visit may open later, are listed only on request.</summary>
    internal static ClassicTravelStop[] ReadCities(byte[] bytes, Func<string, string> resolve, bool hidden = false)
    {
        var stops = new List<ClassicTravelStop>();
        foreach (var (id, fields) in Sections(bytes, "Area"))
        {
            if (!fields.TryGetValue("start_state", out var enabled))
                throw new InvalidDataException($"Unknown initial state for area {id}.");
            var known = Enabled(enabled);
            if (!known && !hidden) continue;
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
                if (parts.Length != 7)
                {
                    // Some places nobody can go to at the start are only half written down.
                    if (!known) continue;
                    throw new InvalidDataException($"Malformed entrance in area {id}.");
                }
                var open = Enabled(parts[0]);
                if (!open && !hidden) continue;
                var elevation = Number(parts[4]);
                var tile = Number(parts[5]);
                var direction = Number(parts[6]);
                if (parts[3].Length == 0 || elevation is < -1 or > 2 || tile is < -1 or >= ClassicHexGrid.Count ||
                    direction is < -1 or >= 6)
                    throw new InvalidDataException($"Invalid entrance in area {id}.");
                string map;
                // The table still lists a few places that were never made.
                try { map = resolve(parts[3]); }
                catch (Exception error) when (!(known && open) && error is InvalidDataException or FileNotFoundException) { continue; }
                stops.Add(new(name, parts[3], map, elevation, tile, direction, x, y, id, known, open));
            }
        }
        return stops.Any(stop => stop is { Known: true, Open: true }) ? stops.ToArray() : throw new InvalidDataException("No open world entrances.");
    }

    internal const int Cathedral = 11, Base = 8, CathedralCrater = 12, BaseCrater = 13;
    private ClassicOverland? _overland;
    internal ClassicOverland Overland => _overland ??= Campaign == "fallout-1" ? ClassicOverland.First(Program(), MapCalled)
        : ClassicOverland.Second(Read("data/worldmap.txt", out _), name =>
        {
            // The table still lists a few places that were never made.
            try { return ResolveLookup(name); }
            catch (Exception error) when (error is InvalidDataException or FileNotFoundException) { return null; }
        });

    internal string? MapCalled(string name) => Maps.FirstOrDefault(path => Path.GetFileNameWithoutExtension(path).Equals(name, StringComparison.OrdinalIgnoreCase));

    private readonly Dictionary<string, Dictionary<int, string>> _said = new(StringComparer.Ordinal);
    /// <summary>A line of one of the game's own message files.</summary>
    internal string? Said(string file, int number)
    {
        if (!_said.TryGetValue(file, out var lines)) _said[file] = lines = ClassicItemDefinitions.Messages(Read($"text/english/game/{file}.msg", out _));
        return lines.GetValueOrDefault(number);
    }

    // The first game's towns are in its program. The two craters stand where the places they were made of stood.
    private ClassicTravelStop[] FirstTowns()
    {
        var stops = new List<ClassicTravelStop>();
        foreach (var town in Overland.Towns)
            for (var way = 0; way < town.Ways.Length; way++)
            {
                var path = Canonical("maps/" + town.Ways[way].Map);
                if (!_pathIndices.TryGetValue(path, out var index) || !_mapDescriptions.TryGetValue(index, out var area)) throw new InvalidDataException($"The town map '{path}' has no name.");
                stops.Add(new(area, Said("worldmap", 200 + 10 * town.Id + way) is { Length: > 0 } name ? name : area, path, AreaId: town.Id, Known: town.Id == 0,
                    X: town.Column < 0 ? null : town.Column * ClassicOverland.Square + ClassicOverland.Square / 2, Y: town.Row < 0 ? null : town.Row * ClassicOverland.Square + ClassicOverland.Square / 2,
                    Entry: town.Ways[way].Entrance, KnownBy: town.KnownBy, OpenBy: town.Ways[way].OpenBy));
            }
        return [.. stops];
    }

    private ClassicTownArea[] FirstAreas() => [.. Destinations.Where(stop => stop.X is not null).GroupBy(stop => stop.AreaId).Select(town =>
        new ClassicTownArea(town.Key, town.Key == 0, [.. town.Select(stop => stop.Area).Distinct()], town.First().X!.Value, town.First().Y!.Value))];

    /// <summary>The hexes a chance meeting on this map may begin on.</summary>
    internal (int Elevation, int Tile)[] RandomStarts(string path)
    {
        if (Campaign == "fallout-1" || !_pathIndices.TryGetValue(path, out var index)) return [];
        var section = Regex.Match(Encoding.Latin1.GetString(Read("data/maps.txt", out _)), @"^\s*\[Map\s+0*" + index + @"\](.*?)(?=^\s*\[|\z)", RegexOptions.IgnoreCase | RegexOptions.Multiline | RegexOptions.Singleline);
        return [.. Regex.Matches(section.Groups[1].Value, @"^\s*random_start_point_\d+\s*=\s*elev:\s*(\d+)\s*,\s*tile_num:\s*(\d+)", RegexOptions.IgnoreCase | RegexOptions.Multiline)
            .Select(match => (Number(match.Groups[1].Value), Number(match.Groups[2].Value)))];
    }

    internal const int WorldExitIndex = -2, TownExitIndex = -1;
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
