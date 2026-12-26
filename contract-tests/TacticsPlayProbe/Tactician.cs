using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Leads a squad through a fight the way a careful player does: together, one enemy after another, and with stimpaks in between.</summary>
internal sealed class Tactician(TacticsPlay play)
{
    // Whoever has less health than this takes a stimpak, in percent.
    private const int Hurt = 60;
    private const int GoodChance = 35;
    private const float LongReach = 25;
    // How far around a ladder a view is looked for, in units.
    private const int Around = 80;
    private const double Moment = .25;

    private const float GatherMetres = 20;
    private const double LeaveSeconds = 600;

    // Whom nobody finds a way to is left alone for a while.
    private const double GiveUpSeconds = 60;

    private readonly HashSet<int> _done = [];
    private readonly Dictionary<int, double> _given = [];

    internal List<TacticsHappening> Seen { get; } = [];
    internal List<string> Deaths { get; } = [];
    internal List<string> Read { get; } = [];

    /// <summary>Fights until it is over, or until nothing has changed for a long time.</summary>
    /// <param name="next">Whom to go for next. Nobody when there is nothing left to fight.</param>
    /// <param name="isOver">What the squad wants to reach.</param>
    internal bool Fight(Func<TacticsSoldier?> next, Func<bool> isOver, double patience)
    {
        for (var end = play.Seconds + patience; play.Seconds < end && play.Story.End is null;)
        {
            if (isOver()) return true;
            Arm();
            Heal();
            if (!Gather() && next() is { } target) Attack(target);
            Wait(Moment);
        }
        return isOver();
    }

    internal void Wait(double seconds)
    {
        play.Advance(seconds);
        var happened = play.TakeHappenings();
        Seen.AddRange(happened);
        foreach (var died in happened.OfType<TacticsDied>()) Deaths.Add($"{play.Seconds:0} s: {Who(died.Soldier)} by {(died.Killer is { } by ? Who(by) : "nobody")}");
        while (play.Story.Windows.TryPeek(out var window))
        {
            Read.AddRange(window.Texts);
            play.CloseWindow();
        }
    }

    /// <summary>Leads everybody to the nearest exit and waits there for the mission to end.</summary>
    internal void Leave()
    {
        var first = play.Squad.First(soldier => soldier.IsHere);
        for (var end = play.Seconds + LeaveSeconds; play.Seconds < end && play.Story.End is null; Wait(1))
            foreach (var soldier in play.Squad.Where(soldier => soldier.IsHere && soldier.Task is null && !play.Board.IsExit(soldier.Foothold)))
                foreach (var exit in play.Board.Exits.OrderBy(exit => exit.MetresTo(first.Spot)).Take(20))
                    if (play.Legs.Send(soldier, exit, 0, runs: false)) break;
    }

    private string Who(int slot)
    {
        var soldier = play.Soldier(slot)!;
        return $"{soldier.Sheet.Name} {slot} of {soldier.Sheet.Player} at {soldier.Spot.X:0} {soldier.Spot.Z:0} with {soldier.Weapon?.Kind.Name}";
    }

    /// <summary>The living enemy nearest to the squad.</summary>
    internal TacticsSoldier? Nearest()
    {
        var hero = play.Squad.FirstOrDefault(soldier => soldier.IsHere);
        return hero is null ? null : play.Soldiers.Where(other => other.IsHere && play.AreEnemies(hero, other) && _given.GetValueOrDefault(other.Slot) <= play.Seconds).MinBy(other => other.Spot.MetresTo(hero.Spot));
    }

    /// <summary>While no enemy is in sight, takes what the dead and the chests around have. Says no when there is nothing.</summary>
    private bool Gather()
    {
        var squad = play.Squad.Where(soldier => soldier.IsHere).ToArray();
        if (squad.Length == 0 || squad.Any(soldier => soldier.Task is TacticsAttack || play.Soldiers.Any(other => other.IsHere && play.AreEnemies(soldier, other) && play.Sight.Sees(soldier, other)))) return false;
        if (squad.Any(soldier => soldier.Task is TacticsSearch or TacticsWalk { After: TacticsSearch })) return true;
        var bodies = play.Soldiers.Where(body => body.IsDead && Useful(body.Pack.Concat(body.Hands.OfType<TacticsGear>()))).Select(body => (body.Slot, body.Spot));
        var chests = play.Stores.Where(store => !store.IsLocked && Useful(store.Items)).Select(store => (store.Slot, store.Spot));
        foreach (var (slot, spot) in bodies.Concat(chests).Where(place => !_done.Contains(place.Slot)).OrderBy(place => place.Spot.MetresTo(squad[0].Spot)))
        {
            var taker = squad.MinBy(soldier => soldier.Spot.MetresTo(spot))!;
            if (taker.Spot.MetresTo(spot) > GatherMetres) return false;
            _done.Add(slot);
            play.Command.Choose([taker]);
            play.Command.Touch(slot);
            for (var patience = play.Seconds + GatherMetres * 2; taker.Task is not null && taker.IsHere && play.Seconds < patience;) Wait(Moment);
            if (play.Story.Screen is not null && taker.IsHere && taker.Spot.MetresTo(spot) < 3) Share(slot, squad);
            play.Story.CloseScreen();
            return true;
        }
        return false;
    }

    private static bool Useful(IEnumerable<TacticsGear> things) => things.Any(IsUseful);

    private static bool IsUseful(TacticsGear gear) => gear.Kind.Remedy is not null || gear.Kind.Ammunition is not null || gear.Kind.Weapon is { Calibre.Length: > 0 } || gear.Kind.Entity == "Keys";

    /// <summary>Everybody gets something of what was found: each thing goes to whoever has the fewest like it.</summary>
    private void Share(int slot, TacticsSoldier[] squad)
    {
        var body = play.Soldier(slot);
        List<TacticsGear>[] places = body is null ? [play.Store(slot)!.Items] : [body.Pack];
        foreach (var things in places)
            foreach (var gear in things.Where(IsUseful).ToArray())
                play.Handwork.Take(squad.Where(soldier => soldier.IsHere).MinBy(soldier => soldier.Carried.Where(item => item.Kind.Name == gear.Kind.Name).Sum(item => item.Count))!, things, gear);
    }

    /// <summary>Whoever can hit an enemy does so. The others come nearer to the one the squad is after.</summary>
    private void Attack(TacticsSoldier target)
    {
        var isLost = true;
        foreach (var soldier in play.Squad.Where(soldier => soldier.IsHere))
        {
            if (soldier.Task is TacticsAttack)
            {
                isLost = false;
                continue;
            }
            var enemies = play.Soldiers.Where(other => other.IsHere && play.AreEnemies(soldier, other));
            var best = enemies.Select(enemy => (Enemy: enemy, Chance: play.Fight.ChanceToHit(soldier, enemy))).MaxBy(one => one.Chance);
            play.Command.Choose([soldier]);
            if (best.Chance >= GoodChance)
            {
                Kneel(soldier.Mode is { Metres: >= LongReach });
                play.Command.Attack(best.Enemy, again: true);
            }
            else if (soldier.Task is not TacticsWalk)
            {
                Kneel(false);
                Approach(soldier, target);
            }
            isLost &= soldier.Task is null;
        }
        if (isLost) _given[target.Slot] = play.Seconds + GiveUpSeconds;
    }

    /// <summary>Goes nearer. Where no way leads to the enemy, somebody with a long reach climbs up and looks for a view from there.</summary>
    private void Approach(TacticsSoldier soldier, TacticsSoldier target)
    {
        play.Command.MoveTo(target.Spot, runs: false);
        if (soldier.Task is not null || soldier.Mode is not { Metres: >= LongReach }) return;
        var views = Heights().Where(place => place.Spot.MetresTo(target.Spot) < soldier.Mode.Metres && play.Board.IsClear(place.Spot.Above(soldier.Bearing.EyeHeight), target.Eyes));
        foreach (var place in views.OrderBy(place => place.Spot.MetresTo(target.Spot)))
            if (play.Legs.Send(soldier, place.Spot, 2, runs: false)) return;
    }

    /// <summary>Places that can be stood on around the heads of ladders.</summary>
    private IEnumerable<TacticsFoothold> Heights()
    {
        foreach (var ladder in play.Board.Ladders)
            for (var z = -Around; z <= Around; z += 2)
                for (var x = -Around; x <= Around; x += 2)
                    if (play.Board.TryStand(ladder.To.X + x, ladder.To.Z + z, ladder.To.Y, TacticsBearing.Of(TacticsStance.Stand).Height, out var place)) yield return place;
    }

    /// <summary>Everybody holds the best gun they have rounds for.</summary>
    private void Arm()
    {
        foreach (var soldier in play.Squad.Where(soldier => soldier.IsHere))
        {
            if (soldier.Pack.Where(item => IsReady(soldier, item)).MaxBy(Worth) is { } better && (soldier.Weapon is not { } held || !IsReady(soldier, held) || Worth(better) > Worth(held))) TacticsHandwork.Equip(soldier, better);
            if (soldier.Weapon is { Left: 0 }) play.Fight.Reload(soldier);
        }
    }

    private static int Worth(TacticsGear gun) => gun.Kind.Weapon!.Least + gun.Kind.Weapon.Most;

    private static bool IsReady(TacticsSoldier soldier, TacticsGear gear) =>
        gear.Kind.Weapon is { Calibre.Length: > 0 } gun && (gear.Left > 0 || soldier.Pack.Any(item => item.Kind.Ammunition?.Calibre == gun.Calibre));

    /// <summary>Whoever shoots goes down on a knee for it, and gets up again to go on.</summary>
    private void Kneel(bool kneels) => play.Command.Take(kneels ? TacticsStance.Crouch : TacticsStance.Stand);

    private void Heal()
    {
        foreach (var soldier in play.Squad.Where(soldier => soldier.IsHere && 100 * soldier.HitPoints < Hurt * soldier.Sheet.MostHitPoints))
            if (soldier.Pack.Find(item => item.Kind.Remedy is not null) is { } remedy) play.Handwork.Swallow(soldier, remedy);
    }
}
