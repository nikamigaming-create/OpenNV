namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Somewhere things lie that can be moved to somewhere else: a pack, a hand, a chest, the ground.</summary>
internal abstract class TacticsShelf
{
    /// <summary>Things only move between two that have the same owner. Nothing where that does not matter.</summary>
    internal TacticsSoldier? Owner { get; init; }

    internal abstract IReadOnlyList<TacticsGear> Things { get; }

    /// <summary>Why so many of something that still lies elsewhere cannot come here. Null when they can.</summary>
    internal virtual TacticsRefusal? WhyNot(TacticsGear gear, int count, TacticsShelf from) => Owner == from.Owner ? null : TacticsRefusal.NotNow;

    internal abstract void Put(TacticsGear gear);

    internal abstract void Remove(TacticsGear gear);
}

/// <summary>A chest, a body, or one side of a trader's table.</summary>
internal sealed class TacticsHeapShelf(List<TacticsGear> things) : TacticsShelf
{
    internal override IReadOnlyList<TacticsGear> Things => things;

    internal override void Put(TacticsGear gear)
    {
        if (things.Find(gear.IsLike) is { } heap) heap.Count += gear.Count;
        else things.Add(gear);
    }

    internal override void Remove(TacticsGear gear) => things.Remove(gear);
}

/// <summary>What somebody has in their pack.</summary>
internal sealed class TacticsPackShelf(TacticsPlay play, TacticsSoldier soldier) : TacticsShelf
{
    // As far as one member of the squad can hand something to another.
    private const float ReachMetres = 3;

    internal TacticsSoldier Soldier => soldier;

    internal override IReadOnlyList<TacticsGear> Things => soldier.Pack;

    internal override TacticsRefusal? WhyNot(TacticsGear gear, int count, TacticsShelf from)
    {
        if (base.WhyNot(gear, count, from) is { } why) return why;
        if (soldier.Carried.Contains(gear)) return null;
        if (play.Command.Members.FirstOrDefault(member => member.Carried.Contains(gear)) is { } giver && giver.Spot.MetresTo(soldier.Spot) > ReachMetres) return TacticsRefusal.TooFar;
        return soldier.Weight + gear.Kind.Weight * count > soldier.MostWeight ? TacticsRefusal.TooHeavy : null;
    }

    internal override void Put(TacticsGear gear) => soldier.Stow(gear);

    internal override void Remove(TacticsGear gear) => soldier.Pack.Remove(gear);
}

/// <summary>One of somebody's hands. A gun is loaded when it is taken, and with the rounds that are laid on it.</summary>
internal sealed class TacticsHandShelf(TacticsPlay play, TacticsSoldier soldier, int hand) : TacticsShelf
{
    internal override IReadOnlyList<TacticsGear> Things => soldier.Hands[hand] is { } held ? [held] : [];

    internal override TacticsRefusal? WhyNot(TacticsGear gear, int count, TacticsShelf from)
    {
        if (gear.Kind.Ammunition is null) return base.WhyNot(gear, count, from);
        return soldier.Pack.Contains(gear) && soldier.Hands[hand] is { } gun && TacticsFight.Takes(gun, gear) ? null : TacticsRefusal.NotNow;
    }

    internal override void Put(TacticsGear gear)
    {
        if (gear.Kind.Ammunition is not null)
        {
            // What does not fit stays in the pack.
            soldier.Pack.Add(gear);
            play.Fight.Load(soldier, soldier.Hands[hand]!, gear);
            return;
        }
        if (soldier.Hands[hand] is { } before) soldier.Stow(before);
        soldier.Hands[hand] = gear;
        play.Fight.LoadFromPack(soldier, gear);
    }

    internal override void Remove(TacticsGear gear) => soldier.Hands[hand] = null;
}

/// <summary>What somebody wears.</summary>
internal sealed class TacticsArmourShelf(TacticsSoldier soldier) : TacticsShelf
{
    internal override IReadOnlyList<TacticsGear> Things => soldier.Armour is { } worn ? [worn] : [];

    internal override TacticsRefusal? WhyNot(TacticsGear gear, int count, TacticsShelf from) => gear.Kind.Armour is null ? TacticsRefusal.NotNow : base.WhyNot(gear, count, from);

    internal override void Put(TacticsGear gear)
    {
        if (soldier.Armour is { } before) soldier.Stow(before);
        soldier.Armour = gear;
    }

    internal override void Remove(TacticsGear gear) => soldier.Armour = null;
}

/// <summary>The ground at somebody's feet.</summary>
internal sealed class TacticsGroundShelf(TacticsPlay play, TacticsSoldier soldier) : TacticsShelf
{
    internal override IReadOnlyList<TacticsGear> Things => [];

    internal override void Put(TacticsGear gear) => play.Drop(soldier, gear);

    internal override void Remove(TacticsGear gear) { }
}
