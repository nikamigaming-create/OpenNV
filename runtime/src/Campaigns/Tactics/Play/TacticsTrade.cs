namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Buying from and selling to somebody. The game's files say what things are worth, but not what traders make of it: that is our own.</summary>
/// <param name="money">What the trader pays with. They take the other kind too.</param>
internal sealed class TacticsTrade(TacticsPlay play, TacticsSoldier buyer, TacticsSoldier trader, TacticsGearKind money, TacticsGearKind otherMoney)
{
    private const float MostAsked = 1.5f, LeastPaid = .25f, MostPaid = .5f;
    private const float MasterPays = .75f;
    private const int GoodBarter = 100, RoundsEachTime = 10;

    private readonly float _skill = Math.Clamp(buyer.Sheet.Skill(TacticsSkill.Barter), 0, GoodBarter) / (float)GoodBarter;

    internal TacticsSoldier Trader => trader;

    /// <summary>What the buyer has to pay with.</summary>
    internal int Purse => buyer.Pack.Where(IsMoney).Sum(gear => gear.Count);

    internal IEnumerable<TacticsGear> Wares => trader.Pack.Where(gear => !IsMoney(gear));
    internal IEnumerable<TacticsGear> Offered => buyer.Pack.Where(gear => !IsMoney(gear));

    /// <summary>How many of a heap change hands at once.</summary>
    internal static int Lot(TacticsGear gear) => Math.Min(gear.Count, gear.Kind.Ammunition is null ? 1 : RoundsEachTime);

    internal int CostOf(TacticsGear gear) => Math.Max(1, (int)MathF.Ceiling(gear.Kind.Value * Lot(gear) * float.Lerp(MostAsked, 1, _skill) * (buyer.Sheet.Rank("masterTrader") > 0 ? MasterPays : 1)));

    internal int WorthOf(TacticsGear gear) => (int)(gear.Kind.Value * Lot(gear) * float.Lerp(LeastPaid, MostPaid, _skill));

    /// <summary>Says no when it is too dear or too heavy.</summary>
    internal bool Buy(TacticsGear gear)
    {
        var (cost, lot) = (CostOf(gear), Lot(gear));
        if (cost > Purse) return false;
        if (buyer.Weight + gear.Kind.Weight * lot > buyer.MostWeight)
        {
            play.Tell(new TacticsRefused(buyer.Slot, TacticsRefusal.TooHeavy));
            return false;
        }
        Pay(cost);
        buyer.Stow(Part(trader, gear, lot));
        return true;
    }

    internal void Sell(TacticsGear gear)
    {
        var (worth, lot) = (WorthOf(gear), Lot(gear));
        trader.Stow(Part(buyer, gear, lot));
        if (worth > 0) buyer.Stow(play.Bring(new(money, worth, 0, 0, null)));
    }

    private bool IsMoney(TacticsGear gear) => gear.Kind.Name == money.Name || gear.Kind.Name == otherMoney.Name;

    private void Pay(int cost)
    {
        foreach (var heap in buyer.Pack.Where(IsMoney).ToArray())
        {
            var paid = Math.Min(cost, heap.Count);
            (heap.Count, cost) = (heap.Count - paid, cost - paid);
            if (heap.Count == 0) buyer.Pack.Remove(heap);
        }
    }

    /// <summary>Takes some of a heap out of somebody's pack, or all of it.</summary>
    private TacticsGear Part(TacticsSoldier owner, TacticsGear gear, int count)
    {
        if (count == gear.Count)
        {
            owner.Pack.Remove(gear);
            return gear;
        }
        gear.Count -= count;
        return play.Bring(TacticsLuggage.Of(gear) with { Count = count });
    }
}
