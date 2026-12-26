namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Whether two groups fight each other. The first looks at the second.</summary>
internal delegate bool TacticsHates(int player, int other);

/// <summary>
/// A mission while it is played: everybody and everything in it, and what they are doing. It knows nothing of pictures or keys. Whoever
/// shows it lets time go by, passes on what the player wants, and takes away what has happened.
/// </summary>
internal sealed class TacticsPlay
{
    internal const int Human = 1;
    private const float Tick = .05f;

    private readonly Dictionary<int, TacticsSoldier> _soldiers;
    private readonly Dictionary<int, TacticsStore> _stores;
    private readonly List<TacticsHappening> _happened = [];
    private readonly TacticsLegs _legs;
    private readonly TacticsHandwork _handwork;
    private readonly TacticsFight _fight;
    private readonly TacticsMinds _minds;
    private float _owed;

    internal TacticsBoard Board { get; }
    internal TacticsPathfinder Ways { get; }
    internal TacticsSight Sight { get; }
    internal TacticsDice Dice { get; }
    internal TacticsHates Hates { get; }
    internal double Seconds { get; private set; }

    internal IReadOnlyCollection<TacticsSoldier> Soldiers => _soldiers.Values;
    internal IReadOnlyCollection<TacticsStore> Stores => _stores.Values;
    internal IEnumerable<TacticsSoldier> Squad => _soldiers.Values.Where(soldier => soldier.Sheet.Player == Human);

    internal TacticsPlay(TacticsBoard board, IEnumerable<TacticsSoldier> soldiers, IEnumerable<TacticsStore> stores, TacticsHates hates, TacticsDice dice)
    {
        (Board, Hates, Dice) = (board, hates, dice);
        (Ways, Sight) = (new(board), new(board));
        _soldiers = soldiers.ToDictionary(soldier => soldier.Slot);
        _stores = stores.ToDictionary(store => store.Slot);
        _legs = new(this);
        _fight = new(this);
        _handwork = new(this, _legs);
        _minds = new(this, _fight, _legs);
    }

    internal TacticsSoldier? Soldier(int slot) => _soldiers.GetValueOrDefault(slot);
    internal TacticsStore? Store(int slot) => _stores.GetValueOrDefault(slot);
    internal TacticsGate? Gate(int slot) => Board.Gates.FirstOrDefault(gate => gate.Slot == slot);
    internal TacticsFight Fight => _fight;
    internal TacticsLegs Legs => _legs;
    internal TacticsHandwork Handwork => _handwork;

    /// <summary>Where the switches are, by the number of their entity.</summary>
    internal IReadOnlyDictionary<int, TacticsSpot> Switches { get; init; } = new Dictionary<int, TacticsSpot>();

    internal void Tell(TacticsHappening happening) => _happened.Add(happening);

    /// <summary>What has happened since somebody last asked.</summary>
    internal IReadOnlyList<TacticsHappening> TakeHappenings()
    {
        var happened = _happened.ToArray();
        _happened.Clear();
        return happened;
    }

    internal bool AreEnemies(TacticsSoldier one, TacticsSoldier other) =>
        one.Sheet.Player != other.Sheet.Player && (Hates(one.Sheet.Player, other.Sheet.Player) || Hates(other.Sheet.Player, one.Sheet.Player));

    internal void Advance(double seconds)
    {
        for (_owed += (float)seconds; _owed >= Tick; _owed -= Tick) Step();
    }

    private void Step()
    {
        Seconds += Tick;
        foreach (var soldier in _soldiers.Values)
        {
            if (soldier.IsDead) continue;
            TacticsFight.Rest(soldier, Tick);
            switch (soldier.Task)
            {
                case TacticsWalk walk: _legs.Walk(soldier, walk, Tick); break;
                case TacticsFollow follow: _legs.Follow(soldier, follow); break;
                case TacticsAttack attack: _fight.Pursue(soldier, attack); break;
                case { } work: _handwork.Do(soldier, work); break;
            }
            _minds.Think(soldier);
        }
    }

    /// <summary>Puts down what somebody drops, where they stand.</summary>
    internal void Drop(TacticsSoldier soldier, TacticsItem item) =>
        _stores[item.Slot] = new(item.Slot, item.Kind.Tag, soldier.Spot, lies: true) { Items = [item] };

    internal void Clear(TacticsStore store)
    {
        if (store.Lies && store.Items.Count == 0) _stores.Remove(store.Slot);
    }
}
