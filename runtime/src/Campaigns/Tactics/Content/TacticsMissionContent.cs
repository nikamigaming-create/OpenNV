using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>When all of its conditions hold, all of its actions happen one after another.</summary>
/// <param name="Period">The seconds between two looks at the conditions.</param>
/// <param name="Again">It can go off more than once.</param>
internal sealed record TacticsRule(string Name, float Period, bool Again, IReadOnlyList<TacticsCondition> Conditions, IReadOnlyList<TacticsAction> Actions);

/// <summary>Everything in a mission but its scenery, which <see cref="TacticsMission.Map"/> has.</summary>
/// <param name="File">What was read, for sides, zones, speeches, marks and sounds.</param>
/// <param name="Actors">Everybody who stands in it, with all they carry.</param>
/// <param name="Items">What lies on the ground.</param>
/// <param name="Fixtures">Doors, containers, lights, starts, waypoints and everything else that stays where it is.</param>
/// <param name="Orders">The orders of whole sides.</param>
/// <param name="NotUnderstood">What nobody can read yet, and how often it occurs.</param>
internal sealed record TacticsMissionContent(string Name, TacticsMission File, IReadOnlyList<TacticsActor> Actors, IReadOnlyList<TacticsItem> Items, IReadOnlyList<TacticsFixture> Fixtures, IReadOnlyList<TacticsOrders> Orders,
    IReadOnlyList<TacticsRule> Rules, IReadOnlyDictionary<string, int> NotUnderstood)
{
    /// <summary>These belong to somebody and are read with them.</summary>
    private static readonly HashSet<string> Belongings = new(StringComparer.Ordinal) { "Inventory", "BaseAI" };

    internal static TacticsMissionContent Read(TacticsMission mission, string name)
    {
        var others = new TacticsEntityReader(mission.Entities.ToDictionary(entity => entity.Slot));
        var actors = new List<TacticsActor>();
        var items = new List<TacticsItem>();
        var fixtures = new List<TacticsFixture>();
        var orders = new List<TacticsOrders>();
        foreach (var entity in mission.Entities.Where(entity => !Belongings.Contains(entity.Kind)))
        {
            if (entity.Kind == "Actor") actors.Add(TacticsActor.Read(entity, others));
            else if (entity.Kind == "Controller") orders.Add(TacticsOrders.Read(entity));
            else if (!TacticsItem.Kinds.Contains(entity.Kind)) fixtures.Add(TacticsFixture.Read(entity, others));
            // Everything that is carried has no place of its own.
            else if (entity.Has("frame")) items.Add(TacticsItem.Read(entity, others));
        }
        var rules = mission.Triggers.Select(ReadRule).ToArray();
        var unknown = new TacticsUnknowns();
        unknown.Add("", others.NotUnderstood);
        foreach (var actor in actors) unknown.Add(actor);
        foreach (var item in items) unknown.Add(item);
        foreach (var fixture in fixtures) unknown.Add(fixture);
        foreach (var order in orders) unknown.Add(order.Placed.Kind, order.Placed.NotUnderstood);
        foreach (var rule in rules) unknown.Add(rule);
        return new(name, mission, actors, items, fixtures, orders, rules, unknown.Counts);
    }

    private static TacticsRule ReadRule(TacticsTrigger trigger) =>
        new(trigger.Name, trigger.Period, trigger.Again, [.. trigger.Conditions.Select(TacticsCondition.Read)], [.. trigger.Actions.Select(TacticsAction.Read)]);
}
