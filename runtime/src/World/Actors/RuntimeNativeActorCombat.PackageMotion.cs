using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private NativeActorCombatAnimation? _packageWalk, _packageRun, _packageIdle;
    private readonly Dictionary<string, FalloutActorMovementAnimation> _packageMovementSelections = [];
    internal FalloutActorMovementAnimation? PackageAnimationSelection { get; private set; }
    private NativeActorCombatAnimation? _packageSneakWalk, _packageSneakRun, _packageSneakIdle;
    private NativeOwnedAnimationSoundPlayer? _packageSounds;
    private NativeOwnedAnimationSoundPlayer PackageSounds()
    {
        if (_packageSounds is not null) return _packageSounds;
        _packageSounds = new(_records, _content, _actor, _skeleton.UnitsToMetres,
            _state.SoundRandom, _state.AnimationSoundEvents,
                (_actor as RuntimeNativeCreature)?.Appearance.Creature);
        _actor.AddChild(_packageSounds);
        return _packageSounds;
    }

    internal void UseIngestible(FalloutFormKey item)
    {
        var context = _context ?? throw new NotSupportedException("Actor ingestible use has no gameplay context.");
        var use = _world.PrepareActorIngestible(_state.Reference, item, context.Level(), context.Globals,
            _world.PlayerHardcore);
        if (use.Sound is { } sound) PackageSounds().PrepareSound(sound);
        use.Commit();
        _world.AidTaken(_state.Reference, item);
        if (use.Sound is { } consumedSound) PackageSounds().DispatchSound(consumedSound);
    }
    internal bool PackageOwnsPose { get; private set; }
    internal bool PackageMoving { get; private set; }
    private Vector3 _packageDestination;
    private bool _packageDestinationActive;
    internal Vector3? PackageDestination => PackageOwnsPose && _packageDestinationActive ? _packageDestination : null;
    internal bool PackageMovementReady => _context is not null &&
        _context.Resident(_actor.GlobalPosition) && _world.IsEnabled(_state.Reference) &&
        !Dead && !_state.Unconscious && !HeldStill;
    /// <summary>One line on how the way goes, for whoever watches.</summary>
    internal string Gait => $"goes={(PackageRoutePending ? "looks for the way" : _pursuitPath.Length > 0 ? $"on the way {_pursuitCursor}/{_pursuitPath.Length}" : "stands")} searches={_routeRequests} failed={_routeFailures} " +
        $"last={_routeMilliseconds:f0}ms door={_routeDoor?.ToString() ?? "-"} blocked={_movementBlock ?? _stepBlock ?? "-"} stall={_routeStall:f2} turning={_routeTurning} next={_waypointDistance:f2} moved={_lastRootMotion.Length() * 1000:f1}mm scale={_motionScale:f2}/{_pathHeadingMotionScale:f2} again={_replanned} from={_actor.GlobalPosition:f2} to={_routeTarget:f2} no={(_routeError is { } wrong ? wrong[..Math.Min(wrong.Length, 420)] : "-")}";
    private Vector3 _lastRootMotion;
    private string _replanned = "-";
    internal bool PackageRouteRestorable => _routeSearch is null && _pursuitPath.Length > 0;
    internal bool PackageRoutePending => _routeSearch is not null;
    internal FalloutTravelRouteFailure? PackageRouteFailure => _routeSearch is null && _routeDoor is null &&
        _pursuitPath.Length == 0 && _routeError is { } error && _routeFailures > 0
            ? new(error, _routeFailures, Math.Max(0, _routeClock)) : null;
    internal RuntimeNativePlayer? PackagePlayer => _context?.Player();
    internal FalloutFormKey? PackagePlayerCell => _context?.PlayerCell?.Invoke();
    private FalloutReferencePlacement? _playerArrival;

    internal void BindPackagesAtArrival(FalloutReferencePlacement? placement, Action bind)
    {
        // The detached destination evaluates package conditions before the
        // player body can move there. Scope the actual save/door destination
        // to that evaluation. Never expose it to live perception or combat.
        _playerArrival = placement;
        try { bind(); }
        finally { _playerArrival = null; }
    }

    internal FalloutReferencePlacement? PackagePlayerPlacement()
    {
        if (_playerArrival is not null) return _playerArrival;
        if (PackagePlayer is not { } player || PackagePlayerCell is not { } cell) return null;
        var position = player.GlobalPosition / _skeleton.UnitsToMetres;
        return new(cell, [position.X, -position.Z, position.Y], [0, 0, Formats.Gamebryo.GamebryoCoordinate.ReferenceEuler(player.GlobalBasis.Orthonormalized()).Z]);
    }

    internal bool PackagePlayerInSameCell() => _world.InSameCell(_state.Reference, _records.RuntimeFormKey(0x14),
        PackagePlayerPlacement() ?? throw new NotSupportedException("Package continuation has no player spatial owner."), _skeleton.UnitsToMetres);
    internal FalloutActorPackageMotion? PackageMotion => _state.PackageMotion;
    internal bool SandboxAdmissionCaptureReady => !Dead && !OwnsPose && !_state.Restrained && StoppedAiPoseCaptureReady &&
        _state.Engagement is null && _state.PackageMotion is null && _pursuitPath.Length == 0 &&
        _routeSearch is null && _routeDoor is null && _packageSounds?.CanCaptureSilent != false;
    internal float PackageActivationRange => _context?.ActivationDistanceMeters is { } range && float.IsFinite(range) && range > 0
        ? range : throw new NotSupportedException("NPC portal has no validated configured interaction range.");
    internal bool RequestPackagePortal(FalloutFormKey door)
    {
        var approach = _routeDoor;
        var admitted = (_context?.RequestPortal ?? throw new NotSupportedException("NPC Travel has no native portal activation owner."))(_state.Reference, door);
        // Publish the real event admission on the matching physical owner.
        // A callback can transfer/retire/rebind this actor before returning.
        if (admitted && approach is { Portal: true } && approach.Reference == door && ReferenceEquals(_routeDoor, approach))
            approach.Requested = true;
        return admitted;
    }
    internal uint PackageRandom(uint bound) => _state.SoundRandom.NextBounded(bound);
    internal void SetPatrolProgress(FalloutPatrolProgress progress)
    {
        if (_state.PackageMotion is { } motion) _state.PackageMotion = motion with { Patrol = progress };
    }
    internal void SetEscortProgress(FalloutEscortProgress progress)
    {
        if (_state.PackageMotion is { } motion) _state.PackageMotion = motion with { Escort = progress };
    }
    internal void SetEditorTravelProgress(FalloutEditorTravelProgress progress)
    {
        if (_state.PackageMotion is { } motion) _state.PackageMotion = motion with { EditorTravel = progress };
    }
    internal void SetSleepProgress(FalloutActorSleepProgress progress)
    {
        if (_state.PackageMotion is not { } motion) throw new NotSupportedException("Sleep has no observed package motion.");
        _state.PackageMotion = motion with { Sleep = progress };
    }
    internal void SetEatPackageProgress(FalloutActorEatPackageProgress progress)
    {
        if (_state.PackageMotion is not { } motion) throw new NotSupportedException("Eat has no observed package motion.");
        _state.PackageMotion = motion with { EatPackage = progress };
    }
    internal void SetTravelProgress(FalloutTravelProgress progress)
    {
        if (_state.PackageMotion is not { } motion) throw new NotSupportedException("Travel has no observed package motion.");
        if (progress.NavigationSha256 is not null)
            progress = progress with
            {
                // Search iterators are disposable. Retain the real pose and
                // target; cold restoration starts that unfinished query again.
                RoutePending = !progress.Complete && PackageRoutePending,
                RouteWaypoints = !progress.Complete && PackageRoutePending ? [] : _pursuitPath.Select(point => new[] { point.X, point.Y, point.Z }).ToArray(),
                RouteCursor = !progress.Complete && PackageRoutePending ? 0 : _pursuitCursor,
                RouteFailure = progress.Complete ? null : PackageRouteFailure
            };
        _state.PackageMotion = motion with { Travel = progress };
    }
    internal void ObservePackageArrival(Vector3 destination, float radius)
    {
        if (!PackageOwnsPose || _mover?.IsOnFloor() != true || !destination.IsFinite() ||
            !float.IsFinite(radius) || radius < 0 || _actor.GlobalPosition.DistanceTo(destination) > radius)
            throw new InvalidOperationException("Package arrival has no observed supported native endpoint.");
        if (_routeSearch is null && _pursuitPath.Length > 0) return;
        DisposeRouteSearch();
        // An actor can begin inside its source destination. This consumed
        // point records its observed stationary pose, with no invented edge.
        _pursuitPath = [_actor.GlobalPosition];
        _pursuitCursor = 1;
        _routePackage = _state.PackageMotion?.Package;
        _routeTarget = destination;
        _routeClock = 0;
        _routeStall = 0;
        _routeError = null;
        _routeFailures = 0;
    }
    internal void CompleteDialoguePackage()
    {
        if (_state.PackageMotion is not { } motion) throw new NotSupportedException("Dialogue completion has no observed package motion.");
        _state.PackageMotion = motion with { DialogueCompleted = true };
    }
    internal void FacePackageDirection(Vector3 direction, double delta)
    {
        TurnToward(_actor.GlobalPosition + direction, delta);
        // Marker/guard facing follows the motion observation in this step.
        // Publish that actual rotation before a save or package retirement.
        if (PackageOwnsPose && _state.PackageMotion is { } motion)
        {
            var rotation = _actor.GlobalBasis.Orthonormalized().GetRotationQuaternion();
            _state.PackageMotion = motion with { Rotation = [rotation.X, rotation.Y, rotation.Z, rotation.W] };
        }
    }
    internal Vector3 ProjectPackageDestination(Vector3 authored)
    {
        PrepareMovement();
        var route = _context!.Route(authored, authored);
        return ProjectPackageDestination(authored, route);
    }

    internal static Vector3 ProjectPackageDestination(Vector3 authored, IReadOnlyList<Vector3> route)
    {
        // Source markers may float above their NAVM floor. Their elevation is
        // not a locomotion step: movement still follows and physically refines
        // the authored route to the projected floor. Retain lateral proximity
        // and the existing bound for projections above the marker.
        var offset = route.Count == 0 ? Vector3.Inf : route[^1] - authored;
        // Where the floor ends short of the spot, one stops at its edge.
        if (!offset.IsFinite())
            throw new NotSupportedException("Package destination has no nearby authored navigation floor.");
        return route[^1];
    }

    internal void StopPackageMotion()
    {
        _packageLayerPosePublished = false;
        if (OwnsPose) InvalidatePackageRouteReceipt();
        _eatObjects?.SetVisible(false);
        PackageOwnsPose = false;
        PackageMoving = false;
        PackageAnimationSelection = null;
        _packageWeapon?.Root.Hide();
        if (!OwnsPose && _mover is not null) _mover.Velocity = Vector3.Up * _mover.Velocity.Y;
    }

    // Accepted package replacement retires disposable navigation, independently
    // of stopping its pose. A committed door activation remains world-owned.
    internal void RetirePackageMotionNavigation(FalloutFormKey outgoingPackage)
    {
        if (_routePackage != outgoingPackage || OwnsPose) return;
        if (_routeSearch is not null)
        {
            DisposeRouteSearch();
            ++_retiredPursuitSearches;
        }
        InvalidatePackageRouteReceipt();
        ResetDoorNavigation();
        _routePackage = null;
        _routeIntent = null;
        _routeArrival = null;
        _routeWork = null;
        _routeTarget = Vector3.Zero;
        _routeEnd = Vector3.Zero;
        _routeClock = 0;
        _routeStall = 0;
        _waypointDistance = float.PositiveInfinity;
        _routeError = null;
        _routeFailures = 0;
        _coarseRouteError = null;
        _routeRefinements = 0;
    }

    internal void RestorePackageMotion()
    {
        if (_state.SandboxAdmissionFailure is not null) return;
        if (_state.Engagement is not null) return;
        if (_state.FurnitureContinuation is { Phase: not 1 }) return;
        if (_state.SelectionFailure is not null) return;
        if (_state.PendingPackageSelection is not null) return;
        if (_state.PendingSandboxStart is not null) return;
        if (_state.DialogueContinuation is not null) return;
        // NPC binding can retry before its body enters the tree. Its registered
        // pre-begin owner already restored the actual pose; a retained motion
        // from the retired package must not overwrite it during Ready.
        if (_state.CanCapturePackageBindingFailure?.Invoke() == true) return;
        if (_state.PackageBindingFailure is { } stopped)
        {
            stopped.Validate();
            _actor.GlobalTransform = new(new Basis(new Vector3(stopped.Basis[0], stopped.Basis[1], stopped.Basis[2]),
                new Vector3(stopped.Basis[3], stopped.Basis[4], stopped.Basis[5]),
                new Vector3(stopped.Basis[6], stopped.Basis[7], stopped.Basis[8])),
                new(stopped.Position[0], stopped.Position[1], stopped.Position[2]));
            return;
        }
        if (_state.PackageMotion is not { } motion) return;
        if (_state.DeferredPackageContinuation?.RetainedAssignment is not null)
        {
            // Unloaded source selection can supersede a previously observed
            // native procedure. Restore that body's last pose, never its old
            // route or clock, while the incoming procedure is still pending.
            motion.Validate();
            _actor.GlobalTransform = new(new Basis(new Quaternion(motion.Rotation[0], motion.Rotation[1],
                motion.Rotation[2], motion.Rotation[3])).Scaled(_actor.Scale),
                new(motion.Position[0], motion.Position[1], motion.Position[2]));
            return;
        }
        if (_state.PackageAssignment is { } assignment && assignment.Package != motion.Package)
        {
            GD.Print($"OPENNV_NATIVE_PACKAGE_MOTION_STALE reference={_state.Reference} saved={motion.Package} current={assignment.Package} restored=false");
            _state.PackageMotion = null;
            return;
        }
        if (_actor is RuntimeNativeNpc { CurrentFurniture: not null }) return;
        motion.Validate();
        if (motion.Travel?.PortalArrival is not null || motion.AccompanyPortal is not null)
        {
            if (motion.Travel is { } portalTravel) _world.ValidateTravelPortalArrival(_state.Reference, portalTravel);
            else motion.AccompanyPortal!.Validate(_records, _world, _state.Reference, _records.GetEffective(motion.Package));
            var placement = _world.Placement(_state.Reference);
            var position = GamebryoCoordinate.ConvertVector(new(placement.Position[0], placement.Position[1], placement.Position[2])) * _skeleton.UnitsToMetres;
            var rotation = GamebryoCoordinate.ConvertReferenceEuler(new(placement.RotationRadians[0], placement.RotationRadians[1],
                placement.RotationRadians[2]), 1).GetRotationQuaternion();
            if (!position.IsEqualApprox(new(motion.Position[0], motion.Position[1], motion.Position[2])) ||
                !rotation.IsEqualApprox(new Quaternion(motion.Rotation[0], motion.Rotation[1], motion.Rotation[2], motion.Rotation[3])))
                throw new InvalidDataException("Saved portal package pose differs from its committed XTEL arrival.");
        }
        if (!Dead && motion.Travel is { NavigationSha256: not null } travel)
        {
            _routePackage = motion.Package;
            _pursuitPath = travel.RouteWaypoints!.Select(point => new Vector3(point[0], point[1], point[2])).ToArray();
            _pursuitCursor = travel.RouteCursor;
            _routeTarget = new(travel.RouteTarget![0], travel.RouteTarget[1], travel.RouteTarget[2]);
            _routeClock = travel.RouteFailure?.RetrySeconds ?? 0;
            _routeError = travel.RouteFailure?.Error;
            _routeFailures = travel.RouteFailure?.Failures ?? 0;
            _routeStall = 0;
            _waypointDistance = float.PositiveInfinity;
        }
        _actor.GlobalTransform = new(new Basis(new Quaternion(motion.Rotation[0], motion.Rotation[1],
            motion.Rotation[2], motion.Rotation[3])).Scaled(_actor.Scale),
            new(motion.Position[0], motion.Position[1], motion.Position[2]));
        RestorePackageAnimationLayers(motion);
    }

    /// <summary>
    /// Walks to a spot where one then turns a certain way, and says whether one stands there. Within the slack nobody walks on: walking
    /// turns the body to the last centimetres while the caller turns it the spot's way, and against each other neither ever gets there.
    /// The last of the stride may carry one closer, but never past the spot and out on its other side.
    /// </summary>
    internal bool WalkToSpot(FalloutPluginRecord package, Vector3 spot, float reach, float slack, bool running, double delta,
        bool weaponDrawn, bool sneaking = false)
    {
        var there = StandsWithin(spot, reach + slack);
        AdvancePackageMotion(package, spot, there ? reach + slack : reach, running, delta, weaponDrawn, requireArrivalHeight: true,
            sneaking, strideEndsAtTarget: true);
        return StandsWithin(spot, reach + slack);
    }

    private bool StandsWithin(Vector3 spot, float distance) =>
        _mover?.IsOnFloor() == true && _actor.GlobalPosition.DistanceTo(spot) <= distance;

    internal bool AdvancePackageMotion(FalloutPluginRecord package, Vector3 target, float distance,
        bool running, double delta, bool weaponDrawn = false, bool requireArrivalHeight = false, bool sneaking = false,
        string? navigationSha256 = null, bool strideEndsAtTarget = false)
    {
        var deferred = _state.DeferredPackageContinuation?.RetainedAssignment is not null
            ? _state.DeferredPackageContinuation : null;
        sneaking |= Routine?.Sneaking == true;
        try
        {
            return AdvancePackageMotionCore(package, target, distance, running, delta, weaponDrawn, requireArrivalHeight,
                sneaking, deferred, navigationSha256, strideEndsAtTarget);
        }
        catch (Exception error) when (deferred is not null)
        {
            // A failed incoming publication may already have moved the body or
            // consumed text-key effects. It cannot become an unchanged unloaded
            // prefix again after retirement.
            _state.ScriptError ??= $"Native package handoff failed: {error.Message}";
            _state.DeferredPackageContinuation = null;
            _state.ProcedureCaptureBlocker = FalloutUnloadedActorPackages.ContinuationBlocker;
            throw;
        }
    }

    private bool AdvancePackageMotionCore(FalloutPluginRecord package, Vector3 target, float distance,
        bool running, double delta, bool weaponDrawn, bool requireArrivalHeight, bool sneaking,
        FalloutActorDeferredPackageContinuation? deferred, string? navigationSha256, bool strideEndsAtTarget)
    {
        if (deferred is not null)
        {
            var incoming = _state.CapturePackageAssignment?.Invoke();
            if (incoming is null || incoming.Done || incoming.Package != package.FormKey ||
                !incoming.Sha256.Equals(package.ReadDataHash(), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Deferred native motion has no matching active source assignment.");
        }
        StopPackageMotion();
        if (OwnsPose || !PackageMovementReady) return false;
        PrepareMovement();
        ValidatePackageRouteContinuity(package.FormKey, target, distance, navigationSha256);
        var hash = package.ReadDataHash();
        var offset = target - _actor.GlobalPosition;
        var moving = (requireArrivalHeight ? offset.Length() : new Vector2(offset.X, offset.Z).Length()) > distance;
        var movementRequested = moving;
        var retained = deferred is null ? _state.PackageMotion : null;
        var retainedArrival = retained?.Package == package.FormKey ? retained.ArrivalTurn : null;
        if (retainedArrival is not null && movementRequested)
            throw new NotSupportedException("Arrival heading has no admitted concurrent movement continuation.");
        Vector3? destination;
        using (OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.PackagePursuit))
            destination = moving ? PursuitTarget(target, delta, distance, package.FormKey, navigationSha256) : null;
        moving &= destination.HasValue;
        FalloutActorPathTurn? pathTurn = null, arrivalTurn = null;
        var turnLeft = false;
        var headingTarget = destination;
        if (headingTarget is null && movementRequested && retained?.Package == package.FormKey && retained.PathTurn is { } pendingTurn)
            headingTarget = new Vector3(pendingTurn.TargetX, pendingTurn.TargetY, pendingTurn.TargetZ);
        bool turning;
        if (retainedArrival is { } arrival)
        {
            headingTarget = new Vector3(arrival.TargetX, arrival.TargetY, arrival.TargetZ);
            var forward = -_actor.GlobalBasis.Orthonormalized().Z;
            var current = MathF.Atan2(-forward.X, -forward.Z);
            var alreadyReached = arrival.MinimumRemainingSeconds == 0 &&
                MathF.Abs(WrappedHeading(arrival.HeadingRadians - current)) <= PathTurnAdmissionRadians;
            turning = FacePath(headingTarget.Value, delta, arrival, out arrivalTurn, out turnLeft);
            if (alreadyReached)
            {
                turning = false;
                _routeTurning = false;
            }
        }
        else turning = headingTarget is { } facingTarget &&
            FacePath(facingTarget, delta, retained?.Package == package.FormKey ? retained.PathTurn : null,
                out pathTurn, out turnLeft);
        if (headingTarget is null) _routeTurning = false;
        moving &= !turning;
        // A pending route or observed arrival needs only an idle. Missing
        // locomotion must not prevent that real observation, nor leave an
        // idle cached as a false indication that every movement clip loaded.
        var requestedClip = turning ? PathTurnClip(turnLeft, sneaking) : SelectPackageMotionClip(moving, running, sneaking);
        var movementSelection = PackageAnimationSelection;
        var idleClip = SelectPackageMotionClip(false, false, sneaking);
        PackageAnimationSelection = movementSelection;
        _packageLayerClips.TryAdd(idleClip.Path, idleClip);
        if (turning) PackageAnimationSelection = null;
        _ = PackageSounds();
        PreparePackageWeapon(package, weaponDrawn, sneaking);
        PackageMoving = moving;
        if (retained?.Package == package.FormKey && !retained.PackageSha256.Equals(hash, StringComparison.OrdinalIgnoreCase))
            throw new NotSupportedException("Saved package differs from its winning source.");
        var playback = AdvancePackageAnimationLayers(retained, turning || moving ? requestedClip : null, delta, idleClip);
        var clip = playback.Clip;
        var next = playback.To;
        Activity.SetMovement(running && moving, sneaking);
        var rootMotion = _lastRootMotion = ConsumePackageAccumulation();
        // The latched source turn handler explicitly clears translation even
        // while old manager sequences continue their actual accumulation.
        var leavesTarget = strideEndsAtTarget && !movementRequested && (_actor.GlobalBasis * rootMotion).Dot(offset with { Y = 0 }) <= 0;
        MoveActor(turning || retainedArrival is not null || leavesTarget ? Vector3.Zero : rootMotion, delta, destination);
        var nativeArrival = navigationSha256 is not null && !movementRequested &&
            NativePackageRouteReceipt.AlreadyWithinRegion(_actor.GlobalPosition, target, distance, _mover!.IsOnFloor(), requireArrivalHeight);
        if (!nativeArrival && navigationSha256 is { } sourceHash && _routeSearch is null && _routeDoor is null && _routeError is null)
        {
            ConsumeReachedPursuitWaypoints();
            nativeArrival = _packageRouteReceipt?.Arrived(PackageRouteIdentity(package.FormKey, target, distance, sourceHash),
                _pursuitPath, _actor.GlobalPosition, _mover!.IsOnFloor(), _pursuitCursor) == true;
            if (nativeArrival) ++_packageRouteArrivals;
        }
        DispatchPackageLayerEvents();
        using (OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.PackagePose))
            if (!_headless)
            {
                PublishPackageAnimationLayers();
                if (weaponDrawn)
                {
                    _packageAim?.Animation.ApplySourceTime(_packageAim.Time(next));
                    _packageGrip?.Animation.ApplySourceTime(_packageGrip.Time(next));
                }
            }
        using var snapshotWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.PackageSnapshot);
        var position = _actor.GlobalPosition;
        var rotation = _actor.GlobalBasis.Orthonormalized().GetRotationQuaternion();
        // A committed Accompany portal receipt ends at this first actual
        // destination-body observation, without repeating its source event.
        _state.PackageMotion = new(package.FormKey, hash, clip.Path, clip.Hash, next,
            (_packageMovementLayer ?? _packageIdleLayer)!.StartPending,
            [position.X, position.Y, position.Z], [rotation.X, rotation.Y, rotation.Z, rotation.W],
            retained?.Package == package.FormKey ? retained.Patrol : null,
            retained?.Package == package.FormKey ? retained.Escort : null,
            retained?.Package == package.FormKey ? retained.EditorTravel : null,
            retained?.Package == package.FormKey && retained.DialogueCompleted,
            retained?.Package == package.FormKey ? retained.Travel : null,
            retained?.Package == package.FormKey ? retained.Guard : null,
            Wander: retained?.Package == package.FormKey ? retained.Wander : null,
            Sandbox: retained?.Package == package.FormKey ? retained.Sandbox : null,
            Sleep: retained?.Package == package.FormKey ? retained.Sleep : null,
            PathTurn: pathTurn, AnimationLayers: CapturePackageAnimationLayers(), ArrivalTurn: arrivalTurn);
        if (deferred is not null)
        {
            _state.DeferredPackageContinuation = null;
            if (_state.ProcedureCaptureBlocker == FalloutUnloadedActorPackages.ContinuationBlocker)
                _state.ProcedureCaptureBlocker = null;
        }
        _packageDestination = target;
        _packageDestinationActive = movementRequested && !nativeArrival;
        PackageOwnsPose = true;
        return nativeArrival;
    }

    private NativeActorCombatAnimation SelectPackageMotionClip(bool moving, bool running, bool sneaking)
    {
        PackageAnimationSelection = null;
        if (sneaking)
        {
            if (!moving) return _packageSneakIdle ??= Load("sneakmtidle", "mtidle", "locomotion/mtidle");
            if (running) return _packageSneakRun ??= Load("sneakmtfastforward", "sneakmtforward", "mtfastforward", "locomotion/mtfastforward", "mtforward", "locomotion/mtforward", "mtidle");
            return _packageSneakWalk ??= Load("sneakmtforward", "mtforward", "locomotion/mtforward", "mtidle", "locomotion/mtidle");
        }
        if (!moving) return _packageIdle ??= Load("mtidle", "locomotion/mtidle");
        var group = running ? "mtfastforward" : "mtforward";
        var clip = running ? (_packageRun ??= LoadMovement(group)) : (_packageWalk ??= LoadMovement(group));
        PackageAnimationSelection = _packageMovementSelections[group];
        return clip;

        NativeActorCombatAnimation LoadMovement(string group)
        {
            string[] folders = _actor is RuntimeNativeNpc npc
                ? ["", "locomotion/" + (npc.Appearance.Female ? "female" : "male"), "locomotion"]
                : ["", "locomotion"];
            var selection = _content.ActorAnimations.ResolveUnmodifiedMovement(
                _skeletonPath[.._skeletonPath.LastIndexOf('/')], group, folders);
            var animation = new NativeActorCombatAnimation(selection.Path, _content, _skeleton, null, true);
            _packageMovementSelections.Add(group, selection);
            return animation;
        }
        NativeActorCombatAnimation Load(params string[] groups) =>
            new(SelectPath(_skeletonPath[.._skeletonPath.LastIndexOf('/')], groups), _content, _skeleton, null, true);
    }
}
