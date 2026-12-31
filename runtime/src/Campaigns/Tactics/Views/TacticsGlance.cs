using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Screens;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>Tells what a click on the world would do, by the mouse the game has for it, and what there is to know of whatever is pointed at.</summary>
internal sealed class TacticsGlance(TacticsSetup setup, TacticsControls controls)
{
    // From one of these shares of the health on, somebody counts as wounded, badly wounded and nearly dead. The game's own limits are not known.
    private static readonly float[] Wounds = [1, .6f, .3f];
    private const int Dead = 4;

    /// <summary>The arrows at the edges of the window, from the upper left corner on with the clock.</summary>
    internal static TacticsPointing Pushing(Vector2I edge)
    {
        Vector2I[] around = [new(-1, -1), new(0, -1), new(1, -1), new(1, 0), new(1, 1), new(0, 1), new(-1, 1), new(-1, 0)];
        return new($"scroll{Array.IndexOf(around, edge)}", AlsoOnWindows: true);
    }

    /// <param name="isAbove">Whether the squad is seen from above. At eye level the mouse is what one aims with.</param>
    internal TacticsPointing At(TacticsPlay play, TacticsPointed at, bool isAbove)
    {
        if (controls.Skill is { } skill) return new("skill", setup.Content.Texts["skill"]["name_" + Formats.Tactics.TacticsAttributes.Skills[(int)skill]] ?? "");
        return at.Target switch
        {
            TacticsTarget.Person when play.Soldier(at.Slot) is { } soldier => AtSomebody(play, soldier, at.Part, isAbove),
            TacticsTarget.Store => new("loot", play.Store(at.Slot) is { Lies: true, Items: [var thing, ..] } ? setup.NameOf(thing.Kind.Name) : ""),
            TacticsTarget.Gate or TacticsTarget.Switch => new("use"),
            _ when !isAbove => new("attack"),
            TacticsTarget.Ground when play.Command.Chosen.Count > 0 => new(Input.IsKeyPressed(Key.Ctrl) ? "run" : "move"),
            _ => TacticsPointing.Plain,
        };
    }

    private TacticsPointing AtSomebody(TacticsPlay play, TacticsSoldier soldier, TacticsBodyPart part, bool isAbove)
    {
        var told = $"{setup.NameOf(soldier.Sheet.Name)}\n{Text("misc", "healthStatus" + HealthOf(soldier))}";
        if (soldier.IsDead) return new("loot", told);
        if (soldier.Sheet.Player == TacticsPlay.Human) return new("select", told);
        if (!controls.IsFoe(soldier) || play.Command.Chosen is not [var first, ..]) return new("speech", told);
        var aims = controls.Aims || !isAbove;
        var chance = play.Fight.ChanceToHit(first, soldier, aims ? part : TacticsBodyPart.Torso);
        return new("attack", $"{told}\n{chance}%{(aims ? " " + NameOf(soldier, part) : "")}");
    }

    private static int HealthOf(TacticsSoldier soldier)
    {
        var share = (float)soldier.HitPoints / soldier.Sheet.MostHitPoints;
        return soldier.IsDead ? Dead : Wounds.Count(limit => share < limit);
    }

    /// <summary>What the game calls a part of the body of somebody's kind. Its texts count from one, in the same order.</summary>
    private string NameOf(TacticsSoldier soldier, TacticsBodyPart part)
    {
        var number = $"{(int)part + 1:00}";
        return setup.Content.Texts["combat"][$"CombatLocation{soldier.Sheet.Race}{number}"] ?? Text("combat", "CombatLocationHumanoid" + number);
    }

    private string Text(string file, string key) => setup.Content.Texts[file][key] ?? key;
}
