using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>The three ways the game lets one fight.</summary>
internal enum TacticsFightMode
{
    /// <summary>Everybody acts at once, and action points come back as time goes by.</summary>
    Continuous,
    /// <summary>One after another, whoever has the highest sequence first.</summary>
    Individual,
    /// <summary>The whole squad at once, and then all the others at once.</summary>
    Squad,
}

/// <summary>
/// Turns in a fight. As the manual has it: a fight begins with the first attack, whoever's turn it is acts with the points they have, and
/// once everybody has had a turn all points come back. While the player thinks, the mission stands still.
/// </summary>
internal sealed class TacticsTurns(TacticsPlay play)
{
    // What a second on one's legs costs. That makes 1.4 metres of a walk for a point, a little more than the hex of Fallout 2, and 2.5 of a run.
    private const float WalkingPoints = 1, RunningPoints = 2;
    // After a look somebody has this long to begin with something. Then their turn is over.
    private const double Hesitates = 3 * TacticsPlay.Tick;
    // The manual says that most of what one does costs from one to four points.
    internal const int StancePoints = 1, SwallowPoints = 2;

    private readonly HashSet<int> _fighters = [];
    private readonly HashSet<int> _watchers = [];
    private readonly List<int[]> _order = [];
    private readonly Dictionary<int, double> _lastDeeds = [];
    private int _at;
    // Whether anybody attacked or saw an enemy since the round began.
    private bool _isSerious;

    /// <summary>How the player wants to fight.</summary>
    internal TacticsFightMode Mode { get; private set; }

    /// <summary>Whether a fight goes on in turns right now.</summary>
    internal bool IsOn => _order.Count > 0;

    internal int Round { get; private set; }

    /// <summary>Whether it is the player's turn.</summary>
    internal bool IsPlayers => IsOn && _order[_at].Any(slot => IsHuman(slot));

    /// <summary>Whether nothing goes on until the player gives an order.</summary>
    internal bool Waits => IsPlayers && Active.All(IsIdle) && !play.Soldiers.Any(soldier => soldier.IsMoving);

    private IEnumerable<TacticsSoldier> Active => _order[_at].Select(slot => play.Soldier(slot)!).Where(soldier => soldier is { IsHere: true, IsAwake: true });

    internal bool MayAct(TacticsSoldier soldier) => soldier.IsAwake && (!IsOn || _order[_at].Contains(soldier.Slot) && !_watchers.Contains(soldier.Slot));

    internal bool IsWatching(TacticsSoldier soldier) => _watchers.Contains(soldier.Slot);

    private bool IsHuman(int slot) => play.Soldier(slot)!.Sheet.Player == TacticsPlay.Human;

    private static bool IsIdle(TacticsSoldier soldier) => soldier.Task is null or TacticsFollow or TacticsSteer { Way.Flat: 0 };

    internal void Choose(TacticsFightMode mode)
    {
        Mode = mode;
        if (IsOn) End();
    }

    /// <summary>Takes turns from now on, whether anybody has attacked yet or not. Says no when nobody sees an enemy.</summary>
    internal bool Begin()
    {
        if (Mode == TacticsFightMode.Continuous || IsOn) return IsOn;
        _isSerious = true;
        NextRound();
        return IsOn;
    }

    /// <summary>Somebody has struck a blow. In turns that begins a fight, and whoever strikes or is struck takes part in it.</summary>
    internal void Attacked(TacticsSoldier attacker, TacticsSoldier target)
    {
        _isSerious = true;
        Join(attacker);
        Join(target);
        Begin();
    }

    /// <summary>Lets somebody take part from the next round on.</summary>
    internal void Join(TacticsSoldier soldier)
    {
        if (Mode != TacticsFightMode.Continuous && !soldier.IsDummy) _fighters.Add(soldier.Slot);
    }

    /// <summary>The player is done with this turn.</summary>
    internal void EndTurn()
    {
        if (IsPlayers) Pass();
    }

    /// <summary>The player wants the fight to be over. It is, unless somebody else still sees an enemy.</summary>
    internal void EndFight()
    {
        if (!IsPlayers) return;
        if (Fighters().Any(soldier => soldier.Sheet.Player != TacticsPlay.Human && SeesEnemy(soldier))) Pass();
        else End();
    }

    /// <summary>Whoever is chosen waits with all their points and shoots at the first enemy that moves. Only those can who have done nothing yet.</summary>
    internal void Watch(TacticsSoldier soldier)
    {
        if (!IsOn || !MayAct(soldier) || soldier.ActionPoints < soldier.Sheet.MostActionPoints)
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.NotNow));
            return;
        }
        Halt(soldier);
        _watchers.Add(soldier.Slot);
        if (Active.All(IsWatching)) Pass();
    }

    /// <summary>Whether somebody has the points to go this far.</summary>
    internal bool CanGo(TacticsSoldier soldier, float units, bool runs) => !IsOn || soldier.ActionPoints >= PointsOf(soldier, units, runs);

    internal void Go(TacticsSoldier soldier, float units, bool runs)
    {
        if (IsOn) soldier.ActionPoints = Math.Max(0, soldier.ActionPoints - PointsOf(soldier, units, runs));
    }

    private static float PointsOf(TacticsSoldier soldier, float units, bool runs)
    {
        var seconds = units * TacticsPoint.Metres / soldier.MetresPerSecond(runs);
        return seconds * (runs ? RunningPoints : WalkingPoints);
    }

    /// <summary>Takes points for something that costs nothing outside of turns. Says no when somebody has too few of them.</summary>
    internal bool TryPay(TacticsSoldier soldier, float points)
    {
        if (!IsOn) return true;
        if (!MayAct(soldier) || soldier.ActionPoints < points)
        {
            play.Tell(new TacticsRefused(soldier.Slot, MayAct(soldier) ? TacticsRefusal.NoPoints : TacticsRefusal.NotNow));
            return false;
        }
        soldier.ActionPoints -= points;
        return true;
    }

    /// <summary>Looks at what has come of the last step, and gives the turn to the next when nobody has anything left to do.</summary>
    internal void Step()
    {
        if (!IsOn) return;
        foreach (var watcher in _watchers.Select(slot => play.Soldier(slot)!).Where(watcher => watcher is { IsHere: true, IsAwake: true }).ToArray()) Interrupt(watcher);
        var isOver = true;
        foreach (var soldier in Active.ToArray())
        {
            if (_fighters.Contains(soldier.Slot) && SeesEnemy(soldier)) _isSerious = true;
            if (IsHuman(soldier.Slot)) isOver &= !IsStuck(soldier) && IsWatching(soldier);
            else isOver &= IsDone(soldier);
        }
        if (isOver) Pass();
    }

    /// <summary>Remembers that somebody gets on with something.</summary>
    internal void Progress(TacticsSoldier soldier) => _lastDeeds[soldier.Slot] = play.Seconds;

    /// <summary>Lets go of an order that takes more points than there are. The player gives another one, or ends the turn.</summary>
    private bool IsStuck(TacticsSoldier soldier)
    {
        if (IsIdle(soldier) || play.Seconds - _lastDeeds.GetValueOrDefault(soldier.Slot) < Hesitates) return false;
        // Whoever is led by hand feels it as soon as they are to go.
        if (soldier.Task is TacticsSteer) return true;
        soldier.Task = soldier.Task is TacticsWalk { After: TacticsFollow follow } ? follow : null;
        play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.NoPoints));
        return true;
    }

    /// <summary>Those of the computer are done when they have looked around since they last did something, and nothing came of it.</summary>
    private bool IsDone(TacticsSoldier soldier)
    {
        var (looked, did) = (soldier.NextLook - TacticsMinds.LookEvery, _lastDeeds.GetValueOrDefault(soldier.Slot));
        var isSpent = soldier.ActionPoints < 1 && play.Seconds - did >= Hesitates;
        var isDone = soldier.IsDummy || isSpent || looked > did && play.Seconds - looked >= Hesitates;
        // Whoever has done nothing at all keeps an eye on the way to them.
        if (isDone && soldier.ActionPoints >= soldier.Sheet.MostActionPoints && soldier.Weapon is { Kind.Weapon.Calibre.Length: > 0 }) _watchers.Add(soldier.Slot);
        return isDone;
    }

    /// <summary>One shot at an enemy who moves within sight. The points for it were saved for that.</summary>
    private void Interrupt(TacticsSoldier watcher)
    {
        if (watcher.Weapon is not { } weapon || watcher.Mode is not { } mode || !weapon.Kind.Weapon!.IsLoaded(weapon, mode) || watcher.ActionPoints < TacticsFightRules.PointsOf(watcher, mode, TacticsBodyPart.Torso)) return;
        var target = Active.FirstOrDefault(other => (other.Spot - other.Before).Length > 0 && play.AreEnemies(watcher, other) && play.Sight.Sees(watcher, other) && play.Fight.ChanceToHit(watcher, other) >= Math.Max(watcher.LeastChance, 1));
        if (target is null) return;
        _watchers.Remove(watcher.Slot);
        play.Fight.Pursue(watcher, new(target.Slot, TacticsBodyPart.Torso, Repeats: false));
        Halt(target);
    }

    private void Pass()
    {
        foreach (var soldier in Active) Halt(soldier);
        do _at++;
        while (_at < _order.Count && !Active.Any());
        if (_at < _order.Count) Announce();
        else NextRound();
    }

    /// <summary>Whoever walks takes the step they are in the middle of. Only those of the squad go on following.</summary>
    private static void Halt(TacticsSoldier soldier)
    {
        var after = soldier.Sheet.Player == TacticsPlay.Human ? soldier.Task as TacticsFollow ?? (soldier.Task as TacticsWalk)?.After as TacticsFollow : null;
        soldier.TakeUp(after);
    }

    private void NextRound()
    {
        foreach (var soldier in play.Soldiers.Where(soldier => soldier.IsHere && !_fighters.Contains(soldier.Slot) && (soldier.Sheet.Player == TacticsPlay.Human || !soldier.Sleeps && SeesEnemy(soldier)))) Join(soldier);
        var fighters = Fighters().ToArray();
        if (!_isSerious || fighters.All(soldier => soldier.Sheet.Player == TacticsPlay.Human))
        {
            End();
            return;
        }
        // Whatever anybody was about when the fight broke out is over.
        if (!IsOn) foreach (var soldier in play.Soldiers.Where(soldier => soldier.IsHere)) Halt(soldier);
        (_at, _isSerious) = (0, false);
        Round++;
        _order.Clear();
        _watchers.Clear();
        foreach (var soldier in fighters) (soldier.ActionPoints, soldier.NextLook) = (soldier.Sheet.MostActionPoints, play.Seconds);
        if (Mode == TacticsFightMode.Individual) _order.AddRange(fighters.OrderByDescending(soldier => soldier.Sheet.Sequence).ThenBy(soldier => soldier.Slot).Select(soldier => new[] { soldier.Slot }));
        else _order.AddRange(fighters.GroupBy(soldier => soldier.Sheet.Player == TacticsPlay.Human).OrderByDescending(side => side.Key).Select(side => side.Select(soldier => soldier.Slot).Order().ToArray()));
        Announce();
    }

    private void Announce()
    {
        foreach (var soldier in Active) (soldier.NextLook, _lastDeeds[soldier.Slot]) = (play.Seconds, play.Seconds);
        if (IsPlayers && Mode == TacticsFightMode.Individual) play.Command.Choose(Active);
        play.Tell(new TacticsTurnBegan(Mode == TacticsFightMode.Individual ? _order[_at][0] : null, IsPlayers));
    }

    /// <summary>From now on everybody acts at once again.</summary>
    internal void End()
    {
        if (!IsOn) return;
        _order.Clear();
        _watchers.Clear();
        _fighters.Clear();
        _lastDeeds.Clear();
        (_at, Round) = (0, 0);
        play.Tell(new TacticsTurnsEnded());
    }

    private IEnumerable<TacticsSoldier> Fighters() => _fighters.Select(slot => play.Soldier(slot)!).Where(soldier => soldier.IsHere);

    private bool SeesEnemy(TacticsSoldier soldier) => play.Soldiers.Any(other => other.IsHere && play.AreEnemies(soldier, other) && play.Sight.Sees(soldier, other));

    internal TacticsSavedTurns Save() => new(Mode, Round, _at, _isSerious, [.. _order], [.. _fighters.Order()], [.. _watchers.Order()], new SortedDictionary<int, double>(_lastDeeds));

    internal void Restore(TacticsSavedTurns saved)
    {
        (Mode, Round, _at, _isSerious) = (saved.Mode, saved.Round, saved.At, saved.IsSerious);
        _order.Clear();
        _order.AddRange(saved.Order);
        _fighters.Clear();
        _fighters.UnionWith(saved.Fighters);
        _watchers.Clear();
        _watchers.UnionWith(saved.Watchers);
        _lastDeeds.Clear();
        foreach (var (slot, seconds) in saved.LastDeeds) _lastDeeds[slot] = seconds;
    }
}
