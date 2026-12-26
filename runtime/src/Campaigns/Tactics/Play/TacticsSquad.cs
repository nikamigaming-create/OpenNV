using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What the player commands: whom they have chosen, and the orders they give them. Every view of the game gives its orders here.</summary>
internal sealed class TacticsSquad(TacticsPlay play)
{
    internal const int Groups = 5;
    // How far apart those who are sent to one spot stand there, in units.
    private const float Apart = 4;

    private readonly HashSet<int> _chosen = [];
    private readonly int[][] _groups = new int[Groups][];

    /// <summary>All members in the order of their entities. Their places in the squad bar follow it.</summary>
    internal IReadOnlyList<TacticsSoldier> Members => [.. play.Squad.Where(soldier => !soldier.IsAway).OrderBy(soldier => soldier.Slot)];

    internal IReadOnlyList<TacticsSoldier> Chosen => [.. Members.Where(soldier => soldier.IsHere && _chosen.Contains(soldier.Slot))];

    internal bool IsChosen(TacticsSoldier soldier) => _chosen.Contains(soldier.Slot);

    /// <param name="more">Whether those who are chosen already stay so. Then somebody chosen twice is let go.</param>
    internal void Choose(IEnumerable<TacticsSoldier> soldiers, bool more = false)
    {
        if (!more) _chosen.Clear();
        foreach (var soldier in soldiers.Where(soldier => soldier.IsHere && soldier.Sheet.Player == TacticsPlay.Human))
            if (!_chosen.Add(soldier.Slot) && more) _chosen.Remove(soldier.Slot);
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
        foreach (var soldier in Chosen) play.Legs.Send(soldier, target + Beside(number++), Apart * 2, runs);
    }

    /// <summary>The first goes to the spot itself, the others around it.</summary>
    private static TacticsSpot Beside(int number)
    {
        if (number == 0) return default;
        var turn = MathF.Tau * (number - 1) / Groups;
        return new(MathF.Round(MathF.Cos(turn) * Apart), 0, MathF.Round(MathF.Sin(turn) * Apart));
    }

    internal void Attack(TacticsSoldier target, TacticsBodyPart part = TacticsBodyPart.Torso, bool again = false) => Order(new TacticsAttack(target.Slot, part, again));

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
        foreach (var soldier in Chosen.Where(soldier => soldier != leader)) Give(soldier, new TacticsFollow(leader.Slot));
    }

    internal void Stop() => Order(null);

    internal void Reload()
    {
        foreach (var soldier in Chosen) play.Fight.Reload(soldier);
    }

    internal void Take(TacticsStance stance)
    {
        foreach (var soldier in Chosen) TakeStance(soldier, stance);
    }

    private void TakeStance(TacticsSoldier soldier, TacticsStance stance)
    {
        if (!play.Board.TryStand(soldier.Foothold.X, soldier.Foothold.Z, soldier.Foothold.Y, TacticsBearing.Of(stance).Height, out _))
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.WrongStance));
            return;
        }
        soldier.Stance = stance;
        // Their way may lead where they fit no longer, or only now.
        if (soldier.Task is TacticsWalk walk) play.Legs.Send(soldier, walk.Target, Apart * 2, walk.Runs && stance == TacticsStance.Stand, walk.After);
    }

    internal void Sneak(bool sneaks)
    {
        foreach (var soldier in Chosen)
        {
            soldier.Sneaking = sneaks;
            if (sneaks && soldier.Task is TacticsWalk { Runs: true } walk) soldier.Task = walk with { Runs = false };
        }
    }

    internal void Watch(TacticsSentry sentry, int leastChance)
    {
        foreach (var soldier in Chosen) (soldier.Sentry, soldier.LeastChance) = (sentry, leastChance);
    }

    /// <summary>One order for everybody chosen.</summary>
    private void Order(TacticsTask? task)
    {
        foreach (var soldier in Chosen) Give(soldier, task);
    }

    /// <summary>One pair of hands is enough for a door. The nearest goes.</summary>
    private void OrderNearest(TacticsTask task)
    {
        if (play.Handwork.SpotOf(task) is { } spot && Chosen.MinBy(soldier => soldier.Spot.MetresTo(spot)) is { } soldier) Give(soldier, task);
    }

    private static void Give(TacticsSoldier soldier, TacticsTask? task)
    {
        soldier.IsMoving = false;
        soldier.Spot = soldier.Foothold.Spot;
        soldier.Task = task;
    }
}
