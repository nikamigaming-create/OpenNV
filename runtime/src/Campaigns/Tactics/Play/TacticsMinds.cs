namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What people do when nobody orders them about: they notice enemies, warn, shoot back, close in or stay where they are.</summary>
internal sealed class TacticsMinds(TacticsPlay play, TacticsFight fight, TacticsLegs legs)
{
    // How often somebody looks around, in seconds.
    private const double LookEvery = .5;
    // Who closes in on somebody comes at least this near before they look again.
    private const float CloseIn = 6;

    private readonly HashSet<int> _spotted = [];

    internal void Think(TacticsSoldier soldier)
    {
        if (soldier.Sleeps || soldier.IsDummy || play.Seconds < soldier.NextLook) return;
        soldier.NextLook = play.Seconds + LookEvery;
        var enemies = Seen(soldier);
        if (soldier.Sheet.Player == TacticsPlay.Human) Warn(soldier, enemies);
        // An order comes first.
        if (soldier.Task is not (null or TacticsFollow or TacticsWalk { IsOwnIdea: true }) || soldier.Sentry == TacticsSentry.Off) return;
        if (Pick(soldier, enemies) is { } target) Attack(soldier, target);
        else if (soldier.Sheet.Player != TacticsPlay.Human && soldier.Sentry == TacticsSentry.Aggressive) Close(soldier, enemies);
    }

    private static void Attack(TacticsSoldier soldier, TacticsSoldier target)
    {
        soldier.IsMoving = false;
        // Whoever stops between two footholds goes back to the last one.
        soldier.Spot = soldier.Foothold.Spot;
        soldier.Task = new TacticsAttack(target.Slot, TacticsBodyPart.Torso, Repeats: false);
    }

    private List<TacticsSoldier> Seen(TacticsSoldier soldier) =>
        play.Soldiers.Where(other => !other.IsDead && play.AreEnemies(soldier, other) && play.Sight.Sees(soldier, other)).ToList();

    private void Warn(TacticsSoldier soldier, List<TacticsSoldier> enemies)
    {
        foreach (var enemy in enemies)
            if (_spotted.Add(enemy.Slot)) play.Tell(new TacticsSpotted(soldier.Slot, enemy.Slot));
    }

    /// <summary>The enemy they hit best, if the chance is good enough. A defensive sentry only shoots back.</summary>
    private TacticsSoldier? Pick(TacticsSoldier soldier, List<TacticsSoldier> enemies)
    {
        var worth = enemies.Where(enemy => soldier.Sentry == TacticsSentry.Aggressive || soldier.LastAttacker == enemy.Slot);
        var best = worth.Select(enemy => (Enemy: enemy, Chance: fight.ChanceToHit(soldier, enemy))).OrderByDescending(one => one.Chance).FirstOrDefault();
        return best.Chance >= Math.Max(soldier.LeastChance, 1) ? best.Enemy : null;
    }

    private void Close(TacticsSoldier soldier, List<TacticsSoldier> enemies)
    {
        if (enemies.Count == 0 || soldier.Sheet.Holds) return;
        var nearest = enemies.MinBy(enemy => enemy.Spot.MetresTo(soldier.Spot))!;
        legs.Send(soldier, nearest.Spot, CloseIn, runs: true);
        // They look again on the way, and stop as soon as they can hit.
        if (soldier.Task is TacticsWalk walk) soldier.Task = walk with { IsOwnIdea = true };
    }
}
