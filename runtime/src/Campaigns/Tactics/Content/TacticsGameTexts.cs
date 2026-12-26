using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>The texts that belong to no single mission, by the files they stand in.</summary>
internal sealed class TacticsGameTexts
{
    private const string Folder = "locale/game/", Suffix = ".txt";

    /// <summary>What is written on the buttons and windows. The other files beside these have no keys: they are pages to read.</summary>
    private static readonly string[] Interface = ["locale/gui/gui_text.txt", "locale/gui/help_text.txt"];

    /// <summary>The ranks of the Brotherhood stand among other texts, from the civilian to those the story gives at its end.</summary>
    private const string FirstRank = "Civilian", LastRank = "DemonSpawn";

    private readonly TacticsInstall _install;
    private readonly Dictionary<string, TacticsTexts> _files = new(StringComparer.OrdinalIgnoreCase);

    internal TacticsGameTexts(TacticsInstall install)
    {
        _install = install;
        foreach (var name in install.Files(Suffix).Where(name => name.StartsWith(Folder, StringComparison.OrdinalIgnoreCase)).Concat(Interface))
            _files[Path.GetFileNameWithoutExtension(name)] = TacticsTexts.Read(install.Read(name), name);
        Perks = Named("perk", TacticsAttributes.Perks);
        Traits = Named("trait", TacticsAttributes.Traits);
        Skills = [.. Named("skill", TacticsAttributes.Skills).Select(skill => TacticsSkill.Read(skill, this["skill"]["mod_" + skill.Key] ?? ""))];
        Ranks = ReadRanks();
    }

    internal IReadOnlyDictionary<string, TacticsTexts> Files => _files;

    internal IReadOnlyList<TacticsNamed> Perks { get; }
    internal IReadOnlyList<TacticsNamed> Traits { get; }
    internal IReadOnlyList<TacticsSkill> Skills { get; }

    /// <summary>From the lowest to the highest. How much reputation each takes stands in no file.</summary>
    internal IReadOnlyList<TacticsNamed> Ranks { get; }

    internal TacticsTexts this[string file] => _files[file];

    /// <summary>The name of a person or thing by the key its entity has.</summary>
    internal TacticsNamed? NameOf(string key) => new[] { "items", "characters", "race" }.Select(file => Find(file, key)).FirstOrDefault(named => named is not null);

    /// <summary>The texts of one mission.</summary>
    internal TacticsTexts OfMission(TacticsHead head) => head.HasTexts ? TacticsTexts.Read(_install.Read(head.Texts), head.Texts) : new();

    private TacticsNamed[] Named(string file, string[] keys) => [.. keys.Select(key => Find(file, key) ?? throw new InvalidDataException($"{key} has no name in {file}."))];

    private TacticsNamed? Find(string file, string key)
    {
        var texts = this[file];
        return texts["name_" + key] is { } name ? new(key, name, texts["desc_" + key], texts["short_" + key]) : null;
    }

    private TacticsNamed[] ReadRanks()
    {
        const string Prefix = "name_";
        var keys = this["misc"].Keys.Where(key => key.StartsWith(Prefix, StringComparison.Ordinal)).Select(key => key[Prefix.Length..]).ToList();
        var (first, last) = (keys.IndexOf(FirstRank), keys.IndexOf(LastRank));
        return first >= 0 && last > first ? Named("misc", [.. keys[first..(last + 1)]]) : throw new InvalidDataException("The ranks are missing.");
    }
}
