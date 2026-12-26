using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Says whether what a trigger waits for is so.</summary>
internal sealed class TacticsConditions(TacticsPlay play)
{
    // The game says that it looks this far and that walls do not matter to it.
    private const float SeesMetres = 100;

    private readonly TacticsCensus _census = new(play);

    /// <param name="since">When the trigger looked the last time, so that nothing in between is missed.</param>
    internal bool Holds(TacticsCondition condition, double since) => condition switch
    {
        TacticsCondition.Always => true,
        TacticsCondition.Never => false,
        TacticsCondition.AllAtExit all => AllAtExit(all.Players),
        TacticsCondition.Sees sees => Sees(sees),
        TacticsCondition.WindowOpen open => IsOpen(open, since),
        TacticsCondition.ThingIs thing => play.IsOn(thing.Tag ?? "") == (thing.On ?? true),
        TacticsCondition.PlayerHas player => _census.Holds(Of(player.Player), player.Count),
        TacticsCondition.TeamHas team => _census.Holds(play.Soldiers.Where(soldier => play.Feelings.IsTeam(soldier.Sheet.Player, team.Team ?? "")), team.Count),
        TacticsCondition.UnitHas unit => _census.Holds(play.Tagged(unit.Tag ?? ""), unit.Count),
        TacticsCondition.PlayerKilled killed => TacticsCensus.Fits(Of(killed.Of).Count(victim => victim.IsDead && victim.Killer is { } killer && IsOf(killed.Player, killer)), killed.Amount),
        TacticsCondition.SkillUsed used => play.Story.HasHappened(TacticsStory.SkillEvent(used.Tag ?? "", used.Skill ?? "", used.On ?? ""), since),
        TacticsCondition.Said said => play.Story.HasHappened(TacticsStory.SpeechEvent(said.Event ?? ""), since),
        TacticsCondition.TimerIs timer => play.Story.Timers.TryGetValue(timer.Timer ?? "", out var clock) && TacticsCensus.Fits(clock.Seconds, timer.Seconds),
        TacticsCondition.VariableIs variable => IsSet(variable),
        _ => Unsupported(condition),
    };

    private bool Unsupported(TacticsCondition condition)
    {
        play.Story.Unsupported.Add($"the condition {condition.GetType().Name}");
        return false;
    }

    internal IEnumerable<TacticsSoldier> Of(TacticsSideOf? side) => play.Soldiers.Where(soldier => IsOf(side, soldier.Sheet.Player));

    private bool IsOf(TacticsSideOf? side, int player)
    {
        if (side is not { } asked) return player == TacticsPlay.Human;
        return asked.Whose switch
        {
            TacticsWhose.Everybody => true,
            TacticsWhose.Player => player == asked.Player,
            TacticsWhose.Allies => play.Feelings.Of(asked.Player, player) > 0,
            TacticsWhose.Enemies => play.Feelings.Hates(asked.Player, player),
            _ => play.Feelings.Of(asked.Player, player) == 0,
        };
    }

    private bool AllAtExit(TacticsSideOf? side)
    {
        var alive = Of(side).Where(soldier => soldier.IsHere).ToArray();
        return play.Story.ExitsOpen && alive.Length > 0 && alive.All(soldier => play.Board.IsExit(soldier.Foothold));
    }

    private bool Sees(TacticsCondition.Sees sees)
    {
        var others = Of(sees.Other).Where(soldier => soldier.IsHere).ToArray();
        return Of(sees.Player).Any(one => one.IsHere && others.Any(other => one.Spot.MetresTo(other.Spot) <= SeesMetres));
    }

    /// <summary>Without a name it asks whether no screen is open.</summary>
    private bool IsOpen(TacticsCondition.WindowOpen open, double since)
    {
        if (open.Window is not { } name) return play.Story.Screen is null;
        var isOpen = play.Story.Screen is { } screen && screen.Name.Equals(name, StringComparison.OrdinalIgnoreCase) && (open.With is null || screen.With.Equals(open.With, StringComparison.OrdinalIgnoreCase));
        return isOpen || play.Story.HasHappened(TacticsStory.ScreenEvent(name, open.With ?? ""), since);
    }

    private bool IsSet(TacticsCondition.VariableIs asked)
    {
        var variables = asked.InCampaign ? play.Story.CampaignVariables : play.Story.Variables;
        return variables.TryGetValue(asked.Variable ?? "", out var value) && value.Equals(asked.Value ?? "", StringComparison.OrdinalIgnoreCase);
    }
}
