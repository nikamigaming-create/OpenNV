namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>
/// What it takes to rise a level, and what somebody gains by it. The game's files have no table of it, but they have some seventy people of
/// every level who can be taken on, and these numbers agree with all of them but the deathclaws, who have more hit points.
/// </summary>
internal static class TacticsLevels
{
    internal const int BestSkill = 300;
    private const int UsualSkillPoints = 5, MoreOrLess = 5, EachEducated = 2, EachLifegiver = 4;
    // Nobody in the game's files has come farther than the end of the table. That it goes on like this is our own guess, and so is the
    // number for the sixteenth level, which nobody has either.
    private const float EachBeyond = 1.25f;

    /// <summary>The experience with which the second level begins, the third, and so on.</summary>
    private static readonly int[] Beginnings =
    [
        1000, 2000, 4000, 7000, 10000, 15000, 20000, 30000, 45000, 60000, 80000, 100000, 130000, 170000, 210000,
        260000, 330000, 410000, 510000, 640000, 810000,
    ];

    internal static int Of(int experience)
    {
        var level = 1;
        while (experience >= BeginningOf(level + 1)) level++;
        return level;
    }

    /// <summary>How much somebody has to have learned for a level.</summary>
    internal static int BeginningOf(int level)
    {
        if (level < 2) return 0;
        var beyond = level - 2 - (Beginnings.Length - 1);
        return beyond <= 0 ? Beginnings[level - 2] : (int)Math.Min(Beginnings[^1] * MathF.Pow(EachBeyond, beyond), int.MaxValue / 2);
    }

    internal static int SkillPointsEachLevel(TacticsSheet sheet) =>
        UsualSkillPoints + 2 * sheet[TacticsStat.Intelligence] + EachEducated * sheet.Rank("educated") + MoreOrLess * (sheet.Rank("skilled") - sheet.Rank("gifted"));

    internal static int HitPointsEachLevel(TacticsSheet sheet) => 3 + sheet[TacticsStat.Endurance] / 2 + EachLifegiver * sheet.Rank("lifegiver");

    /// <summary>After how many levels somebody learns something special. The manual gives it for each race, and none for robots.</summary>
    internal static int? LevelsEachPerk(TacticsSheet sheet)
    {
        if (sheet.Is("Robot")) return null;
        var usual = sheet.Is("Dog") ? 2 : sheet.Is("Ghoul") || sheet.Is("Mutant") || sheet.Is("Deathclaw") ? 4 : 3;
        return usual + sheet.Rank("skilled") - sheet.Rank("fearTheReaper");
    }

    /// <summary>What it costs to get better at something, the more the better somebody is already. It is what Fallout 2 asks for.</summary>
    internal static int CostOfBetter(int percent) => percent switch
    {
        <= 100 => 1,
        <= 125 => 2,
        <= 150 => 3,
        <= 175 => 4,
        <= 200 => 5,
        _ => 6,
    };
}
