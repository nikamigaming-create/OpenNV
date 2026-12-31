using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Does what triggers want done.</summary>
internal sealed class TacticsDeeds(TacticsPlay play, TacticsConditions conditions)
{
    private const int Priorities = 5;

    /// <summary>Does it, and says what the next action has to wait for, if anything.</summary>
    internal TacticsPauseOf? Do(TacticsAction action)
    {
        if (action is TacticsAction.Wait wait) return action.Blocks ? new(play.Seconds + (wait.Seconds ?? 0), null) : null;
        if (Window(action) is { } window)
        {
            var number = play.Story.Open(window);
            return action.Blocks ? new(0, number) : null;
        }
        if (!Tell(action) && !Change(action) && !Order(action)) play.Story.Unsupported.Add($"the action {action.GetType().Name}");
        return null;
    }

    private TacticsWindow? Window(TacticsAction action)
    {
        switch (action)
        {
            case TacticsAction.ShowText { Text: { } text }: return new(TacticsWindowKind.Text, [text], null, []);
            case TacticsAction.ShowDebriefing: return new(TacticsWindowKind.Debriefing, [.. play.Story.Debriefing.Values], null, []);
            case TacticsAction.PlayFilm film: return new(TacticsWindowKind.Film, film.Files, null, []);
            case TacticsAction.Say { Speech: { } speech } say: return play.Tagged(say.Tag ?? "").FirstOrDefault() is { } speaker ? play.Speak(speaker, speech) : null;
            default: return null;
        }
    }

    /// <summary>What becomes part of the story.</summary>
    private bool Tell(TacticsAction action)
    {
        var story = play.Story;
        switch (action)
        {
            case TacticsAction.AddObjective { Text: { } text } add:
                story.Objectives.Add(new(text));
                if (add.WithWindow == true) story.Open(new(TacticsWindowKind.Text, [text], null, []));
                break;
            case TacticsAction.CompleteObjective done:
                foreach (var objective in story.Objectives.Where(objective => objective.Text == done.Text)) objective.Done = true;
                break;
            case TacticsAction.AddToDebriefing { Text: { } text } line: story.Debriefing[line.Position ?? 0] = text; break;
            case TacticsAction.SetDeathText death: story.DeathText = death.Text; break;
            case TacticsAction.EndMission end: story.End = end.To ?? "World Map"; break;
            case TacticsAction.SetVariable variable: (variable.InCampaign ? story.CampaignVariables : story.Variables)[variable.Variable ?? ""] = variable.Value ?? ""; break;
            case TacticsAction.SetTimer timer: Set(timer); break;
            case TacticsAction.StopTimer stop: Timer(stop.Timer).Runs = stop.Stop == false; break;
            case TacticsAction.ShowTimer show: Timer(show.Timer).Shown = show.Show ?? false; break;
            case TacticsAction.AddExperience gain: play.Growth.Learn(gain.Points ?? 0); break;
            case TacticsAction.AddReputation gain: story.Reputation += gain.Points ?? 0; break;
            case TacticsAction.GoToMission go: story.ForCampaign.Add(new(TacticsNewsKind.Go, go.Mission ?? "")); break;
            case TacticsAction.CompleteMission complete: story.ForCampaign.Add(new(TacticsNewsKind.Complete, complete.Mission ?? "")); break;
            case TacticsAction.OpenMission open: story.ForCampaign.Add(new(TacticsNewsKind.Open, open.Mission ?? "")); break;
            case TacticsAction.SetMissionState state: story.ForCampaign.Add(new(TacticsNewsKind.State, state.Mission ?? "", state.State ?? "")); break;
            case TacticsAction.EnableForce force: story.ForCampaign.Add(new(TacticsNewsKind.Force, force.Force ?? "", force.Enabled == true ? "on" : "")); break;
            case TacticsAction.AddSupplies supplies: story.ForCampaign.Add(new(TacticsNewsKind.Supplies, supplies.Tag ?? "")); break;
            case TacticsAction.AddOffers offers: story.ForCampaign.Add(new(TacticsNewsKind.Offers, offers.Tag ?? "")); break;
            // Speech that floats has already been said.
            case TacticsAction.Say: break;
            default: return false;
        }
        return true;
    }

    private TacticsTimer Timer(string? name)
    {
        if (!play.Story.Timers.TryGetValue(name ?? "", out var timer)) play.Story.Timers[name ?? ""] = timer = new();
        return timer;
    }

    private void Set(TacticsAction.SetTimer set)
    {
        var timer = Timer(set.Timer);
        var change = set.Change ?? default;
        var seconds = play.Dice.Roll(change.Least, Math.Max(change.Least, change.Most));
        timer.Seconds = change.Reckoning switch
        {
            TacticsReckoning.Add => timer.Seconds + seconds,
            TacticsReckoning.Subtract => timer.Seconds - seconds,
            _ => seconds,
        };
        (timer.Down, timer.Runs) = (set.Down ?? true, true);
    }

    /// <summary>What changes in people and things.</summary>
    private bool Change(TacticsAction action)
    {
        switch (action)
        {
            case TacticsAction.SetThing thing: return play.Set(thing.Tag ?? "", thing.On ?? true);
            case TacticsAction.LockDoor door:
                foreach (var gate in play.Board.Gates.Where(gate => gate.Tag.Equals(door.Tag, StringComparison.OrdinalIgnoreCase))) gate.IsLocked = door.Locked ?? true;
                foreach (var store in play.Stores.Where(store => store.Tag.Equals(door.Tag, StringComparison.OrdinalIgnoreCase))) store.IsLocked = door.Locked ?? true;
                break;
            case TacticsAction.OpenExits exits: play.Story.ExitsOpen = exits.Open ?? false; break;
            case TacticsAction.SetSpeech speech:
                foreach (var soldier in play.Tagged(speech.Tag ?? ""))
                    if (speech.InPassing) soldier.SaysInPassing = speech.Speech;
                    else soldier.SaysWhenAsked = speech.Speech;
                break;
            case TacticsAction.GiveItem gift: return Give(gift);
            case TacticsAction.Kill kill:
                if (string.IsNullOrEmpty(kill.Tag)) return false;
                foreach (var soldier in play.Tagged(kill.Tag).ToArray()) play.Fight.Hurt(soldier, soldier.HitPoints, null);
                foreach (var fixture in play.Durable(kill.Tag)) fixture.Destroyed = true;
                return play.Set(kill.Tag, false) || play.Tagged(kill.Tag).Any() || play.Durable(kill.Tag).Any();
            case TacticsAction.KillInZone { Zone: { } name } zone when play.Zone(name) is { } area:
                foreach (var soldier in play.Soldiers.Where(soldier => soldier.IsHere && area.Contains(soldier.Spot) != (zone.Outside ?? false)).ToArray()) play.Fight.Hurt(soldier, soldier.HitPoints, null);
                break;
            case TacticsAction.CenterView { Tag: { } tag }: play.Tell(new TacticsLookHere(tag)); break;
            case TacticsAction.PlaySound { File: { } file } sound: play.Tell(new TacticsSounded(file, sound.AtTag ?? "")); break;
            default: return false;
        }
        return true;
    }

    private bool Give(TacticsAction.GiveItem gift)
    {
        foreach (var giver in play.Tagged(gift.From ?? ""))
            if (giver.Pack.Find(item => item.Kind.Tag.Equals(gift.ItemTag, StringComparison.OrdinalIgnoreCase)) is { } item && play.Squad.Where(soldier => soldier.IsHere).MinBy(soldier => soldier.Spot.MetresTo(giver.Spot)) is { } taker)
            {
                giver.Pack.Remove(item);
                taker.Pack.Add(item);
                return true;
            }
        return false;
    }

    /// <summary>What people of the computer do from now on, and what they think of others.</summary>
    private bool Order(TacticsAction action)
    {
        switch (action)
        {
            case TacticsAction.Deactivate away: foreach (var soldier in conditions.Of(away.Player)) soldier.IsAway = true; break;
            case TacticsAction.StandStill still: Move(still.Player, TacticsMovement.Stay, ""); break;
            case TacticsAction.FollowWaypoints follow: Move(follow.Player, TacticsMovement.Waypoints, follow.First ?? ""); break;
            case TacticsAction.SetPriority { Player.Player: var player } set:
                var command = play.CommandOf(player);
                if (set.Priority == TacticsPriority.Aggression) command.Aggression = set.Level ?? Priorities;
                if (set.Priority == TacticsPriority.Movement) command.MovePriority = set.Level ?? Priorities;
                break;
            case TacticsAction.SetVictim { Player.Player: var hunter } hunt:
                play.CommandOf(hunter).Victim = new(hunt.Victim?.Player, hunt.VictimTag ?? "");
                break;
            case TacticsAction.SetFeeling feeling: return play.Feelings.Set(feeling.Team ?? "", feeling.Towards ?? "", feeling.Feeling ?? 0);
            case TacticsAction.ChangeTeam { Player.Player: var player } change: return play.Feelings.Move(player, change.Team ?? "");
            default: return false;
        }
        return true;
    }

    private void Move(TacticsSideOf? side, TacticsMovement movement, string target)
    {
        foreach (var player in conditions.Of(side).GroupBy(soldier => soldier.Sheet.Player))
        {
            var command = play.CommandOf(player.Key);
            (command.Movement, command.Target) = (movement, target);
            foreach (var soldier in player) (soldier.IsAway, soldier.Post, soldier.WayEnds, soldier.PauseEnds) = (false, null, false, null);
        }
    }
}
