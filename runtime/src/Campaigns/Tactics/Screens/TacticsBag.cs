using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>What somebody carries, and beside it what lies in a chest or on a body.</summary>
/// <param name="other">The chest or the body they look into. Null when they only look at their own things.</param>
internal sealed partial class TacticsBag(TacticsPlay play, TacticsSoldier soldier, int? other, Func<string, string> nameOf, Action close) : TacticsColumns(nameOf, close)
{
    /// <summary>What the chest or the body holds that is looked into.</summary>
    private List<TacticsGear>? Theirs => other is not { } slot ? null : play.Store(slot)?.Items ?? play.Soldier(slot)?.Pack;

    protected override void Fill()
    {
        var own = Column($"{NameOf(soldier.Sheet)}   {soldier.Weight:0} of {soldier.MostWeight:0} lb");
        foreach (var (worn, place) in new[] { (soldier.Hands[0], "first hand"), (soldier.Hands[1], "second hand"), (soldier.Armour, "worn") })
            if (worn is not null) own.AddChild(TacticsMakeshift.Line($"{Told(worn)}  ({place})", 16, TacticsMakeshift.Good));
        foreach (var gear in soldier.Pack) own.AddChild(Row(Told(gear), [.. Uses(gear)]));
        if (other is not { } slot) return;
        var theirs = Column(play.Soldier(slot) is { } body ? NameOf(body.Sheet) : "In here");
        foreach (var gear in Theirs ?? []) theirs.AddChild(Row(Told(gear), ("Take", () => play.Handwork.Take(soldier, Theirs!, gear))));
        theirs.AddChild(TacticsMakeshift.Key("Take all", () => Do(TakeAll)));
    }

    private IEnumerable<(string, Action)> Uses(TacticsGear gear)
    {
        if (gear.Kind.Weapon is not null) yield return ("Hold", () => TacticsHandwork.Equip(soldier, gear));
        if (gear.Kind.Armour is not null) yield return ("Wear", () => TacticsHandwork.Equip(soldier, gear));
        if (gear.Kind.Remedy is not null) yield return ("Use", () => play.Handwork.Swallow(soldier, gear));
        if (Theirs is { } theirs) yield return ("Put in", () => Give(theirs, gear));
        else yield return ("Drop", () => play.Drop(soldier, gear));
    }

    private void Give(List<TacticsGear> to, TacticsGear gear)
    {
        soldier.Pack.Remove(gear);
        to.Add(gear);
    }

    private void TakeAll()
    {
        foreach (var gear in Theirs!.ToArray())
            if (!play.Handwork.Take(soldier, Theirs!, gear)) return;
    }
}
