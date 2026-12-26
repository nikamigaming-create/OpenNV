using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The squad, and beside it who waits in the bunker to be taken along.</summary>
internal sealed partial class TacticsRoster(TacticsPlay play, TacticsJourney journey, Func<string, string> nameOf, Action close) : TacticsColumns(nameOf, close)
{
    private static readonly TacticsSkill[] Telling = [TacticsSkill.SmallGuns, TacticsSkill.BigGuns, TacticsSkill.MeleeWeapons, TacticsSkill.FirstAid, TacticsSkill.Lockpick, TacticsSkill.Sneak];

    protected override void Fill()
    {
        var squad = play.Squad.Where(soldier => soldier.IsHere).OrderBy(soldier => soldier.Slot).ToList();
        var own = Column($"The squad   {squad.Count + journey.Newcomers.Count} of {TacticsJourney.MostInSquad}");
        foreach (var member in squad) own.AddChild(Row(Who(member.Sheet, member.HitPoints), ("Leave here", () => journey.Leave(play, member))));
        foreach (var newcomer in journey.Newcomers) own.AddChild(Row($"{Who(newcomer.Sheet, newcomer.HitPoints)}, comes along", ("Send back", () => journey.Refuse(newcomer))));
        var others = Column("Waiting here");
        foreach (var recruit in journey.Recruits(play))
        {
            others.AddChild(journey.HasRoom(play) ? Row(Who(recruit.Sheet, recruit.HitPoints), ("Take along", () => journey.Enlist(recruit))) : Row(Who(recruit.Sheet, recruit.HitPoints)));
            others.AddChild(TacticsMakeshift.Line(Skills(recruit.Sheet), 13, TacticsMakeshift.Pale));
        }
    }

    private string Who(TacticsSheet sheet, int hitPoints) => $"{NameOf(sheet)}   {hitPoints} of {sheet.MostHitPoints}";

    /// <summary>What somebody does best.</summary>
    private static string Skills(TacticsSheet sheet) => string.Join("   ", Telling.OrderByDescending(sheet.Skill).Take(3).Select(skill => $"{skill} {sheet.Skill(skill)} %"));
}
