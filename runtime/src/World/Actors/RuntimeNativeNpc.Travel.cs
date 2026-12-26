using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private const string MarkerTravelCaptureBlocker = "Marker Travel native route or portal retirement is not ready for capture.";
    private CellNavigationGraph? _navigation;
    private GamebryoRootMotionTravel? _travelProgress;
    private FalloutPackageTravelGoal? _nativeMarkerTravel;
    private FalloutTravelProgress? _nativeMarkerTravelProgress;
    private Vector3? _nativeMarkerTravelDestination;
    private bool _nativeMarkerTravelRestored;
    private (FalloutPluginRecord Package, bool Initializing, FalloutPackageTravelGoal? Goal)? _pendingCurrentLocationTravel;
    private bool _travelActive => _travelProgress?.Active == true || _nativeMarkerTravelProgress is { Complete: false } ||
        _pendingCurrentLocationTravel is not null;
    private Transform3D _travelDestination;
    private double _baseElapsedSeconds;
    private float _travelPublishedDistance;
    private double _travelPublishedSeconds;
    private float _travelTurnSpeed;
    private float _travelCycleDistance;
    private float _travelRootStart;
    private FalloutFormKey? _travelPackage;
    private FalloutFormKey? _travelTarget;
    private string? _travelPurpose;
    private int _travelLocationRadiusGameUnits;
    private Vector3 _travelLocationPosition;

    private object TravelState => new
    {
        active = _travelActive,
        package = _travelPackage?.ToString(),
        reference = _travelTarget?.ToString(),
        purpose = _travelPurpose,
        waypoints = _travelProgress?.Waypoints ?? 0,
        cursor = _travelProgress?.Cursor ?? 0,
        arrivalPending = _travelProgress?.ArrivalPending == true,
        target = new[] { _travelDestination.Origin.X, _travelDestination.Origin.Y, _travelDestination.Origin.Z },
        location = new[] { _travelLocationPosition.X, _travelLocationPosition.Y, _travelLocationPosition.Z },
        locationRadiusGameUnits = _travelLocationRadiusGameUnits,
        markerTravel = _nativeMarkerTravel is null ? null : new
        {
            package = _nativeMarkerTravel.Form.ToString(),
            progress = _nativeMarkerTravelProgress,
            projectedEndpoint = _nativeMarkerTravelDestination is { } endpoint ? new[] { endpoint.X, endpoint.Y, endpoint.Z } : null,
            restored = _nativeMarkerTravelRestored,
            portalRetirementWait = _markerPortalRetirementWait,
            portalRangeOwner = "validated-configured-interaction-range",
            _nativeMarkerTravel.ContinueCombat,
            _nativeMarkerTravel.NoCombatAlert,
            _nativeMarkerTravel.AllowFalls,
            fallRoutes = _nativeMarkerTravel.AllowFalls ? "unbound;grounded-route-subset-only" : "not-permitted-by-package",
            combatBoundary = "no-partial-detection-search; concurrent-travel-firing-explicitly-unbound",
            navigationDoorAssociationErrors = _navigation?.DoorAssociationErrors,
            owner = "source-navm-native-capsule-and-package-kf",
        },
        rootCycleDistance = _travelCycleDistance,
        source = "winning-navm-and-kf-accumulation",
        unbound = new[] { "dynamic-obstacle-avoidance", "turn-blending", "retail-path-costs" },
    };

    /// <summary>Where a journey goes on to that no fight interrupts, and whether a door stands there.</summary>
    internal (Vector3 To, float Radius, bool Door)? RoadInCombat()
    {
        if (_aiError is not null || _nativeMarkerTravel is not { ContinueCombat: true, Sleep: null, Eat: null } || _nativeMarkerTravelProgress is not { Complete: false } progress || _navigation is null) return null;
        var location = progress.PortalDoor is { } portal ? _aiWorld!.Placement(portal).Position : progress.Location;
        var authored = GetParent<Node3D>().ToGlobal(new Vector3(location[0], location[2], -location[1]) * Skeleton.UnitsToMetres);
        var destination = _nativeMarkerTravelDestination ??= Combat!.ProjectPackageDestination(authored);
        return (destination, MarkerTravelRadius(progress), progress.PortalDoor is not null);
    }

    private void StartTravel(FalloutPluginRecord package, FalloutPlacedReference target, Transform3D? furnitureApproach = null,
        int destinationRadiusGameUnits = 0)
    {
        if (furnitureApproach is null) RequireTravelMarker(package, target);
        var destination = furnitureApproach ?? _referenceTransform!(target);
        StartTravelTo(package, target.FormKey, destination,
            furnitureApproach is null ? "reference-marker" : "furniture-approach", furnitureApproach is not null,
            destinationRadiusGameUnits);
    }

    private void BeginMarkerTravel(FalloutPluginRecord package, bool initializing, FalloutPackageTravelGoal? goal = null)
    {
        var world = _aiWorld ?? throw new NotSupportedException("Marker Travel has no shared reference owner.");
        var source = goal ?? FalloutPackageTravelGoal.Read(_aiStack!, world, Appearance.Reference!.Value, package);
        var actor = Appearance.Reference!.Value;
        var state = world.Get(actor);
        var retainedMotion = state.PackageMotion is { } motion && motion.Package == package.FormKey ? motion : null;
        var restored = initializing ? retainedMotion?.Travel : null;
        var retainedAssignment = state.PackageAssignment is { } assignment && assignment.Package == package.FormKey
            ? assignment : null;
        if (initializing && retainedAssignment is { Done: false } && restored is null)
            initializing = false; // caught between deciding to go and going: they set out now
        if (source.EndsOnArrival && restored is not null && retainedAssignment is not null && restored.Complete != retainedAssignment.Done)
            throw new InvalidDataException("Saved marker Travel arrival differs from its package event lifecycle.");
        var completedFromLifecycle = initializing && restored is null && retainedAssignment is { Done: true } &&
            _packageEvents is { Done: true, Active: { Form: var activeForm } } && activeForm == package.FormKey;
        if (completedFromLifecycle && source.LocationType == 2)
            throw new NotSupportedException("Saved completed current-location Travel lacks its retained start anchor.");

        if (restored is null && source.LocationType == 2 && !IsInsideTree())
        {
            // The combat child's Ready restores the saved global pose after
            // attachment. Capture this new package's anchor only afterward,
            // when the actual parent coordinate frame is also available.
            _pendingCurrentLocationTravel = (package, initializing, goal);
            _aiPackage = package;
            state.ProcedureCaptureBlocker = MarkerTravelCaptureBlocker;
            return;
        }
        float[]? currentLocation = null;
        if (restored is null && source.LocationType == 2)
        {
            // Travel.Location is in the native cell parent's source frame;
            // AdvanceMarkerTravel applies that parent's transform once.
            var position = Position / Skeleton.UnitsToMetres;
            currentLocation = [position.X, -position.Z, position.Y];
        }
        var progress = restored ?? source.Start(_aiStack!, world, actor, currentLocation);
        if (restored is null && (goal is null || goal.Post) && !completedFromLifecycle && IsInsideTree() && !world.TravelPrepared(actor, progress.Cell))
        {
            _pendingCurrentLocationTravel = (package, initializing, goal);
            _aiPackage = package;
            state.ProcedureCaptureBlocker = MarkerTravelCaptureBlocker;
            return;
        }
        if (completedFromLifecycle)
        {
            if (retainedMotion is null)
            {
                if (source.Radius != 0)
                    throw new NotSupportedException("Saved completed marker Travel region lacks its actual retained endpoint.");
                var marker = _aiCell!.References.SingleOrDefault(value => value.FormKey == source.Reference) ??
                    throw new NotSupportedException("Saved completed marker Travel requires its resident source marker.");
                // Older completed exact-marker procedures retained their
                // lifecycle but no native motion snapshot. Preserve that
                // source-derived cold placement contract without replaying
                // walking, package start, or arrival effects.
                Transform = _referenceTransform!(marker);
            }
            progress = progress with { Complete = true };
        }
        if (restored is not null) source.Validate(_aiStack!, world, actor, restored);
        var arrival = progress.PortalArrival is not null;
        var routeCell = progress.RouteCell ?? _aiCell!.Cell.FormKey;
        _navigation = restored is { RouteCell: null, PortalArrival: null }
            ? FalloutNavigationSources.Cell(_aiStack!, progress.Cell) : world.TravelNavigation(routeCell);
        if (restored is not null && !arrival && (restored.NavigationSha256 is not { } navigationSha256 ||
            !navigationSha256.Equals(_navigation.SourceSha256, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidDataException("Saved marker Travel route differs from its winning NAVM source.");
        if (restored is null || arrival)
            progress = progress with
            {
                NavigationSha256 = _navigation.SourceSha256,
                RouteCell = routeCell,
                PortalDoor = progress.Complete ? null : world.TravelPortal(actor, progress.Cell),
                PortalArrival = null
            };

        _nativeMarkerTravel = source;
        _nativeMarkerTravelProgress = progress;
        _nativeMarkerTravelDestination = null;
        _nativeMarkerTravelRestored = restored is not null;
        _markerPortalRequested = false;
        _markerPortalRefusedFor = 0;
        _markerPortalRetirementWait = null;
        MarkerPortalTransferred = false;
        _aiPackage = package;
        BreakOffTravel();
        if (_packageEvents!.Active is null)
        {
            if ((retainedAssignment is not null && retainedMotion is not null) || restored is not null)
                _packageEvents!.Restore(_packageIdleSource!, retainedAssignment?.Done ?? restored!.Complete);
            else
                _packageEvents.Change(_packageIdleSource);
        }
        else if (_packageEvents.Active.Form != package.FormKey)
            throw new InvalidOperationException("Marker Travel lifecycle differs from its selected package.");
        else if (initializing && restored is null && !_packageEvents.Done)
            throw new NotSupportedException("Saved active marker Travel lifecycle has no native route continuation.");

        if (source.LocationType == 2 && restored is null)
            world.SetActorPackageStartLocation(actor, new(progress.Cell, progress.Location));
        state.ProcedureCaptureBlocker = (restored is null || arrival) && !completedFromLifecycle
            ? MarkerTravelCaptureBlocker : null;
        GD.Print($"OPENNV_NATIVE_MARKER_TRAVEL_READY reference={actor} package={package.FormKey} " +
            $"navigation={_navigation.SourceSha256} restored={restored is not null} complete={progress.Complete}");
    }

    private void AdvanceMarkerTravel(double delta)
    {
        if ((_nativeMarkerTravel is null && _pendingCurrentLocationTravel is null) || Combat is null || _aiError is not null || Combat.OwnsPose ||
            !Combat.PackageMovementReady || _conversationTarget is not null) return;
        try
        {
            if (_pendingCurrentLocationTravel is { } pending)
            {
                _pendingCurrentLocationTravel = null;
                BeginMarkerTravel(pending.Package, pending.Initializing, pending.Goal);
                if (_pendingCurrentLocationTravel is not null) return;
            }
            var source = _nativeMarkerTravel ?? throw new InvalidOperationException("Current-location Travel did not acquire its native start anchor.");
            var progress = _nativeMarkerTravelProgress!;
            if (MarkerPortalTransferred || _markerPortalRequested) return;
            if (source.Furniture is { } furniture && progress.PortalDoor is null &&
                _aiWorld!.SameTravelRegion(_aiWorld.Placement(Appearance.Reference!.Value).Cell, progress.Cell))
            {
                EnterFurnitureTravelRegion(furniture);
                return;
            }
            if (source.Post && progress.PortalDoor is null)
            {
                EnterGuardRegion();
                return;
            }
            if (!progress.Complete && progress.PortalDoor is null && source.ActorDestination is { } target)
            {
                // Travel uses the current center of the other actor's radius,
                // with no activation, interaction or indefinite Follow behavior.
                var live = _aiWorld!.SpatialPlacement(target, null, Skeleton.UnitsToMetres);
                if (live.Cell != progress.Cell)
                {
                    if (!_aiWorld.SameTravelRegion(live.Cell, progress.Cell)) throw new NotSupportedException("Moving Travel destination left its current route region.");
                    progress = progress with { Cell = live.Cell };
                }
                if (!progress.Location.SequenceEqual(live.Position))
                {
                    progress = progress with { Location = live.Position, RouteTarget = null };
                    _nativeMarkerTravelDestination = null;
                }
            }
            var location = progress.PortalDoor is { } portal ? _aiWorld!.Placement(portal).Position : progress.Location;
            var authored = GetParent<Node3D>().ToGlobal(new Vector3(location[0], location[2], -location[1]) * Skeleton.UnitsToMetres);
            var destination = _nativeMarkerTravelDestination ??= Combat.ProjectPackageDestination(authored);
            if (progress.RouteTarget is { } retainedTarget)
            {
                var retained = new Vector3(retainedTarget[0], retainedTarget[1], retainedTarget[2]);
                if (retained.DistanceTo(destination) > MarkerTravelRadius(progress) + .1f)
                    throw new InvalidDataException("Saved marker Travel endpoint differs from its projected source destination.");
            }
            var radius = MarkerTravelRadius(progress);
            var reached = IsOnFloor() && GlobalPosition.DistanceTo(destination) <= radius + .1f;
            // ContinueIfPCNear retains the selected package during reevaluation;
            // it does not defer the end result of a physically completed Travel.
            var completedNow = source.Sleep is null && source.Eat is null && source.Furniture is null && reached && !progress.Complete && progress.PortalDoor is null;
            progress = progress with
            {
                NavigationSha256 = _navigation!.SourceSha256,
                RouteTarget = [destination.X, destination.Y, destination.Z],
            };
            Combat.AdvancePackageMotion(_aiPackage!, progress.Complete ? GlobalPosition : destination,
                progress.Complete ? 0 : radius, source.Running, delta, source.WeaponDrawn, requireArrivalHeight: true, sneaking: source.Sneaking);
            if (reached && !completedNow && !progress.Complete && progress.PortalDoor is null)
                Combat.ObservePackageArrival(destination, radius + .1f);
            var routePublished = Combat.PackageRouteRestorable || Combat.PackageRoutePending || Combat.PackageRouteFailure is not null || reached;
            if (routePublished)
                Combat.SetTravelProgress(progress);
            if (completedNow)
            {
                progress = progress with { Complete = true, RouteFailure = null };
                if (FalloutTravelArrivalHeading.Read(_aiStack!, _aiWorld!, source) is { } heading)
                    Combat.CompleteTravelWithHeading(_aiPackage!, progress, destination, heading, source.Sneaking);
                else Combat.SetTravelProgress(progress);
                _nativeMarkerTravelProgress = Combat.PackageMotion!.Travel!;
                if (source.EndsOnArrival) _packageEvents!.Complete();
            }
            // Until this leg publishes a route, retained motion still owns
            // the preceding committed portal receipt. Reading it back here
            // would replace the new pending leg and attach its future route
            // to that already completed transition.
            else _nativeMarkerTravelProgress = routePublished ? Combat.PackageMotion!.Travel! : progress;

            var state = _aiWorld!.Get(Appearance.Reference!.Value);
            if (progress.Complete || Combat.PackageRouteRestorable || Combat.PackageRoutePending || Combat.PackageRouteFailure is not null)
                state.ProcedureCaptureBlocker = null;
            else state.ProcedureCaptureBlocker = MarkerTravelCaptureBlocker;
            _nativeMarkerTravelRestored = true;
            if (progress.PortalDoor is { } door && IsOnFloor() &&
                (reached || Combat.PackagePortalContactInReach(door)))
            {
                // A broad door's checked collision surface can be in genuine
                // interaction reach before its authored pivot is. This only
                // attempts the ordinary fresh range/ray activation below; it
                // does not complete Travel or bypass the blocking collision.
                // Keep publishing the ordinary idle clock while finite source
                // audio retires. No event or placement is admitted early.
                if (_markerPortalRefusedFor > 0) _markerPortalRefusedFor -= delta;
                else if (PortalPlaybackReady())
                {
                    _markerPortalRequested = Combat.RequestPackagePortal(door);
                    if (_markerPortalRequested) state.ProcedureCaptureBlocker = PendingMarkerPortalCaptureBlocker;
                }
                else state.ProcedureCaptureBlocker = MarkerTravelCaptureBlocker;
                return;
            }
            if (progress.Complete)
            {
                // Keep the package KF clock and final physical pose in the same
                // shared snapshot after the source completion event is consumed.
                Combat.AdvancePackageMotion(_aiPackage!, GlobalPosition, 0, source.Running, 0, source.WeaponDrawn, requireArrivalHeight: true, sneaking: source.Sneaking);
                Combat.SetTravelProgress(progress);
                if (!source.EndsOnArrival && _packageEvents!.Done != true && Combat.AdvanceDeed(_aiPackage!, source.Movement, delta)) _packageEvents.Complete();
            }
            if (completedNow) GD.Print($"OPENNV_NATIVE_MARKER_TRAVEL_ARRIVAL reference={Appearance.Reference} package={source.Form} " +
                $"position={GlobalPosition} routeCursor={progress.RouteCursor} arrivalReplayed=false");
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        {
            Combat.StopPackageMotion();
            _aiError = error.Message;
            _failedPackage = _aiPackage?.FormKey;
            BlockSelectionCapture($"Marker Travel continuation is unbound: {error.Message}");
            GD.PushError($"OPENNV_NATIVE_MARKER_TRAVEL_DIVERGENCE reference={Appearance.Reference}: {_aiError}");
        }
    }

    private void RequireTravelMarker(FalloutPluginRecord package, FalloutPlacedReference target)
    {
        if (!FalloutNewVegasBuiltinForms.IsInternalStatic(_aiCell!.BaseObjects[target.Base].Signature,
            _aiStack!.RuntimeFormId(target.Base)))
            throw new NotSupportedException($"PACK {package.FormKey} requires its non-marker interaction owner.");
    }

    private void StartTravelTo(FalloutPluginRecord package, FalloutFormKey target, Transform3D destination,
        string purpose, bool exact = false, int destinationRadiusGameUnits = 0)
    {
        if (destinationRadiusGameUnits < 0 || exact && destinationRadiusGameUnits != 0)
            throw new InvalidDataException("Exact actor interaction cannot use a travel location radius.");
        _navigation ??= FalloutNavigationSources.Cell(_aiStack!, _aiCell!.Cell.FormKey);
        var units = Skeleton.UnitsToMetres;
        var sourceStart = new Vector3(Position.X, -Position.Z, Position.Y) / units;
        var sourceDestination = new Vector3(destination.Origin.X, -destination.Origin.Z, destination.Origin.Y) / units;
        var path = _navigation.FindPath(sourceStart, sourceDestination, destinationRadiusGameUnits: destinationRadiusGameUnits)
            .Select(value => GamebryoCoordinate.ConvertVector(value) * units).ToArray();
        if (path.Length == 0) throw new InvalidDataException("Owned NAVM returned no travel corridor.");
        if (exact && path[^1] != destination.Origin) path = [.. path, destination.Origin];
        _travelDestination = exact ? destination : new(destination.Basis.Orthonormalized().Scaled(Scale), path[^1]);
        _travelPackage = package.FormKey;
        _travelTarget = target;
        _travelPurpose = purpose;
        _travelLocationRadiusGameUnits = destinationRadiusGameUnits;
        _travelLocationPosition = destination.Origin;
        _travelProgress?.Cancel();
        _travelProgress = new(path);
        _travelPublishedDistance = 0;
        _travelPublishedSeconds = 0;
        _travelTurnSpeed = Mathf.DegToRad(FalloutGameSettingFloats.ReadRetained(_aiStack!,
            "fCharacterDefaultTurningSpeed", nameof(RuntimeNativeNpc)));
        if (!float.IsFinite(_travelTurnSpeed) || _travelTurnSpeed <= 0)
            throw new InvalidDataException("Source travel turning speed is not positive and finite.");
        if (_bindingInitialBase && _packageEvents is { Done: true, Active: { } retained } && retained.Form == package.FormKey)
        {
            if (destinationRadiusGameUnits != 0 || purpose == "furniture-approach")
                throw new NotSupportedException("Saved completed travel region requires its selected controller endpoint owner.");
            // The saved source lifecycle already consumed arrival/results.
            // Its exact marker destination supplies the settled placement;
            // restarting walking would contradict the saved idle clock and
            // replay a completed procedure during cold assembly.
            _travelProgress = GamebryoRootMotionTravel.RestoreCompleted(path);
            Transform = _travelDestination;
            PlayLocomotion(false);
            GD.Print($"OPENNV_NATIVE_PACKAGE_TRAVEL_RESTORE reference={Appearance.Reference} package={package.FormKey} target={target} completed=true arrivalReplayed=false");
            return;
        }
        // This locomotion owner publishes the ordinary walking group.
        Activity.SetMovement(running: false, sneaking: false);
        PlayLocomotion(true);
        GD.Print($"OPENNV_NATIVE_PACKAGE_TRAVEL reference={Appearance.Reference} package={package.FormKey} target={target} " +
            $"navmeshes={_navigation.NavMeshes} waypoints={_travelProgress.Waypoints} locationRadius={destinationRadiusGameUnits} " +
            $"distancePerCycle={_travelCycleDistance:R} parity=unmeasured");
    }

    private void PlayLocomotion(bool moving, FalloutActorAnimationSnapshot? continuation = null, bool publishPose = true)
    {
        if (continuation is not null && (!moving || !_travelActive))
            throw new InvalidOperationException("A retained walking clock requires its still-active travel controller.");
        var directory = Appearance.SkeletonPath[..Appearance.SkeletonPath.LastIndexOf('/')];
        // These are the engine's ordinary movement-group directories. The
        // source NPC sex selects the authored locomotion variant.
        var path = moving ? $"{directory}/locomotion/{(Appearance.Female ? "female" : "male")}/mtforward.kf"
            : $"{directory}/locomotion/mtidle.kf";
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned files are absent.");
        if (!content.TryRead(path, null, out var bytes, out var identity)) throw new FileNotFoundException("Owned locomotion is absent.", path);
        var nif = FalloutNifFile.Read(bytes);
        var sequence = nif.Roots.Select(nif.ReadObject).OfType<FalloutNifControllerSequence>().Single();
        if (sequence.CycleType != 0 || sequence.Frequency <= 0 || sequence.StopTime <= sequence.StartTime)
            throw new NotSupportedException("Locomotion requires a positive source loop.");
        Action<FalloutNifAnimationSample>? root = null;
        if (moving)
        {
            var channel = sequence.ControlledBlocks.Single(link => link.NodeName == sequence.TargetName && link.ControllerType == "NiTransformController");
            var sampler = new FalloutNifAnimationSampler(nif, channel.Interpolator);
            var start = sampler.Sample(sequence.StartTime);
            var end = sampler.Sample(sequence.StopTime);
            RequireTranslationOnlyRoot(start);
            RequireTranslationOnlyRoot(end);
            _travelRootStart = start.Translation!.Value.Y;
            _travelCycleDistance = end.Translation!.Value.Y - _travelRootStart;
            if (_travelCycleDistance <= 0 || start.Translation.Value.X != end.Translation.Value.X || start.Translation.Value.Z != end.Translation.Value.Z)
                throw new NotSupportedException("Locomotion accumulation requires a forward source displacement.");
            root = sample =>
            {
                RequireTranslationOnlyRoot(sample);
                var cycles = Math.Floor(_baseElapsedSeconds * sequence.Frequency / (sequence.StopTime - sequence.StartTime));
                var distance = (float)(cycles * _travelCycleDistance) + sample.Translation!.Value.Y - _travelRootStart;
                AdvanceTravel((distance - _travelPublishedDistance) * Skeleton.UnitsToMetres,
                    _baseElapsedSeconds - _travelPublishedSeconds);
                _travelPublishedDistance = distance;
                _travelPublishedSeconds = _baseElapsedSeconds;
            };
        }
        _baseAnimation = new(nif, sequence, Skeleton, accumulationRoot: root);
        if (publishPose) Skeleton.Node.SetBonePose(Skeleton.BoneIndex(sequence.TargetName), Transform3D.Identity);
        _baseAnimationSeconds = sequence.StartTime;
        _baseElapsedSeconds = 0;
        if (moving && continuation is null)
        {
            _travelPublishedDistance = 0;
            _travelPublishedSeconds = 0;
        }
        BindBaseClock(nif, path, ambient: !moving, continuation, publishPose);
        _baseLocomotionMoving = moving;
        if (publishPose)
        {
            if (_animation is null) _baseAnimation.ApplySourceTime(_baseAnimationSeconds);
            else RuntimeNativeNifAnimation.ApplyLayers((_baseAnimation, _baseAnimationSeconds), (_animation, _animationSeconds));
        }
        SetMeta("opennv_base_animation_source", identity);
    }

    private void AdvanceTravel(float distance, double delta)
    {
        if (!_travelActive || _conversationTarget is not null) return;
        if (!double.IsFinite(delta) || delta < 0)
            throw new InvalidDataException("Source travel turning clock moved backwards.");
        var step = _travelProgress!.Advance(Position, distance);
        Position = step.Position;
        if (step.Direction is { } offset)
        {
            var horizontal = new Vector3(offset.X, 0, offset.Z);
            if (horizontal.LengthSquared() > 0)
            {
                var current = Basis.Orthonormalized().GetRotationQuaternion();
                var destination = Basis.LookingAt(horizontal.Normalized(), Vector3.Up).GetRotationQuaternion();
                var angle = current.AngleTo(destination);
                Basis = new Basis(current.Slerp(destination, angle <= .00001f ? 1 :
                    Math.Min(1, _travelTurnSpeed * (float)delta / angle))).Scaled(Scale);
            }
        }
        if (!_travelActive) Transform = _travelDestination;
    }

    // Whoever is told something else in mid-stride comes to a stand first: the next walk grows out of standing, never out of a walk.
    private void BreakOffTravel()
    {
        _travelProgress?.Cancel();
        if (_baseLocomotionMoving) PlayLocomotion(moving: false, publishPose: false);
    }

    private void CompletePendingTravel()
    {
        if (_travelProgress?.TakeArrival() == true) CompleteTravel();
    }

    private Vector3 SourceTranslation(FalloutNifAnimationSample sample)
    {
        if (sample.Translation is not { } value) throw new NotSupportedException("Source accumulation has no translation.");
        return GamebryoCoordinate.ConvertVector(new(value.X, value.Y, value.Z)) * Skeleton.UnitsToMetres;
    }

    private static void RequireTranslationOnlyRoot(FalloutNifAnimationSample sample)
    {
        if (sample.Translation is null || sample.Scale is { } scale && scale != 1 ||
            sample.Rotation is { } rotation && (rotation.W != 1 || rotation.X != 0 || rotation.Y != 0 || rotation.Z != 0))
            throw new NotSupportedException("Source accumulation requires rotation/scale extraction.");
    }
}
