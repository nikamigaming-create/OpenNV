namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>
/// What somebody can do, or what a thing asks for or changes in them: one number for each ability, by the game's own names.
/// The game writes them either by name or packed as a row of numbers in a fixed order. What is zero is left out here.
/// </summary>
internal sealed class TacticsAttributes
{
    private const int Version = 3, Length = 800, OlderVersion = 2, SameUntil = 311;

    internal static readonly TacticsAttributes None = new([], []);

    internal static readonly string[] Stats = ["strength", "perception", "endurance", "charisma", "intelligence", "agility", "luck"];

    internal static readonly string[] Skills =
    [
        "smallGuns", "bigGuns", "energyWeapons", "unarmed", "meleeWeapons", "throwing", "firstAid", "doctor", "sneak",
        "lockpick", "steal", "traps", "science", "repair", "pilot", "barter", "gambling", "outdoorsman",
    ];

    internal static readonly string[] Traits =
    [
        "fastMetabolism", "bruiser", "smallFrame", "oneHander", "finesse", "kamikaze", "heavyHanded", "fastShot", "bloodyMess", "jinxed", "goodNatured",
        "chemReliant", "chemResistant", "nightPerson", "skilled", "gifted", "glowingOne", "techWizard", "fearTheReaper", "vatSkin", "hamFisted",
        "domesticated", "rabid", "tightNuts", "targetingComputer", "empShielding", "betaSoftware",
    ];

    internal static readonly string[] Perks =
    [
        "awareness", "bonusHtHAttacks", "bonusHtHDamage", "bonusMove", "bonusRangedDamage", "bonusRateofFire", "fasterHealing", "moreCriticals", "nightVision",
        "radResistance", "toughness", "strongBack", "sharpshooter", "silentRunning", "survivalist", "masterTrader", "educated", "healer", "fortuneFinder",
        "betterCriticals", "slayer", "sniper", "silentDeath", "actionBoy", "lifegiver", "dodger", "snakeater", "mrFixit", "medic", "masterThief", "heaveHo",
        "pickpocket", "ghost", "explorer", "flowerChild", "pathfinder", "scout", "mysteriousStranger", "ranger", "quickPockets", "swiftLearner", "tag",
        "mutate", "adrenalineRush", "cautiousNature", "comprehension", "demolitionExpert", "gambler", "gainStrength", "gainPerception", "gainEndurance",
        "gainCharisma", "gainIntelligence", "gainAgility", "gainLuck", "harmless", "hereandNow", "hthEvade", "lightStep", "livingAnatomy", "negotiator",
        "packRat", "pyromaniac", "quickRecovery", "salesman", "stonewall", "thief", "weaponHandling", "stuntMan", "crazyBomber", "roadWarrior", "gunner",
        "leadFoot", "tunnelRat", "bracing", "flexible", "bendTheRules", "breakTheRules", "loner", "teamPlayer", "leader", "hitTheDeck", "boneHead",
        "brownNoser", "dieHard", "drunkenMaster", "radChild", "cancerousGrowth", "bonsai", "steadyArm", "psychotic", "toughHide", "deathSense",
        "brutishHulk", "talonOfFear", "hideOfScars", "wayOfTheFruit", "stat", "twitchGamer", "bluffMaster", "divineFavour",
    ];

    private static readonly string[] Kinds = ["Human", "Ghoul", "Mutant", "Robot", "Deathclaw", "Dog"];

    /// <summary>What the number of the sex stands for.</summary>
    private static readonly string[] Genders = ["male", "female", "androgynous"];

    private static readonly string[] Moods = ["doNightPerson", "doDrunkenMaster", "doHthEvade", "doDieHard", "doAdrenalineRush"];

    /// <summary>Where in the packed row the numbers stand whose meaning is known, apart from the long lists above.</summary>
    private static readonly (int At, string Name)[] Known =
    [
        (40, "experience"), (44, "skillPoints"), (48, "tagsAvailable"), (52, "statsAvailable"), (56, "perksToTake"), (68, "age"), (76, "sex"), (80, "race"),
        (84, "maxHitPoints"), (88, "maxCarryWeight"), (92, "maxActionPoints"), (96, "radiationResist"), (100, "poisonResist"), (104, "armorClass"), (108, "criticalChance"),
        (112, "fallover"), (116, "normalThresh"), (120, "energyThresh"), (124, "fireThresh"), (128, "gasThresh"), (132, "explodeThresh"), (136, "electricalThresh"),
        (140, "normalResist"), (144, "energyResist"), (148, "fireResist"), (152, "gasResist"), (156, "explodeResist"), (160, "electricalResist"), (172, "meleeDamage"),
        (760, "buffoutAddiction"), (764, "afterburnerAddiction"), (768, "mentatsAddiction"), (772, "psychoAddiction"), (776, "radAwayAddiction"),
        (780, "voodooAddiction"), (784, "nukaColaAddiction"), (788, "boozeAddiction"), (796, "drunk"),
    ];

    private readonly Dictionary<string, int> _values;

    private TacticsAttributes(Dictionary<string, int> values, IReadOnlyList<string> notUnderstood)
    {
        _values = values;
        NotUnderstood = notUnderstood;
    }

    /// <summary>Numbers that were written down elsewhere, such as in a save.</summary>
    internal static TacticsAttributes Of(IReadOnlyDictionary<string, int> values) => new(new(values, StringComparer.Ordinal), []);

    /// <summary>The same numbers with something added to some of them.</summary>
    internal TacticsAttributes With(ReadOnlySpan<(string Name, int More)> changes)
    {
        var values = new Dictionary<string, int>(_values, StringComparer.Ordinal);
        foreach (var (name, more) in changes) values[name] = values.GetValueOrDefault(name) + more;
        return new(values, NotUnderstood);
    }

    internal int this[string name] => _values.GetValueOrDefault(name);

    internal IReadOnlyDictionary<string, int> Values => _values;

    /// <summary>What is written there without anybody knowing what it means.</summary>
    internal IReadOnlyList<string> NotUnderstood { get; }

    internal bool IsTagged(string skill) => this["tg" + skill] != 0;

    internal static TacticsAttributes Read(TacticsFields fields) =>
        fields.Has("Binary") && fields.Switch("Binary") ? ReadPacked(fields.Inside(TacticsFields.Packed)) : ReadNamed(fields);

    private static TacticsAttributes ReadNamed(TacticsFields fields)
    {
        var values = new Dictionary<string, int>(StringComparer.Ordinal);
        var unknown = new List<string>();
        foreach (var field in fields.All) AddNamed(fields, field, values, unknown);
        return new(values, unknown);
    }

    private static void AddNamed(TacticsFields fields, TacticsField field, Dictionary<string, int> values, List<string> unknown)
    {
        switch (field.Kind)
        {
            case TacticsFieldKind.Whole:
                values[field.Name] = fields.Whole(field.Name);
                break;
            case TacticsFieldKind.Switch:
                values[field.Name] = fields.Switch(field.Name) ? 1 : 0;
                break;
            case TacticsFieldKind.Choice when field.Name == "sex" && Array.IndexOf(Genders, fields.Text(field.Name)) is >= 0 and var gender:
                values[field.Name] = gender;
                break;
            case TacticsFieldKind.Table when fields.Table(field.Name) is { } table:
                foreach (var inner in table.All) AddNamed(table, inner, values, unknown);
                break;
            case TacticsFieldKind.Table when fields.Inside(field.Name) is { Left: 0 }:
                break;
            default:
                unknown.Add(field.Name);
                break;
        }
    }

    private static TacticsAttributes ReadPacked(TacticsReader? packed)
    {
        if (packed is null) return new([], ["packed numbers that are missing"]);
        var length = packed.Left;
        var version = packed.Part("<attribs>");
        packed.Position -= length - packed.Left;
        return version switch
        {
            Version when length == Length => new PackedRow(packed, length, length).Read(),
            // Older rows begin alike and are shorter further on, where the perks are.
            OlderVersion when length is > SameUntil and < Length => new PackedRow(packed, length, SameUntil).Read(),
            _ => new([], [$"{length} packed bytes of version {version}"]),
        };
    }

    /// <summary>Goes through the packed row. The places count from its beginning, and only those before the limit are known.</summary>
    private sealed class PackedRow(TacticsReader reader, int length, int limit)
    {
        private readonly int _start = reader.Position;
        private readonly Dictionary<string, int> _values = new(StringComparer.Ordinal);
        private readonly bool[] _understood = new bool[length];

        internal TacticsAttributes Read()
        {
            _understood.AsSpan(0, "<attribs>\0".Length + "3\0".Length).Fill(true);
            Numbers(12, Stats);
            foreach (var (at, name) in Known) Numbers(at, [name]);
            Numbers(188, Skills);
            Marks(260, [.. Skills.Select(skill => "tg" + skill)]);
            Marks(278, Traits);
            Marks(305, Kinds);
            Marks(311, Moods);
            Numbers(316, Perks);
            return new(_values, Rest());
        }

        private void Numbers(int at, string[] names)
        {
            for (var number = 0; number < names.Length && at + sizeof(int) <= limit; number++, at += sizeof(int))
            {
                reader.Position = _start + at;
                if (reader.Int() is not 0 and var value) _values[names[number]] = value;
                _understood.AsSpan(at, sizeof(int)).Fill(true);
            }
        }

        private void Marks(int at, string[] names)
        {
            for (var number = 0; number < names.Length && at < limit; number++, at++)
            {
                reader.Position = _start + at;
                var mark = reader.Byte();
                // A few old files have numbers where there should be marks.
                _understood[at] = mark <= 1;
                if (mark == 1) _values[names[number]] = 1;
            }
        }

        private List<string> Rest()
        {
            var rest = new List<string>();
            for (var at = 0; at < length; at++)
            {
                reader.Position = _start + at;
                if (reader.Byte() != 0 && !_understood[at]) rest.Add($"packed number at {at / sizeof(int) * sizeof(int)}");
            }
            return [.. rest.Distinct()];
        }
    }
}
