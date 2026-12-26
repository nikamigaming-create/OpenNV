namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Writes down how people and things of a mission stand, and puts them back.</summary>
/// <param name="gear">All things of the mission as it begins, by their numbers.</param>
internal sealed class TacticsKeeper(IReadOnlyDictionary<int, TacticsGear> gear)
{
    /// <param name="brought">What came into the mission later.</param>
    internal static TacticsKeeper For(TacticsPlay play, IReadOnlyDictionary<int, TacticsGearKind> brought)
    {
        var gear = play.Soldiers.SelectMany(soldier => soldier.Carried).Concat(play.Stores.SelectMany(store => store.Items)).ToDictionary(item => item.Slot);
        foreach (var (slot, kind) in brought) gear[slot] = new(slot, kind);
        return new(gear);
    }

    internal static TacticsSavedSoldier Write(TacticsSoldier soldier) => new()
    {
        Slot = soldier.Slot,
        Numbers = soldier.Sheet.Player == TacticsPlay.Human ? soldier.Sheet.Numbers : null,
        Foothold = soldier.Foothold,
        Spot = soldier.Spot,
        Ahead = soldier.Ahead,
        Home = soldier.Home,
        Stance = soldier.Stance,
        Sentry = soldier.Sentry,
        LeastChance = soldier.LeastChance,
        Sneaking = soldier.Sneaking,
        Sleeps = soldier.Sleeps,
        IsAway = soldier.IsAway,
        IsMoving = soldier.IsMoving,
        HitPoints = soldier.HitPoints,
        Injuries = soldier.Injuries,
        RecoversAt = soldier.RecoversAt,
        ActionPoints = soldier.ActionPoints,
        Task = soldier.Task,
        Pack = [.. soldier.Pack.Select(Write)],
        Hands = [.. soldier.Hands.Select(held => held is null ? null : Write(held))],
        ActiveHand = soldier.ActiveHand,
        Armour = soldier.Armour is { } worn ? Write(worn) : null,
        Kills = soldier.Kills,
        Killer = soldier.Killer,
        LastAttacker = soldier.LastAttacker,
        NextLook = soldier.NextLook,
        SaysInPassing = soldier.SaysInPassing,
        SaysWhenAsked = soldier.SaysWhenAsked,
        Post = soldier.Post,
        PauseEnds = soldier.PauseEnds,
        WayEnds = soldier.WayEnds,
    };

    internal void Restore(TacticsSoldier soldier, TacticsSavedSoldier saved)
    {
        if (saved.Numbers is { } numbers) soldier.Sheet = soldier.Sheet with { Numbers = numbers };
        (soldier.Foothold, soldier.Spot, soldier.Ahead, soldier.Home) = (saved.Foothold, saved.Spot, saved.Ahead, saved.Home);
        soldier.Before = soldier.Spot;
        (soldier.Stance, soldier.Sentry, soldier.LeastChance) = (saved.Stance, saved.Sentry, saved.LeastChance);
        (soldier.Sneaking, soldier.Sleeps, soldier.IsAway, soldier.IsMoving) = (saved.Sneaking, saved.Sleeps, saved.IsAway, saved.IsMoving);
        (soldier.HitPoints, soldier.ActionPoints, soldier.Task) = (saved.HitPoints, saved.ActionPoints, saved.Task);
        (soldier.Injuries, soldier.RecoversAt) = (saved.Injuries, saved.RecoversAt);
        soldier.Pack.Clear();
        soldier.Pack.AddRange(saved.Pack.Select(Restore));
        for (var hand = 0; hand < soldier.Hands.Length; hand++) soldier.Hands[hand] = saved.Hands[hand] is { } held ? Restore(held) : null;
        (soldier.ActiveHand, soldier.Armour) = (saved.ActiveHand, saved.Armour is { } worn ? Restore(worn) : null);
        (soldier.Kills, soldier.Killer, soldier.LastAttacker, soldier.NextLook) = (saved.Kills, saved.Killer, saved.LastAttacker, saved.NextLook);
        (soldier.SaysInPassing, soldier.SaysWhenAsked) = (saved.SaysInPassing, saved.SaysWhenAsked);
        (soldier.Post, soldier.PauseEnds, soldier.WayEnds) = (saved.Post, saved.PauseEnds, saved.WayEnds);
    }

    internal static TacticsSavedStore Write(TacticsStore store) =>
        new(store.Slot, store.Tag, store.Spot, store.Lies, store.IsLocked, store.IsOpen, store.Difficulty, [.. store.Items.Select(Write)]);

    internal TacticsStore Restore(TacticsSavedStore saved) => new(saved.Slot, saved.Tag, saved.Spot, saved.Lies)
    {
        IsLocked = saved.IsLocked,
        IsOpen = saved.IsOpen,
        Difficulty = saved.Difficulty,
        Items = [.. saved.Items.Select(Restore)],
    };

    private static TacticsSavedGear Write(TacticsGear item) => new(item.Slot, item.Count, item.Left, item.Mode, item.Loaded?.Ammunition);

    private TacticsGear Restore(TacticsSavedGear saved)
    {
        if (!gear.TryGetValue(saved.Slot, out var item)) throw new InvalidDataException($"The save has a thing {saved.Slot} that the mission does not know.");
        (item.Count, item.Left, item.Mode) = (saved.Count, saved.Left, saved.Mode);
        item.Loaded = saved.Rounds is { } rounds ? TacticsGearKind.Of(rounds) : null;
        return item;
    }
}
