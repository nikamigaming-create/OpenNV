using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What the squad learns, and what each of them makes of it.</summary>
internal sealed class TacticsGrowth(TacticsPlay play)
{
    private const float EachSwiftLearner = .05f;
    private const int EachTagged = 2;

    /// <summary>The squad has learned something. The manual shares it equally among all of them; what cannot be shared waits for the next time.</summary>
    internal void Learn(int points)
    {
        var story = play.Story;
        story.Experience += points;
        story.Unshared += points;
        var learners = play.Squad.Where(soldier => soldier.IsHere).ToArray();
        if (learners.Length == 0) return;
        var share = story.Unshared / learners.Length;
        story.Unshared -= share * learners.Length;
        foreach (var learner in learners) Learn(learner, (int)(share * (1 + EachSwiftLearner * learner.Sheet.Rank("swiftLearner"))));
    }

    private void Learn(TacticsSoldier soldier, int points)
    {
        var before = soldier.Sheet.Level;
        Change(soldier, ("experience", points));
        for (var level = before + 1; level <= soldier.Sheet.Level; level++) Rise(soldier, level);
    }

    private void Rise(TacticsSoldier soldier, int level)
    {
        var sheet = soldier.Sheet;
        var hitPoints = TacticsLevels.HitPointsEachLevel(sheet);
        Change(soldier, ("maxHitPoints", hitPoints), ("skillPoints", TacticsLevels.SkillPointsEachLevel(sheet)));
        soldier.HitPoints += hitPoints;
        if (TacticsLevels.LevelsEachPerk(sheet) is { } levels && level % levels == 0)
        {
            Change(soldier, ("perksToTake", 1));
            play.Story.Unsupported.Add($"the perks {string.Join(", ", TacticsPerks.NotOffered)}, which are not offered");
        }
        play.Tell(new TacticsRose(soldier.Slot, level));
    }

    /// <summary>Spends skill points on getting better at something. Says no when there are too few of them.</summary>
    internal bool Improve(TacticsSoldier soldier, TacticsSkill skill)
    {
        var (sheet, name) = (soldier.Sheet, TacticsAttributes.Skills[(int)skill]);
        var percent = sheet.Skill(skill);
        var cost = TacticsLevels.CostOfBetter(percent);
        if (sheet.SkillPoints < cost || percent >= TacticsLevels.BestSkill) return false;
        Change(soldier, ("skillPoints", -cost), (name, StepOf(sheet, name)));
        return true;
    }

    /// <summary>Gives back what the last step in a skill has cost, as long as the player is still making up their mind.</summary>
    internal void TakeBack(TacticsSoldier soldier, TacticsSkill skill)
    {
        var (sheet, name) = (soldier.Sheet, TacticsAttributes.Skills[(int)skill]);
        var step = StepOf(sheet, name);
        Change(soldier, ("skillPoints", TacticsLevels.CostOfBetter(sheet.Skill(skill) - step)), (name, -step));
    }

    private static int StepOf(TacticsSheet sheet, string skill) => sheet.Numbers.IsTagged(skill) ? EachTagged : 1;

    /// <summary>Learns something special. Says no when it is not to be had.</summary>
    internal bool Take(TacticsSoldier soldier, TacticsPerk perk)
    {
        var sheet = soldier.Sheet;
        if (sheet.PerksToTake == 0 || !perk.IsFor(sheet)) return false;
        Change(soldier, [("perksToTake", -1), (perk.Name, 1), .. perk.Gains]);
        if (perk.Name == "hereandNow") Learn(soldier, TacticsLevels.BeginningOf(sheet.Level + 1) - sheet.Learned);
        return true;
    }

    /// <summary>Takes up one more skill as one of their own.</summary>
    internal bool Tag(TacticsSoldier soldier, TacticsSkill skill)
    {
        var name = TacticsAttributes.Skills[(int)skill];
        if (soldier.Sheet.Numbers["tagsAvailable"] == 0 || soldier.Sheet.Numbers.IsTagged(name)) return false;
        Change(soldier, ("tagsAvailable", -1), ("tg" + name, 1));
        return true;
    }

    private static void Change(TacticsSoldier soldier, params ReadOnlySpan<(string Number, int More)> changes) => soldier.Sheet = soldier.Sheet with { Numbers = soldier.Sheet.Numbers.With(changes) };
}
