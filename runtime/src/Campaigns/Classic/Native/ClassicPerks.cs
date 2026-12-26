namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One perk: how often and from which level it can be taken, what it asks for, and what it always changes.</summary>
internal sealed record ClassicPerk(int Id, int Ranks, int Level, int[] Special, (int Skill, int Value)[] Skills)
{
    /// <summary>A stat number and its change for each rank.</summary>
    internal (int Stat, int Change)[] Stats { get; init; } = [];
    /// <summary>A skill number and its change for each rank.</summary>
    internal (int Skill, int Change)[] Skilled { get; init; } = [];
    /// <summary>An attribute that must stay below a value.</summary>
    internal (int Stat, int Limit)? Below { get; init; }
}

/// <summary>The perks of both classic campaigns, by the number their scripts and texts use.</summary>
internal static class ClassicPerks
{
    // The seven attributes in order: strength, perception, endurance, charisma, intelligence, agility, luck.
    private static ClassicPerk Row(int id, int ranks, int level, int st = 0, int pe = 0, int en = 0, int ch = 0, int iq = 0, int ag = 0, int lk = 0) =>
        new(id, ranks, level, [st, pe, en, ch, iq, ag, lk], []);

    private static readonly ClassicPerk[] Both =
    [
        Row(0, 1, 3, pe: 5), Row(1, 1, 15, ag: 6), Row(2, 3, 3, st: 6, ag: 6) with { Stats = [(11, 2)] }, Row(3, 2, 6, ag: 5), Row(4, 2, 6, ag: 6, lk: 6),
        Row(5, 1, 15, pe: 6, iq: 6, ag: 7), Row(6, 3, 3, pe: 6) with { Stats = [(13, 2)] }, Row(7, 3, 3, en: 6) with { Stats = [(14, 1)] },
        Row(8, 3, 6, lk: 6) with { Stats = [(15, 5)] }, Row(9, 1, 3, pe: 6), Row(10, 3, 3, ch: 6), Row(11, 2, 6, en: 6, iq: 4) with { Stats = [(31, 15)] },
        Row(12, 3, 3, en: 6, lk: 6) with { Stats = [(24, 10)] }, Row(13, 3, 3, st: 6, en: 6) with { Stats = [(12, 50)] }, Row(14, 1, 9, pe: 7, iq: 6),
        Row(15, 1, 6, ag: 6) with { Skills = [(8, 50)] }, Row(16, 1, 3, en: 6, iq: 6) with { Skills = [(17, 40)], Skilled = [(17, 25)] },
        Row(17, 1, 12, ch: 7) with { Skills = [(15, 75)] }, Row(18, 3, 6, iq: 6), Row(19, 2, 3, pe: 7, iq: 5, ag: 6) with { Skills = [(6, 40)] },
        Row(20, 1, 6, lk: 8), Row(21, 1, 9, pe: 6, ag: 4, lk: 6), Row(22, 1, 6, pe: 7, iq: 5), Row(23, 1, 24, st: 8, ag: 8) with { Skills = [(3, 80)] },
        Row(24, 1, 24, pe: 8, ag: 8) with { Skills = [(0, 80)] }, Row(25, 1, 18, ag: 10) with { Skills = [(8, 80), (3, 80)] }, Row(26, 2, 12, ag: 5) with { Stats = [(8, 1)] },
        Row(28, 2, 12, en: 4), Row(29, 1, 9, ag: 6) with { Stats = [(9, 5)] }, Row(30, 2, 6, en: 3) with { Stats = [(32, 25)] },
        Row(31, 1, 12) with { Skills = [(13, 40), (12, 40)], Skilled = [(13, 10), (12, 10)] }, Row(32, 1, 12) with { Skills = [(6, 40), (7, 40)], Skilled = [(6, 10), (7, 10)] },
        Row(33, 1, 12) with { Skills = [(10, 50), (9, 50)], Skilled = [(10, 15), (9, 15)] }, Row(34, 1, 9) with { Skills = [(14, 50)], Skilled = [(14, 20)] },
        Row(35, 3, 6) with { Below = (0, 9) }, Row(37, 1, 15, ag: 8) with { Skills = [(10, 80)] }, Row(38, 1, 6) with { Skills = [(8, 60)] }, Row(39, 1, 12, ch: 10),
        Row(40, 1, 9, lk: 8), Row(41, 1, 9), Row(43, 2, 6, en: 6) with { Skills = [(17, 40)] }, Row(44, 1, 9, iq: 5) with { Skills = [(17, 25)] }, Row(45, 1, 3, pe: 7),
        Row(46, 1, 9, lk: 4), Row(47, 1, 6, pe: 6) with { Skilled = [(17, 15)] }, Row(48, 1, 3, ag: 5), Row(49, 3, 3, iq: 4), Row(50, 3, 3, iq: 4), Row(51, 1, 12), Row(52, 1, 9),
    ];

    private static readonly ClassicPerk[] Second =
    [
        Row(79, 1, 6) with { Below = (0, 10) }, Row(80, 1, 3, pe: 6), Row(81, 1, 3, iq: 6), Row(82, 1, 9, ag: 4) with { Skills = [(11, 75)] },
        Row(83, 1, 6) with { Skills = [(16, 50)], Skilled = [(16, 20)] },
        .. Enumerable.Range(0, 7).Select(stat => Row(84 + stat, 1, 12) with { Below = (stat, 10), Stats = [(stat, 1)] }),
        Row(91, 1, 6) with { Skills = [(10, 50)], Skilled = [(10, 20)] }, Row(92, 1, 3), Row(93, 1, 12, ag: 6) with { Skills = [(3, 75)] }, Row(94, 1, 3, en: 5, ag: 5),
        Row(95, 1, 9, ch: 6), Row(96, 1, 9, ag: 5, lk: 5), Row(97, 1, 12) with { Skills = [(7, 60)], Skilled = [(7, 10)] }, Row(98, 1, 3) with { Below = (3, 10) },
        Row(99, 1, 6) with { Skills = [(15, 50), (14, 50)], Skilled = [(15, 10), (14, 10)] }, Row(100, 1, 6) with { Stats = [(12, 50)] }, Row(101, 1, 9) with { Skills = [(1, 75)] },
        Row(102, 1, 6, ag: 5), Row(103, 1, 6) with { Skills = [(15, 50)], Skilled = [(15, 20)] }, Row(104, 1, 3, st: 6),
        Row(105, 1, 3) with { Skilled = [(8, 10), (9, 10), (10, 10), (11, 10)] }, Row(106, 1, 12, ag: 5),
    ];

    // Only scripts hand these out.
    private static readonly ClassicPerk[] Given =
    [
        Row(74, 1, 0) with { Stats = [(24, 5), (30, 5)] }, Row(75, 1, 0) with { Stats = [(24, 10), (30, 10)] },
        Row(76, 1, 0) with { Stats = [(25, 5), (26, 5), (27, 5)] }, Row(77, 1, 0) with { Stats = [(25, 10), (26, 10), (27, 10)] },
        Row(78, 1, 0) with { Stats = [(31, 10), (32, 10)] }, Row(107, 1, 0) with { Skilled = [(6, 5), (7, 5)] }, Row(116, 1, 0) with { Skilled = [(14, 5)] },
        Row(108, 1, 0) with { Stats = [(7, 2)] }, Row(109, 1, 0) with { Stats = [(7, 4)] }, Row(110, 1, 0) with { Stats = [(7, -2)] }, Row(111, 1, 0) with { Stats = [(7, -4)] },
        Row(112, 1, 0) with { Stats = [(7, 2)] }, Row(113, 1, 0) with { Stats = [(7, 4)] }, Row(114, 1, 0) with { Stats = [(7, -2)] }, Row(115, 1, 0) with { Stats = [(7, -4)] },
    ];

    internal static IReadOnlyList<ClassicPerk> Choices(string campaign) => campaign == "fallout-2" ? [.. Both, .. Second] : Both;
    private static readonly Dictionary<int, ClassicPerk> All = Both.Concat(Second).Concat(Given).ToDictionary(row => row.Id);

    internal static int Stat(IReadOnlyDictionary<int, int> perks, int stat) =>
        perks.Sum(owned => All.TryGetValue(owned.Key, out var perk) ? perk.Stats.Where(row => row.Stat == stat).Sum(row => row.Change) * owned.Value : 0);
    internal static int Skill(IReadOnlyDictionary<int, int> perks, int skill) =>
        perks.Sum(owned => All.TryGetValue(owned.Key, out var perk) ? perk.Skilled.Where(row => row.Skill == skill).Sum(row => row.Change) * owned.Value : 0);
}

internal sealed partial class ClassicPlayerSession
{
    /// <summary>Perks earned and not yet chosen: one every third level, or every fourth for the skilled.</summary>
    internal int OwedPerks => Math.Max(0, ExperienceLevel / (Choice.Character.Traits.Contains(14) ? 4 : 3) - Progress.PerksTaken);

    internal IReadOnlyList<ClassicPerk> PerkChoices()
    {
        if (OwedPerks == 0) return [];
        var skills = EffectiveSkills();
        return [.. ClassicPerks.Choices(Choice.Campaign).Where(perk => ExperienceLevel >= perk.Level && Progress.Perks.GetValueOrDefault(perk.Id) < perk.Ranks &&
            perk.Special.Select((least, stat) => Stats.Special[stat] >= least).All(met => met) && (perk.Below is not { } limit || Stats.Special[limit.Stat] < limit.Limit) &&
            perk.Skills.All(row => skills?[row.Skill] >= row.Value))];
    }

    internal bool TakePerk(int id)
    {
        if (PerkChoices().All(row => row.Id != id)) return false;
        Progress = Progress with { Perks = Merge(Progress.Perks, [(id, Progress.Perks.GetValueOrDefault(id) + 1)]), PerksTaken = Progress.PerksTaken + 1 };
        if (id == 28) Progress = Progress with { LevelHitPoints = Progress.LevelHitPoints + 4 };
        if (id == 92) GainExperience(ClassicIntPlayerProgress.Threshold(ExperienceLevel + 1) - Experience);
        Stats = CurrentStats();
        Changed?.Invoke();
        return true;
    }
}
