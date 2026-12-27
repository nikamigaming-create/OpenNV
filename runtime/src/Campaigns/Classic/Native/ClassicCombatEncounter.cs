using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal enum ClassicCombatPhase { Unknown, Exploration, PlayerTurn, AttackPending, ActorTurn, Defeated }

/// <summary>Lasting health and injuries of one body. Serial -1 is the player, whose health the session owns.</summary>
internal sealed record ClassicBodyCondition(string Map, int Serial, int HitPoints, int Results, int Pose);
internal sealed record ClassicFightMember(int Handle, int ActionPoints, int Target, bool Fighting, int OutFor = 0);
/// <summary>Health recorded by saves made before fights had any number of members.</summary>
internal sealed record ClassicEarlierBody(string? Map, int Serial, int HitPoints, int Results, int After, int Animation);
internal sealed record ClassicCombatEncounterSave(string Schema, ClassicCombatPhase Phase, ClassicBodyCondition[]? Bodies = null,
    ClassicFightMember[]? Order = null, int Turn = 0, int Round = 0, int PlayerActionPoints = 0, int PendingExperience = 0, int Kills = 0,
    ClassicEarlierBody[]? Participants = null, ClassicEarlierBody[]? Health = null);

/// <summary>
/// Turn-based fights between any number of characters, for both classic games. This owner decides turns, attacks and
/// their consequences on a gameplay clock; every view only draws the poses it publishes.
/// </summary>
internal sealed partial class ClassicCombatEncounter
{
    private const string Schema = "opennv-classic-combat/v2", EarlierSchema = "opennv-classic-combat/v1";
    internal const int PlayerHandle = ClassicFighter.Player;
    private readonly ClassicPlayerSession _player;
    private readonly Dictionary<(string Map, int Serial), ClassicBodyCondition> _bodies = [];
    private readonly List<ClassicFightMember> _order = [];
    private readonly Queue<(int Attacker, int Target)> _requests = [];
    private int _turn, _round, _pendingExperience, _lastDeed;
    private ClassicStrike? _strike;

    internal ClassicCombatEncounter(ClassicPlayerSession player, bool known, ClassicCombatEncounterSave? saved = null)
    {
        _player = player;
        PlayerActionPoints = player.Stats.ActionPoints;
        Phase = known ? ClassicCombatPhase.Exploration : ClassicCombatPhase.Unknown;
        if (saved is not null) Restore(saved);
    }

    internal ClassicCombatPhase Phase { get; private set; }
    internal bool? Active => Phase switch { ClassicCombatPhase.Unknown => null, ClassicCombatPhase.Exploration => false, _ => true };
    internal int PlayerActionPoints { get; private set; }
    internal int Kills { get; private set; }
    internal int Round => _round;
    internal int TurnHandle => Active == true && _turn < _order.Count ? _order[_turn].Handle : 0;
    internal bool UseSecondary { get; private set; }
    internal int AimedLocation { get; private set; } = Uncalled;
    internal IReadOnlyList<ClassicFightMember> Members => _order;
    internal ClassicStrike? PendingStrike => _strike;
    internal event Action? CommittedExit;
    internal event Action? WorldChanged;
    internal event Action<string>? ActionChanged;

    // Health and injuries.
    private ClassicBodyCondition? Body(string map, int serial) => _bodies.GetValueOrDefault((map, serial));
    internal int? ActorHitPoints(int serial) => Body(_player.MapPath, serial)?.HitPoints;
    internal int? ActorResults(int serial) => Body(_player.MapPath, serial)?.Results;
    internal void InjurePlayer(int hurt, int healed) =>
        _bodies[("", -1)] = (Body("", -1) ?? new("", -1, Math.Max(1, _player.HitPoints), 0, 0)) with { Results = PlayerResults & ~healed | hurt };
    internal int PlayerResults => Body("", -1)?.Results ?? 0;
    internal bool Dead(int serial) => Dead(_player.MapPath, serial);
    internal bool Dead(string map, int serial) => Body(map, serial) is { HitPoints: 0 };
    internal int Injuries(string map, int serial) => (_player.Actors?.Trait(map, serial, ClassicIntInjury.Trait, 0) ?? 0) & ~(ClassicHitFlags.KnockedOut | ClassicHitFlags.KnockedDown);
    internal int? ActorRotation(int serial) => _player.Level.Objects.TopLevelObjects.FirstOrDefault(row => row.Serial == serial) is { } source
        ? _player.ActorMotion.Rotation(_player.MapPath, source) : null;

    internal int HitPointsOf(int handle) => Fighter(handle).HitPoints;
    internal int MaximumHitPoints(int handle) => Fighter(handle).Stat(7);

    private void SetBody(int handle, int hitPoints, int results, int pose)
    {
        if (handle == PlayerHandle)
        {
            _bodies[("", -1)] = new("", -1, Math.Max(1, hitPoints), results, pose);
            return;
        }
        _bodies[(_player.MapPath, handle - 1)] = new(_player.MapPath, handle - 1, hitPoints, hitPoints == 0 ? results | ClassicHitFlags.Dead : results & ~ClassicHitFlags.Dead, pose);
    }

    /// <summary>Health changed by a script, an item or time instead of an attack.</summary>
    internal void Succeed(string from, int serial, string to, int arrived)
    {
        if (Body(from, serial) is { } body) _bodies[(to, arrived)] = body with { Map = to, Serial = arrived }; else _bodies.Remove((to, arrived));
    }

    internal void RecordHealth(string map, int serial, int? before, int after, int animation)
    {
        if (serial < 0)
        {
            if (after == 0) Defeat();
            return;
        }
        var source = _player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        var initial = ClassicCritterInstance.Read(source);
        var known = Body(map, serial) ?? new(map, serial, initial.HitPoints, initial.Results, 0);
        if ((before ?? known.HitPoints) == after) return;
        _bodies[(map, serial)] = known with
        { HitPoints = after, Results = after == 0 ? known.Results | ClassicHitFlags.Dead : known.Results & ~ClassicHitFlags.Dead, Pose = after == 0 ? animation : known.Pose };
        if (after == 0) WorldChanged?.Invoke();
    }

    private void Defeat()
    {
        _strike = null;
        Phase = ClassicCombatPhase.Defeated;
        ActionChanged?.Invoke("You have died. Return to the menu to start or load a game.");
    }

    internal bool IsLivingTarget(int serial) => _player.Level.Objects.TopLevelObjects.Any(row => row.Serial == serial && row.Prototype.ObjectType == 1 &&
        row.Elevation == _player.Elevation) && Fighter(serial + 1).Living;

    internal void ApplyActorTraits(string map, IReadOnlyList<ClassicIntTraitAssignment> changes)
    {
        // Being knocked over or out passes; the rest of an injury stays with the character.
        const int passing = ClassicHitFlags.KnockedOut | ClassicHitFlags.KnockedDown;
        foreach (var row in changes.Where(row => map == _player.MapPath && row.Trait == ClassicIntInjury.Trait && (row.Amount & passing) != 0 && Active == true))
            if (Fighter(row.ObjectHandle) is { Living: true } body) SetBody(row.ObjectHandle, body.HitPoints, body.Results | row.Amount & passing, 20);
        foreach (var row in changes.Where(row => map == _player.MapPath && row.Trait == ClassicIntScriptEffects.TruceTrait && row.Amount != 0))
            Update(row.ObjectHandle, member => member with { Fighting = false, Target = 0 });
    }

    internal void RequireExploration()
    {
        if (Active != false) throw new NotSupportedException(Phase switch
        {
            ClassicCombatPhase.Unknown => "This save does not say whether a fight was going on.",
            ClassicCombatPhase.Defeated => "You have died.",
            _ => "Finish the fight first.",
        });
    }

    // The player's side of a fight.
    internal void ToggleMode() => UseSecondary = !UseSecondary;
    internal void Aim(int location) => AimedLocation = location is >= 0 and <= Uncalled ? location : Uncalled;

    internal string RequestPlayerAttack(int serial)
    {
        if (Phase is not (ClassicCombatPhase.Exploration or ClassicCombatPhase.PlayerTurn)) return Phase == ClassicCombatPhase.Defeated ? "You have died." : "Wait for your turn.";
        if (_player.Moving) throw new InvalidOperationException("Finish the current hex before attacking.");
        if (!IsLivingTarget(serial)) throw new InvalidOperationException("There is nobody left to attack there.");
        var me = Fighter(PlayerHandle);
        var target = Fighter(serial + 1);
        var options = me.Options(me.Held).ToArray();
        if (options.Length == 0) return "Your injured arms cannot use that.";
        var option = options.FirstOrDefault(row => row.Secondary == UseSecondary) ?? options[0];
        var location = option.Type is ClassicAttackOption.BurstFire or ClassicAttackOption.Flame || me.Trait(7) ? Uncalled : AimedLocation;
        var cost = option.Cost + (location == Uncalled ? 0 : 1);
        var available = Active == true ? PlayerActionPoints : me.Stat(8);
        if (!option.Loaded) return "Out of ammunition. Press R to reload.";
        if (ClassicHexGrid.Distance(me.Tile, target.Tile) > option.Range) return "That target is out of range.";
        if (Sheltered(me.Tile, target.Tile, me.Elevation)) return "Something blocks the way to that target.";
        if (cost > available) return $"That takes {cost} action points. You have {available}.";
        if (Active == false) Begin(PlayerHandle, serial + 1);
        Strike(me, target, option, location, cost);
        return $"{(option.Item?.Definition.Name ?? (option.Type == ClassicAttackOption.Kick ? "Kick" : "Punch"))}, {Math.Max(0, _strike!.Chance)}% to hit" +
            (location == Uncalled ? "." : $" the {LocationName(location)}.");
    }

    internal string EndTurn()
    {
        if (Phase == ClassicCombatPhase.Exploration) return "No fight is going on.";
        if (Phase != ClassicCombatPhase.PlayerTurn) return "Wait for your turn.";
        _player.Stop();
        NextTurn();
        return Active == true ? "Turn ended." : "Combat ended.";
    }

    /// <summary>Pays for one hex. False once the player has no movement left.</summary>
    internal bool PayStep()
    {
        if (Active != true) return true;
        _lastDeed = _round;
        PlayerActionPoints = Math.Max(0, PlayerActionPoints - StepCost(PlayerResults));
        return PlayerActionPoints >= StepCost(PlayerResults);
    }
    internal int StepsLeft => Active != true ? int.MaxValue : Phase == ClassicCombatPhase.PlayerTurn ? PlayerActionPoints / StepCost(PlayerResults) : 0;
    internal bool Pay(int cost)
    {
        if (Active != true) return true;
        if (Phase != ClassicCombatPhase.PlayerTurn || PlayerActionPoints < cost) return false;
        PlayerActionPoints -= cost;
        return true;
    }
    private static int StepCost(int results) => (results & (ClassicHitFlags.LeftLeg | ClassicHitFlags.RightLeg)) switch { 0 => 1, ClassicHitFlags.LeftLeg | ClassicHitFlags.RightLeg => 8, _ => 4 };

    // Joining and leaving.
    /// <summary>A script sets one character on another. The fight opens once the current step and event are over.</summary>
    internal void RequestAttack(int attacker, int target) => _requests.Enqueue((attacker, target));

    private void Admit()
    {
        while (_requests.TryPeek(out var request))
        {
            if (Phase is ClassicCombatPhase.Unknown or ClassicCombatPhase.Defeated)
            {
                _requests.Clear();
                return;
            }
            if (!Able(request.Attacker) || !Able(request.Target) || request.Attacker == request.Target)
            {
                _requests.Dequeue();
                continue;
            }
            if (Active == false)
            {
                if (_player.Doors.Conversation is not null) return;
                if (_player.Moving)
                {
                    _player.Stop();
                    return;
                }
                _requests.Dequeue();
                Begin(request.Attacker, request.Target);
                BeginTurn();
                continue;
            }
            _requests.Dequeue();
            Provoke(request.Attacker, request.Target);
        }
    }

    private bool Able(int handle)
    {
        if (handle == PlayerHandle) return _player.HitPoints > 0;
        return _player.Level.Objects.TopLevelObjects.Any(row => row.Serial == handle - 1 && row.Prototype.ObjectType == 1 && row.Elevation == _player.Elevation) && Fighter(handle).Conscious;
    }

    private void Provoke(int handle, int target)
    {
        // A blow may have ended the fight through the program of whoever took it.
        if (Active != true) return;
        if (_order.All(row => row.Handle != handle)) _order.Add(new(handle, 0, target, true));
        else Update(handle, member => member with { Target = target, Fighting = true });
    }

    private void Update(int handle, Func<ClassicFightMember, ClassicFightMember> change)
    {
        var at = _order.FindIndex(row => row.Handle == handle);
        if (at >= 0) _order[at] = change(_order[at]);
    }

    private void Begin(int attacker, int target)
    {
        _order.Clear();
        _strike = null;
        _turn = 0;
        _round = _lastDeed = 1;
        _player.ActorMotion.HaltAll();
        _order.Add(new(attacker, 0, target, true));
        _order.Add(new(target, 0, attacker, true));
        if (attacker != PlayerHandle && target != PlayerHandle) _order.Add(new(PlayerHandle, 0, 0, false));
        foreach (var member in _order) _player.Sequences?.Stop(member.Handle);
        PlayerActionPoints = attacker == PlayerHandle ? _player.Stats.ActionPoints : 0;
        Phase = attacker == PlayerHandle ? ClassicCombatPhase.PlayerTurn : ClassicCombatPhase.ActorTurn;
        ActionChanged?.Invoke("Combat begins.");
    }

    private bool Continues()
    {
        foreach (var member in _order)
        {
            if (member.Handle == PlayerHandle || !member.Fighting || !Able(member.Handle) && !Fighter(member.Handle).Living) continue;
            if (member.Target != 0 && Fighter(member.Target).Living) return true;
        }
        return false;
    }

    private void NextTurn()
    {
        _strike = null;
        if (Phase == ClassicCombatPhase.Defeated) return;
        if (!Continues())
        {
            Finish();
            return;
        }
        _turn++;
        if (_turn >= _order.Count) NextRound();
        if (Active == true && Phase != ClassicCombatPhase.Defeated) BeginTurn();
    }

    private void NextRound()
    {
        _round++;
        _turn = 0;
        // Enemies who can neither reach nor hit anyone lose interest.
        if (_round - _lastDeed > IdleRounds)
        {
            Finish();
            return;
        }
        _player.Doors.CompleteCombatRound();
        _order.RemoveAll(row => row.Handle != PlayerHandle && !Fighter(row.Handle).Living);
        // Everyone near enough to care gets a chance to take a side.
        foreach (var body in Bodies(_player.Elevation).Where(row => !row.IsPlayer && row.Conscious && _order.FirstOrDefault(known => known.Handle == row.Handle) is not { Fighting: true }).ToArray())
        {
            Notify(body.Handle, 12);
            if (Aggressor(body) is { } enemy) Provoke(body.Handle, enemy);
        }
        while (_requests.TryDequeue(out var request)) if (Able(request.Attacker) && Able(request.Target)) Provoke(request.Attacker, request.Target);
        var sequence = _order.ToDictionary(row => row.Handle, row => (Fighter(row.Handle).Stat(13) + 2 * Fighter(row.Handle).Perk(6), Fighter(row.Handle).Stat(6)));
        var sorted = _order.OrderByDescending(row => sequence[row.Handle].Item1).ThenByDescending(row => sequence[row.Handle].Item2).ToArray();
        _order.Clear();
        _order.AddRange(sorted);
    }

    /// <summary>Whoever is attacking this character's side within its sight.</summary>
    private const int IdleRounds = 2;
    private int? Aggressor(ClassicFighter body)
    {
        foreach (var member in _order.Where(row => row.Target != 0 && row.Handle != body.Handle))
        {
            var friend = member.Target == body.Handle || Fighter(member.Target).Team == body.Team;
            if (friend && Fighter(member.Handle) is { Living: true } enemy && enemy.Team != body.Team && Notices(body, enemy)) return member.Handle;
        }
        return null;
    }

    private bool Notices(ClassicFighter observer, ClassicFighter other)
    {
        var distance = ClassicHexGrid.Distance(observer.Tile, other.Tile);
        var perception = (observer.Results & ClassicHitFlags.Blind) != 0 ? 1 : observer.Stat(1);
        return distance <= ClassicSight.Range(perception, false, true) ||
            distance <= ClassicSight.Range(perception, true, true) && !Sheltered(observer.Tile, other.Tile, observer.Elevation);
    }

    private void Finish()
    {
        _player.AwardCombatExperience(_pendingExperience);
        _pendingExperience = 0;
        _strike = null;
        _order.Clear();
        _turn = 0;
        _round = 0;
        // Nobody stays down once the fighting stops.
        foreach (var (key, body) in _bodies.ToArray())
            if (body.HitPoints > 0) _bodies[key] = body with { Results = body.Results & ~(ClassicHitFlags.KnockedDown | ClassicHitFlags.KnockedOut | ClassicHitFlags.LoseTurn), Pose = 0 };
        Phase = ClassicCombatPhase.Exploration;
        PlayerActionPoints = _player.Stats.ActionPoints;
        CommittedExit?.Invoke();
        WorldChanged?.Invoke();
        ActionChanged?.Invoke("Combat ended.");
    }

    internal void RequireScriptedEnd()
    {
        if (_strike is not null) throw new NotSupportedException("A script ends combat while an attack is still being played.");
    }
    internal void EndByScript() => Finish();

    // Turns.
    private void BeginTurn()
    {
        while (Active == true)
        {
            var member = _order[_turn];
            var fighter = Fighter(member.Handle);
            if (!fighter.Living)
            {
                if (!Advanceable()) return;
                continue;
            }
            var results = fighter.Results;
            if ((results & ClassicHitFlags.KnockedOut) != 0)
            {
                if (member.OutFor > 1)
                {
                    _order[_turn] = member with { OutFor = member.OutFor - 1, ActionPoints = 0 };
                    if (!Advanceable()) return;
                    continue;
                }
                results = results & ~ClassicHitFlags.KnockedOut | ClassicHitFlags.KnockedDown;
            }
            var points = fighter.Stat(8);
            var idle = (results & ClassicHitFlags.LoseTurn) != 0;
            if ((results & ClassicHitFlags.KnockedDown) != 0) points = Math.Max(0, points - 3);
            results &= ~(ClassicHitFlags.KnockedDown | ClassicHitFlags.LoseTurn);
            if (results != fighter.Results) SetBody(member.Handle, fighter.HitPoints, results, 0);
            if (idle)
            {
                _order[_turn] = member with { ActionPoints = 0 };
                if (!Advanceable()) return;
                continue;
            }
            _order[_turn] = member with { ActionPoints = points, OutFor = 0 };
            if (fighter.IsPlayer)
            {
                PlayerActionPoints = points;
                Phase = ClassicCombatPhase.PlayerTurn;
                ActionChanged?.Invoke($"Your turn. {points} action points.");
                return;
            }
            Phase = ClassicCombatPhase.ActorTurn;
            var handled = Notify(member.Handle, 13, 4);
            // Its own script may have called the fight off.
            if (Active != true) return;
            if (handled || !Fighter(member.Handle).Living || !_order[_turn].Fighting)
            {
                if (!Advanceable()) return;
                continue;
            }
            return;
        }
        bool Advanceable()
        {
            if (!Continues())
            {
                Finish();
                return false;
            }
            if (++_turn >= _order.Count) NextRound();
            return Active == true;
        }
    }

    /// <summary>Runs a character's own procedure. A procedure that cannot run is reported and the ordinary behavior continues.</summary>
    private bool Notify(int handle, int action, int? parameter = null, int source = 0, int? hitPoints = null, int target = 0)
    {
        if (handle == PlayerHandle || !_player.Actors.Contains(handle - 1)) return false;
        var handled = false;
        try { _player.Doors.AnswerBlow(target, () => handled = _player.Actors.Dispatch(handle - 1, action, parameter, source, hitPoints: hitPoints)); }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException)
        {
            return false;
        }
        return handled;
    }

    internal void AdvanceAction(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (_strike is { } strike)
        {
            _strike = strike = strike with { Elapsed = strike.Elapsed + seconds };
            if (strike.Elapsed < strike.Duration) return;
            _strike = null;
            Phase = strike.Attacker == PlayerHandle ? ClassicCombatPhase.PlayerTurn : ClassicCombatPhase.ActorTurn;
            Commit(strike);
            return;
        }
        Admit();
        if (Phase != ClassicCombatPhase.ActorTurn || _player.ActorMotion.Moving(TurnHandle - 1)) return;
        Think();
    }

    private void Strike(ClassicFighter attacker, ClassicFighter target, ClassicAttackOption option, int location, int cost)
    {
        _lastDeed = _round;
        var dice = new ClassicDice(_player);
        var strike = Resolve(attacker, target, option, location, cost, dice);
        dice.Commit();
        if (attacker.IsPlayer) PlayerActionPoints -= cost;
        Update(attacker.Handle, member => member with { ActionPoints = Math.Max(0, attacker.IsPlayer ? PlayerActionPoints : member.ActionPoints - cost), Target = target.Handle, Fighting = true });
        Face(attacker.Handle, strike.Rotation);
        // Rounds and thrown items leave the hand at the shot, not at the wound.
        if (option.Item is { } item)
        {
            if ((strike.Mishap & ClassicHitFlags.LoseAmmunition) != 0 && item.Definition.Weapon!.Capacity > 0) _player.Inventory.SpendRounds(item, option.Rounds);
            else if (strike.Rounds > 0) _player.Inventory.SpendRounds(item, strike.Rounds);
            if (option.Type == ClassicAttackOption.Throw)
                _player.Inventory.Move(item, option.Blast > 0 ? ClassicItemLocation.Removed : ClassicItemLocation.Ground(_player.MapPath, Math.Max(0, strike.LandingTile), attacker.Elevation));
        }
        _strike = strike;
        Phase = ClassicCombatPhase.AttackPending;
    }

    private void Face(int handle, int rotation)
    {
        if (handle == PlayerHandle) _player.Face(rotation);
        else _player.Actors.PrepareTraits([new(handle, 1, 10, rotation)])();
    }

    private void Commit(ClassicStrike strike)
    {
        var report = new List<string>();
        var weapon = strike.Option.Item is { } held ? ClassicInventory.StackHandle(held.Id) : 0;
        foreach (var wound in strike.Wounds)
        {
            var body = Fighter(wound.Handle);
            if (!body.Living) continue;
            if (wound.Damage == 0 && wound.Flags == 0 && wound.HitPoints != 0)
            {
                if (wound.Handle == strike.Target && !strike.Hit) report.Add($"{Name(strike.Attacker)} missed{(strike.Attacker == PlayerHandle ? "" : " " + Name(wound.Handle))}.");
            }
            else report.Add($"{(body.IsPlayer ? "You were" : body.Name + " was")} hit for {wound.Damage}{(strike.Critical && wound.Handle == strike.Target ? " critical" : "")} damage{(wound.HitPoints == 0 && !body.IsPlayer ? " and died" : "")}.");
            var left = wound.HitPoints == 0 ? 0 : Math.Max(0, body.HitPoints - wound.Damage);
            if (!body.IsPlayer)
            {
                if (wound.Damage > 0) Notify(wound.Handle, 14, wound.Damage, strike.Attacker, left, weapon);
                if (left == 0) Notify(wound.Handle, 18, null, strike.Attacker, 0);
            }
            SetBody(wound.Handle, left, body.Results | wound.Flags & ClassicHitFlags.Lasting, left == 0 || (wound.Flags & 3) != 0 ? wound.Animation : 0);
            if ((wound.Flags & ClassicHitFlags.KnockedOut) != 0) Update(wound.Handle, member => member with { OutFor = Math.Max(1, (35 - 3 * body.Stat(2) + 4) / 5) });
            if (body.IsPlayer)
            {
                _player.SetCombatHealth(left);
                if (left == 0)
                {
                    Defeat();
                    return;
                }
            }
            else if (left == 0) Bury(wound.Handle, strike.Attacker);
            else if (wound.Handle != strike.Attacker) Provoke(wound.Handle, strike.Attacker);
        }
        // Being shot at is reason enough to fight back.
        if (strike.Target != PlayerHandle && Fighter(strike.Target).Living && strike.Target != strike.Attacker) Provoke(strike.Target, strike.Attacker);
        if (strike.Hit) Notify(strike.Attacker, 13, 2, strike.Target, target: strike.Target);
        Suffer(strike);
        if (report.Count != 0) ActionChanged?.Invoke(string.Join("\n", report));
        WorldChanged?.Invoke();
        if (Active == true && !Continues()) Finish();
    }

    private string Name(int handle) => Fighter(handle).Name;

    private void Bury(int handle, int killer)
    {
        var body = Fighter(handle);
        if (Fighter(killer).Team == 0)
        {
            _pendingExperience = checked(_pendingExperience + body.Experience);
            Kills++;
        }
        _player.Doors.RemoveActorTimers(handle - 1);
        _player.Actors.Retire(handle - 1);
        Update(handle, member => member with { Fighting = false, ActionPoints = 0 });
    }

    /// <summary>The weapon and the turn pay for a critical failure.</summary>
    private void Suffer(ClassicStrike strike)
    {
        if (strike.Mishap == 0) return;
        ActionChanged?.Invoke($"{Name(strike.Attacker)} failed badly.");
        if ((strike.Mishap & ClassicHitFlags.LoseTurn) != 0)
        {
            Update(strike.Attacker, member => member with { ActionPoints = 0 });
            if (strike.Attacker == PlayerHandle) PlayerActionPoints = 0;
        }
        var held = Fighter(strike.Attacker).Held;
        if (held is null || strike.Option.Item is null || held.Id != strike.Option.Item.Id) return;
        if ((strike.Mishap & (ClassicHitFlags.Destroy | ClassicHitFlags.Explode)) != 0)
        {
            // Its rounds go with it.
            if (held.Definition.Weapon!.Capacity > 0) _player.Inventory.SpendRounds(held, strike.Option.Rounds);
            _player.Inventory.Move(Fighter(strike.Attacker).Held ?? held, ClassicItemLocation.Removed);
        }
        else if ((strike.Mishap & ClassicHitFlags.Drop) != 0)
            _player.Inventory.Move(held, ClassicItemLocation.Ground(_player.MapPath, Fighter(strike.Attacker).Tile, Fighter(strike.Attacker).Elevation));
    }

    // Poses.
    internal ClassicActionPose? PlayerActionPose => Struck(PlayerHandle) ?? (_player.HitPoints == 0 ? Resting(PlayerHandle, 20) :
        (PlayerResults & (ClassicHitFlags.KnockedDown | ClassicHitFlags.KnockedOut)) != 0 ? Resting(PlayerHandle, Body("", -1)!.Pose) : null);
    /// <summary>What a character should be drawn doing: its attack or fall first, then its script's animation, then a weapon it took up.</summary>
    internal ClassicActionPose? PresentedPose(int serial) => ActorActionPose(serial) ?? _player.Sequences?.Pose(serial) ?? Armed(serial);
    internal ClassicActionPose? ActorActionPose(int serial) => Struck(serial + 1) ?? (Body(_player.MapPath, serial) switch
    {
        { HitPoints: 0 } dead => Resting(serial + 1, dead.Pose),
        { } down when (down.Results & (ClassicHitFlags.KnockedDown | ClassicHitFlags.KnockedOut)) != 0 => Resting(serial + 1, down.Pose),
        _ => null
    });

    private ClassicActionPose? Struck(int handle)
    {
        if (_strike is not { } strike) return null;
        if (strike.Attacker == handle && strike.Clip is { } clip && strike.Elapsed < clip.Duration)
            return new(clip.Path, clip.Frame(strike.Elapsed), strike.Rotation, strike.Option.Animation, Math.Min(1, strike.Elapsed / clip.Duration));
        if (strike.Elapsed < strike.Contact || strike.Wounds.FirstOrDefault(row => row.Handle == handle) is not { Clip: { } reaction } wound) return null;
        var elapsed = strike.Elapsed - strike.Contact;
        return elapsed >= reaction.Duration && wound.HitPoints > 0 && (wound.Flags & 3) == 0 ? null
            : new(reaction.Path, reaction.Frame(elapsed), wound.Rotation, wound.Animation, Math.Min(1, elapsed / reaction.Duration));
    }

    // The body rests on the last frame of its fall, or of an ordinary one when its art lacks that.
    private ClassicActionPose? Resting(int handle, int requested)
    {
        var fighter = Fighter(handle);
        foreach (var animation in new[] { requested, 48, 20, 21 }.Where(value => value is >= 20 and < 64))
            if (Clip(fighter, animation) is { } clip) return new(clip.Path, clip.Frames - 1, fighter.Rotation, animation is >= 48 ? 20 : animation, 1);
        return null;
    }

    private ClassicActionPose? Armed(int serial)
    {
        if (!_player.Inventory.Rearmed(serial) || _player.ActorMotion.Moving(serial)) return null;
        var source = _player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        var path = ClassicArtCache.ResolveCritter(name => _player.Catalog.Read(name, out _), _player.Inventory.ResidentArt(source) & ~0x00ff0000u, 0).Path;
        return new(path, 0, _player.ActorMotion.Rotation(_player.MapPath, source), 0, 0);
    }

    // Saving.
    internal ClassicCombatEncounterSave Save()
    {
        if (_strike is not null || Phase == ClassicCombatPhase.ActorTurn) throw new InvalidOperationException("Wait for your turn before saving.");
        return new(Schema, Phase, [.. _bodies.Values.OrderBy(row => row.Map, StringComparer.Ordinal).ThenBy(row => row.Serial)], [.. _order], _turn, _round,
            PlayerActionPoints, _pendingExperience, Kills);
    }

    internal void Restore(ClassicCombatEncounterSave saved)
    {
        if (saved.Schema == EarlierSchema)
        {
            if (saved.Phase is not (ClassicCombatPhase.Unknown or ClassicCombatPhase.Exploration)) throw new InvalidDataException("This save was made during a fight by an earlier version.");
            foreach (var row in (saved.Participants ?? []).Where(row => row.Map is not null)) _bodies[(row.Map!, row.Serial)] = new(row.Map!, row.Serial, row.HitPoints, row.Results, 20);
            foreach (var row in (saved.Health ?? []).Where(row => row.Map is not null && row.Serial >= 0))
                _bodies[(row.Map!, row.Serial)] = new(row.Map!, row.Serial, row.After, row.After == 0 ? ClassicHitFlags.Dead : 0, row.Animation);
            Phase = saved.Phase;
            return;
        }
        if (saved.Schema != Schema || !Enum.IsDefined(saved.Phase) || saved.Phase is ClassicCombatPhase.AttackPending or ClassicCombatPhase.ActorTurn ||
            saved.PendingExperience < 0 || saved.Kills < 0 || saved.PlayerActionPoints < 0 ||
            saved.Phase == ClassicCombatPhase.PlayerTurn && (saved.Order is not { Length: > 0 } || saved.Turn < 0 || saved.Turn >= saved.Order.Length || saved.Order[saved.Turn].Handle != PlayerHandle))
            throw new InvalidDataException("Saved combat state is invalid.");
        foreach (var row in saved.Bodies ?? [])
        {
            if (row.HitPoints < 0 || row.Serial >= 0 && !_player.Residents.Load(row.Map).Objects.TopLevelObjects.Any(item => item.Serial == row.Serial && item.Prototype.ObjectType == 1) ||
                !_bodies.TryAdd((row.Map, row.Serial), row)) throw new InvalidDataException("Saved combat state names an unknown body.");
        }
        foreach (var row in saved.Order ?? [])
        {
            _ = Fighter(row.Handle);
            if (row.Target != 0) _ = Fighter(row.Target);
            _order.Add(row);
        }
        _turn = saved.Turn;
        _round = _lastDeed = saved.Round;
        _pendingExperience = saved.PendingExperience;
        Kills = saved.Kills;
        PlayerActionPoints = saved.PlayerActionPoints;
        Phase = saved.Phase;
    }
}
