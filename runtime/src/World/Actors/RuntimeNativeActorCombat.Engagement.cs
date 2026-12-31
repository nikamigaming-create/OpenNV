using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed record NativeActorNavigationRoute(Vector3[] Points,
    NativeNavigationProjectionRegion? Projection = null, Func<Vector3, bool>? Arrival = null,
    Func<Vector3, int, Func<Vector3, bool>>? PrefixArrival = null,
    string? SourceSha256 = null, Func<Vector3, bool>? TerminalFloor = null,
    Func<Vector3, bool>? CorridorFloor = null)
{
    internal static Func<Vector3, bool> ReadTerminalFloor(IReadOnlyList<Vector3> path,
        Func<Vector3, int, Func<Vector3, bool>> prefix)
    {
        if (path.Count == 0) throw new InvalidDataException("Source route has no terminal floor.");
        // FindPath emits one point per traversed triangle: preceding portals,
        // then the destination. PrefixRegion indexes the triangle after that
        // portal; a single-triangle route uses its endpoint as the cut plane.
        var index = path.Count - 1;
        return prefix(path[index == 0 ? 0 : index - 1], index);
    }
}

internal sealed record NativeActorCombatContext(Func<RuntimeNativePlayer?> Player, Func<GameplayVitals> Vitals,
    Action<FalloutWeaponDamage, byte> DamagePlayer, Func<Vector3, Vector3, Vector3[]> Route, Func<Vector3, bool> Resident,
    Func<int> Level, FalloutGlobalState Globals, float StepHeight, float Gravity,
    Action<FalloutFormKey, string>? DispatchEvent = null, Func<FalloutFormKey?>? PlayerCell = null,
    float MaximumWalkableSlopeDegrees = PlayerConfiguration.DefaultMaximumWalkableSlopeDegrees,
    Func<FalloutFormKey, ulong, bool, NativeRouteDoorStatus>? RouteDoor = null,
    Func<ulong, FalloutFormKey?>? CollisionReference = null,
    Func<FalloutFormKey, FalloutFormKey, bool>? RequestPortal = null,
    float? ActivationDistanceMeters = null,
    Func<Vector3, Vector3, float, NativeActorNavigationRoute>? RouteRegion = null,
    Func<FalloutFormKey, bool>? DialogueBusy = null,
    Func<FalloutFormKey, FalloutFormKey, bool>? TryAmbientConversation = null,
    Action<FalloutFormKey, FalloutFormKey>? RequestUse = null, Action<NativeActorVolley>? FireAt = null,
    Func<RuntimeNativePlayer?>? Effects = null);

internal sealed partial class RuntimeNativeActorCombat
{
    private NativeActorCombatContext? _context;
    private FalloutActorThreat? _threat;
    private FalloutActorThreat? _sourceThreat;
    private FalloutActorThreat CurrentThreat()
    {
        _threat = _world.ActorThreat(_state.Reference, _sourceThreat ??= FalloutActorThreat.Read(_records, _state.Base, _state.Templates));
        return Harmless ? _threat = _threat with { Aggression = 0, Confidence = 0 } : _threat;
    }
    private uint? _relation;
    private float _detectRange;
    private double _detectionClock;
    private string? _engagementError;
    internal string? EngagementError => _engagementError;
    private string? _assistanceError;
    private bool _engagementPrepared;
    private bool _engagementFleePrepared;
    private long _attacks, _hits, _assistsReceived;
    private int _pendingHitscanImpacts;
    private object? _lastAttack;
    private object? _lastHitscanImpact;
    private object? _lastExplosion;
    private FalloutActorActivityState Activity => _actor is RuntimeNativeNpc npc ? npc.Activity : ((RuntimeNativeCreature)_actor).Activity;
    internal bool OwnsPose => _state.KnockedDown || _fatigueKnockoutError is not null || _context is not null && (_state.Engagement is not null || _state.AggroWarning is not null || _state.Investigation is not null || MindsProperty || ReactingToHit);
    internal bool Restrained => _state.Restrained;
    internal int? ScriptCombatProcedure => _state.Engagement is null ? null : _state.Engagement.Action == "flee" ? 16 : 13;
    internal int? ScriptCombatPackage => _state.Engagement is null ? null : _state.Engagement.Action == "flee" ? 10 : 5;
    private FalloutScriptPackage? Routine => _actor is RuntimeNativeNpc npc ? npc.Routine : ((RuntimeNativeCreature)_actor).Routine;
    private bool PackageAllowsUnprovokedCombat(FalloutFormKey? attackedTarget = null)
    {
        return _actor switch
        {
            RuntimeNativeCreature creature => creature.PackageAllowsUnprovokedCombat(attackedTarget),
            RuntimeNativeNpc npc => npc.PackageAllowsUnprovokedCombat(attackedTarget),
            _ => true
        };
    }
    private object EngagementObservation => new
    {
        state = _state.Engagement,
        ingestibles = _state.Ingestibles,
        threat = _threat,
        relation = _relation,
        lastAttackDecision = _state.Engagement is { } current && _attackDecision is { } decision &&
            decision.Target == current.Target ? (AttackDecision?)decision : null,
        attacks = _attacks,
        hits = _hits,
        assistsReceived = _assistsReceived,
        pendingHitscanImpacts = _pendingHitscanImpacts,
        enemySounds = _enemySounds?.CaptureDiagnostic,
        enemySoundLast = _enemySounds?.LastEvent,
        lastAttack = _lastAttack,
        lastHitscanImpact = _lastHitscanImpact,
        impactMaterialError = _impactMaterialError,
        lastExplosion = _lastExplosion,
        error = _engagementError,
        assistanceError = _assistanceError,
        acquisition = _lastAcquisition,
        warning = _state.AggroWarning,
        investigation = _state.Investigation,
        outmatched = _outmatched,
        warningSounds = _warningSounds?.State,
        warningPresentationBoundary = "source-idle-and-turn;GuardTrespass-dialogue-and-special-warning-idles-unbound",
        motion = MotionObservation,
        boundary = "source-aggression-confidence-0-flee-and-faction-assistance;stealth-avoidance-cover-and-retail-tactics-unmatched"
    };

    private void RestoreEngagementPose()
    {
        // Stopped AI owns the complete captured matrix. Its combat quaternion
        // is derived history and must not round that independent pose again.
        if (RestoreStoppedAiPose()) return;
        if ((_state.Engagement?.Position ?? _state.Investigation?.Position) is not { } position || (_state.Engagement?.Rotation ?? _state.Investigation?.Rotation) is not { } rotation) return;
        _actor.GlobalTransform = new(new Basis(new Quaternion(rotation[0], rotation[1], rotation[2], rotation[3]))
            .Scaled(_actor.Scale), new(position[0], position[1], position[2]));
    }

    private FalloutActorEngagement? CaptureEngagement()
    {
        if (_fatigueKnockoutError is { } fatigueError)
            throw new NotSupportedException("Fatigue knockout continuation is unbound: " + fatigueError);
        if (!Dead && _hitKnockbackError is { } knockbackFailure)
            throw new NotSupportedException($"Living actor hit knockback continuation remains unowned: {knockbackFailure}");
        // A hit can create an engagement before the next physics update. A
        // capture must not publish unsupported combat merely because its policy
        // boundary has not been reached by that update yet. This read does not
        // select a target or mutate the capability latch.
        if (_state.Engagement is not { } state) return null;
        if (!Dead && (Error ?? _engagementError ?? _assistanceError) is { } failure)
            throw new NotSupportedException($"Living actor combat continuation remains unowned: {failure}");
        var p = _actor.GlobalPosition;
        var q = _actor.GlobalBasis.Orthonormalized().GetRotationQuaternion();
        return _state.Engagement = state with
        {
            Position = [p.X, p.Y, p.Z],
            Rotation = [q.X, q.Y, q.Z, q.W],
            WeaponHandling = _enemyWeaponHandling?.Capture() ?? state.WeaponHandling
        };
    }

    private void Provoke(FalloutFormKey attacker)
    {
        if (Dead || _state.Unconscious || attacker == _state.Reference || Lifeless || _state.EssentialKnockout is not null) return;
        // A trap/projectile or non-actor magic caster retains its physical
        // damage attribution, but cannot become an Actor combat target. Do
        // not substitute the player, an ownership faction or an inferred NPC.
        if (!FalloutActorEngagement.IsActorAttacker(_records, attacker)) return;
        if (_world.IgnoresFriendlyHits(_state.Reference) &&
            (attacker == _records.RuntimeFormKey(0x14) && _state.PlayerTeammate || _world.ActorRelation(_state.Reference, attacker) >= 2)) return;
        if (Forgives(attacker)) return;
        _state.AggroWarning = null;
        _state.Investigation = null;
        _struckBy = attacker;
        _state.Engagement ??= new(attacker);
        Activity.RecordAttack();
        Activity.SetAlerted(true);
        Activity.SetCombat(true);
        NotifyAssistance(attacker, attacked: true);
    }

    // Friends strike one another by mistake now and then, above all in a fight. Whoever is already after the other forgives nothing.
    private bool Forgives(FalloutFormKey attacker)
    {
        if (EngagedWith(attacker)) return false;
        var player = _records.RuntimeFormKey(0x14);
        var teammate = attacker == player || _world.Get(attacker).PlayerTeammate;
        var relation = _state.PlayerTeammate && teammate ? 2 : _world.ActorRelation(_state.Reference, attacker);
        var fighting = _state.Engagement is not null || (attacker == player ? _world.PlayerInCombat() : _world.IsInCombat(attacker));
        return _world.FriendlyHits.Forgives(_state.Reference, attacker, relation, fighting);
    }

    private void NotifyAssistance(FalloutFormKey attacker, bool attacked = false)
    {
        if (_context is null) return;
        var player = _context.Player();
        var opponent = attacker == _records.RuntimeFormKey(0x14) ? null :
            CombatActor(attacker);
        if (opponent is null && (attacker != _records.RuntimeFormKey(0x14) || player is not { CollisionResident: true })) return;
        var threat = CurrentThreat();
        foreach (var candidate in CombatActors)
        {
            if (candidate == this) continue;
            try
            {
                candidate.TryAssist(_state, _actor.GlobalPosition, attacker, player, opponent,
                    attacked, threat.Aggression != 3);
            }
            catch (Exception error)
            {
                candidate._assistanceError = error.Message;
                GD.PushError($"OPENNV_COMBAT_ASSISTANCE_UNBOUND reference={candidate._state.Reference} {error.Message}");
            }
        }
    }

    private bool TryAssist(FalloutReferenceInstance victim, Vector3 origin, FalloutFormKey attacker,
        RuntimeNativePlayer? player, RuntimeNativeActorCombat? opponent, bool attacked, bool factionAssistance)
    {
        if (attacker == _state.Reference || Dead || !EffectiveEnabled || _state.Unconscious || HeldStill || _state.EssentialKnockout is not null || _state.Engagement is not null ||
            _engagementError is not null || !_context!.Resident(_actor.GlobalPosition)) return false;
        var passiveCombat = PackageAllowsUnprovokedCombat();
        if (!PackageAllowsUnprovokedCombat(attacked ? victim.Reference : null)) return false;
        var defendingPackageTarget = attacked && !passiveCombat;
        var threat = CurrentThreat();
        if (!defendingPackageTarget)
        {
            if (!factionAssistance || threat.Aggression == 3 || threat.Assistance == 0) return false;
            var relation = _world.ActorRelation(_state.Reference, victim.Reference);
            if (relation != 2 && !(threat.Assistance == 2 && relation == 3)) return false;
        }
        var radius = ThreatRadius(threat);
        if (!float.IsFinite(radius) || radius <= 0 || _actor.GlobalPosition.DistanceTo(origin) > radius ||
            !attacked && !CanSeePoint(opponent?.BodyTargetPoint() ?? player!.CombatTargetPoint, opponent)) return false;
        // Whoever does not see the attacker runs to the one who is attacked.
        _state.AggroWarning = null;
        _state.Investigation = null;
        _state.Engagement = new(attacker, Search: new(Believed: Place(origin)));
        _assistsReceived++;
        Activity.RecordAttack();
        Activity.SetAlerted(true);
        Activity.SetCombat(true);
        _assistanceError = null;
        return true;
    }

    private float ThreatRadius(FalloutActorThreat threat) =>
        (threat.RadiusBehavior ? threat.Radius : FalloutGameSettingFloats.Read(_records, "fSneakMaxDistance")) * _skeleton.UnitsToMetres;

    public override void _PhysicsProcess(double delta)
    {
        try
        {
            AdvanceCombatPhysics(delta);
            AdvanceRetiringPackageAnimationLayers(delta);
        }
        finally
        {
            FinishHitKnockbackPhysics(delta);
            AdvanceLootedBody(delta);
        }
    }

    private void AdvanceCombatPhysics(double delta)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.Combat);
        _enemyMuzzle?.Advance(delta);
        if (_state.ProjectileLaunch is { } launch && EffectiveEnabled)
        {
            try
            {
                _state.ProjectileLaunch = launch.Advance(delta,
                    _records.IniSettings.Float("fAimChaseLookingMult:Combat"),
                    _records.IniSettings.Float("fAnimationMult:General"));
            }
            catch (Exception error)
            {
                _engagementError = error.Message;
                _launchRefusalOwnsError = false;
                GD.PushError($"OPENNV_ACTOR_AIM_CHASE_UNBOUND reference={_state.Reference} {error.Message}");
                return;
            }
        }
        ShowCriticalStage();
        if (Dead)
        {
            RestoreDeath();
            return;
        }
        if (_context is null || !EffectiveEnabled || _state.Unconscious && _state.FatigueKnockout is null) return;
        RefreshProcessEquipment();
        var player = _context.Player();
        if (!_context.Resident(_actor.GlobalPosition)) return;
        if (AdvanceFatigueKnockout()) return;
        AdvanceShouts(player, delta);
        if (_enemyWeapon is { AmmoRegenerationSeconds: > 0 } recharging && !GetTree().Paused)
        {
            try { _enemyWeaponHandling!.AdvanceRecharge(recharging, delta); }
            catch (Exception error)
            {
                if (_engagementError != error.Message) GD.PushError($"OPENNV_ACTOR_RECHARGE_UNBOUND reference={_state.Reference} {error.Message}");
                _engagementError = error.Message;
                return;
            }
        }
        if (_state.ConversationSuppressionSeconds is { } suppression)
            _state.ConversationSuppressionSeconds = FalloutConversationSuppression.Advance(suppression, delta);
        if (ReactingToHit && !_engagementPrepared && _state.Engagement is not null)
        {
            try
            {
                PrepareCombatPresentation();
            }
            catch (Exception error)
            {
                if (_engagementError != error.Message) GD.PushError($"OPENNV_ACTOR_COMBAT_UNBOUND reference={_state.Reference} {error.Message}");
                _engagementError = error.Message;
                _launchRefusalOwnsError = false;
            }
        }
        if (AdvanceEssentialKnockdown(delta) || AdvanceKnockdown() || AdvanceHitReaction(delta) || Dazed(delta) || HeldStill || _engagementError is not null) return;
        try
        {
            if (AdvanceProperty(player, delta)) return;
            if (_state.Engagement is null && !TryCompanionCombat())
            {
                _detectionClock -= delta;
                _shaken = Math.Max(0, _shaken - delta);
                _passing = Math.Max(0, _passing - delta);
                if (_detectionClock <= 0)
                {
                    _detectionClock = .2; // broad-phase scheduling; source rules own eligibility
                    _threat = CurrentThreat();
                    if (_state.PlayerTeammate || _threat.Confidence == 0 || _threat.Aggression == 0 || _shaken > 0 || _passing > 0 ||
                        !PackageAllowsUnprovokedCombat())
                    {
                        ClearRadiusWarning();
                        _state.EndInvestigation();
                    }
                    else if (!TryAcquireThreat(player)) Listen(player);
                }
                if (_state.Engagement is null)
                {
                    AdvanceRadiusWarning(player, delta);
                    if (_state.AggroWarning is not null) _state.Investigation = null;
                    if (_state.Engagement is null)
                    {
                        AdvanceInvestigation(player, delta);
                        return;
                    }
                }
                NotifyAssistance(_state.Engagement!.Target);
            }
            _state.AggroWarning = null;
            _state.Investigation = null;
            if (!ResolveTarget(player))
            {
                if (_state.Engagement is not null) AdvanceAbsence(delta);
                return;
            }
            if (LeavesThroughDoor() || AdvanceSearch(player, delta)) return;
            StopPackageMotion();
            _enemyObject?.Root.Show();
            _threat = CurrentThreat();
            _detectRange = ThreatRadius(_threat);
            if (!float.IsFinite(_detectRange) || _detectRange <= 0) throw new InvalidDataException("Actor threat radius is invalid.");
            WeighFight(player, delta);
            if (Flees)
            {
                PrepareCombatPresentation();
                AdvanceFlee(player, delta);
                return;
            }
            PrepareCombatPresentation();
            AdvanceEngagement(player, delta);
        }
        catch (Exception error)
        {
            _engagementError = error.Message;
            _launchRefusalOwnsError = error is LaunchAdmissionException admission && ReferenceEquals(admission.Refusal, _launchRefusal);
            if (_actor is CharacterBody3D body) body.Velocity = Vector3.Zero;
            _previousKnockbackVertical = 0;
            GD.PushError($"OPENNV_ACTOR_COMBAT_UNBOUND reference={_state.Reference} {error}");
        }
    }

    private void PrepareCombatPresentation()
    {
        if (_engagementError is not null) return;
        _threat = CurrentThreat();
        var fleeing = Flees;
        if (_engagementPrepared && _engagementFleePrepared != fleeing)
        {
            var previous = _state.Engagement!;
            // Confidence belongs to mutable actor values. Crossing cowardly
            // confidence replaces the old action palette, not the target,
            // item magazines, fired projectiles or authoritative random stream.
            RetireCombatWeaponPresentation();
            _state.Engagement = previous with
            { WeaponHandling = _enemyWeaponHandling?.Capture() ?? previous.WeaponHandling };
            _engagementPrepared = false;
        }
        _state.Engagement = _state.Engagement!.ForConfidence(fleeing ? (byte)0 : _threat.Confidence);
        if (!_engagementPrepared)
        {
            if (fleeing) PrepareFlee();
            else PrepareEngagement();
            _engagementFleePrepared = fleeing;
            _engagementPrepared = true;
            _state.CaptureEngagement = CaptureEngagement;
        }
        // Models remain prepared after an engagement ends. Each new
        // engagement binds the actor's existing stream without drawing from it.
        _state.Engagement = FalloutAttackAnimationSelection.BindRandomOwner(_state.Engagement!, _state.AttackRandom.State);
        Activity.SetAlerted(true);
        Activity.SetCombat(true);
        Activity.SetWeaponDrawn(_enemyWeapon is not null);
    }

    private void PrepareFlee()
    {
        PrepareMovement();
        if (_enemySounds is null)
        {
            _enemySounds = new(_records, _content, _actor, _skeleton.UnitsToMetres, _state.SoundRandom, _state.AnimationSoundEvents);
            _actor.AddChild(_enemySounds);
        }
        var directory = _skeletonPath[.._skeletonPath.LastIndexOf('/')];
        var gender = _actor is RuntimeNativeNpc npc && npc.Appearance.Female ? "female/" : "";
        _movementPath = SelectPath(directory, $"locomotion/{gender}mtfastforward", $"locomotion/{gender}mtforward",
            "locomotion/mtfastforward", "locomotion/mtforward", "mtforward", "locomotion/mtidle", "mtidle"); // what is bolted down only stands
        _combatIdle = Clip(SelectPath(directory, "locomotion/mtidle", "mtidle"), true);
        _ = Clip(_movementPath, true);
    }

    private void AdvanceFlee(RuntimeNativePlayer? player, double delta)
    {
        var state = _state.Engagement!;
        var offset = _actor.GlobalPosition - TargetPosition(player);
        offset.Y = 0;
        var distance = offset.Length();
        if (distance >= _detectRange)
        {
            EndEngagement();
            return;
        }
        if (offset.IsZeroApprox()) offset = _actor.GlobalBasis.Z;
        var target = _actor.GlobalPosition + offset.Normalized() * _detectRange;
        var destination = PursuitTarget(target, delta, 0);
        if (state.Action != "flee") state = state.Transition("flee");
        FalloutActorPathTurn? pathTurn = null;
        var turnLeft = false;
        var headingTarget = destination;
        if (headingTarget is null && state.PathTurn is { } pendingTurn)
            headingTarget = new Vector3(pendingTurn.TargetX, pendingTurn.TargetY, pendingTurn.TargetZ);
        var turning = headingTarget is { } facingTarget && FacePath(facingTarget, delta, state.PathTurn, out pathTurn, out turnLeft);
        if (headingTarget is null) _routeTurning = false;
        var clip = turning ? PathTurnClip(turnLeft) : destination.HasValue ? Clip(_movementPath, true) : _combatIdle!;
        if (state.Animation is { } previous && !previous.Equals(clip.Path, StringComparison.OrdinalIgnoreCase))
        {
            if (!IsPathClip(previous) ||
                !state.AnimationHash!.Equals(Clip(previous, true).Hash, StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException("Saved flee animation differs from the winning source.");
            state = state.Transition("flee");
        }
        if (state.Animation is not null && (!state.Animation.Equals(clip.Path, StringComparison.OrdinalIgnoreCase) ||
            !state.AnimationHash!.Equals(clip.Hash, StringComparison.OrdinalIgnoreCase)))
            throw new NotSupportedException("Saved flee animation differs from the winning source.");
        state = state with { Animation = clip.Path, AnimationHash = clip.Hash, PathTurn = pathTurn };
        var next = state.Seconds + delta;
        Activity.SetMovement(running: destination.HasValue && !turning, sneaking: false);
        MoveActor(destination.HasValue && !turning ? clip.RootDisplacement(state.Seconds, next) : Vector3.Zero, delta, destination);
        foreach (var key in clip.Events.Crossed(state.Seconds, next, state.StartPending))
            _enemySounds!.Dispatch(key);
        PublishCombatPose(clip, clip.Time(next), next);
        _state.Engagement = state with { Seconds = next, StartPending = false };
    }

    private bool _sourceBindingsRetired;

    internal void RetireSourceBindings(bool leaving = false)
    {
        if (_sourceBindingsRetired) return;
        _sourceBindingsRetired = true;
        try
        {
            // Ready may have queued corpse construction earlier in this frame.
            // A streamed candidate can retire before that deferred call runs.
            // Complete its actual native body while it still owns the binding.
            if (!leaving && Dead && !_deathPresentationAttempted && _state.CaptureCorpseEquipment == CaptureCorpseEquipment)
                RestoreDeath();
            SettleLootedBody();
            RetainCorpseEquipment();
            RetainStoppedPoseReadiness();
            // A destination can already own the same reference. Only the
            // current binding may retain its pose during retirement.
            if (_state.CaptureEngagement == CaptureEngagement) CaptureEngagement();
        }
        finally
        {
            if (_state.PrepareNativeInventoryRemoval == PrepareNativeInventoryRemoval) _state.PrepareNativeInventoryRemoval = null;
            if (_state.StopCombat == StopCombat) _state.StopCombat = null;
            if (_state.StopLooking == StopLooking) _state.StopLooking = null;
            if (_state.QuerySpatialPlacement == CaptureSpatialPlacement) _state.QuerySpatialPlacement = null;
            if (_state.CaptureEngagement == CaptureEngagement)
            {
                _world.RetireOutgoingWeaponTarget(_state.Reference);
                _state.CaptureEngagement = null;
            }
            if (_state.CanCaptureCorpseEquipment == CorpseEquipmentCaptureReady) _state.CanCaptureCorpseEquipment = null;
            if (_state.CaptureCorpseEquipment == CaptureCorpseEquipment) _state.CaptureCorpseEquipment = null;
            if (_state.CaptureCorpseEquipmentForFiniteWait == CaptureCorpseEquipmentForFiniteWait) _state.CaptureCorpseEquipmentForFiniteWait = null;
            DisposeRouteSearch();
            _stepQueries?.Dispose();
            _stepQueries = null;
            _movementEdge?.Dispose();
            _movementEdge = null;
            _eatObjects?.Dispose();
            _eatObjects = null;
        }
    }

    internal void RestoreSourceBindings()
    {
        if (!IsInsideTree() || _sourceBindingsRetired ||
            _state.QuerySpatialPlacement is not null && _state.QuerySpatialPlacement != CaptureSpatialPlacement) return;
        _state.QuerySpatialPlacement ??= CaptureSpatialPlacement;
        _state.StopCombat ??= StopCombat;
        _state.StopLooking ??= StopLooking;
        _state.CaptureEngagement ??= CaptureEngagement;
        _state.CanCaptureCorpseEquipment ??= CorpseEquipmentCaptureReady;
        _state.CaptureCorpseEquipment ??= CaptureCorpseEquipment;
        _state.CaptureCorpseEquipmentForFiniteWait ??= CaptureCorpseEquipmentForFiniteWait;
        _state.PrepareNativeInventoryRemoval ??= PrepareNativeInventoryRemoval;
    }
}
