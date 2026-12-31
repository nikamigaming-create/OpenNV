namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What people do when nobody orders them about: they notice enemies, warn, shoot back, close in, run away or stay where they are.</summary>
internal sealed class TacticsMinds(TacticsPlay play, TacticsPatrols patrols)
{
    // How often somebody looks around, in seconds.
    internal const double LookEvery = .5;
    // Who closes in on somebody comes at least this near before they look again, in units.
    private const float CloseIn = 6;
    // Those who sleep wake when somebody comes this near.
    private const float WakeMetres = 4;
    // Each point of communication carries a warning this far. Ten carry it everywhere.
    private const float MetresEachPoint = 4;
    private const int Everywhere = 10;
    // Each point of aggression makes somebody follow an enemy this far from where they belong.
    private const float ChaseMetresEachPoint = 4;
    // Now and then people say something when the squad is near.
    private const float HearMetres = 10;
    private const int SaysOneLookIn = 40;

    private readonly HashSet<int> _spotted = [];

    /// <summary>The enemies the squad has been warned of.</summary>
    internal ISet<int> Spotted => _spotted;

    internal void Think(TacticsSoldier soldier)
    {
        var isHuman = soldier.Sheet.Player == TacticsPlay.Human;
        if (soldier.IsDummy || !soldier.IsHere || play.Seconds < soldier.NextLook || !isHuman && !play.Turns.MayAct(soldier)) return;
        soldier.NextLook = play.Seconds + LookEvery;
        if (soldier.Sleeps && !Wakes(soldier)) return;
        if (!isHuman) Chat(soldier);
        var enemies = Seen(soldier);
        if (isHuman) Warn(soldier, enemies);
        // An order comes first, and in turns nobody of the squad does anything without one.
        if (isHuman && play.Turns.IsOn || soldier.Task is not (null or TacticsFollow or TacticsWalk { IsOwnIdea: true })) return;
        if (!isHuman && enemies.Count > 0)
        {
            TacticsFight.Arm(soldier);
            Call(soldier, enemies[0]);
        }
        if (soldier.Sentry != TacticsSentry.Off && Pick(soldier, enemies) is { } target) Attack(soldier, target);
        else if (!isHuman && enemies.Count > 0) Decide(soldier, enemies);
        else if (!isHuman && soldier.Task is null) patrols.Go(soldier);
    }

    private bool Wakes(TacticsSoldier soldier)
    {
        soldier.Sleeps = !play.Squad.Any(other => other.IsHere && !other.Sneaking && other.Spot.MetresTo(soldier.Spot) <= WakeMetres);
        return !soldier.Sleeps;
    }

    private void Chat(TacticsSoldier soldier)
    {
        if (soldier.SaysInPassing is not { } speech || soldier.Task is TacticsAttack || play.Dice.Roll(1, SaysOneLookIn) > 1) return;
        if (play.Squad.Any(other => other.IsHere && other.Spot.MetresTo(soldier.Spot) <= HearMetres)) play.Speak(soldier, speech);
    }

    private List<TacticsSoldier> Seen(TacticsSoldier soldier) =>
        play.Soldiers.Where(other => other.IsHere && play.AreEnemies(soldier, other) && play.Sight.Sees(soldier, other)).ToList();

    private void Warn(TacticsSoldier soldier, List<TacticsSoldier> enemies)
    {
        foreach (var enemy in enemies)
            if (_spotted.Add(enemy.Slot)) play.Tell(new TacticsSpotted(soldier.Slot, enemy.Slot));
    }

    /// <summary>Tells one's own side where the enemy is. Whoever hears it and may leave their place goes there.</summary>
    private void Call(TacticsSoldier soldier, TacticsSoldier enemy)
    {
        var points = play.CommandOf(soldier.Sheet.Player).Communication;
        foreach (var friend in play.Soldiers)
        {
            if (friend == soldier || !friend.IsHere || friend.Sheet.Player != soldier.Sheet.Player || friend.IsDummy) continue;
            if (points < Everywhere && friend.Spot.MetresTo(soldier.Spot) > points * MetresEachPoint) continue;
            friend.Sleeps = false;
            play.Turns.Join(friend);
            if (!friend.Sheet.Holds && friend.Task is null) Chase(friend, enemy);
        }
    }

    /// <summary>The enemy they hit best, if the chance is good enough. A defensive sentry only shoots back.</summary>
    private TacticsSoldier? Pick(TacticsSoldier soldier, List<TacticsSoldier> enemies)
    {
        if (soldier.Weapon is not { } weapon || !TacticsFight.IsOfUse(soldier, weapon)) return null;
        var worth = enemies.Where(enemy => soldier.Sentry == TacticsSentry.Aggressive || soldier.LastAttacker == enemy.Slot);
        var best = worth.Select(enemy => (Enemy: enemy, Chance: play.Fight.ChanceToHit(soldier, enemy))).OrderByDescending(one => one.Chance).FirstOrDefault();
        return best.Chance >= Math.Max(LeastChance(soldier), 1) ? best.Enemy : null;
    }

    /// <summary>The player sets it for the squad. The more aggressive the others are, the less they ask for.</summary>
    private int LeastChance(TacticsSoldier soldier) =>
        soldier.Sheet.Player == TacticsPlay.Human ? soldier.LeastChance : soldier.LastAttacker is null ? 5 * (Everywhere - play.CommandOf(soldier.Sheet.Player).Aggression) : 1;

    private void Decide(TacticsSoldier soldier, List<TacticsSoldier> enemies)
    {
        var isAfraid = soldier.Sheet.Nature == "Coward" && 2 * soldier.HitPoints < soldier.Sheet.MostHitPoints;
        if (isAfraid) patrols.Flee(soldier, play.CommandOf(soldier.Sheet.Player).Retreat);
        else if (!soldier.Sheet.Holds || soldier.LastAttacker is not null && soldier.Sheet.Nature != "Turret") Chase(soldier, enemies.MinBy(enemy => enemy.Spot.MetresTo(soldier.Spot))!);
    }

    /// <summary>Goes after somebody who is not too far from where they belong. Whoever has been hurt minds that less.</summary>
    private void Chase(TacticsSoldier soldier, TacticsSoldier enemy)
    {
        var metres = play.CommandOf(soldier.Sheet.Player).Aggression * ChaseMetresEachPoint * (soldier.LastAttacker == enemy.Slot ? 2 : 1);
        if (enemy.Spot.MetresTo(soldier.Home) <= metres) GoNear(soldier, enemy);
    }

    /// <summary>Goes down on a knee to shoot, unless that hides the enemy.</summary>
    private void Kneel(TacticsSoldier soldier, TacticsSoldier target)
    {
        if (soldier.Stance != TacticsStance.Stand || soldier.IsMoving) return;
        var standing = play.Fight.ChanceToHit(soldier, target);
        soldier.Stance = TacticsStance.Crouch;
        if (play.Fight.ChanceToHit(soldier, target) <= standing || !play.Turns.TryPay(soldier, TacticsTurns.StancePoints)) soldier.Stance = TacticsStance.Stand;
    }

    private void GoNear(TacticsSoldier soldier, TacticsSoldier enemy)
    {
        play.Legs.Send(soldier, enemy.Spot, CloseIn, runs: true);
        // They look again on the way, and stop as soon as they can hit.
        if (soldier.Task is TacticsWalk walk) soldier.Task = walk with { IsOwnIdea = true };
    }

    private void Attack(TacticsSoldier soldier, TacticsSoldier target)
    {
        if (soldier.Sheet.Player != TacticsPlay.Human && soldier.Sheet.TakesCover) Kneel(soldier, target);
        soldier.TakeUp(new TacticsAttack(target.Slot, TacticsBodyPart.Torso, Repeats: false));
    }
}
