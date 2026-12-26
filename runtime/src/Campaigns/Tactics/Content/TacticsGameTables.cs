using System.Globalization;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>A name and a description as the game shows them.</summary>
/// <param name="Key">What the files call it.</param>
/// <param name="Short">A shorter name for narrow places, if there is one.</param>
internal sealed record TacticsNamed(string Key, string Name, string? Description, string? Short);

/// <param name="Body">Which body it has: this decides where it can be hit.</param>
/// <param name="Traits">The kind whose natural traits it has.</param>
/// <param name="CanBePlayed">Somebody can be made of it at the beginning.</param>
internal sealed record TacticsRace(int Number, string Name, string Body, string Traits, bool CanBePlayed);

/// <summary>Strength, perception, endurance, charisma, intelligence, agility and luck of a kind, in this order.</summary>
internal sealed record TacticsStatRange(IReadOnlyList<int> Least, IReadOnlyList<int> Usual, IReadOnlyList<int> Most);

/// <summary>A blow or kick that somebody of a race learns.</summary>
/// <param name="Attack">The name of the weapon that stands for it.</param>
/// <param name="Level">What it takes: the level, the skill, strength and agility.</param>
internal sealed record TacticsBlow(int Race, string Attack, int Level, int Unarmed, int Strength, int Agility);

/// <summary>How a skill begins: a base in percent, and some abilities together times a factor.</summary>
/// <param name="Text">The formula as the game shows it.</param>
internal sealed partial record TacticsSkill(TacticsNamed Named, string Text, int Base, int Factor, IReadOnlyList<string> Abilities)
{
    private static readonly Dictionary<string, string> Short = new(StringComparer.Ordinal)
    {
        ["ST"] = "strength",
        ["PE"] = "perception",
        ["EN"] = "endurance",
        ["CH"] = "charisma",
        ["IN"] = "intelligence",
        ["AG"] = "agility",
        ["LK"] = "luck",
    };

    internal static TacticsSkill Read(TacticsNamed named, string text)
    {
        // Such as 30% + (2 x (AG + ST)), or 10% + (PE + AG) without a factor.
        var match = Formula().Match(text);
        if (!match.Success) throw new InvalidDataException($"The formula {text} of {named.Key} is unknown.");
        var factor = match.Groups["factor"] is { Success: true } times ? int.Parse(times.ValueSpan, CultureInfo.InvariantCulture) : 1;
        var abilities = match.Groups["ability"].Captures.Select(ability => Short[ability.Value]).ToArray();
        return new(named, text, int.Parse(match.Groups["base"].ValueSpan, CultureInfo.InvariantCulture), factor, abilities);
    }

    /// <summary>What somebody has of it before they learn anything.</summary>
    internal int BaseFor(TacticsAttributes somebody) => Base + Factor * Abilities.Sum(ability => somebody[ability]);

    [GeneratedRegex(@"^(?<base>\d+)% \+ \((?:(?<factor>\d+) x )?\(?(?<ability>[A-Z]{2})(?: \+ (?<ability>[A-Z]{2}))*\)?\)$")]
    private static partial Regex Formula();
}

/// <summary>How somebody of a nature decides what to do.</summary>
/// <param name="Wishes">How much they like each demeanour.</param>
internal sealed record TacticsNature(string Name, IReadOnlyDictionary<string, int> Wishes);

/// <summary>The rules of the game as far as the install states them. What only the program knows is not in here.</summary>
/// <param name="Stats">The ranges by the kind they are for.</param>
/// <param name="HitPlaces">For each body, which part is hit in which of eight directions.</param>
/// <param name="Demeanours">How much each demeanour is liked at first.</param>
/// <param name="Reactions">What an event adds to each demeanour.</param>
internal sealed record TacticsGameTables(IReadOnlyList<TacticsRace> Races, IReadOnlyDictionary<string, TacticsStatRange> Stats, IReadOnlyList<TacticsBlow> Punches, IReadOnlyList<TacticsBlow> Kicks,
    IReadOnlyDictionary<string, IReadOnlyList<int>> HitPlaces, IReadOnlyDictionary<string, int> Demeanours, IReadOnlyList<TacticsNature> Natures, IReadOnlyList<TacticsNature> Reactions)
{
    private const string StatsPrefix = "statbase_", PlacesPrefix = "locmap_";

    internal static TacticsGameTables Read(TacticsInstall install)
    {
        var races = TacticsTable.ReadAll(install.Read("tables/races.txt"), "races.txt");
        var minds = TacticsTable.ReadAll(install.Read("tables/aitable.txt"), "aitable.txt");
        var demeanours = minds["demeanours"].Words.ToArray();
        return new(ReadRaces(races), WithPrefix(races, StatsPrefix, ReadRange), ReadBlows(races, "punch"), ReadBlows(races, "kick"), WithPrefix<IReadOnlyList<int>>(races, PlacesPrefix, Numbers),
            Wishes(demeanours, minds["starting_demeanours"]), ReadNatures(minds["natures"], demeanours, minds["demeanours_versus_natures"]), ReadNatures(minds["events"], demeanours, minds["demeanours_versus_events"]));
    }

    private static TacticsRace[] ReadRaces(Dictionary<string, TacticsCell> tables)
    {
        var playable = tables["usable_races"].Words.ToHashSet(StringComparer.Ordinal);
        return [.. tables["races"].Cells.Select((row, number) => ReadRace(number, [.. row.Words], playable))];
    }

    private static TacticsRace ReadRace(int number, string[] words, HashSet<string> playable) => new(number, words[0], words[1], words[2], playable.Contains(words[0]));

    private static TacticsStatRange ReadRange(TacticsCell table) =>
        table.Cells.Count == 3 ? new(Numbers(table.Cells[0]), Numbers(table.Cells[1]), Numbers(table.Cells[2])) : throw new InvalidDataException("A range of abilities has not three rows.");

    private static TacticsBlow[] ReadBlows(Dictionary<string, TacticsCell> tables, string kind)
    {
        var attacks = tables[kind + "_entities"].Words.ToArray();
        return [.. tables[kind + "_table"].Cells.Select(Numbers).Select(row => new TacticsBlow(row[0], attacks[row[1]], row[2], row[3], row[4], row[5]))];
    }

    private static TacticsNature[] ReadNatures(TacticsCell names, string[] demeanours, TacticsCell rows) => [.. names.Words.Zip(rows.Cells, (name, row) => new TacticsNature(name, Wishes(demeanours, row)))];

    private static Dictionary<string, int> Wishes(string[] demeanours, TacticsCell row)
    {
        var numbers = Numbers(row);
        if (numbers.Length != demeanours.Length) throw new InvalidDataException("A row of the table of demeanours is too long or too short.");
        return demeanours.Zip(numbers).ToDictionary(wish => wish.First, wish => wish.Second, StringComparer.Ordinal);
    }

    private static Dictionary<string, T> WithPrefix<T>(Dictionary<string, TacticsCell> tables, string prefix, Func<TacticsCell, T> read) =>
        tables.Where(table => table.Key.StartsWith(prefix, StringComparison.Ordinal)).ToDictionary(table => table.Key[prefix.Length..], table => read(table.Value), StringComparer.Ordinal);

    private static int[] Numbers(TacticsCell row) => [.. row.Cells.Select(cell => cell.Whole)];
}
