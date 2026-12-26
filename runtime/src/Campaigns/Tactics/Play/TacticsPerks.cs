using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Something special that somebody can learn.</summary>
/// <param name="Name">As the game's own numbers call it.</param>
/// <param name="Level">The level somebody has to have.</param>
/// <param name="Needs">What else they need for it.</param>
/// <param name="Gains">The numbers that change with it once and for all. The rest of what it does is looked up where it matters.</param>
internal sealed record TacticsPerk(string Name, int Level, Func<TacticsSheet, bool> Needs, params (string Number, int More)[] Gains)
{
    /// <summary>How many times it can be learned.</summary>
    internal int Ranks { get; init; } = 1;

    internal bool IsFor(TacticsSheet sheet) => sheet.Level >= Level && sheet.Rank(Name) < Ranks && Needs(sheet);
}

/// <summary>
/// What there is to learn, and for whom, as the manual says. Only what makes a difference in what can be played so far is offered. The people
/// in the game's files show which numbers change with it.
/// </summary>
internal static class TacticsPerks
{
    private const int UsualMost = 10;

    private static readonly TacticsPerk[] All =
    [
        new("actionBoy", 12, sheet => sheet[TacticsStat.Agility] >= 5, ("maxActionPoints", 1)) { Ranks = 2 },
        new("adrenalineRush", 6, sheet => sheet[TacticsStat.Strength] < 9),
        new("betterCriticals", 9, sheet => sheet[TacticsStat.Perception] >= 6 && sheet[TacticsStat.Agility] >= 4 && sheet[TacticsStat.Luck] >= 6 && !sheet.Is("Mutant")),
        new("boneHead", 6, sheet => sheet[TacticsStat.Strength] < 9),
        new("bonusHtHAttacks", 15, sheet => sheet[TacticsStat.Agility] >= 6),
        new("bonusHtHDamage", 3, sheet => sheet[TacticsStat.Strength] >= 6 && sheet[TacticsStat.Agility] >= 6, ("meleeDamage", 2)) { Ranks = 3 },
        new("bonusMove", 6, sheet => sheet[TacticsStat.Agility] >= 5) { Ranks = 2 },
        new("bonusRangedDamage", 6, sheet => sheet[TacticsStat.Agility] >= 6 && sheet[TacticsStat.Luck] >= 6) { Ranks = 2 },
        new("bonusRateofFire", 15, sheet => sheet[TacticsStat.Perception] >= 6 && sheet[TacticsStat.Intelligence] >= 6 && sheet[TacticsStat.Agility] >= 7),
        new("bracing", 4, sheet => sheet.Skill(TacticsSkill.BigGuns) >= 60 && sheet[TacticsStat.Endurance] >= 5),
        new("dieHard", 2, sheet => sheet.Skill(TacticsSkill.FirstAid) >= 40 && sheet[TacticsStat.Endurance] >= 6),
        new("dodger", 9, sheet => sheet[TacticsStat.Agility] >= 6, ("armorClass", 5)),
        new("educated", 6, sheet => sheet[TacticsStat.Intelligence] >= 6) { Ranks = 3 },
        new("flexible", 4, sheet => sheet[TacticsStat.Agility] >= 6),
        Gain("gainStrength", TacticsStat.Strength),
        Gain("gainPerception", TacticsStat.Perception),
        Gain("gainEndurance", TacticsStat.Endurance),
        Gain("gainCharisma", TacticsStat.Charisma),
        Gain("gainIntelligence", TacticsStat.Intelligence),
        Gain("gainAgility", TacticsStat.Agility),
        Gain("gainLuck", TacticsStat.Luck),
        new("healer", 3, sheet => sheet.Skill(TacticsSkill.FirstAid) >= 40 && sheet[TacticsStat.Perception] >= 7 && sheet[TacticsStat.Intelligence] >= 5 && sheet[TacticsStat.Agility] >= 6),
        new("heaveHo", 6, sheet => sheet[TacticsStat.Strength] < 9) { Ranks = 3 },
        new("hereandNow", 3, _ => true),
        new("hitTheDeck", 4, sheet => sheet[TacticsStat.Agility] >= 6),
        new("lifegiver", 12, sheet => sheet[TacticsStat.Endurance] >= 4) { Ranks = 2 },
        new("livingAnatomy", 12, sheet => sheet.Skill(TacticsSkill.Doctor) >= 60, ("doctor", 10)),
        new("masterThief", 12, sheet => sheet.Skill(TacticsSkill.Steal) >= 50 && sheet.Skill(TacticsSkill.Lockpick) >= 50, ("steal", 15), ("lockpick", 15)),
        new("masterTrader", 12, sheet => sheet.Skill(TacticsSkill.Barter) >= 75 && sheet[TacticsStat.Charisma] >= 7 && !IsAnimal(sheet)),
        new("medic", 12, sheet => sheet.Skill(TacticsSkill.FirstAid) >= 40 || sheet.Skill(TacticsSkill.Doctor) >= 40, ("firstAid", 10), ("doctor", 10)),
        new("moreCriticals", 6, sheet => sheet[TacticsStat.Luck] >= 6 && !sheet.Is("Mutant"), ("criticalChance", 5)) { Ranks = 3 },
        new("mrFixit", 12, sheet => (sheet.Skill(TacticsSkill.Repair) >= 40 || sheet.Skill(TacticsSkill.Science) >= 40) && !IsAnimal(sheet), ("repair", 10), ("science", 10)),
        new("negotiator", 6, sheet => sheet.Skill(TacticsSkill.Barter) >= 70, ("barter", 20)),
        new("nightVision", 3, sheet => sheet[TacticsStat.Perception] >= 6),
        new("packRat", 6, _ => true, ("maxCarryWeight", 50)),
        new("quickPockets", 3, sheet => sheet[TacticsStat.Agility] >= 5),
        new("quickRecovery", 6, sheet => sheet[TacticsStat.Agility] >= 5),
        new("salesman", 6, sheet => sheet.Skill(TacticsSkill.Barter) >= 50 && !IsAnimal(sheet), ("barter", 20)),
        new("sharpshooter", 9, sheet => sheet[TacticsStat.Perception] >= 7 && sheet[TacticsStat.Intelligence] >= 6),
        new("silentDeath", 18, sheet => sheet.Skill(TacticsSkill.Sneak) >= 80 && sheet.Skill(TacticsSkill.Unarmed) >= 80 && sheet[TacticsStat.Agility] >= 10),
        new("silentRunning", 6, sheet => sheet.Skill(TacticsSkill.Sneak) >= 50 && sheet[TacticsStat.Agility] >= 6),
        new("slayer", 24, sheet => sheet.Skill(TacticsSkill.Unarmed) >= 80 && sheet[TacticsStat.Strength] >= 8 && sheet[TacticsStat.Agility] >= 8),
        new("sniper", 24, sheet => sheet.Skill(TacticsSkill.SmallGuns) >= 80 && sheet[TacticsStat.Perception] >= 8 && sheet[TacticsStat.Agility] >= 8 && !IsAnimal(sheet)),
        new("stat", 3, sheet => sheet.Skill(TacticsSkill.FirstAid) >= 75 && sheet.Skill(TacticsSkill.Doctor) >= 50 && sheet[TacticsStat.Agility] >= 6) { Ranks = 2 },
        new("steadyArm", 4, sheet => sheet[TacticsStat.Strength] >= 6 && sheet.Is("Mutant")),
        new("stonewall", 3, sheet => sheet[TacticsStat.Strength] >= 6),
        new("strongBack", 3, sheet => sheet[TacticsStat.Strength] >= 6 && sheet[TacticsStat.Endurance] >= 6, ("maxCarryWeight", 50)) { Ranks = 3 },
        new("swiftLearner", 3, sheet => sheet[TacticsStat.Intelligence] >= 4) { Ranks = 3 },
        new("tag", 12, _ => true, ("tagsAvailable", 1)),
        new("thief", 3, _ => true, ("sneak", 10), ("lockpick", 10), ("steal", 10), ("traps", 10)),
        new("toughHide", 12, sheet => sheet[TacticsStat.Endurance] < 8 && sheet.Is("Mutant"), ("armorClass", 15), ("radiationResist", 10), ("poisonResist", 10), ("normalResist", 10),
            ("energyResist", 10), ("fireResist", 10), ("gasResist", 10), ("explodeResist", 10), ("electricalResist", 10)),
        new("toughness", 3, sheet => sheet[TacticsStat.Endurance] >= 6 && sheet[TacticsStat.Luck] >= 6, ("normalResist", 10)) { Ranks = 3 },
        new("tunnelRat", 8, sheet => sheet[TacticsStat.Agility] >= 6),
        new("weaponHandling", 12, sheet => sheet[TacticsStat.Strength] < 7 && sheet[TacticsStat.Agility] >= 5 && !IsAnimal(sheet)),
    ];

    /// <summary>What the game has and nobody can learn here, because nothing would come of it yet.</summary>
    internal static IReadOnlyList<string> NotOffered { get; } = [.. TacticsAttributes.Perks.Except(All.Select(perk => perk.Name))];

    /// <summary>What somebody could learn as they are now.</summary>
    internal static IReadOnlyList<TacticsPerk> For(TacticsSheet sheet) => [.. All.Where(perk => perk.IsFor(sheet))];

    // The manual lets it go up to the most of the race. For all but people that is not looked up yet.
    private static TacticsPerk Gain(string name, TacticsStat stat) => new(name, 12, sheet => sheet[stat] < UsualMost, (TacticsAttributes.Stats[(int)stat], 1));

    private static bool IsAnimal(TacticsSheet sheet) => sheet.Is("Dog") || sheet.Is("Deathclaw");
}
