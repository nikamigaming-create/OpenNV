namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>Counts what nobody has understood, so that it is named and not lost.</summary>
internal sealed class TacticsUnknowns
{
    private readonly SortedDictionary<string, int> _counts = new(StringComparer.Ordinal);

    internal IReadOnlyDictionary<string, int> Counts => _counts;

    internal void Add(string owner, IEnumerable<string> notUnderstood)
    {
        foreach (var name in notUnderstood) AddOne(owner.Length > 0 ? $"{owner}: {name}" : name);
    }

    internal void Add(TacticsActor actor)
    {
        Add(actor.Placed.Kind, actor.Placed.NotUnderstood);
        TacticsItem?[] held = [actor.Hands.First, actor.Hands.Second, actor.Hands.Armour, .. actor.Fists];
        foreach (var item in held) if (item is not null) Add(item);
        foreach (var carried in actor.Things) Add(carried.Item);
        if (actor.Mind?.Orders is { } orders) Add(orders.Placed.Kind, orders.Placed.NotUnderstood);
    }

    internal void Add(TacticsItem item)
    {
        Add(item.Placed.Kind, item.Placed.NotUnderstood);
        if (item.Use is TacticsWeapon { Loaded: { } loaded }) Add(loaded);
    }

    internal void Add(TacticsFixture fixture)
    {
        Add(fixture.Placed.Kind, fixture.Placed.NotUnderstood);
        if (fixture.Part is TacticsUnknownPart) AddOne($"{fixture.Placed.Kind}: the whole kind");
        IReadOnlyList<TacticsCarried> things = fixture.Part switch
        {
            TacticsContainer container => container.Things,
            TacticsVehicle vehicle => vehicle.Things,
            _ => [],
        };
        foreach (var carried in things) Add(carried.Item);
        if (fixture.Part is TacticsVehicle { Weapon: { } weapon }) Add(weapon);
    }

    internal void Add(TacticsRule rule)
    {
        foreach (var condition in rule.Conditions)
        {
            Add(condition.GetType().Name, condition.NotUnderstood);
            if (condition is TacticsCondition.Unknown unknown) AddOne($"condition {unknown.Name}");
        }
        foreach (var action in rule.Actions)
        {
            Add(action.GetType().Name, action.NotUnderstood);
            if (action is TacticsAction.Unknown unknown) AddOne($"action {unknown.Name}");
        }
    }

    private void AddOne(string name) => _counts[name] = _counts.GetValueOrDefault(name) + 1;
}
