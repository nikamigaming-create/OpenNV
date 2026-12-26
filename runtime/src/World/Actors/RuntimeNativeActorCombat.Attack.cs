using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private readonly record struct AttackDecision(FalloutFormKey Target, string PriorAction,
        double PriorActionSeconds, float DistanceMeters, float PlanarDistanceSquared, float VerticalOffsetMeters,
        float ReachMeters, float AttackRangeMeters, float ActorRadiusMeters, float TargetRadiusUsedMeters,
        float ActorMeleeExtentMeters, float TargetMeleeExtentMeters, float ActorSafeMarginMeters, bool Visible, bool? Facing, float? FacingDot,
        string? RequestedAction, string SelectedAction, string? PursuitIdleReason);
    private AttackDecision? _attackDecision;

    private FalloutWeaponPresentation? _enemyWeapon;
    private FalloutWeaponHandling? _enemyWeaponHandling;
    private NativeActorWeaponAttachment? _enemyObject;
    private FalloutWeaponDamageResolver? _enemyDamage;
    private byte[]? _enemySkillValues;
    private float _naturalDamage, _attackRange, _baseWeaponDamage;
    private NativeOwnedAnimationSoundPlayer? _enemySounds;
    private readonly Dictionary<string, NativeActorCombatAnimation> _combatClips = new(StringComparer.OrdinalIgnoreCase);
    private NativeActorCombatAnimation? _combatIdle, _combatAim, _combatGrip;
    private string _movementPath = "", _attackPath = "";
    private IReadOnlyList<string> _attackPaths = [], _heavyPaths = [];
    private float _heavyChance, _blockChance;
    private NativeActorCombatAnimation? _blockClip;
    private double _blocking = -1, _dazed;
    private int _attackHitCount;
    private bool Ranged => _enemyWeapon is not null && !_enemyWeapon.IsMeleeWeapon;
    private readonly (RuntimeNativeNifAnimation Animation, float SourceSeconds)[] _combatLayers = new (RuntimeNativeNifAnimation, float)[4];

    private void PrepareEngagement()
    {
        _creatureReachGameUnits = null;
        PrepareMovement();
        if (_enemySounds is null)
        {
            _enemySounds = new(_records, _content, _actor, _skeleton.UnitsToMetres, _state.SoundRandom, _state.AnimationSoundEvents);
            _actor.AddChild(_enemySounds);
        }
        var directory = _skeletonPath[.._skeletonPath.LastIndexOf('/')];
        var stats = FalloutActorTemplateOwner.Resolve(_records, _records.GetEffective(_state.Base), 2, _state.Templates);
        var statsData = stats.ReadSubrecords().Single(field => field.Signature == "DATA").Data;
        if (SelectCombatWeapon() is { } item)
            PrepareWeapon(item, stats, directory);
        else if (stats.Signature == "NPC_")
        {
            var skills = stats.ReadSubrecords().Single(field => field.Signature == "DNAM").Data;
            if (statsData.Length != 11 || skills.Length != 28)
                throw new NotSupportedException("NPC unarmed stat/skill extent is unbound.");
            _naturalDamage = NaturalAttackDamage();
            _attackRange = FalloutGameSettingFloats.ReadRetained(_records, "fCombatDistance", nameof(RuntimeNativeActorCombat)) * _skeleton.UnitsToMetres;
            var gender = _actor is RuntimeNativeNpc npc && npc.Appearance.Female ? "female" : "male";
            _movementPath = SelectPath(directory, "locomotion/h2hfastforward", "locomotion/h2hforward",
                $"locomotion/{gender}/mtfastforward", "locomotion/mtfastforward", "locomotion/mtforward");
            _attackPaths = SelectAttackPaths(directory, "h2hattackleft", "h2hattackright");
            PrepareHeavy(directory, "h2h", "mt");
            _combatIdle = Clip(SelectPath(directory, "locomotion/mtidle", "mtidle"), true);
            _combatAim = Clip(SelectPath(directory, "h2haim"), true);
        }
        else
        {
            if (statsData.Length != 17) throw new NotSupportedException("Creature attack data extent is unbound.");
            _naturalDamage = BinaryPrimitives.ReadInt16LittleEndian(statsData.Span[8..]);
            var model = FalloutActorTemplateOwner.Resolve(_records, _records.GetEffective(_state.Base), 64, _state.Templates);
            var reach = model.ReadSubrecords().Single(field => field.Signature == "RNAM").Data.Span;
            if (reach.Length != 1) throw new InvalidDataException("Creature reach extent is invalid.");
            _creatureReachGameUnits = reach[0];
            _movementPath = SelectPath(directory, "locomotion/mtfastforward", "locomotion/mtforward", "mtforward", "locomotion/mtidle", "mtidle");
            _attackPaths = SelectAttackPaths(directory, "h2hattackleft", "h2hattackright");
            PrepareHeavy(directory, "h2h", null);
            _combatIdle = Clip(SelectPath(directory, "mtidle", "locomotion/mtidle"), true);
        }
        if (!float.IsFinite(CurrentAttackRange) || !float.IsFinite(_naturalDamage) || CurrentAttackRange <= 0 || _naturalDamage < 0)
            throw new InvalidDataException("Actor attack range/damage is invalid.");
        foreach (var path in _attackPaths)
            if (Clip(path, _enemyWeapon?.Automatic == true).Events.Discharges == 0)
                throw new NotSupportedException($"Actor attack {path} requires a source Hit, Fire or Release event.");
        _ = Clip(_movementPath, true);
    }

    private string SelectPath(string directory, params string[] groups)
    {
        foreach (var group in groups)
        {
            if (_content.ActorAnimations.Find(directory, group) is { } path) return path;
        }
        throw new FileNotFoundException("Source actor group is absent: " + string.Join(',', groups));
    }

    private IReadOnlyList<string> SelectAttackPaths(string directory, params string[] groups) => FindAttackPaths(directory, groups) ??
        throw new FileNotFoundException("Source actor attack group is absent: " + string.Join(',', groups));

    private IReadOnlyList<string>? FindAttackPaths(string directory, params string[] groups)
    {
        foreach (var group in groups)
        {
            var paths = _actor is RuntimeNativeCreature creature
                ? _content.ActorAnimations.Variants(directory, group, creature.Appearance.AnimationFiles)
                : _content.ActorAnimations.Variants(directory, group);
            if (paths.Count != 0) return paths;
        }
        return null;
    }

    private string Directory => _skeletonPath[.._skeletonPath.LastIndexOf('/')];
    // Many creatures carry weapons only for whoever kills them: a behemoth has a pistol on it and no way to hold one.
    private bool KnowsHow(FalloutWeaponPresentation weapon) => _actor is RuntimeNativeNpc || FindAttackPaths(Directory, weapon.AttackGroups) is not null;
    /// <summary>Somebody with nothing to strike with: a computer, a raven. They do not fight; those that can move get away.</summary>
    private bool? _harmless;
    private bool Harmless => _context is not null && (_harmless ??= _actor is RuntimeNativeCreature && FindAttackPaths(Directory, "h2hattackleft", "h2hattackright") is null &&
        !_world.Inventory(_state.Reference, _context!.Level(), _context.Globals).Contents.Items.Any(item => item.RecordType == "WEAP" && KnowsHow(_world.WeaponPresentation(item.FormKey, false))));

    // A thing in a tank or an eye on a wall has no way to stand, run or strike, and takes no part in a fight.
    private bool Lifeless => Harmless && _content.ActorAnimations.Find(Directory, "locomotion/mtidle") is null && _content.ActorAnimations.Find(Directory, "mtidle") is null;

    private void PrepareHeavy(string directory, string group, string? guard)
    {
        var style = _world.CombatStyle(_state.Reference);
        _heavyPaths = _enemyWeapon?.Automatic == true ? [] : [.. new[] { "attackpower", "attackforwardpower" }.SelectMany(kind => FindAttackPaths(directory, group + kind) ?? [])
            .Where(path => { try { return Clip(path, false).Events.Discharges > 0; } catch (NotSupportedException) { return false; } })];
        _heavyChance = style?.HeavyBlowChance ?? _records.NumericSettings.Float(_actor is RuntimeNativeNpc ? "fAIPowerAttackNPCChance" : "fAIPowerAttackCreatureChance");
        _blockClip = guard is not null && _content.ActorAnimations.Find(directory, guard + "blockhit") is { } hold ? Clip(hold, false) : null;
        _blockChance = _blockClip is null ? 0 : style?.BlockChance ?? 30;
    }

    /// <summary>How much of a blow gets through. Somebody with a blade or bare hands who is not striking may ward it off, if it comes from the front.</summary>
    internal float Ward(Vector3 from)
    {
        if (_blockClip is null || Dead || _state.Unconscious || _state.KnockedDown || HeldStill || _dazed > 0 || Ranged || _state.Engagement is not { Action: "pursue" or "idle" } state) return 1;
        var toward = from - _actor.GlobalPosition;
        toward.Y = 0;
        if (!toward.IsZeroApprox() && (-_actor.GlobalBasis.Z).Normalized().Dot(toward.Normalized()) < .5f) return 1;
        var random = new FalloutSoundRandomState(_state.AttackRandom.State);
        var roll = random.NextUInt32() % 100;
        _state.AttackRandom.Restore(random.State);
        _state.Engagement = state with { AttackRandomState = random.State };
        if (roll >= _blockChance) return 1;
        _blocking = 0;
        var warded = FalloutMeleeRules.Warded(_records, _actor is RuntimeNativeNpc ? _world.ActorValue(_state.Reference, _enemyWeapon is null ? "Unarmed" : "MeleeWeapons") : 0, _enemyWeapon is null);
        GD.Print($"OPENNV_ACTOR_BLOCK reference={_state.Reference} warded={warded:0.00}");
        return 1 - warded;
    }

    /// <summary>Dust in the eyes, or a kick to the ground.</summary>
    internal void Overpower(bool fall, double dazed)
    {
        if (fall) FallDown();
        if (!Dead) _dazed = Math.Max(_dazed, dazed);
    }

    private bool Dazed(double delta)
    {
        if (_dazed <= 0) return false;
        _dazed -= delta;
        return true;
    }

    private NativeActorCombatAnimation Clip(string path, bool loop)
    {
        if (!_combatClips.TryGetValue(path, out var clip))
            _combatClips.Add(path, clip = new(path, _content, _skeleton, _enemyObject, loop,
                _attackPaths.Contains(path, StringComparer.OrdinalIgnoreCase) && (_enemyWeapon is { Automatic: true, AttackAnimation: 74 } || path.Contains("attackloop", StringComparison.OrdinalIgnoreCase))));
        return clip;
    }

    private void AdvanceEngagement(RuntimeNativePlayer? player, double delta)
    {
        var state = _state.Engagement!;
        // A committed finite strike finishes its source animation. Other
        // decision boundaries may replace a broken, consumed or exhausted
        // weapon through the same inventory selection used at combat entry.
        if (_weaponChanged && (state.Action != "attack" || state.StartPending || _enemyWeapon is { } lost && !_enemyWeaponHandling!.CanUse(lost))) state = ReselectCombatWeapon(state);
        else if (_enemyWeapon is { } current &&
            (state.Action != "attack" || state.StartPending || current.Automatic) &&
            (!_enemyWeaponHandling!.CanUse(current) ||
             Ranged && current.AmmoRegenerationSeconds == 0 && !_enemyWeaponHandling.CanFire(current) && !_enemyWeaponHandling.CanReload(current)))
            state = ReselectCombatWeapon(state);
        var offset = TargetPosition(player) - _actor.GlobalPosition;
        var distance = offset.Length();
        var targetRadius = Ranged ? 0 : TargetRadius(player);
        var meleeExtent = Ranged ? 0 : MeleeSurfaceExtent;
        var targetMeleeExtent = Ranged ? 0 : TargetMeleeExtent(player);
        var reach = CurrentAttackRange + meleeExtent + targetMeleeExtent;
        var priorAction = state.Action;
        var priorSeconds = state.Seconds;
        bool? decisionFacing = null;
        float? decisionFacingDot = null;
        string? requestedAction = null, pursuitIdleReason = null;
        var visible = CanSeeTarget(player);
        Vector3? destination = null;
        var requestedPursuit = false;
        GuardRange? guard = null;
        var aligning = false;
        // Finite swings and reloads retain their committed animation. An
        // automatic attack has no end boundary, so it must reconsider the
        // target or it can remain firing/holding behind cover forever instead
        // of returning control to pursuit.
        if (state.Action is "pursue" or "idle" || state.Action == "attack" && _enemyWeapon?.Automatic == true)
        {
            var direction = offset;
            direction.Y = 0;
            var facingDot = direction.IsZeroApprox() ? 1 : (-_actor.GlobalBasis.Z).Normalized().Dot(direction.Normalized());
            var facing = facingDot > .95f;
            decisionFacing = facing;
            decisionFacingDot = facingDot;
            var action = distance > reach || !visible ? "pursue" : facing ? "attack" : "idle";
            if (Onward(delta, action != "pursue")) action = "pursue";
            requestedAction = action;
            if (action == "pursue")
            {
                guard = GuardPursuitRange();
                var target = _road ?? TargetPosition(player);
                var limited = guard is { } area ? area.Limit(_actor.GlobalPosition, target) : target;
                if (limited is not { } goal)
                {
                    action = "idle";
                    pursuitIdleReason = "guard-radius";
                    if (_routeSearch is not null || _pursuitPath.Length != 0) RetireDisplacedPursuit();
                }
                else
                {
                    requestedPursuit = true;
                    destination = PursuitTarget(goal, delta, _road is not null ? _radius : Ranged ? _radius * 2 + TargetRadius(player) : reach);
                    if (guard is { } boundary && destination is { } waypoint)
                    {
                        destination = boundary.Limit(_actor.GlobalPosition, waypoint);
                        if (destination is null)
                        {
                            action = "idle";
                            pursuitIdleReason = "guard-radius";
                        }
                    }
                }
                if (action == "pursue" && destination is null && state.PathTurn is null)
                {
                    action = "idle";
                    pursuitIdleReason = _routeSearch is not null ? "route-query-pending" :
                        _routeError is not null ? "route-source-refusal" :
                        _coarseRouteError is not null ? "route-physical-refusal" : "no-unconsumed-waypoint";
                }
            }
            // Source attacks keep their committed clocks. Between actions,
            // walk an off-centre combatant onto a free pad only if the move
            // preserves its actual weapon range and Guard constraint.
            if (player?.HexViewActive == true && state.Action is "idle" or "pursue" &&
                requestedAction != "pursue" && state.PathTurn is null)
            {
                guard = GuardPursuitRange();
                var target = TargetPosition(player);
                if (TacticalLanding(player, pad => pad.DistanceTo(target) <= reach &&
                    (guard is not { } boundary || boundary.Fraction(_actor.GlobalPosition, pad - _actor.GlobalPosition) >= 1)) is { } pad)
                {
                    destination = pad;
                    aligning = true;
                    action = "pursue";
                }
            }
            if (action != state.Action) state = state.Transition(action);
        }
        if (!requestedPursuit) RetireUnusedPursuitSearch();
        if (state.Action == "attack" && state.StartPending && Ranged && !_enemyWeaponHandling!.CanFire(_enemyWeapon!))
        {
            state = _enemyWeapon!.AmmoRegenerationSeconds > 0 ? state.Transition("idle") : BeginWeaponReload(state);
        }
        // Retain only values from this actual decision; no diagnostic raycast
        // or navigation query, and no per-frame reference object allocation.
        _attackDecision = new(state.Target, priorAction, priorSeconds, distance,
            offset.X * offset.X + offset.Z * offset.Z, offset.Y, reach, CurrentAttackRange,
            _radius, targetRadius, meleeExtent, targetMeleeExtent, _mover!.SafeMargin, visible, decisionFacing, decisionFacingDot,
            requestedAction, state.Action, pursuitIdleReason);
        if (state.Action == "attack")
        {
            var ways = _attackPaths;
            if (state.Animation is { } begun)
            {
                if (_heavyPaths.Contains(begun, StringComparer.OrdinalIgnoreCase)) ways = _heavyPaths;
            }
            else if (_heavyPaths.Count != 0)
            {
                var random = new FalloutSoundRandomState(state.AttackRandomState!.Value);
                if (random.NextUInt32() % 100 < _heavyChance) ways = _heavyPaths;
                state = state with { AttackRandomState = random.State };
                if (ReferenceEquals(ways, _heavyPaths)) Cry("PowerAttack", state.Target, 1);
            }
            state = FalloutAttackAnimationSelection.Bind(state, ways,
                path => Clip(path, _enemyWeapon?.Automatic == true).Hash);
            _attackPath = state.Animation!;
            _state.AttackRandom.Restore(state.AttackRandomState!.Value);
            _state.Engagement = state;
        }
        FalloutActorPathTurn? pathTurn = null;
        var turnLeft = false;
        var headingTarget = destination;
        if (headingTarget is null && state.Action == "pursue" && state.PathTurn is { } pendingTurn)
            headingTarget = new Vector3(pendingTurn.TargetX, pendingTurn.TargetY, pendingTurn.TargetZ);
        var turning = state.Action == "pursue" && headingTarget is { } facingTarget &&
            FacePath(facingTarget, delta, state.PathTurn, out pathTurn, out turnLeft);
        if (state.Action != "pursue" || headingTarget is null)
        {
            _routeTurning = false;
            TurnToward(TargetPosition(player), delta);
        }
        var path = turning ? PathTurnClip(turnLeft).Path : state.Action switch
        {
            "pursue" => _movementPath,
            "attack" => _attackPath,
            "idle" => _combatIdle!.Path,
            "reload" => _enemyWeapon!.FindReload(_content.ActorAnimations, _skeletonPath[.._skeletonPath.LastIndexOf('/')], _enemyWeapon.ReloadGroup) ?? throw new FileNotFoundException("Source actor reload group is absent."),
            _ => throw new InvalidDataException("Actor engagement action is invalid.")
        };
        var clip = Clip(path, state.Action is "pursue" or "idle");
        if (state.Action == "pursue" && state.Animation is { } previous &&
            !previous.Equals(path, StringComparison.OrdinalIgnoreCase))
        {
            if (!IsPathClip(previous) || !state.AnimationHash!.Equals(Clip(previous, true).Hash, StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException("Saved pursuit animation differs from the winning source.");
            state = state.Transition("pursue");
        }
        if (state.Animation is not null && (!state.Animation.Equals(path, StringComparison.OrdinalIgnoreCase) ||
            !state.AnimationHash!.Equals(clip.Hash, StringComparison.OrdinalIgnoreCase)))
            throw new NotSupportedException("Saved combat animation differs from the winning source.");
        state = state with { Animation = path, AnimationHash = clip.Hash, PathTurn = pathTurn };
        if (state.Action == "attack") _attackHitCount = clip.Events.Discharges;
        double factor = state.Action is "attack" or "reload" ? _enemyWeapon?.AnimationMultiplier ?? 1 : 1;
        if (state.Action == "attack" && _enemyWeapon?.Automatic == true)
        {
            var sequence = clip.Animation.Sequence;
            var duration = sequence.StopTime - sequence.StartTime;
            var rate = _enemyWeapon.AttackShotsPerSecond;
            if (!float.IsFinite(rate) || rate <= 0 || !float.IsFinite(sequence.Frequency) || sequence.Frequency <= 0 ||
                duration <= 0 || _attackHitCount <= 0)
                throw new InvalidDataException("Actor automatic attack cadence is invalid.");
            factor = clip.Events.Period * rate / clip.Events.Discharges;
        }
        else if (state.Action == "attack") factor *= _enemyWeapon?.AttackMultiplier ?? 1;
        if (!double.IsFinite(factor) || factor <= 0) throw new InvalidDataException("Actor attack animation rate is invalid.");
        var next = state.Seconds + delta * factor;
        if (state.Action == "reload" || state.Action == "attack" && _enemyWeapon?.Automatic != true)
            next = Math.Min(next, clip.Duration);
        // Inside weapon range is not arrival when the target is occluded.
        // Waiting to face a visible target uses the idle, never a running clip.
        var moving = state.Action == "pursue" && destination.HasValue && !turning;
        Activity.SetMovement(running: moving, sneaking: false);
        MoveActor(moving ? clip.RootDisplacement(state.Seconds, next) : Vector3.Zero, delta, destination, guard, aligning);
        foreach (var key in clip.Events.Crossed(state.Seconds, next, state.StartPending))
        {
            PublishCombatPose(clip, key.SourceSeconds, next);
            foreach (var text in key.Text.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries).Select(value => value.Trim()))
            {
                if (state.Action == "attack" && FalloutWeaponAnimationTimeline.DischargesWeapon(text)) AttackTarget(player);
                else _enemySounds!.Dispatch(key with { Text = text });
            }
        }
        if (_blocking >= 0 && _blockClip is { } guarding && state.Action is "pursue" or "idle" && (_blocking += delta) < guarding.Duration) PublishCombatPose(guarding, guarding.Time(_blocking), _blocking);
        else
        {
            _blocking = -1;
            PublishCombatPose(clip, clip.Time(next), next);
        }
        state = state with { Seconds = next, StartPending = false };
        var finiteAction = state.Action == "reload" || state.Action == "attack" && _enemyWeapon?.Automatic != true;
        if (finiteAction && next >= clip.Duration)
        {
            if (state.Action == "reload") _enemyWeaponHandling!.CompleteReload(_enemyWeapon!);
            state = state.Transition("pursue");
        }
        if (state.Action == "attack" && _enemyWeapon?.Automatic == true && Ranged &&
            !_enemyWeaponHandling!.CanFire(_enemyWeapon))
        {
            state = _enemyWeapon.AmmoRegenerationSeconds > 0 ? state.Transition("idle") : _enemyWeaponHandling.CanReload(_enemyWeapon)
                ? BeginWeaponReload(state) : ReselectCombatWeapon(state);
        }
        _state.Engagement = state;
    }

    private FalloutActorEngagement BeginWeaponReload(FalloutActorEngagement state)
    {
        var weapon = _enemyWeapon!;
        var path = _skeletonPath[.._skeletonPath.LastIndexOf('/')] + "/" + weapon.AnimationGroup + weapon.ReloadGroup + ".kf";
        if (_content.TryResolve(path, null, out _) || _actor is not RuntimeNativeCreature && weapon.FindReload(_content.ActorAnimations, _skeletonPath[.._skeletonPath.LastIndexOf('/')], weapon.ReloadGroup) is not null) return state.Transition("reload");
        if (_actor is not RuntimeNativeCreature)
            throw new FileNotFoundException("Source actor reload group is absent: " + path);
        // Creatures without a movement for loading, a behemoth or an alien,
        // have it loaded all the same. Refill their virtual magazine at the attack boundary; never
        // borrow a humanoid animation or manufacture carried ammunition.
        // This recovery policy is explicit; retail recharge cadence is unmeasured.
        _enemyWeaponHandling!.CompleteReload(weapon);
        GD.Print($"OPENNV_ACTOR_EMBEDDED_RECHARGE reference={_state.Reference} weapon={weapon.Form} loaded={_enemyWeaponHandling.Loaded(weapon.Form)} boundary=attack-end retailCadence=unmeasured");
        return state.Transition("pursue");
    }

    private ulong _lastPosed;
    private void PublishCombatPose(NativeActorCombatAnimation clip, float seconds, double elapsed)
    {
        if (!NativeActorPace.PoseDue(_actor, ref _lastPosed)) return;
        _skeleton.ResetSourceBonePoses();
        _skeleton.Node.SetBonePose(_skeleton.BoneIndex(clip.Animation.Sequence.TargetName), Transform3D.Identity);
        var count = 0;
        _combatLayers[count++] = (_combatIdle!.Animation, _combatIdle.Time(elapsed));
        if (_combatAim is not null) _combatLayers[count++] = (_combatAim.Animation, _combatAim.Time(elapsed));
        if (_combatGrip is not null) _combatLayers[count++] = (_combatGrip.Animation, _combatGrip.Time(elapsed));
        _combatLayers[count++] = (clip.Animation, seconds);
        RuntimeNativeNifAnimation.ApplyLayers(_combatLayers.AsSpan(0, count));
    }

    private void AttackTarget(RuntimeNativePlayer? player)
    {
        ++_attacks;
        if (TargetHealth(player) <= 0) return;
        if (Ranged)
        {
            ShootTarget(player);
            return;
        }
        MakeNoise(_world.Loudness(null));
        var distance = _actor.GlobalPosition.DistanceTo(TargetPosition(player));
        var allowed = CurrentAttackRange + MeleeSurfaceExtent + TargetMeleeExtent(player);
        var before = TargetHealth(player);
        var resolvedDamage = _enemyWeapon is null ? new FalloutWeaponDamage(NaturalAttackDamage(), 1, 0, 1) :
            _enemyDamage!.Resolve(_enemyWeapon.Form, _baseWeaponDamage);
        if (_heavyPaths.Contains(_attackPath, StringComparer.OrdinalIgnoreCase))
            resolvedDamage = resolvedDamage with { Amount = resolvedDamage.Amount * FalloutMeleeRules.Heavy(_records, _attackPath.Contains("forward", StringComparison.OrdinalIgnoreCase) ? "forward" : "") };
        var strikeBone = _actor is RuntimeNativeNpc
            ? _enemyWeapon is null && _attackPath.Contains("attackleft", StringComparison.OrdinalIgnoreCase) ? "Bip01 L Hand" : "Bip01 R Hand"
            : (_world.BodyParts(_state.Reference).Parts.SingleOrDefault(part => part.Type == 1) ??
                _world.BodyParts(_state.Reference).Parts.Single(part => part.Type == 0)).Node;
        var bone = _skeleton.BoneIndex(strikeBone);
        var origin = bone >= 0
            ? (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(bone)).Origin
            : _actor.GlobalPosition + Vector3.Up * _radius;
        byte? part = null;
        if (distance <= allowed && CanSeeTarget(player) && _opponent is null && player!.CombatHitPartFrom(origin, _actor) is { } selectedPart)
        {
            part = selectedPart;
            resolvedDamage = resolvedDamage with { Amount = resolvedDamage.Amount * player.Ward(_actor.GlobalPosition) };
            _world.RecordActorWeaponContact(_records.RuntimeFormKey(0x14), _state.Reference, _enemyWeapon?.Form, resolvedDamage.WeaponScriptInstance);
            _context!.DamagePlayer(resolvedDamage with { By = _state.Reference, With = _enemyWeapon?.Form }, selectedPart);
            if (_enemyWeapon is { } weapon) player!.ReceiveWeaponTouchEffects(_state.Reference, weapon.Form);
            player!.ReceiveMeleeKnockback(_actor.GlobalPosition, resolvedDamage.Amount);
            ++_hits;
        }
        else if (distance <= allowed && _opponent is not null && TargetContact(origin) is { } collider)
        {
            resolvedDamage = resolvedDamage with { Amount = resolvedDamage.Amount * _opponent.Ward(_actor.GlobalPosition) };
            part = _opponent.Hit(collider, resolvedDamage, _state.Reference, _context!.Level(), _context.Globals,
                hitWeapon: _enemyWeapon?.Form).Part;
            _opponent.ReceiveMeleeKnockback(_actor.GlobalPosition, resolvedDamage.Amount);
            ++_hits;
        }
        // Only what it strikes wears a weapon; a swing through the air does not.
        if (part is not null && _enemyWeapon?.IsMeleeWeapon == true)
            _enemyWeaponHandling!.ApplyMeleeConditionWear(_enemyWeapon, _records);
        if (_enemyWeapon?.Sounds.TryGetValue("empty", out var swing) == true) _enemySounds!.DispatchSound(swing);
        _lastAttack = new
        {
            kind = "source-melee-Hit",
            source = _state.Base.ToString(),
            range = allowed,
            distance,
            part,
            healthBefore = before,
            healthAfter = TargetHealth(player),
            damage = resolvedDamage.Amount,
            limbDamage = part is null ? (float?)null : resolvedDamage.Amount * resolvedDamage.LimbMultiplier
        };
        GD.Print($"OPENNV_ACTOR_ATTACK reference={_state.Reference} kind=melee target={_state.Engagement?.Target} part={part} health={before:R}->{TargetHealth(player):R}");
    }

    private float NaturalAttackDamage()
    {
        var damage = _actor is RuntimeNativeNpc
            ? _world.StrikingValue(_state.Reference, 56) * FalloutHitRules.Arm(_records, _world.StrikingValue(_state.Reference, FalloutHitRules.WeaponArm))
            : _naturalDamage;
        if (!float.IsFinite(damage) || damage < 0)
            throw new InvalidDataException("Actor natural attack damage is invalid.");
        return damage;
    }
}
