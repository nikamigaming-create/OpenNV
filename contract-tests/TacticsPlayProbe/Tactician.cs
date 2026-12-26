using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.TacticsPlayProbe;

/// <summary>
/// Leads a squad through a fight the way a careful player does: together, one enemy after another, and with stimpaks in between. While all is
/// quiet it saves, and it loads again when one of the squad has died.
/// </summary>
/// <param name="again">Sets the same mission up once more, to load into. Null for whoever has to manage without.</param>
internal sealed class Tactician(TacticsPlay play, Func<TacticsPlay>? again = null)
{
    // Whoever has less health than this takes a stimpak, in percent.
    private const int Hurt = 85;
    private const int GoodChance = 35;
    private const float LongReach = 25;
    // How far around a ladder a view is looked for, in units.
    private const int Around = 80;
    private const double Moment = .25;
    private const float TogetherMetres = 5;
    private const int StepsAhead = 8;
    private const float BesideUnits = 4;

    private const float GatherMetres = 20;
    private const double LeaveSeconds = 600;

    // Whom nobody finds a way to is left alone for a while.
    private const double GiveUpSeconds = 60;

    // From here on whoever shoots lies down for it.
    private const float LieMetres = 10;
    // How far somebody runs for cover, how much of them it has to hide, and how long they stay there.
    private const int CoverUnits = 24, CoverSteps = 3;
    private const float WorthRunning = .3f;
    private const double SecondsInCover = 12;
    private static readonly float[] Parts = [.15f, .4f, .65f, .9f];
    private readonly Dictionary<int, double> _covered = [];
    private const int MostSearches = 4;
    private readonly Dictionary<int, int> _searches = [];

    private const double SecondsBetweenSaves = 15;
    // Whoever has loaded a game so often without luck goes back to the one before it.
    private const int TriesEach = 4, MostLoads = 120;

    private readonly Stack<Kept> _saves = [];
    private readonly HashSet<int> _done = [];
    private readonly Dictionary<int, double> _given = [];
    private int? _leader;

    /// <summary>A saved game, and what the player has searched by then.</summary>
    private sealed record Kept(byte[] File, double Seconds, int Alive, int[] Done)
    {
        internal int Tries { get; set; }
    }

    /// <summary>The mission as it stands. Loading puts another in its place.</summary>
    internal TacticsPlay Play => play;
    internal int Loads { get; private set; }
    internal int Killed => play.Soldiers.Count(soldier => soldier.IsDead && soldier.Killer == TacticsPlay.Human);

    internal List<TacticsHappening> Seen { get; } = [];
    internal List<string> Deaths { get; } = [];
    internal List<string> Read { get; } = [];

    /// <summary>Fights until it is over, or until nothing has changed for a long time.</summary>
    /// <param name="next">Whom to go for next. Nobody when there is nothing left to fight.</param>
    /// <param name="isOver">What the squad wants to reach.</param>
    /// <param name="otherwise">What they do while there is nobody to fight. Unless told, they look for a key, because somebody they want to get to is behind a door.</param>
    internal bool Fight(Func<TacticsSoldier?> next, Func<bool> isOver, double patience, Action? otherwise = null)
    {
        for (var end = play.Seconds + patience; play.Seconds < end;)
        {
            if (Load()) continue;
            if (isOver()) return true;
            if (play.Story.End is not null) return false;
            Keep();
            if (play.Turns is { IsOn: true, IsPlayers: false })
            {
                Wait(Moment);
                continue;
            }
            Arm();
            Heal();
            if (!Nurse() && !Gather(GatherMetres))
            {
                if (next() is { } target) Attack(target);
                else if (otherwise is not null) otherwise();
                else Gather(float.PositiveInfinity);
            }
            Wait(Moment);
        }
        return isOver();
    }

    private int Alive => play.Squad.Count(soldier => soldier.IsHere);

    private void Keep()
    {
        if (again is null) return;
        if (_saves.TryPeek(out var last))
        {
            if (play.Turns.IsOn || play.Seconds < last.Seconds + SecondsBetweenSaves) return;
            if (play.Squad.Any(soldier => soldier.IsHere && (soldier.Task is TacticsAttack || SeesEnemy(soldier)))) return;
        }
        _saves.Push(new(play.Save("", []).Write(), play.Seconds, Alive, [.. _done]));
    }

    /// <summary>Goes back to the last saved game when somebody has died since. Says no when all is well.</summary>
    private bool Load()
    {
        if (!_saves.TryPeek(out var kept) || Alive >= kept.Alive || Loads >= MostLoads) return false;
        if (kept.Tries == TriesEach && _saves.Count > 1)
        {
            _saves.Pop();
            kept = _saves.Peek();
            kept.Tries = 0;
        }
        kept.Tries++;
        Loads++;
        play = again!();
        play.Restore(TacticsSave.Read(kept.File));
        _done.Clear();
        _done.UnionWith(kept.Done);
        _given.Clear();
        _covered.Clear();
        _searches.Clear();
        _leader = null;
        // The dice are saved as well, so it takes a moment's waiting for other luck.
        Wait(Loads * TacticsPlay.Tick);
        return true;
    }

    internal void Wait(double seconds)
    {
        var before = play.Seconds;
        play.Advance(seconds);
        var happened = play.TakeHappenings();
        // Nothing went on, or somebody has too few points for what they were told: there is no more to do in this turn.
        if (play.Turns.Waits && (play.Seconds == before || happened.OfType<TacticsRefused>().Any(refused => refused.Why == TacticsRefusal.NoPoints))) play.Turns.EndTurn();
        Seen.AddRange(happened);
        foreach (var died in happened.OfType<TacticsDied>()) Deaths.Add($"{play.Seconds:0} s: {Who(died.Soldier)} by {(died.Killer is { } by ? Who(by) : "nobody")}");
        while (play.Story.Windows.TryPeek(out var window))
        {
            Read.AddRange(window.Texts);
            play.CloseWindow();
        }
    }

    /// <summary>The squad goes to somebody together and one of them speaks. Whoever attacks them on the way is seen to first.</summary>
    internal bool TalkTo(string tag)
    {
        const double Longest = 1200;
        int Talks() => Seen.OfType<TacticsTalked>().Count();
        var before = Talks();
        var talked = Fight(InSight, () => Talks() > before, Longest, () => GoAndTalk(play.Tagged(tag).Single()));
        // Their answer begins something only after a moment.
        Wait(2);
        if (!talked) Console.WriteLine($"     nobody gets to {tag}");
        return talked;
    }

    private void GoAndTalk(TacticsSoldier other)
    {
        var squad = play.Squad.Where(soldier => soldier.IsHere).OrderBy(soldier => soldier.Slot).ToArray();
        if (squad.Length == 0 || squad[0].Task is not null) return;
        play.Command.Choose(squad);
        Kneel(false);
        play.Command.MoveTo(other.Spot, runs: false);
        play.Command.Choose([squad[0]]);
        play.Command.Touch(other.Slot);
    }

    private TacticsSoldier? InSight() => play.Soldiers.Where(other => other.IsHere && play.Squad.Any(soldier => soldier.IsHere && play.AreEnemies(soldier, other) && play.Sight.Sees(soldier, other))).MinBy(other => play.Squad.Where(soldier => soldier.IsHere).Min(soldier => soldier.Spot.MetresTo(other.Spot)));

    /// <summary>Leads everybody back to where they came from and waits there for the mission to end.</summary>
    internal void Leave(TacticsSpot start)
    {
        play.Command.Choose(play.Command.Members);
        play.Command.Take(TacticsStance.Stand);
        play.Command.Stop();
        for (var end = play.Seconds + LeaveSeconds; play.Seconds < end && play.Story.End is null; Wait(1))
            foreach (var soldier in play.Squad.Where(soldier => soldier.IsHere && soldier.Task is null && !play.Board.IsExit(soldier.Foothold)))
                foreach (var exit in play.Board.Exits.OrderBy(exit => exit.MetresTo(start)).Take(20))
                    if (play.Legs.Send(soldier, exit, 0, runs: false)) break;
    }

    /// <summary>Says who is left and why nobody got to them, for whoever wants to know why a fight did not end.</summary>
    internal void Tell()
    {
        foreach (var soldier in play.Squad.Where(soldier => soldier.IsHere)) Console.WriteLine($"     {Who(soldier.Slot)}: {soldier.Task?.ToString() ?? "nothing to do"}, {soldier.Stance}");
        foreach (var enemy in play.Soldiers.Where(other => other.IsHere && play.Squad.Any(soldier => soldier.IsHere && play.AreEnemies(soldier, other))))
        {
            var ways = play.Squad.Where(soldier => soldier.IsHere).Select(soldier => { play.Command.Choose([soldier]); return Approach(soldier, enemy) ? $"{soldier.Slot} can go" : $"{soldier.Slot} cannot go"; });
            Console.WriteLine($"     {Who(enemy.Slot)}: {string.Join(", ", ways)}, given up until {_given.GetValueOrDefault(enemy.Slot):0} s");
        }
    }

    /// <summary>Those of the squad who may act now.</summary>
    private IEnumerable<TacticsSoldier> Ready => play.Squad.Where(soldier => soldier.IsHere && play.Turns.MayAct(soldier));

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
    /// <param name="reach">How far somebody goes for it, in metres.</param>
    private bool Gather(float reach)
    {
        var squad = Ready.ToArray();
        // In a fight by turns nobody has the points for it, and it can wait until the fight is over.
        if (play.Turns.IsOn || squad.Length == 0 || squad.Any(soldier => soldier.Task is TacticsAttack || SeesEnemy(soldier))) return false;
        if (squad.Any(soldier => soldier.Task is TacticsSearch or TacticsWalk { After: TacticsSearch })) return true;
        var bodies = play.Soldiers.Where(body => body.IsDead && Useful(body.Pack.Concat(body.Hands.OfType<TacticsGear>()))).Select(body => (body.Slot, body.Spot));
        var chests = play.Stores.Where(store => !store.IsLocked && Useful(store.Items)).Select(store => (store.Slot, store.Spot));
        foreach (var (slot, spot) in bodies.Concat(chests).Where(place => !_done.Contains(place.Slot)).OrderBy(place => place.Spot.MetresTo(squad[0].Spot)))
        {
            var taker = squad.MinBy(soldier => soldier.Spot.MetresTo(spot))!;
            if (taker.Spot.MetresTo(spot) > reach) return false;
            play.Command.Choose([taker]);
            play.Command.Touch(slot);
            // An ending stops the mission clock even if the searcher still has an outstanding order.
            var patience = play.Seconds + GatherMetres * 2 + taker.Spot.MetresTo(spot);
            while (play.Story.End is null && taker.Task is not null && taker.IsHere && play.Seconds < patience) Wait(Moment);
            if (play.Story.End is not null) return false;
            var isThere = play.Story.Screen is not null && taker.IsHere && taker.Spot.MetresTo(spot) < 3;
            if (isThere) Share(slot, squad);
            // A fight may have come between. Then there is another time for it, or a key would be lost.
            var tries = _searches[slot] = _searches.GetValueOrDefault(slot) + 1;
            if (isThere || tries >= MostSearches) _done.Add(slot);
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
        // What lay on the ground by itself is in somebody's pack already.
        if ((play.Soldier(slot)?.Pack ?? play.Store(slot)?.Items) is not { } things) return;
        foreach (var gear in things.Where(IsUseful).ToArray())
            play.Handwork.Take(squad.Where(soldier => soldier.IsHere).MinBy(soldier => soldier.Carried.Where(item => item.Kind.Name == gear.Kind.Name).Sum(item => item.Count))!, things, gear);
    }

    /// <summary>Whoever can hit an enemy does so. Otherwise the squad goes nearer to the one it is after, and stays together on the way.</summary>
    private void Attack(TacticsSoldier target)
    {
        var squad = Ready.OrderBy(soldier => soldier.Spot.MetresTo(target.Spot)).ToArray();
        if (squad.Length == 0) return;
        var fights = false;
        foreach (var soldier in squad) fights |= soldier.Task is TacticsAttack || IsRunningForCover(soldier) || Hide(soldier) || Shoot(soldier);
        var first = squad.FirstOrDefault(soldier => soldier.Slot == _leader) ?? squad[0];
        foreach (var other in squad.Where(soldier => soldier != first && soldier.Task is null && soldier.Spot.MetresTo(first.Spot) > TogetherMetres))
        {
            play.Command.Choose([other]);
            Kneel(false);
            play.Command.MoveTo(first.Spot, runs: fights);
        }
        var isTogether = squad.All(soldier => soldier.Spot.MetresTo(first.Spot) <= 2 * TogetherMetres);
        if (fights || !isTogether || first.Task is not null) return;
        // Not everybody has the key to every door. Whoever gets through goes first from then on.
        if (!Approach(first, target)) first = squad.FirstOrDefault(soldier => soldier != first && Approach(soldier, target));
        _leader = first?.Slot;
        if (first is null)
        {
            _given[target.Slot] = play.Seconds + GiveUpSeconds;
            return;
        }
        // One goes ahead a little and looks before the others come after.
        for (var steps = 0; steps < StepsAhead && first.Task is TacticsWalk && Best(first).Chance < GoodChance; steps++) Wait(Moment);
        if (first is { IsHere: true, Task: TacticsWalk }) first.TakeUp(null);
    }

    private bool Shoot(TacticsSoldier soldier)
    {
        if (soldier.Weapon is not { } weapon || !TacticsFight.IsOfUse(soldier, weapon)) return false;
        var best = Best(soldier);
        if (best.Chance < GoodChance) return false;
        play.Command.Choose([soldier]);
        play.Command.Take(BestStance(soldier, best.Enemy));
        play.Command.Attack(best.Enemy, again: true);
        return true;
    }

    /// <summary>As low as one can get and still hit: lying down from afar, on a knee nearer by. Whoever is low may not see over what lies between.</summary>
    private TacticsStance BestStance(TacticsSoldier soldier, TacticsSoldier enemy)
    {
        var now = soldier.Stance;
        int From(TacticsStance stance)
        {
            soldier.Stance = stance;
            return play.Fight.ChanceToHit(soldier, enemy);
        }
        var low = enemy.Spot.MetresTo(soldier.Spot) > LieMetres && !play.Turns.IsOn ? TacticsStance.Prone : TacticsStance.Crouch;
        var standing = From(TacticsStance.Stand);
        var best = From(low) >= standing ? low : From(TacticsStance.Crouch) >= standing ? TacticsStance.Crouch : TacticsStance.Stand;
        soldier.Stance = now;
        return best;
    }

    private bool IsRunningForCover(TacticsSoldier soldier) => soldier.Task is TacticsWalk && _covered.GetValueOrDefault(soldier.Slot) > play.Seconds;

    /// <summary>Runs behind something near by that hides more of them from whoever could shoot at them, and from where they can still shoot.</summary>
    private bool Hide(TacticsSoldier soldier)
    {
        if (play.Turns.IsOn || soldier.Task is not null || _covered.GetValueOrDefault(soldier.Slot) > play.Seconds) return false;
        var shooters = play.Soldiers.Where(other => other.IsHere && play.AreEnemies(soldier, other) && other.Mode is { Metres: > TogetherMetres } && play.Sight.Sees(other, soldier)).ToArray();
        if (shooters.Length == 0) return false;
        _covered[soldier.Slot] = play.Seconds + SecondsInCover;
        var (kneeling, here) = (TacticsBearing.Of(TacticsStance.Crouch), soldier.Foothold);
        // How much of somebody on a knee all of them together see.
        float Seen(TacticsSpot spot) => shooters.Sum(shooter => Parts.Count(height => play.Board.IsClear(shooter.Eyes, spot.Above(kneeling.Height * height)))) / (float)(shooters.Length * Parts.Length);
        var open = Seen(here.Spot);
        TacticsFoothold? best = null;
        var least = open - WorthRunning;
        for (var z = -CoverUnits; z <= CoverUnits; z += CoverSteps)
            for (var x = -CoverUnits; x <= CoverUnits; x += CoverSteps)
            {
                if (!play.Board.TryStand(here.X + x, here.Z + z, here.Y, kneeling.Height, out var place) || play.Soldiers.Any(other => other != soldier && other.IsHere && other.Spot.MetresTo(place.Spot) < 1)) continue;
                var seen = Seen(place.Spot);
                // From a place that hides everything nobody can shoot either.
                if (seen <= 0 || seen > least || !shooters.Any(shooter => play.Board.IsClear(place.Spot.Above(kneeling.EyeHeight), shooter.Eyes))) continue;
                (best, least) = (place, seen - .01f);
            }
        if (best is not { } cover) return false;
        play.Command.Choose([soldier]);
        play.Command.MoveTo(cover.Spot, runs: true);
        return soldier.Task is TacticsWalk;
    }

    /// <summary>The enemy somebody hits most easily.</summary>
    private (TacticsSoldier Enemy, int Chance) Best(TacticsSoldier soldier) =>
        play.Soldiers.Where(other => other.IsHere && play.AreEnemies(soldier, other)).Select(enemy => (Enemy: enemy, Chance: play.Fight.ChanceToHit(soldier, enemy))).MaxBy(one => one.Chance);

    private bool SeesEnemy(TacticsSoldier soldier) => play.Soldiers.Any(other => other.IsHere && play.AreEnemies(soldier, other) && play.Sight.Sees(soldier, other));

    /// <summary>Goes nearer. Where no way leads to the enemy, somebody with a long reach climbs up and looks for a view from there. Says no when neither helps.</summary>
    private bool Approach(TacticsSoldier soldier, TacticsSoldier target)
    {
        play.Command.Choose([soldier]);
        Kneel(false);
        // Two metres from somebody there may be a wall between.
        play.Legs.Send(soldier, target.Spot, BesideUnits, runs: false);
        if (soldier.Task is not null) return true;
        if (soldier.Mode is not { Metres: >= LongReach }) return false;
        var views = Heights().Where(place => place.Spot.MetresTo(target.Spot) < soldier.Mode.Metres && play.Board.IsClear(place.Spot.Above(soldier.Bearing.EyeHeight), target.Eyes));
        return views.OrderBy(place => place.Spot.MetresTo(target.Spot)).Any(place => play.Legs.Send(soldier, place.Spot, 2, runs: false));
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
        foreach (var soldier in Ready)
        {
            if (soldier.Pack.Where(item => IsReady(soldier, item)).MaxBy(Worth) is { } better && (soldier.Weapon is not { } held || !IsReady(soldier, held) || Worth(better) > Worth(held))) TacticsHandwork.Equip(soldier, better);
            if (soldier.Weapon is not { Kind.Weapon.Calibre.Length: > 0 } gun || soldier.Mode is not { } mode || gun.Kind.Weapon.IsLoaded(gun, mode)) continue;
            if (!IsReady(soldier, gun)) AskForRounds(soldier, gun);
            if (IsReady(soldier, gun)) play.Fight.Reload(soldier);
        }
    }

    private static int Worth(TacticsGear gun) => gun.Kind.Weapon!.Least + gun.Kind.Weapon.Most;

    private static bool IsReady(TacticsSoldier soldier, TacticsGear gear) =>
        gear.Kind.Weapon is { Calibre.Length: > 0 } && TacticsFight.IsOfUse(soldier, gear);

    /// <summary>A nearby squad member can spare up to half a stack, as in the inventory screen.</summary>
    private void AskForRounds(TacticsSoldier soldier, TacticsGear gun)
    {
        var pack = new TacticsPackShelf(play, soldier);
        foreach (var friend in play.Squad.Where(other => other.IsHere && other != soldier).OrderBy(other => other.Spot.MetresTo(soldier.Spot)))
        {
            var from = new TacticsPackShelf(play, friend);
            foreach (var heap in friend.Pack.Where(item => item.Count > 1 && item.Kind.Ammunition is not null && TacticsFight.Takes(gun, item)))
            {
                var count = Math.Min(gun.Kind.Weapon!.Magazine, heap.Count / 2);
                if (count <= 0 || pack.WhyNot(heap, count, from) is not null || !play.Board.IsClear(friend.Eyes, soldier.Eyes)) continue;
                pack.Put(play.Split(heap, count));
                return;
            }
        }
    }

    /// <summary>Whoever shoots goes down on a knee for it, and gets up again to go on.</summary>
    private void Kneel(bool kneels) => play.Command.Take(kneels ? TacticsStance.Crouch : TacticsStance.Stand);

    /// <summary>While nobody is in sight, whoever has a kit looks after the wounded. Says no when there is nothing to do.</summary>
    private bool Nurse()
    {
        var squad = Ready.ToArray();
        if (squad.Any(soldier => soldier.Task is TacticsAttack || SeesEnemy(soldier))) return false;
        if (squad.Any(soldier => soldier.Task is TacticsUseSkill or TacticsWalk { After: TacticsUseSkill })) return true;
        foreach (var hurt in squad.Where(soldier => 100 * soldier.HitPoints < Hurt * soldier.Sheet.MostHitPoints))
            foreach (var helper in squad)
                foreach (var kit in helper.Carried.Where(item => item.Kind.Kit is TacticsSkill.FirstAid or TacticsSkill.Doctor && item.Left > 0))
                {
                    play.Command.Choose([helper]);
                    play.Command.UseSkill(kit.Kind.Kit!.Value, hurt.Slot);
                    return true;
                }
        return false;
    }

    private void Heal()
    {
        foreach (var soldier in Ready.Where(soldier => 100 * soldier.HitPoints < Hurt * soldier.Sheet.MostHitPoints))
            if (soldier.Pack.Find(item => item.Kind.Remedy is not null) is { } remedy) play.Handwork.Swallow(soldier, remedy);
    }
}
