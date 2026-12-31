using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>
/// Something that has to be so before a trigger goes off. Where a value is missing, the editor's first choice was left standing.
/// </summary>
internal abstract record TacticsCondition
{
    /// <summary>The values that are written for it and that nobody reads yet.</summary>
    internal IReadOnlyList<string> NotUnderstood { get; init; } = [];

    internal static TacticsCondition Read(TacticsStep step)
    {
        var form = new TacticsForm(step.Fields);
        var condition = Read(step.Name, form);
        return condition with { NotUnderstood = form.NotUnderstood() };
    }

    private static TacticsCondition Read(string name, TacticsForm form) => name switch
    {
        "Always" => new Always(),
        "Never" => new Never(),
        "Main Actor Alive" => new LeaderAlive(),
        "MP - Game Timed Out" => new GameTimedOut(),
        "All Alive at Exit Grid" => new AllAtExit(form.Side("Players at Exit Grid")),
        "Can See" => new Sees(form.Side("Player1"), form.Side("Player2")),
        "Gui Open" => new WindowOpen(form.Text("Gui"), form.Text("Other Unit")),
        "Object Script State" => new ThingIs(form.Text("Unit"), form.Switch("ScriptState")),
        "Quantity - Player" => new PlayerHas(form.Side("Player"), ReadCount(form)),
        "Quantity - Team" => new TeamHas(form.Text("Team"), ReadCount(form)),
        "Quantity - Unit" => new UnitHas(form.Text("Unit"), ReadCount(form)),
        "Quantity - Player Kills" => new PlayerKilled(form.Side("Player"), form.Amount("has killed"), form.Side("of Player")),
        "Skill Use Occured" => new SkillUsed(form.Text("Entity"), form.Text("used Skill"), form.Text("on Entity")),
        "Speech Occured" => new Said(form.Text("Speech Event was")),
        "Timer" => new TimerIs(form.Text("Timer"), form.Amount("is")),
        "Variable" => new VariableIs(form.Switch("Campaign") ?? false, form.Text("Variable"), form.Text("is Value")),
        _ => new Unknown(name),
    };

    private static Counted ReadCount(TacticsForm form) => new(form.Amount("has"), form.Quantity("type"), form.Text("at"), form.Switch("inLocation"));

    /// <summary>So much of something, there or anywhere.</summary>
    /// <param name="Inside">Whether it is counted inside the zone or outside of it.</param>
    internal sealed record Counted(TacticsAmount? Amount, TacticsQuantity? Of, string? Zone, bool? Inside);

    internal sealed record Always : TacticsCondition;
    internal sealed record Never : TacticsCondition;

    /// <summary>The one whom the player made at the beginning is alive.</summary>
    internal sealed record LeaderAlive : TacticsCondition;

    internal sealed record GameTimedOut : TacticsCondition;
    internal sealed record AllAtExit(TacticsSideOf? Players) : TacticsCondition;

    /// <summary>Within a hundred metres. What stands between them does not count.</summary>
    internal sealed record Sees(TacticsSideOf? Player, TacticsSideOf? Other) : TacticsCondition;

    internal sealed record WindowOpen(string? Window, string? With) : TacticsCondition;
    internal sealed record ThingIs(string? Tag, bool? On) : TacticsCondition;
    internal sealed record PlayerHas(TacticsSideOf? Player, Counted Count) : TacticsCondition;
    internal sealed record TeamHas(string? Team, Counted Count) : TacticsCondition;
    internal sealed record UnitHas(string? Tag, Counted Count) : TacticsCondition;
    internal sealed record PlayerKilled(TacticsSideOf? Player, TacticsAmount? Amount, TacticsSideOf? Of) : TacticsCondition;
    internal sealed record SkillUsed(string? Tag, string? Skill, string? On) : TacticsCondition;

    /// <summary>A line or a speech with this event was said.</summary>
    internal sealed record Said(string? Event) : TacticsCondition;

    internal sealed record TimerIs(string? Timer, TacticsAmount? Seconds) : TacticsCondition;

    /// <param name="InCampaign">The variable is kept from one mission to the next.</param>
    internal sealed record VariableIs(bool InCampaign, string? Variable, string? Value) : TacticsCondition;

    internal sealed record Unknown(string Name) : TacticsCondition;
}
