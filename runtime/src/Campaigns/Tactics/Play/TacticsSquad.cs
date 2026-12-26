using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What the player commands: whom they have chosen, and the orders they give them. Every view of the game gives its orders here.</summary>
internal sealed class TacticsSquad(TacticsPlay play)
{
    internal const int Groups = 5;
    // How far apart those who are sent to one spot stand there, in units.
    private const float Apart = 4;

    private readonly HashSet<int> _chosen = [];
    private readonly int[]?[] _groups = new int[]?[Groups];

    /// <summary>All members in the order of their entities. Their places in the squad bar follow it.</summary>
    internal IReadOnlyList<TacticsSoldier> Members => [.. play.Squad.Where(soldier => !soldier.IsAway).OrderBy(soldier => soldier.Slot)];

    internal IReadOnlyList<TacticsSoldier> Chosen => [.. Members.Where(soldier => soldier.IsHere && _chosen.Contains(soldier.Slot))];

    /// <summary>Those of the chosen who may act now. In a fight by turns the others wait for theirs, and say so.</summary>
    private TacticsSoldier[] Ready
    {
        get
        {
            var ready = Chosen.Where(play.Turns.MayAct).ToArray();
            if (ready.Length == 0 && Chosen is [var first, ..]) play.Tell(new TacticsRefused(first.Slot, TacticsRefusal.NotNow));
            return ready;
        }
    }

    internal bool IsChosen(TacticsSoldier soldier) => _chosen.Contains(soldier.Slot);

    /// <param name="more">Whether those who are chosen already stay so. Then somebody chosen twice is let go.</param>
    internal void Choose(IEnumerable<TacticsSoldier> soldiers, bool more = false)
    {
        if (!more) _chosen.Clear();
        foreach (var soldier in soldiers.Where(soldier => soldier.IsHere && soldier.Sheet.Player == TacticsPlay.Human))
            if (!_chosen.Add(soldier.Slot) && more) _chosen.Remove(soldier.Slot);
    }

    internal TacticsSavedChoice Save() => new([.. _chosen], [.. _groups]);

    internal void Restore(TacticsSavedChoice saved)
    {
        _chosen.Clear();
        _chosen.UnionWith(saved.Chosen);
        for (var number = 0; number < Groups; number++) _groups[number] = saved.Groups[number];
    }

    internal void KeepGroup(int number) => _groups[number] = [.. _chosen];

    internal void ChooseGroup(int number)
    {
        if (_groups[number] is { } group) Choose(Members.Where(soldier => group.Contains(soldier.Slot)));
    }

    /// <summary>Sends everybody chosen to a place. They stand beside each other there.</summary>
    internal void MoveTo(TacticsSpot target, bool runs)
    {
        var number = 0;
        foreach (var soldier in Ready) play.Legs.Send(soldier, target + Beside(number++), Apart * 2, runs);
    }

    /// <summary>The first goes to the spot itself, the others around it.</summary>
    private static TacticsSpot Beside(int number)
    {
        if (number == 0) return default;
        var turn = MathF.Tau * (number - 1) / Groups;
        return new(MathF.Round(MathF.Cos(turn) * Apart), 0, MathF.Round(MathF.Sin(turn) * Apart));
    }

    internal void Attack(TacticsSoldier target, TacticsBodyPart part = TacticsBodyPart.Torso, bool again = false) => Order(new TacticsAttack(target.Slot, part, again));

    /// <summary>Leads somebody by hand. They finish climbing or walking somewhere first, and drop whatever else they do as soon as they are to go.</summary>
    internal void Steer(TacticsSoldier soldier, TacticsSpot way, TacticsSpot ahead, bool runs)
    {
        if (!soldier.IsHere || !play.Turns.MayAct(soldier) || soldier.Task is TacticsWalk || soldier.Task is not (null or TacticsSteer) && way.Flat == 0) return;
        if (runs && way.Flat > 0 && play.Board.TryStand(soldier.Foothold.X, soldier.Foothold.Z, soldier.Foothold.Y, soldier.BearingFor(TacticsStance.Stand).Height, out _)) soldier.GetUpToRun();
        soldier.Task = new TacticsSteer(way, ahead, runs);
    }

    /// <summary>The player no longer leads them by hand.</summary>
    internal void LetGo(TacticsSoldier soldier)
    {
        if (soldier.Task is TacticsSteer) (soldier.Task, soldier.IsMoving) = (null, false);
    }

    /// <summary>What a simple touch means: speak to a friend, attack an enemy, open a door, look into a chest or a body, throw a switch.</summary>
    internal void Touch(int slot)
    {
        if (play.Soldier(slot) is { } other)
        {
            if (other.IsDead) OrderNearest(new TacticsSearch(slot));
            else if (Chosen.Any(soldier => play.AreEnemies(soldier, other))) Attack(other);
            else if (other.Sheet.Player == TacticsPlay.Human) Choose([other]);
            else OrderNearest(new TacticsTalk(slot));
        }
        else if (play.Gate(slot) is not null) OrderNearest(new TacticsUseGate(slot));
        else if (play.Store(slot) is not null) OrderNearest(new TacticsSearch(slot));
        else if (play.Thing(slot) is { Lever: not null }) OrderNearest(new TacticsThrowSwitch(slot));
    }

    internal void UseSkill(TacticsSkill skill, int slot) => OrderNearest(new TacticsUseSkill(skill, slot));

    internal void Follow(TacticsSoldier leader)
    {
        foreach (var soldier in Chosen.Where(soldier => soldier != leader)) soldier.TakeUp(new TacticsFollow(leader.Slot));
    }

    /// <summary>All others go wherever this one goes.</summary>
    internal void LeadBy(TacticsSoldier leader)
    {
        foreach (var soldier in Members.Where(soldier => soldier.IsHere && soldier != leader)) soldier.TakeUp(new TacticsFollow(leader.Slot));
    }

    /// <summary>Lets go of whoever is chosen and takes the member after them.</summary>
    internal void ChooseNext()
    {
        var here = Members.Where(soldier => soldier.IsHere).ToList();
        if (here.Count > 0) Choose([here[(here.FindLastIndex(IsChosen) + 1) % here.Count]]);
    }

    /// <summary>Goes on to the next way of using a weapon, such as from single shots to bursts.</summary>
    internal void NextMode()
    {
        foreach (var soldier in Chosen)
            if (soldier.Weapon is { Kind.Weapon.Modes.Count: > 0 and var count } weapon) weapon.Mode = (weapon.Mode + 1) % count;
    }

    internal void SwapHands()
    {
        foreach (var soldier in Chosen) soldier.ActiveHand = 1 - soldier.ActiveHand;
    }

    internal void Stop() => Order(null);

    internal void Reload()
    {
        foreach (var soldier in Ready) play.Fight.Reload(soldier);
    }

    internal void Take(TacticsStance stance)
    {
        foreach (var soldier in Ready) TakeStance(soldier, stance);
    }

    private void TakeStance(TacticsSoldier soldier, TacticsStance stance)
    {
        if (!play.Board.TryStand(soldier.Foothold.X, soldier.Foothold.Z, soldier.Foothold.Y, soldier.BearingFor(stance).Height, out _))
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.WrongStance));
            return;
        }
        if (soldier.Stance == stance || !play.Turns.TryPay(soldier, TacticsTurns.StancePoints / (1f + soldier.Sheet.Rank("flexible")))) return;
        soldier.Stance = stance;
        // Their way may lead where they fit no longer, or only now.
        if (soldier.Task is TacticsWalk walk) play.Legs.Send(soldier, walk.Target, Apart * 2, walk.Runs && stance == TacticsStance.Stand, walk.After);
    }

    internal void Sneak(bool sneaks)
    {
        foreach (var soldier in Chosen)
        {
            soldier.Sneaking = sneaks;
            if (sneaks && soldier.Task is TacticsWalk { Runs: true } walk && soldier.Sheet.Rank("silentRunning") == 0) soldier.Task = walk with { Runs = false };
        }
    }

    internal void Watch(TacticsSentry sentry)
    {
        foreach (var soldier in Chosen) soldier.Sentry = sentry;
    }

    /// <summary>Whoever keeps watch only shoots when a hit is at least this likely.</summary>
    internal void Require(int leastChance)
    {
        foreach (var soldier in Chosen) soldier.LeastChance = leastChance;
    }

    /// <summary>In a fight by turns: they save their points for an enemy who comes into sight.</summary>
    internal void Overwatch()
    {
        foreach (var soldier in Ready) play.Turns.Watch(soldier);
    }

    /// <summary>One order for everybody chosen.</summary>
    private void Order(TacticsTask? task)
    {
        foreach (var soldier in Ready) soldier.TakeUp(task);
    }

    /// <summary>One pair of hands is enough for a door. The nearest goes.</summary>
    private void OrderNearest(TacticsTask task)
    {
        if (play.Handwork.SpotOf(task) is { } spot && Ready.MinBy(soldier => soldier.Spot.MetresTo(spot)) is { } soldier) soldier.TakeUp(task);
    }
}
