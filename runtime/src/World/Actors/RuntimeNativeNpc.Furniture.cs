using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private Transform3D _furnitureOccupied;
    private bool _furnitureApproaching;
    private bool _furnitureInitialPlacement;
    private bool _furnitureSandboxActivity;
    private Transform3D _furnitureApproach;
    private Vector3? _furnitureApproachFloor;
    private FurnitureClip? _furnitureEntry;
    private FalloutFormKey? _reservedFurniture;
    private FurnitureClip? _furnitureClip;
    private string? _furnitureModel, _furnitureModelHash;

    private sealed record FurnitureClip(FalloutNifFile Nif, FalloutNifControllerSequence Sequence, string Identity,
        string Path, FalloutFormKey Idle, string IdleHash, FalloutActorIdleSource Source)
    {
        // The furniture asks nothing of them just now: they stand there as anybody stands.
        internal bool Standing => Path != Source.AnimationPath;
    }

    private void BeginFurniturePackage(FalloutPluginRecord package, FalloutPlacedReference reference,
        FalloutPluginRecord furniture, bool initializing)
    {
        if (!TryBeginFurniturePackage(package, reference, furniture, initializing))
            throw new NotSupportedException("Furniture has no unreserved source seat.");
    }

    private bool TryBeginFurniturePackage(FalloutPluginRecord package, FalloutPlacedReference reference,
        FalloutPluginRecord furniture, bool initializing, bool sandboxActivity = false, bool parentOwnsLifecycle = false)
    {
        if (_aiWorld is { } world)
        {
            var placement = world.Placement(reference.FormKey);
            reference = reference with { Cell = placement.Cell, Position = placement.Position, RotationRadians = placement.RotationRadians };
        }
        var path = (_aiWorld?.PlacedSource(reference.FormKey).BaseObject ?? _aiCell!.BaseObjects[reference.Base]).ModelPath
            ?? throw new InvalidDataException("Furniture has no model.");
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned files are absent.");
        if (!content.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException("Furniture model is absent.", path);
        var nif = FalloutNifFile.Read(bytes);
        var seats = FalloutFurnitureSource.ReadSeats(_aiStack!, furniture, nif);
        Transform3D Occupied(FalloutFurnitureSeat value) => NativeFurnitureRootMotion.Occupied(
            reference.FormKey, _referenceTransform!(reference), value, Skeleton.UnitsToMetres, Scale);
        var candidates = seats.Select(value => (Seat: value, Occupied: Occupied(value)))
            .OrderBy(value => value.Occupied.Origin.DistanceSquaredTo(Position));
        var chosen = candidates.FirstOrDefault(value => _aiWorld?.ReserveFurnitureSeat(reference.FormKey,
            value.Seat.Index, Appearance.Reference!.Value) ?? seats.Count == 1);
        if (chosen.Seat is not { } seat) return false;
        try
        {
            _reservedFurniture = reference.FormKey;
            _furnitureSandboxActivity = sandboxActivity;
            _furnitureModel = path;
            _furnitureModelHash = nif.Sha256;
            if (_aiReferenceState is { } state) state.ProcedureCaptureBlocker = FindFurnitureCaptureBlocker;
            _furnitureIdles ??= new(_aiStack!, Appearance.SkeletonPath);
            _seat = seat;
            _furnitureOccupied = chosen.Occupied;

            _aiPackage = package;
            _furnitureInitialPlacement = initializing;
            if (!sandboxActivity && !parentOwnsLifecycle) _packageEvents!.Change(_packageIdleSource);
            // Initial process binding retains the existing source placement. A
            // later package must physically approach and enter before it is done.
            if (initializing)
            {
                Transform = _furnitureOccupied;
                _furnitureReference = reference.FormKey;
                OccupyFurniture();
                return true;
            }
            _furnitureEntry = ReadFurnitureClip(2);
            var (start, end) = FurnitureRootEndpoints(_furnitureEntry);
            var motion = NativeFurnitureRootMotion.Enter(_furnitureOccupied, seat.HeadingDelta, end);
            _furnitureApproaching = true;
            _furnitureApproach = motion.Sample(start);
            _furnitureApproachFloor = null;
            _sitting = 0;
            _travelProgress?.Cancel();
            _travelTarget = reference.FormKey;
            _travelPackage = package.FormKey;
            _travelPurpose = "furniture-approach";
            _travelDestination = _furnitureApproach;
            PlayLocomotion(false);
            return true;
        }
        catch
        {
            ClearFurniture();
            throw;
        }
    }

    private void AdvanceFurnitureApproach(double delta)
    {
        if (Combat is null || _aiError is not null || Combat.OwnsPose || !Combat.PackageMovementReady ||
            _conversationTarget is not null) return;
        try
        {
            var parent = GetParent<Node3D>();
            var authored = parent.ToGlobal(_furnitureApproach.Origin);
            if (_furnitureApproachFloor is null)
            {
                // NAVM bounds the source corridor, not the chair's entry root.
                // The shared capsule route walks that prefix before refining
                // the authored reference approach against native collision.
                _furnitureApproachFloor = Combat.ProjectPackageDestination(authored);
                GD.Print($"OPENNV_NATIVE_FURNITURE_APPROACH reference={Appearance.Reference} target={_reservedFurniture} " +
                    $"authored={authored} navm={_furnitureApproachFloor.Value} owner=source-corridor-and-native-capsule arrival=unobserved");
            }
            var travelMovement = FurnitureTravelMovement();
            var running = travelMovement?.Running ?? (_furnitureSandboxActivity ? _sandboxPackage!.Running :
                _findFurniture?.Running == true || _eatPackage?.Running == true || _sleepPackage?.Running == true);
            var weaponDrawn = travelMovement?.WeaponDrawn ?? (_furnitureSandboxActivity && _sandboxPackage!.WeaponDrawn);
            Combat.AdvancePackageMotion(_aiPackage!, authored, .08f, running,
                delta, weaponDrawn: weaponDrawn, requireArrivalHeight: true, sneaking: travelMovement?.Sneaking == true);
            if (!IsOnFloor() || GlobalPosition.DistanceTo(authored) > .1f) return;
            var direction = -(parent.GlobalBasis * _furnitureApproach.Basis.Z).Normalized();
            Combat.FacePackageDirection(direction, delta);
            if (GlobalBasis.Orthonormalized().Z.AngleTo(-direction) > .04f) return;
            Combat.StopPackageMotion();
            var arrival = GlobalPosition;
            Transform = _furnitureApproach;
            _furnitureApproaching = false;
            _furnitureReference = _reservedFurniture;
            _sitting = 2;
            StartFurnitureAnimation();
            GD.Print($"OPENNV_NATIVE_FURNITURE_ENTRY reference={Appearance.Reference} target={_furnitureReference} sourceIndex={_seat!.Index} " +
                $"arrival={arrival} authored={authored} distance={arrival.DistanceTo(authored):R} owner=native-capsule-arrival");
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        {
            Combat.StopPackageMotion();
            _aiError = error.Message;
            _failedPackage = _aiPackage?.FormKey;
            ClearFurniture();
            BlockSelectionCapture($"Furniture approach continuation is unbound: {error.Message}");
            GD.PushError($"OPENNV_NATIVE_FURNITURE_APPROACH_DIVERGENCE reference={Appearance.Reference}: {error.Message}");
        }
    }

    private FurnitureClip ReadFurnitureClip(int sitting)
    {
        var idle = _furnitureIdles!.Select(condition => condition.Function switch
        {
            // Branch requests use the base-idle loading phase (1), while the
            // public occupied query reports phase 3 for the running loop.
            159 => _seat?.Sleeping == true ? 0 : sitting,
            49 => _seat?.Sleeping == true ? sitting : 0,
            // This request owns ordinary physical sitting/sleeping, not a
            // Sandman assassination or a Cannibal corpse action. Those other
            // action contexts still require their own gameplay executor.
            226 or 227 => 0,
            // The accepted Sandbox already owns its actual data phase during
            // entry preflight/approach. Use that existing public query owner;
            // the requested sitting pose does not invent another procedure.
            143 when sitting == 2 && condition.RunOn == 0 && condition.Argument1 == 0 && condition.Argument2 == 0 &&
                _sandboxPackage is not null && _furnitureSandboxActivity &&
                Combat?.CurrentSandboxActivity is { } activity && activity.Target == _reservedFurniture => CurrentSandboxAiProcedure,
            143 when sitting == 2 && condition.RunOn == 0 => CurrentAiProcedure,
            _ => EvaluateAiCondition(condition),
        });
        return ReadFurnitureClip(idle, sitting);
    }

    private FurnitureClip ReadFurnitureClip(FalloutPluginRecord idle, int sitting)
    {
        var source = FalloutActorIdleSource.Resolve(_aiStack!, idle);
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned files are absent.");
        var path = source.AnimationPath.EndsWith(".kf", StringComparison.OrdinalIgnoreCase) ? source.AnimationPath
            : $"{Appearance.SkeletonPath[..Appearance.SkeletonPath.LastIndexOf('/')]}/locomotion/mtidle.kf";
        if (!content.TryRead(path, null, out var bytes, out var identity))
            throw new FileNotFoundException("Furniture animation is absent.", path);
        var nif = FalloutNifFile.Read(bytes);
        var sequence = FalloutKfSequenceSource.Primary(nif);
        // Whether it would go round or stop is no matter: getting on and off ends with its last picture, being there goes on.
        if (sequence.Frequency <= 0 || sequence.StopTime <= sequence.StartTime)
            throw new NotSupportedException("Furniture procedure has an unsupported source clock.");
        return new(nif, sequence, identity, path, idle.FormKey,
            OpenNV.Runtime.World.Cells.FalloutActorFurnitureContinuation.RecordHash(idle), source);
    }

    private (Vector3 Start, Vector3 End) FurnitureRootEndpoints(FurnitureClip clip)
    {
        var root = clip.Standing ? null : clip.Sequence.ControlledBlocks.SingleOrDefault(link =>
            link.NodeName == clip.Sequence.TargetName && link.ControllerType == "NiTransformController");
        if (root is null) return (Vector3.Zero, Vector3.Zero); // done on the spot
        var sampler = new FalloutNifAnimationSampler(clip.Nif, root.Interpolator);
        var start = sampler.Sample(clip.Sequence.StartTime);
        var end = sampler.Sample(clip.Sequence.StopTime);
        RequireTranslationOnlyRoot(start);
        RequireTranslationOnlyRoot(end);
        return (SourceTranslation(start), SourceTranslation(end));
    }

    private void StartFurnitureAnimation(FurnitureClip? retained = null)
    {
        var clip = retained ?? (_sitting == 2 ? _furnitureEntry ?? throw new InvalidOperationException("Furniture entry source is absent.")
            : ReadFurnitureClip(_sitting));
        if (retained is not null)
        {
            PublishFurnitureAnimation(clip);
            return;
        }
        var generation = ++_furnitureIdleGeneration;
        var package = _aiPackage?.FormKey;
        var furniture = _reservedFurniture;
        var seat = _seat;
        var sitting = _sitting;
        QueueProcedureIdle(_aiStack!, clip.Idle, "furniture",
            () => generation == _furnitureIdleGeneration && _aiPackage?.FormKey == package &&
                _reservedFurniture == furniture && ReferenceEquals(_seat, seat) && _sitting == sitting,
            bind =>
        {
            PublishFurnitureAnimation(clip);
            bind(_baseAnimation!, clip.Path);
        });
    }

    private ulong _furnitureIdleGeneration;

    private void PublishFurnitureAnimation(FurnitureClip clip)
    {
        _furnitureClip = clip;
        Action<FalloutNifAnimationSample>? rootOwner = null;
        if (clip.Standing || _sitting is not (2 or 4))
        {
            if (clip.Standing) Transform = _furnitureOccupied;
            rootOwner = _ => { };
        } // they stay where they are
        else
        {
            var (start, end) = FurnitureRootEndpoints(clip);
            var motion = _sitting == 2
                ? NativeFurnitureRootMotion.Enter(_furnitureOccupied, _seat!.HeadingDelta, end)
                : NativeFurnitureRootMotion.Exit(_furnitureOccupied, _seat!.HeadingDelta, start);
            rootOwner = sample =>
            {
                RequireTranslationOnlyRoot(sample);
                Transform = motion.Sample(SourceTranslation(sample));
            };
        }
        // What they hold while they sit there: a cup, a welding torch, a wrench.
        ReleaseFurnitureObjects();
        if (clip.Source.Objects.Count != 0)
            _furnitureObjects = new(_aiStack!, RuntimeLiveContentSource.Current!, Skeleton, clip.Source);
        var held = _furnitureObjects;
        var animation = new RuntimeNativeNifAnimation(clip.Nif, clip.Sequence, Skeleton,
            held is null ? null : link => held.Bind(link), accumulationRoot: rootOwner, externalObjectTargets: held?.Targets);
        held?.SetVisible(true);
        Skeleton.Node.SetBonePose(Skeleton.BoneIndex(animation.Sequence.TargetName), Transform3D.Identity);
        animation.ApplySourceTime(animation.Sequence.StartTime);
        _baseAnimation = animation;
        _baseAnimationSeconds = animation.Sequence.StartTime;
        _baseElapsedSeconds = 0;
        BindBaseClock(clip.Nif, clip.Path, ambient: _sitting == 1);
        _baseLocomotionMoving = false;
        SetMeta("opennv_base_animation_source", clip.Identity);
    }

    private void CompleteTravel()
    {
        if (_furnitureApproaching)
        {
            _furnitureApproaching = false;
            _furnitureReference = _travelTarget;
            _sitting = 2;
            StartFurnitureAnimation();
            return;
        }
        PlayLocomotion(false);
        if (_dialoguePackage is null) _packageEvents!.Complete();
    }

    private void OccupyFurniture()
    {
        _sitting = 1;
        StartFurnitureAnimation();
        _furnitureEntry = null;
        if (!_furnitureSandboxActivity && _sleepPackage is null && _eatPackage is null && _dialoguePackage is null) _packageEvents!.Complete();
        else if ((_sleepPackage is not null || _eatPackage is not null) && _packageEvents?.Active is { } kept && (kept.Flags & FalloutScriptPackage.DoorFlags) != 0)
            _aiWorld?.RequirePackageDoorActions(Appearance.Reference!.Value, kept, "PLDT");
        GD.Print($"OPENNV_NATIVE_FURNITURE_OCCUPIED reference={Appearance.Reference} package={_aiPackage!.FormKey} " +
            $"target={_furnitureReference} marker={_seat!.MarkerId} sourceIndex={_seat.Index} " +
            $"initialPlacement={_furnitureInitialPlacement} animation={_baseAnimation!.Sequence.Name} parity=unmeasured");
    }

    private void CompleteFurnitureEntry()
    {
        var previous = _baseAnimation!.Sequence;
        var remaining = Math.Max(0, _baseElapsedSeconds - (previous.StopTime - previous.StartTime) / previous.Frequency);
        Transform = _furnitureOccupied;
        OccupyFurniture();
        var loop = _baseAnimation!.Sequence;
        _baseElapsedSeconds = remaining;
        _baseClock.Restore(new(_baseResource, _baseHash, remaining, false));
        _baseAnimationSeconds = loop.StartTime + (float)(remaining * loop.Frequency % (loop.StopTime - loop.StartTime));
        _baseAnimation.ApplySourceTime(_baseAnimationSeconds);
        if (_furnitureSandboxActivity && _aiReferenceState?.PackageMotion?.Sandbox is { } activity)
            ObserveSandboxFurniturePose(activity);
        _aiQuestRevision = -1;
    }

    private void CompleteFurnitureExit()
    {
        Basis = _furnitureOccupied.Basis;
        var sandboxActivity = _furnitureSandboxActivity;
        var sleep = _sleepPackage is not null;
        var eat = _eatPackage is not null;
        var packageExit = _sandboxFurniturePackageExit;
        ClearFurniture();
        if (sleep)
        {
            _requestedSelection = _furniturePendingSelection ??
                throw new InvalidOperationException("Sleep exit lost its accepted package selection.");
            _furniturePendingSelection = null;
            _sleepPackage = null;
            _sleepProgress = null;
            _sleepBeds = null;
        }
        if (eat)
        {
            _requestedSelection = _furniturePendingSelection ??
                throw new InvalidOperationException("Eat exit lost its accepted package selection.");
            _furniturePendingSelection = null;
            CancelProcedureIdle("eat");
            _eatPackage = null;
            _eatProgress = null;
        }
        if (sandboxActivity && !packageExit)
        {
            // The chair is an activity inside the retained Sandbox package.
            // Releasing its pose cannot complete or replace that package.
            _baseAnimation = null;
            _sandboxWander = null;
            PlayLocomotion(moving: false);
            if (_aiReferenceState?.PackageMotion?.Sandbox is { } activity)
                ObserveSandboxFurniturePose(activity);
            return;
        }
        if (sandboxActivity)
        {
            _requestedSelection = _furniturePendingSelection ??
                throw new InvalidOperationException("Sandbox chair exit lost its accepted parent selection.");
            _furniturePendingSelection = null;
            _sandboxPackage = null;
            _sandboxWander = null;
            _pendingCurrentLocationSandbox = null;
            ClearPendingSandboxStart(clearBlocker: true);
        }
        _packageEvents!.Change(null);
        if (sleep)
        {
            Combat?.RetirePackageMotionNavigation(_aiPackage!.FormKey);
            if (_aiReferenceState?.PackageMotion?.Package == _aiPackage!.FormKey)
                _aiReferenceState.PackageMotion = null;
        }
        _aiPackage = null;
        _findFurniture = null;
        _packageIdleSource = null;
        _packageIdles = null;
        ClearDialoguePackage();
        _baseAnimation = null;
        _aiQuestRevision = -1;
        _pendingPackage = null;
        PlayLocomotion(moving: false);
        AdvanceAi();
    }

    private NativeActorIdleObjects? _furnitureObjects;
    private void ReleaseFurnitureObjects()
    {
        _furnitureObjects?.Dispose();
        _furnitureObjects = null;
    }

    private void ClearFurniture(bool retire = true)
    {
        ReleaseFurnitureObjects();
        _furnitureIdleGeneration++;
        CancelProcedureIdle("furniture");
        if (retire && _reservedFurniture is { } furniture && _seat is { } seat)
            _aiWorld?.ReleaseFurnitureSeat(furniture, seat.Index, Appearance.Reference!.Value);
        if (retire && _aiReferenceState is { } state)
        {
            state.FurnitureContinuation = null;
            if (state.ProcedureCaptureBlocker == FindFurnitureCaptureBlocker) state.ProcedureCaptureBlocker = null;
        }
        _reservedFurniture = null;
        _seat = null;
        _furnitureReference = null;
        _furnitureEntry = null;
        _furnitureClip = null;
        _furnitureModel = null;
        _furnitureModelHash = null;
        _furnitureApproaching = false;
        _furnitureApproachFloor = null;
        _furnitureInitialPlacement = false;
        _furnitureSandboxActivity = false;
        _sandboxFurniturePackageExit = false;
        _sitting = 0;
    }

    private bool RetainFurniturePackage(FalloutPluginRecord selected)
    {
        var source = FalloutScriptPackage.Read(selected);
        if (source.Procedure == 3) return RetainEatFurniture(selected, source);
        if (_furnitureSandboxActivity) return false;
        FalloutFindFurniturePackage? find = null;
        if (source.Procedure == 0)
        {
            find = FalloutFindFurniturePackage.Read(selected);
            if (!find.Candidates(_aiStack!, _aiWorld!, Appearance.Reference!.Value, _aiCell!)
                .Any(reference => reference.FormKey == _furnitureReference)) return false;
        }
        else if (!FalloutPackageTravelGoal.LeadsTo(_aiWorld!, Appearance.Reference!.Value, source, _furnitureReference) &&
            (source.Procedure != 15 || source.LocationType != 0 || source.LocationRadius != 0 || source.LocationReference != _furnitureReference)) return false;
        var dialogue = source.Procedure == 15 ? FalloutDialoguePackage.ReadSeated(selected, source, _furnitureReference!.Value) : null;
        // A source package can enable seated conversation after occupation.
        // Its change/end events do not require leaving and re-entering the
        // same seat, and its existing animation keeps its observed phase.
        CancelIdle();
        ClearDialoguePackage();
        if (_sleepPackage is { } sleep)
        {
            _packageEvents!.Change(null);
            Combat?.RetirePackageMotionNavigation(sleep.Form);
            _sleepPackage = null;
            _sleepProgress = null;
            _sleepBeds = null;
            // FurnitureContinuation retains the physical seat and clock.
            // The outgoing Sleep movement intent cannot own the new PACK.
            if (_aiReferenceState?.PackageMotion?.Package == sleep.Form)
                _aiReferenceState.PackageMotion = null;
        }
        if (_eatPackage is { } eating)
        {
            CancelProcedureIdle("eat");
            _packageEvents!.Change(null);
            Combat?.RetirePackageMotionNavigation(eating.Form);
            _eatPackage = null;
            _eatProgress = null;
            if (_aiReferenceState?.PackageMotion?.Package == eating.Form)
                _aiReferenceState.PackageMotion = null;
        }
        _aiPackage = selected;
        _packageIdleSource = source;
        _findFurniture = find;
        _packageIdles = CreatePackageIdles(source);
        if (dialogue is not null) ConfigureSeatedDialogue(dialogue, false);
        _packageEvents!.Change(source);
        if (dialogue is null) _packageEvents.Complete();
        return true;
    }

    private bool _sourceBindingsRetired;

    public override void _ExitTree() => RetireSourceBindings();

    internal void RetireSourceBindings()
    {
        if (_sourceBindingsRetired) return;
        _sourceBindingsRetired = true;
        var ownsFurniture = _furnitureCapture is not null && _aiReferenceState is { } owner &&
            ReferenceEquals(owner.CaptureFurniture, _furnitureCapture) && ReferenceEquals(owner.CanCaptureFurniture, _furnitureCaptureReady);
        var retainedFurniture = false;
        var retainedMarker = false;
        // Only the body that stands in the world speaks for its person; one that never got there leaves them as they were.
        var speaks = IsInsideTree() && !HasDetachedPendingSandboxStart && _sandboxAdmissionStaging is null or { IsLive: true } &&
            _aiReferenceState is { } person && _packageEvents is not null && ReferenceEquals(person.QueryCurrentPackage, _currentPackageQuery);
        string? lost = null;
        try
        {
            if (HasDetachedPendingSandboxStart) return;
            if (_sandboxAdmissionStaging is { } staging)
            {
                if (!staging.Retire(RetainLiveSources)) ReleaseDetachedSandboxAdmission();
            }
            else RetainLiveSources();
        }
        catch (Exception error) when (speaks && FalloutReferenceWorld.RoutineFault(error)) { lost = error.Message; }
        finally
        {
            ReleaseSourceBindings();
            ClearFurniture(retire: ownsFurniture && !retainedFurniture);
            ClearSandboxMarker(release: !retainedMarker, clearRetained: !retainedMarker);
        }
        if (speaks && _aiWorld?.PutAway(Appearance.Reference!.Value, lost) is { } reason)
            GD.Print($"OPENNV_NATIVE_ROUTINE_ANEW actor={Appearance.Reference} reason={reason}");

        void RetainLiveSources()
        {
            try
            {
                RetainHeadTracking();
                RetainPendingSelection();
                RetainPendingSandboxStart();
                RetainBindingFailure();
                RetainSandboxAdmissionFailure();
                RetainSelectionFailure();
                RetainDialogueContinuation();
                retainedFurniture = RetainFurnitureContinuation();
                retainedMarker = RetainSandboxMarkerContinuation();
                RetainIdleRequestContinuation();
            }
            finally
            {
                if (_aiReferenceState is { } state && ReferenceEquals(state.QueryCurrentPackage, _currentPackageQuery) && _packageEvents is not null)
                    _aiWorld?.UnloadedPackages?.Retain(Appearance.Reference!.Value, _packageEvents);
            }
        }
    }
}
