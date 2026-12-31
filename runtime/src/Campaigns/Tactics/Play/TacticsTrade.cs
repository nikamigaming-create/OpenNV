namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>
/// Barter with somebody: what each side gives lies on a table until both agree. The game's files say what things are worth, but not what traders make of it: that is our own.
/// </summary>
/// <param name="money">What counts for as much as is written on it: the money of the wasteland and that of the Brotherhood.</param>
internal sealed class TacticsTrade(TacticsPlay play, TacticsSoldier buyer, TacticsSoldier trader, params TacticsGearKind[] money)
{
    private const float MostAsked = 1.5f, LeastPaid = .25f, MostPaid = .5f;
    private const float MasterPays = .75f;
    private const int GoodBarter = 100;

    private readonly float _skill = Math.Clamp(buyer.Sheet.Skill(TacticsSkill.Barter), 0, GoodBarter) / (float)GoodBarter;
    private readonly List<TacticsGear> _given = [], _wanted = [];

    internal TacticsSoldier Buyer => buyer;
    internal TacticsSoldier Trader => trader;

    /// <summary>What each side lays on the table. It belongs to its owner until they agree.</summary>
    internal IReadOnlyList<TacticsGear> Given => _given;
    internal IReadOnlyList<TacticsGear> Wanted => _wanted;

    internal TacticsShelf GivenShelf => new TacticsHeapShelf(_given) { Owner = buyer };
    internal TacticsShelf WantedShelf => new TacticsHeapShelf(_wanted) { Owner = trader };

    /// <summary>What the trader makes of what they are offered.</summary>
    internal int Worth => _given.Sum(gear => IsMoney(gear) ? gear.Count : (int)(gear.Kind.Value * gear.Count * float.Lerp(LeastPaid, MostPaid, _skill)));

    /// <summary>What the trader asks for what is wanted of them.</summary>
    internal int Price => _wanted.Sum(gear => IsMoney(gear) ? gear.Count : Math.Max(1, (int)MathF.Ceiling(gear.Kind.Value * gear.Count * Asked)));

    /// <summary>Changes the things on the table over if the trader agrees. Says no when they do not, or when it is too much to carry.</summary>
    internal bool Offer()
    {
        if (Worth < Price) return false;
        if (buyer.Weight + _wanted.Sum(gear => gear.Weight) > buyer.MostWeight)
        {
            play.Tell(new TacticsRefused(buyer.Slot, TacticsRefusal.TooHeavy));
            return false;
        }
        Hand(_given, trader);
        Hand(_wanted, buyer);
        return true;
    }

    /// <summary>Everybody takes back what is theirs.</summary>
    internal void Clear()
    {
        Hand(_given, buyer);
        Hand(_wanted, trader);
    }

    /// <summary>How many times its value a thing costs.</summary>
    private float Asked => float.Lerp(MostAsked, 1, _skill) * (buyer.Sheet.Rank("masterTrader") > 0 ? MasterPays : 1);

    private static void Hand(List<TacticsGear> things, TacticsSoldier owner)
    {
        foreach (var gear in things) owner.Stow(gear);
        things.Clear();
    }

    private bool IsMoney(TacticsGear gear) => money.Any(kind => kind.Name == gear.Kind.Name);
}
