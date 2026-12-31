using System.Text.Json.Serialization;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

internal enum TacticsStat { Strength, Perception, Endurance, Charisma, Intelligence, Agility, Luck }

/// <summary>In the order in which the game keeps them.</summary>
internal enum TacticsSkill
{
    SmallGuns, BigGuns, EnergyWeapons, Unarmed, MeleeWeapons, Throwing, FirstAid, Doctor, Sneak,
    Lockpick, Steal, Traps, Science, Repair, Pilot, Barter, Gambling, Outdoorsman,
}

/// <summary>What somebody does for the squad in a bunker.</summary>
internal enum TacticsDuty { None, Recruiter, Quartermaster }

/// <summary>What a blow does harm with.</summary>
internal enum TacticsHarm { Normal, Energy, Fire, Gas, Explode, Electrical }

/// <summary>Who somebody is and what they can do, whatever becomes of them in the mission.</summary>
/// <param name="Name">What the game's own texts call them by.</param>
/// <param name="Tag">The name by which triggers know them. Empty when they have none.</param>
/// <param name="Player">The group they belong to. The human player is always the first.</param>
/// <param name="Experience">What the squad learns from beating them.</param>
/// <param name="Nature">How they behave when it gets serious, by the game's own word.</param>
internal sealed record TacticsSheet(string Name, string Tag, int Player, string Race, string Sprite, bool Female, int Experience, string Nature, bool AlwaysFriendly, TacticsAttributes Numbers)
{
    /// <summary>Whether they stay at their post whatever comes.</summary>
    [JsonInclude]
    internal bool Holds { get; init; }

    /// <summary>The stand height specified on the actor. Absent on older sheets and on actors of ordinary height.</summary>
    [JsonInclude]
    internal int? StandHeight { get; init; }

    /// <summary>The file of the game that describes them, from which they get their body.</summary>
    [JsonInclude]
    internal string File { get; init; } = "";

    /// <summary>Whether they go down on a knee to shoot.</summary>
    [JsonInclude]
    internal bool TakesCover { get; init; }

    [JsonInclude]
    internal TacticsDuty Duty { get; init; }

    /// <summary>Whether one can buy from them and sell to them.</summary>
    [JsonInclude]
    internal bool Trades { get; init; }

    /// <summary>Whether they pay in the money of the Brotherhood and not in that of the wasteland.</summary>
    [JsonInclude]
    internal bool PaysInScrip { get; init; }

    /// <summary>Their rank in the Brotherhood, by the game's own name.</summary>
    [JsonInclude]
    internal string Standing { get; init; } = "Civilian";

    // The game's texts give the starting value of each skill as a share and a sum of statistics. These follow the order of the skills.
    private static readonly (int Usual, int Times, TacticsStat One, TacticsStat? Other)[] Beginnings =
    [
        (5, 4, TacticsStat.Agility, null),
        (0, 2, TacticsStat.Agility, null),
        (0, 2, TacticsStat.Agility, null),
        (30, 2, TacticsStat.Agility, TacticsStat.Strength),
        (20, 2, TacticsStat.Agility, TacticsStat.Strength),
        (0, 4, TacticsStat.Agility, null),
        (30, 2, TacticsStat.Perception, TacticsStat.Intelligence),
        (0, 1, TacticsStat.Perception, TacticsStat.Intelligence),
        (0, 3, TacticsStat.Agility, null),
        (10, 1, TacticsStat.Perception, TacticsStat.Agility),
        (0, 3, TacticsStat.Agility, null),
        (10, 1, TacticsStat.Perception, TacticsStat.Agility),
        (0, 4, TacticsStat.Intelligence, null),
        (0, 3, TacticsStat.Intelligence, null),
        (0, 2, TacticsStat.Perception, TacticsStat.Agility),
        (0, 4, TacticsStat.Charisma, null),
        (0, 5, TacticsStat.Luck, null),
        (0, 2, TacticsStat.Endurance, TacticsStat.Intelligence),
    ];
    private const int TaggedSkill = 20;
    private static readonly string[] HarmNames = ["normal", "energy", "fire", "gas", "explode", "electrical"];

    internal int this[TacticsStat stat] => Numbers[TacticsAttributes.Stats[(int)stat]];

    /// <summary>What they have learned themselves so far.</summary>
    internal int Learned => Numbers["experience"];
    internal int Level => TacticsLevels.Of(Learned);
    /// <summary>What they can still spend on their skills, and how many special things they may learn.</summary>
    internal int SkillPoints => Numbers["skillPoints"];
    internal int PerksToTake => Numbers["perksToTake"];

    /// <summary>How many times they have learned something special, or whether they were born with it.</summary>
    internal int Rank(string perk) => Numbers[perk];

    // The manual says a brahmin and whatever is bigger is hit more easily.
    private static readonly HashSet<string> Large = ["Brahmin", "Deathclaw", "RobotTank", "RobotBehemoth", "RobotLifter", "RobotPacification", "Tank", "Hummer", "Scouter", "APC", "DuneBuggy"];
    internal bool IsLarge => Large.Contains(Race);

    /// <summary>Whether they are of a kind, such as a ghoul or a dog.</summary>
    internal bool Is(string kind) => Numbers[kind] != 0;

    // The same sums as in Fallout and Fallout 2. The actors of the missions agree with them.
    internal int MostHitPoints => Math.Max(1, 15 + this[TacticsStat.Strength] + 2 * this[TacticsStat.Endurance] + Numbers["maxHitPoints"]);
    internal int MostActionPoints => Math.Max(1, 5 + this[TacticsStat.Agility] / 2 + Numbers["maxActionPoints"]);
    internal int ArmorClass => this[TacticsStat.Agility] + Numbers["armorClass"];
    internal int ThresholdAgainst(TacticsHarm harm) => Against(Numbers, harm, "Thresh");
    internal int ResistAgainst(TacticsHarm harm) => Against(Numbers, harm, "Resist");
    internal int MeleeDamage => Math.Max(1, this[TacticsStat.Strength] - 5) + Numbers["meleeDamage"];
    internal int MostWeight => 25 + 25 * this[TacticsStat.Strength] + Numbers["maxCarryWeight"];
    internal int CriticalChance => this[TacticsStat.Luck] + Numbers["criticalChance"];
    internal int PoisonResist => 5 * this[TacticsStat.Endurance] + Numbers["poisonResist"];
    internal int RadiationResist => 2 * this[TacticsStat.Endurance] + Numbers["radiationResist"];
    internal int HealRate => Math.Max(1, this[TacticsStat.Endurance] / 3);
    internal int Sequence => 2 * this[TacticsStat.Perception];

    /// <summary>What somebody's own skin or a piece of armour does against one kind of harm.</summary>
    internal static int Against(TacticsAttributes numbers, TacticsHarm harm, string how) => numbers[HarmNames[(int)harm] + how];

    internal int Skill(TacticsSkill skill)
    {
        var name = TacticsAttributes.Skills[(int)skill];
        var (usual, times, one, other) = Beginnings[(int)skill];
        var sum = this[one] + (other is { } second ? this[second] : 0);
        return usual + times * sum + (Numbers.IsTagged(name) ? TaggedSkill : 0) + Numbers[name];
    }
}
