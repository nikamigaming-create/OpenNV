using System.Buffers.Binary;
using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One town of the first game: its square on the map, the variable that says it is known, and its ways in.</summary>
internal sealed record ClassicOverlandTown(int Id, int Column, int Row, int KnownBy, (string Map, int Entrance, int OpenBy)[] Ways);

/// <summary>A condition on the campaign for something to be met: what is compared, how, and with what.</summary>
internal sealed record ClassicRoadCondition(string Fact, int Argument, string Comparison, int Value);
internal sealed record ClassicRoadGroup(int Least, int Most, string Party);
/// <summary>One thing that may be met. <see cref="FightsAfter"/> counts the groups before whoever is attacked; the player when no group follows.</summary>
internal sealed record ClassicRoadEvent(string Key, int Chance, int Uses, bool Special, string? Map, ClassicRoadGroup[] Groups, int? FightsAfter, ClassicRoadCondition[] Conditions, int Message);
internal sealed record ClassicRoadTable(string[] Maps, ClassicRoadEvent[] Events);
internal sealed record ClassicRoadItem(int Pid, int Least, int Most, bool Worn);
internal sealed record ClassicRoadMember(int? Ratio, int Pid, int? Distance, ClassicRoadItem[] Items, int Script, bool Dead, ClassicRoadCondition[] Conditions);
internal sealed record ClassicRoadParty(ClassicRoadMember[] Members, string Formation, int Spacing, int? Distance, int? Team);

/// <summary>The country between the towns: what ground each square is, how slow it is to cross and who is about there.</summary>
internal sealed class ClassicOverland
{
    internal const int Square = 50;
    internal int Columns { get; private init; }
    internal int Rows { get; private init; }
    /// <summary>The first game's towns. The second keeps its own in a table of cities.</summary>
    internal ClassicOverlandTown[] Towns { get; private init; } = [];

    private string[] _ground = [];
    private Dictionary<string, int> _cost = new(StringComparer.OrdinalIgnoreCase);
    // For each square: the chance of a meeting by time of day, and the kind of people about.
    private int[][] _chances = [];
    private string[] _zones = [];
    private int[] _difficulty = [];
    private readonly Dictionary<string, ClassicRoadTable> _tables = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, ClassicRoadParty> _parties = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, string[]> _maps = new(StringComparer.OrdinalIgnoreCase);

    private int Index(int x, int y) => Math.Clamp(y / Square, 0, Rows - 1) * Columns + Math.Clamp(x / Square, 0, Columns - 1);
    internal string Ground(int x, int y) => _ground[Index(x, y)];
    internal int Cost(int x, int y) => _cost.GetValueOrDefault(Ground(x, y), 1);
    /// <summary>The chance at a time of day: morning, afternoon or night. The first game has one for the whole day.</summary>
    internal int Chance(int x, int y, int part) => Chances(x, y)[Math.Min(part, Chances(x, y).Length - 1)];
    internal int[] Chances(int x, int y) => _chances[Index(x, y)];
    internal string Zone(int x, int y) => _zones[Index(x, y)];
    internal int Difficulty(int x, int y) => _difficulty.Length == 0 ? 0 : _difficulty[Index(x, y)];
    internal ClassicRoadTable Table(int x, int y) => _tables.GetValueOrDefault(Zone(x, y)) ?? throw new InvalidDataException($"Nobody is listed for the country '{Zone(x, y)}'.");
    internal ClassicRoadParty Party(string name) => _parties.GetValueOrDefault(name) ?? throw new InvalidDataException($"The party '{name}' is not listed.");
    internal IReadOnlyDictionary<string, ClassicRoadTable> Tables => _tables;
    internal IReadOnlyDictionary<string, ClassicRoadParty> Parties => _parties;
    /// <summary>The maps that look like a kind of ground.</summary>
    internal string[] Maps(string ground) => _maps.GetValueOrDefault(ground) ?? [];

    private static readonly string[] Grounds = ["Desert", "Mountain", "City", "Coast"];
    // The first game has three maps for each kind of ground and calls them by these words and a number.
    private static readonly string[] GroundMaps = ["desert", "mountn", "city", "coast"];
    /// <summary>The first game's rare places and how likely each is among them, out of a hundred.</summary>
    internal static readonly (string Map, int Share)[] Rare = [("foot", 30), ("talkcow", 20), ("usedcar", 20), ("tardis", 10), ("fsauser", 10), ("colatruk", 10)];

    /// <summary>The first game keeps these tables inside its program. They are found by their shape.</summary>
    internal static ClassicOverland First(byte[] program, Func<string, string?> resolve)
    {
        const int columns = 28, rows = 30, squares = columns * rows, towns = 12, ways = 7, row = 22, all = 15;
        short Word(int at) => BinaryPrimitives.ReadInt16LittleEndian(program.AsSpan(at));
        var gate = program.AsSpan().IndexOf("V13ENT.MAP\0"u8) - 6;
        if (gate < 0 || gate + all * ways * row > program.Length) throw new InvalidDataException("The game's program has no table of towns.");
        bool Fits(int at)
        {
            if (at < 3 * squares || at + towns * (6 + 2 * ways) > program.Length) return false;
            var seen = new HashSet<(int, int)>();
            for (var town = 0; town < towns; town++)
            {
                int x = Word(at + 4 * town), y = Word(at + 4 * town + 2), known = Word(at + 4 * towns + 2 * town);
                if (x is < 0 or >= columns || y is < 0 or >= rows || !seen.Add((x, y)) || known is <= 0 or > 700) return false;
            }
            var zones = program.AsSpan(at - squares, squares);
            var chances = program.AsSpan(at - 2 * squares, squares);
            var ground = program.AsSpan(at - 3 * squares, squares);
            return ground.IndexOfAnyExceptInRange((byte)0, (byte)3) < 0 && chances.IndexOfAnyExceptInRange((byte)0, (byte)3) < 0 && zones.IndexOfAnyExceptInRange((byte)0, (byte)15) < 0 &&
                ground.IndexOfAnyExcept((byte)0) >= 0;
        }
        var found = Enumerable.Range(0, program.Length / 4).Select(index => index * 4).Where(Fits).Take(2).ToArray();
        if (found is not [var places]) throw new InvalidDataException("The game's program has no single map of the wasteland.");
        string Name(int at) => Encoding.ASCII.GetString(program.AsSpan(at, 16)).Split('\0')[0];
        var result = new ClassicOverland
        {
            Columns = columns,
            Rows = rows,
            _ground = [.. Enumerable.Range(places - 3 * squares, squares).Select(at => Grounds[program[at]])],
            _cost = new(StringComparer.OrdinalIgnoreCase) { ["Mountain"] = 2 },
            _chances = [.. Enumerable.Range(places - 2 * squares, squares).Select(at => new[] { program[at] switch { 0 => 5, 1 => 6, 2 => 8, _ => 9 } })],
            _zones = [.. Enumerable.Range(places - squares, squares).Select(at => program[at].ToString(CultureInfo.InvariantCulture))],
            Towns = [.. Enumerable.Range(0, all).Select(town => new ClassicOverlandTown(town, town < towns ? Word(places + 4 * town) : -1, town < towns ? Word(places + 4 * town + 2) : -1,
                town < towns ? Word(places + 4 * towns + 2 * town) : -1,
                [.. Enumerable.Range(0, ways).Select(way => (Map: Name(gate + (town * ways + way) * row + 6), Entrance: (int)Word(gate + (town * ways + way) * row + 4),
                    OpenBy: town < towns ? Word(places + 6 * towns + 2 * (town * ways + way)) : 0)).Where(way => way.Map.Length != 0)]))],
        };
        for (var ground = 0; ground < Grounds.Length; ground++)
            result._maps[Grounds[ground]] = [.. Enumerable.Range(1, 3).Select(number => resolve(GroundMaps[ground] + number)).OfType<string>()];
        return result;
    }

    private static readonly Regex Condition = new(@"(Global|Player|Rand)\s*\(\s*(\w+)\s*%?\s*\)|(time_of_day|days_played)", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    private static ClassicRoadCondition[] Conditions(string text) => [.. Regex.Matches(text, @"\bIf\s*\(((?:[^()]|\([^()]*\))*)\)", RegexOptions.IgnoreCase).Select(match =>
    {
        var inside = match.Groups[1].Value;
        var fact = Condition.Match(inside);
        var test = Regex.Match(inside, @"(>=|<=|==|!=|>|<)\s*(-?\d+)\s*$");
        if (!fact.Success || !test.Success && !fact.Groups[1].Value.Equals("Rand", StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException($"Unknown condition '{inside}' for a meeting on the road.");
        var name = (fact.Groups[1].Success ? fact.Groups[1].Value : fact.Groups[3].Value).ToLowerInvariant();
        if (name == "player" && !fact.Groups[2].Value.Equals("Level", StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException($"Unknown condition '{inside}' for a meeting on the road.");
        return new ClassicRoadCondition(name, name is "global" or "rand" ? int.Parse(fact.Groups[2].Value, CultureInfo.InvariantCulture) : 0, test.Groups[1].Value,
            test.Success ? int.Parse(test.Groups[2].Value, CultureInfo.InvariantCulture) : 0);
    })];

    /// <summary>The second game writes all of it down in one text.</summary>
    internal static ClassicOverland Second(byte[] bytes, Func<string, string?> resolve)
    {
        const int across = 7, down = 6;
        var sections = new List<(string Name, List<(string Key, string Value)> Rows)>();
        foreach (var raw in Encoding.Latin1.GetString(bytes).Split('\n'))
        {
            var line = raw.Split(';', 2)[0].Trim();
            if (line.StartsWith('[') && line.IndexOf(']') is > 0 and var end)
            {
                sections.Add((line[1..end].Trim(), []));
                continue;
            }
            var field = line.Split('=', 2, StringSplitOptions.TrimEntries);
            if (field.Length == 2 && sections.Count != 0) sections[^1].Rows.Add((field[0], field[1]));
        }
        static int Number(string text) => int.Parse(text.TrimEnd('%', ' '), NumberStyles.Integer, CultureInfo.InvariantCulture);
        List<(string Key, string Value)> Section(string name) => sections.FirstOrDefault(row => row.Name.Equals(name, StringComparison.OrdinalIgnoreCase)).Rows ?? throw new InvalidDataException($"The world table has no {name}.");
        var data = Section("Data").ToDictionary(row => row.Key, row => row.Value, StringComparer.OrdinalIgnoreCase);
        int Often(string word) => word.Equals("None", StringComparison.OrdinalIgnoreCase) ? 0 : Number(data[word]);
        var columns = Number(Section("Tile Data").First(row => row.Key.Equals("num_horizontal_tiles", StringComparison.OrdinalIgnoreCase)).Value) * across;
        var tiles = sections.Where(row => Regex.IsMatch(row.Name, @"^Tile\s+\d+$", RegexOptions.IgnoreCase)).OrderBy(row => Number(row.Name[4..])).ToArray();
        var rows = tiles.Length / (columns / across) * down;
        var ground = new string[columns * rows];
        var chances = new int[ground.Length][];
        var zones = new string[ground.Length];
        var difficulty = new int[ground.Length];
        for (var tile = 0; tile < tiles.Length; tile++)
        {
            var harder = tiles[tile].Rows.Where(row => row.Key.Equals("encounter_difficulty", StringComparison.OrdinalIgnoreCase)).Select(row => Number(row.Value)).FirstOrDefault();
            foreach (var (key, value) in tiles[tile].Rows)
            {
                if (Regex.Match(key, @"^(\d+)_(\d+)$") is not { Success: true } at || value.Split(',', StringSplitOptions.TrimEntries) is not [var land, _, var morning, var noon, var night, var zone, ..]) continue;
                var index = (tile / (columns / across) * down + Number(at.Groups[2].Value)) * columns + tile % (columns / across) * across + Number(at.Groups[1].Value);
                ground[index] = land;
                chances[index] = [Often(morning), Often(noon), Often(night)];
                zones[index] = zone;
                difficulty[index] = harder;
            }
        }
        if (Array.IndexOf(ground, null) >= 0) throw new InvalidDataException("The world table leaves squares of the map out.");
        var result = new ClassicOverland
        {
            Columns = columns,
            Rows = rows,
            _ground = ground,
            _chances = chances,
            _zones = zones,
            _difficulty = difficulty,
            _cost = data["terrain_types"].Split(',', StringSplitOptions.TrimEntries).Select(row => row.Split(':')).ToDictionary(row => row[0].Trim(), row => Number(row[1]), StringComparer.OrdinalIgnoreCase),
        };
        string[] Known(IEnumerable<string> names) => [.. names.Select(resolve).OfType<string>()];
        foreach (var (name, lines) in sections)
        {
            if (name.StartsWith("Random Maps:", StringComparison.OrdinalIgnoreCase)) result._maps[name[12..].Trim()] = Known(lines.Where(row => row.Key.StartsWith("map_", StringComparison.OrdinalIgnoreCase)).Select(row => row.Value));
            else if (name.StartsWith("Encounter Table", StringComparison.OrdinalIgnoreCase))
            {
                var number = Number(name[15..]);
                var events = lines.Where(row => row.Key.StartsWith("enc_", StringComparison.OrdinalIgnoreCase)).Select(row => Event(name + ":" + row.Key, row.Value, 3000 + 50 * number + Number(row.Key[4..]), resolve)).ToArray();
                result._tables[lines.First(row => row.Key.Equals("lookup_name", StringComparison.OrdinalIgnoreCase)).Value] =
                    new(Known(lines.Where(row => row.Key.Equals("maps", StringComparison.OrdinalIgnoreCase)).SelectMany(row => row.Value.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))), events);
            }
            else if (name.StartsWith("Encounter:", StringComparison.OrdinalIgnoreCase))
            {
                var place = lines.Where(row => row.Key.Equals("position", StringComparison.OrdinalIgnoreCase)).Select(row => row.Value).FirstOrDefault() ?? "surrounding";
                int? Of(string text, string word) => Regex.Match(text, word + @"\s*:\s*(\d+)", RegexOptions.IgnoreCase) is { Success: true } match ? Number(match.Groups[1].Value) : null;
                result._parties[name[10..].Trim()] = new([.. lines.Where(row => row.Key.StartsWith("type_", StringComparison.OrdinalIgnoreCase)).Select(row => new ClassicRoadMember(
                    Of(row.Value, "ratio"), Of(row.Value, "pid") ?? -1, Of(row.Value, "distance"),
                    [.. Regex.Matches(row.Value, @"\bItem:\s*(?:\((\d+)-(\d+)\)\s*)?(\d+)\s*([({]\s*wielded\s*[)}])?", RegexOptions.IgnoreCase).Select(item => new ClassicRoadItem(Number(item.Groups[3].Value),
                        item.Groups[1].Success ? Number(item.Groups[1].Value) : 1, item.Groups[2].Success ? Number(item.Groups[2].Value) : 1, item.Groups[4].Success))],
                    Of(row.Value, "script") ?? -1, Regex.IsMatch(row.Value, @"(^|,)\s*Dead\b", RegexOptions.IgnoreCase), Conditions(row.Value)))],
                    place.Split(',')[0].Trim().ToLowerInvariant(), Of(place, "spacing") ?? 1, Of(place, "distance"),
                    lines.Where(row => row.Key.Equals("team_num", StringComparison.OrdinalIgnoreCase)).Select(row => (int?)Number(row.Value)).FirstOrDefault());
            }
        }
        return result;
    }

    private static ClassicRoadEvent Event(string key, string text, int message, Func<string, string?> resolve)
    {
        string? Field(string name) => Regex.Match(text, @"(?:^|,)\s*" + name + @"\s*:\s*([^,]*)", RegexOptions.IgnoreCase) is { Success: true } match ? match.Groups[1].Value.Trim() : null;
        var who = Regex.Replace(Field("Enc") ?? "", @"\bIf\s*\(.*$", "", RegexOptions.IgnoreCase);
        var parts = Regex.Split(who, @"\b(AND|FIGHTING|AMBUSH)\b", RegexOptions.IgnoreCase);
        var groups = new List<ClassicRoadGroup>();
        int? fights = null;
        for (var part = 0; part < parts.Length; part += 2)
        {
            if (part > 0 && !parts[part - 1].Equals("AND", StringComparison.OrdinalIgnoreCase)) fights = groups.Count;
            var group = Regex.Match(parts[part], @"^\s*(?:\((\d+)-(\d+)\)\s*)?(\w+)\s*$");
            if (!group.Success || group.Groups[3].Value.Equals("Player", StringComparison.OrdinalIgnoreCase)) continue;
            int Bound(int index) => group.Groups[index].Success ? int.Parse(group.Groups[index].Value, CultureInfo.InvariantCulture) : 1;
            groups.Add(new(Bound(1), Bound(2), group.Groups[3].Value));
        }
        return new(key, int.Parse((Field("Chance") ?? "0").TrimEnd('%'), CultureInfo.InvariantCulture), Field("Counter") is { } uses ? int.Parse(uses, CultureInfo.InvariantCulture) : -1,
            Regex.IsMatch(text, @"(^|,)\s*Special\s*(,|$)", RegexOptions.IgnoreCase), Field("Map") is { } map ? resolve(map) ?? "" : null, [.. groups], fights, Conditions(text), message);
    }
}
