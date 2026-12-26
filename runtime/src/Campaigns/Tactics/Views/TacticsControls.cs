using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>Does what keys and buttons ask for, by the names the game itself has for it. What belongs to windows and views is passed on.</summary>
internal sealed class TacticsControls(Func<string, bool> elsewhere, Action<string> say)
{
    // The three ways of keeping watch, and how likely a hit has to be for each.
    private const int WatchChance = 33, SureChance = 66;

    private TacticsPlay _play = null!;

    /// <summary>What the next click is to be used for. Null when it means what it always does.</summary>
    internal TacticsSkill? Skill { get; private set; }

    /// <summary>Whether attacks go to the part of the body that is pointed at.</summary>
    internal bool Aims { get; private set; }

    internal void Take(TacticsPlay play) => (_play, Skill) = (play, null);

    internal void Do(IReadOnlyList<string> functions)
    {
        if (functions.Count == 0 || functions.Any(Do)) return;
        say($"{functions[0]} is not supported yet");
    }

    /// <summary>Says no when nobody knows how.</summary>
    internal bool Do(string function)
    {
        var squad = _play.Command;
        switch (function)
        {
            case "stand": squad.Take(TacticsStance.Stand); return true;
            case "crouch": squad.Take(TacticsStance.Crouch); return true;
            case "prone": squad.Take(TacticsStance.Prone); return true;
            case "stop": squad.Stop(); return true;
            case "reload": squad.Reload(); return true;
            case "sneak": squad.Sneak(!squad.Chosen.All(soldier => soldier.Sneaking)); return true;
            case "lockpick": return Use(TacticsSkill.Lockpick);
            case "firstAid": return Use(TacticsSkill.FirstAid);
            case "doctor": return Use(TacticsSkill.Doctor);
            case "toggleTargettedShot": Aims = !Aims; say(Aims ? "Aimed attacks" : "Plain attacks"); return true;
            case "cycleWeaponModes": squad.NextMode(); return true;
            case "swapHands": squad.SwapHands(); return true;
            case "characterEndTurn" when _play.Turns is { IsOn: true, Mode: TacticsFightMode.Individual }: _play.Turns.EndTurn(); return true;
            case "squadEndTurn" when _play.Turns.IsOn: _play.Turns.EndTurn(); return true;
            case "toggleTurnBased": ToggleTurns(); return true;
            case "sentryOff" or "sentryScout" or "sentryOn" or "overwatch" when _play.Turns.IsOn: squad.Overwatch(); return true;
            case "sentryOff": squad.Watch(TacticsSentry.Off, WatchChance); return true;
            case "sentryScout": squad.Watch(TacticsSentry.Defensive, SureChance); return true;
            case "sentryOn": squad.Watch(TacticsSentry.Aggressive, WatchChance); return true;
            case "selectAll": squad.Choose(squad.Members); return true;
            case "cycleMembers": squad.ChooseNext(); return true;
            case "follow":
                if (squad.Chosen is [var leader, ..]) squad.LeadBy(leader);
                return true;
            default: return Numbered(function) || elsewhere(function);
        }
    }

    private void ToggleTurns()
    {
        var turns = _play.Turns;
        if (turns.IsOn) turns.EndFight();
        else if (turns.Mode == TacticsFightMode.Continuous) say("Fights are fought without turns. The menu changes that");
        else if (!turns.Begin()) say("There is nobody to fight");
    }

    /// <summary>These end with the number of a member or a group.</summary>
    private bool Numbered(string function)
    {
        if (!char.IsAsciiDigit(function[^1])) return false;
        var (squad, number) = (_play.Command, function[^1] - '1');
        switch (function[..^1])
        {
            case "select" or "modSelect":
                if (number < squad.Members.Count) squad.Choose([squad.Members[number]], function[0] == 'm');
                return true;
            case "setGroup": squad.KeepGroup(number); return true;
            case "recallGroup": squad.ChooseGroup(number); return true;
            default: return false;
        }
    }

    private bool Use(TacticsSkill skill)
    {
        Skill = Skill == skill ? null : skill;
        return true;
    }

    /// <summary>Uses what is pointed at. A chosen skill is used on it once.</summary>
    internal void Click(TacticsPointed at, bool runs, bool more)
    {
        var squad = _play.Command;
        if (Skill is { } skill)
        {
            Skill = null;
            if (at.Target is TacticsTarget.Person or TacticsTarget.Gate or TacticsTarget.Store) squad.UseSkill(skill, at.Slot);
            return;
        }
        switch (at.Target)
        {
            case TacticsTarget.Ground: squad.MoveTo(at.Spot, runs); break;
            case TacticsTarget.Person when _play.Soldier(at.Slot) is { IsHere: true } other:
                if (other.Sheet.Player == TacticsPlay.Human) squad.Choose([other], more);
                else if (IsFoe(other)) squad.Attack(other, Aims ? at.Part : TacticsBodyPart.Torso, again: true);
                else squad.Touch(at.Slot);
                break;
            case TacticsTarget.Nothing: break;
            default: squad.Touch(at.Slot); break;
        }
    }

    internal bool IsFoe(TacticsSoldier other) => _play.Command.Chosen.Any(soldier => _play.AreEnemies(soldier, other));
}
