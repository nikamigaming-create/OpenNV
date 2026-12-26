using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private Func<bool>? _furnitureCaptureReady;
    private Func<FalloutActorFurnitureContinuation?>? _furnitureCapture;
    private Action? _seatLeaving;
    private bool _seatLeft;

    private bool FurnitureProcedureActive => _findFurniture is not null || _seat is not null;
    private bool CanCaptureFurnitureContinuation() => FurnitureProcedureActive && !_seatLeft && !_bindingInitialBase &&
        !_travelActive && _requestedSelection is null && _aiError is null &&
        AnimationError is null && _packageEvents is { Active: not null, Error: null } &&
        _packageIdleSource is not null && (_animation is null || CanCaptureIdleRequestContinuation()) && !_responseIdleActive &&
        _conversationTarget is null && Combat?.OwnsPose != true &&
        (_dialoguePackage is null || _dialoguePackageRequested == _packageEvents.Done && NpcDialogueActive?.Invoke() != true) &&
        _baseClock.Resource.Length != 0 && _aiReferenceState?.ProcedureCaptureBlocker == FindFurnitureCaptureBlocker;

    private void BindFurnitureCapture()
    {
        if (_aiReferenceState is not { } state) return;
        state.CanCaptureFurniture = _furnitureCaptureReady = CanCaptureFurnitureContinuation;
        state.CaptureFurniture = _furnitureCapture = CaptureFurnitureContinuation;
        // A script of their own may be what moves them, so the seat is given up only at their next step.
        state.LeaveSeat = _seatLeaving = () => _seatLeft = _seat is not null;
    }

    /// <summary>Put elsewhere while seated: the seat stays behind, and the routine they had begins anew from where they are now.</summary>
    private void LeaveSeatBehind()
    {
        _seatLeft = false;
        if (_seat is null || _aiPackage is not { } package) return;
        CancelIdle();
        CancelProcedureIdle("eat");
        Combat?.RetirePackageMotionNavigation(package.FormKey);
        if (_aiReferenceState is { } state && state.PackageMotion?.Package == package.FormKey) state.PackageMotion = null;
        _travelProgress?.Cancel();
        ClearFurniture();
        ClearDialoguePackage();
        ClearPendingSandboxStart(clearBlocker: true);
        _furniturePendingSelection = null;
        _pendingPackage = null;
        _findFurniture = null;
        _sleepPackage = null;
        _sleepProgress = null;
        _sleepBeds = null;
        _eatPackage = null;
        _eatProgress = null;
        _sandboxPackage = null;
        _sandboxWander = null;
        _pendingCurrentLocationSandbox = null;
        _nativeMarkerTravel = null;
        _nativeMarkerTravelProgress = null;
        _nativeMarkerTravelDestination = null;
        _aiPackage = null;
        _packageIdleSource = null;
        _packageIdles = null;
        _baseAnimation = null;
        _aiQuestRevision = -1;
        PlayLocomotion(moving: false);
    }

    private FalloutActorFurnitureContinuation? CaptureFurnitureContinuation()
    {
        if (!FurnitureProcedureActive) return null;
        if (!CanCaptureFurnitureContinuation())
            throw new NotSupportedException("Furniture still has an unowned approach, idle or source selection continuation.");
        var lifecycle = _packageEvents!;
        var state = new FalloutActorFurnitureContinuation(FalloutActorPackageAssignment.Capture(_aiStack!, lifecycle)!,
            lifecycle.Revision, lifecycle.LastEvent, lifecycle.LastPackage,
            lifecycle.LastPackage is { } previous ? FalloutActorFurnitureContinuation.RecordHash(_aiStack!.GetEffective(previous)) : null,
            _furnitureApproaching ? 1 : FurniturePhase, Math.Clamp(_furnitureSearchRemaining, 0, .5), WriteFurniturePose(Transform),
            _selectedSourcePackage, _pendingPackage?.FormKey, _aiRandom.State, Math.Max(0, _aiPollRemaining),
            _aiScheduleTime, _blink?.Capture(), _reservedFurniture,
            _seat is { } seat ? FalloutActorFurnitureContinuation.RecordHash(_aiStack!.GetEffective(seat.Furniture)) : null,
            _furnitureModel, _furnitureModelHash, _seat is null ? null : _seat with { PlacementOffset = (float[])_seat.PlacementOffset.Clone() },
            _seat is null ? null : WriteFurniturePose(_furnitureOccupied),
            (_furnitureApproaching ? _furnitureEntry : _furnitureClip) is { } clip ? new(clip.Idle, clip.IdleHash, clip.Path, clip.Nif.Sha256) : null,
            _furnitureInitialPlacement, _furnitureSandboxActivity ? null : CapturePackageIdleState(captureAnimation: true),
            _furnitureSandboxActivity, _sandboxFurniturePackageExit,
            _furnitureApproaching ? WriteFurniturePose(_furnitureApproach) : null,
            _furnitureApproaching && _furnitureApproachFloor is { } floor ? [floor.X, floor.Y, floor.Z] : null,
            _furniturePendingSelection is not null, _furniturePendingSelection?.Forced == true, _sleepPackage is not null, _eatPackage is not null,
            _dialoguePackage is not null);
        state.Validate();
        state.ValidateClock(_baseClock.Capture());
        return state;
    }

    private void RestoreFurnitureContinuation(FalloutActorFurnitureContinuation saved)
    {
        saved.Validate(_aiStack!, _aiWorld!, _aiReferenceState!);
        var package = _aiStack!.GetEffective(saved.Assignment.Package);
        var source = FalloutScriptPackage.Read(package);
        FurnitureClip? clip = null;
        if (saved.Furniture is { } furniture)
        {
            var selected = _aiWorld!.PlacedSource(furniture);
            var reference = selected.Reference;
            var model = selected.BaseObject.ModelPath;
            var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned furniture files are absent.");
            if (!string.Equals(model, saved.Model, StringComparison.OrdinalIgnoreCase) ||
                !content.TryRead(saved.Model!, null, out var bytes, out _))
                throw new InvalidDataException("Saved furniture model differs from its winning source.");
            var nif = FalloutNifFile.Read(bytes);
            var seat = FalloutFurnitureSource.ReadSeats(_aiStack, _aiStack.GetEffective(reference.Base), nif)
                .SingleOrDefault(value => value.Index == saved.Seat!.Index);
            if (!nif.Sha256.Equals(saved.ModelSha256, StringComparison.OrdinalIgnoreCase) || seat is null ||
                seat.Furniture != saved.Seat!.Furniture || seat.MarkerId != saved.Seat.MarkerId || seat.Marker != saved.Seat.Marker ||
                seat.HeadingDelta != saved.Seat.HeadingDelta || seat.Sleeping != saved.Seat.Sleeping || !seat.PlacementOffset.SequenceEqual(saved.Seat.PlacementOffset))
                throw new InvalidDataException("Saved furniture marker, placement settings or NIF differs from its winning source.");
            clip = ReadFurnitureClip(_aiStack.GetEffective(saved.Clip!.Idle), saved.Phase is 1 or 2 ? 2 : saved.Phase == 3 ? 1 : saved.Phase);
            if (!clip.Path.Equals(saved.Clip.Resource, StringComparison.OrdinalIgnoreCase) ||
                !clip.Nif.Sha256.Equals(saved.Clip.Sha256, StringComparison.OrdinalIgnoreCase) ||
                !clip.IdleHash.Equals(saved.Clip.IdleSha256, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Saved furniture KF or selected IDLE differs from its winning source.");
            if (!_aiWorld!.OwnsFurnitureSeat(furniture, seat.Index, Appearance.Reference!.Value))
                throw new InvalidDataException("Saved furniture reservation has no matching shared owner.");
            _seat = seat;
            _reservedFurniture = furniture;
            _furnitureReference = saved.Phase == 1 ? null : furniture;
            _furnitureOccupied = ReadFurniturePose(saved.Occupied!);
            _furnitureModel = saved.Model;
            _furnitureModelHash = saved.ModelSha256;
            _furnitureInitialPlacement = saved.InitialPlacement;
        }
        _aiPackage = package;
        _packageIdleSource = source;
        if (source.Procedure == 4)
        {
            _sleepPackage = FalloutSleepPackage.Read(package);
            _sleepProgress = new(_aiWorld!.Placement(saved.Furniture!.Value).Cell, saved.Furniture.Value, true);
            _sleepBeds = _sleepPackage.Source(_aiStack!, _aiWorld, Appearance.Reference!.Value);
            _sleepPackage.Validate(_aiStack!, _aiWorld, Appearance.Reference!.Value, _sleepProgress);
        }
        else if (saved.EatPackage)
        {
            _eatPackage = FalloutEatPackage.Read(package);
            _eatProgress = _aiReferenceState!.PackageMotion?.EatPackage ??
                throw new InvalidDataException("Saved physical Eat has no parent procedure intent.");
            _eatPackage.Validate(_aiStack!, _aiWorld!, Appearance.Reference!.Value, _eatProgress);
        }
        _findFurniture = source.Procedure == 0 ? FalloutFindFurniturePackage.Read(package) : null;
        _furnitureSandboxActivity = saved.SandboxActivity;
        _sandboxFurniturePackageExit = saved.SandboxPackageExit;
        _sandboxPackage = saved.SandboxActivity ? FalloutSandboxPackage.Read(package) : null;
        _sandboxWander = null;
        _packageIdles = saved.SandboxActivity ? null : CreatePackageIdles(source);
        RestorePackageIdleState(saved.IdleState);
        _furnitureIdles = new(_aiStack, Appearance.SkeletonPath);
        _furnitureSearchRemaining = saved.SearchRemaining;
        _furnitureApproaching = saved.Phase == 1;
        _furnitureApproach = saved.Approach is { } approach ? ReadFurniturePose(approach) : default;
        _furnitureApproachFloor = saved.ApproachFloor is { } floor ? new Vector3(floor[0], floor[1], floor[2]) : null;
        _sitting = saved.Phase == 1 ? 0 : saved.Phase == 3 ? 1 : saved.Phase;
        if (saved.DialoguePackage)
            ConfigureSeatedDialogue(FalloutDialoguePackage.ReadSeated(package, source, saved.Furniture!.Value), saved.Assignment.Done);
        _furnitureEntry = saved.Phase is 1 or 2 ? clip : null;
        if (_furnitureApproaching)
        {
            _travelTarget = _reservedFurniture;
            _travelPackage = package.FormKey;
            _travelPurpose = "furniture-approach";
            _travelDestination = _furnitureApproach;
        }
        _pendingPackage = saved.PendingPackage is { } pending ? _aiStack.GetEffective(pending) : null;
        _furniturePendingSelection = saved.PendingSelectionAccepted
            ? new(_pendingPackage, _pendingPackage is null ? null : FalloutScriptPackage.Read(_pendingPackage), saved.PendingSelectionForced) : null;
        _selectedSourcePackage = saved.SelectedPackage;
        _sourceSelectionKnown = true;
        if (_packageEvents!.Active is null) saved.Assignment.Bind(_aiStack, _packageEvents);
        else if (_packageEvents.Active.Form != saved.Assignment.Package || _packageEvents.Done != saved.Assignment.Done)
            throw new InvalidDataException("Restored furniture lifecycle disagrees with its retained package.");
        _packageEvents.RestoreHistory(saved.EventRevision, saved.LastEvent, saved.LastPackage);
        _aiRandom.Restore(saved.RandomState);
        if (saved.Blink is { } blink)
            (_blink ?? throw new InvalidDataException("Saved furniture has no source blink owner.")).Restore(blink);
        else if (_blink is not null) throw new InvalidDataException("Saved furniture is missing its source blink continuation.");
        Transform = ReadFurniturePose(saved.Pose);
        if (clip is not null && !_furnitureApproaching) StartFurnitureAnimation(clip);
        else PlayLocomotion(false);
        if (_aiReferenceState!.IdleRequests is null && saved.IdleState?.ActiveAnimation is { } animation) RestoreFurnitureIdleAnimation(animation);
        _aiQuestRevision = _questState!.ProgressRevision;
        _aiActivityRevision = Activity.Revision;
        _aiPollRemaining = saved.PollRemaining;
        _aiScheduleTime = saved.ScheduleTime;
        _aiReferenceState!.ProcedureCaptureBlocker = FindFurnitureCaptureBlocker;
    }

    private bool RetainFurnitureContinuation()
    {
        if (_aiReferenceState is not { } state) return false;
        var retained = _furnitureCapture is not null && ReferenceEquals(state.CaptureFurniture, _furnitureCapture) &&
            ReferenceEquals(state.CanCaptureFurniture, _furnitureCaptureReady) && CanCaptureFurnitureContinuation();
        if (retained)
        {
            var continuation = CaptureFurnitureContinuation() ??
                throw new InvalidOperationException("Capturable furniture lost its source continuation during retirement.");
            state.PackageAssignment = continuation.Assignment;
            state.FurnitureContinuation = continuation;
        }
        return retained;
    }

    private static float[] WriteFurniturePose(Transform3D pose) =>
        [pose.Basis.X.X, pose.Basis.X.Y, pose.Basis.X.Z, pose.Basis.Y.X, pose.Basis.Y.Y, pose.Basis.Y.Z,
            pose.Basis.Z.X, pose.Basis.Z.Y, pose.Basis.Z.Z, pose.Origin.X, pose.Origin.Y, pose.Origin.Z];
    private static Transform3D ReadFurniturePose(float[] pose) => new(
        new Basis(new Vector3(pose[0], pose[1], pose[2]), new Vector3(pose[3], pose[4], pose[5]), new Vector3(pose[6], pose[7], pose[8])),
            new Vector3(pose[9], pose[10], pose[11]));

    private FalloutActorPackageIdleState CapturePackageIdleState(bool captureAnimation = false) => new(_packageIdleSource!.Form,
        FalloutActorFurnitureContinuation.RecordHash(_aiStack!.GetEffective(_packageIdleSource.Form)),
        _packageIdles!.Capture(), _idleReplays.Remaining.Select(value => new FalloutIdleReplayCooldown(value.Key,
            FalloutActorFurnitureContinuation.RecordHash(_aiStack.GetEffective(value.Key)), value.Value)).ToArray(), _packageIdleError,
        captureAnimation && _animation is not null && _idleRequestsCapture is null ? CaptureFurnitureIdleAnimation() : null);

    private void RestorePackageIdleState(FalloutActorPackageIdleState? saved)
    {
        if (saved is null) return;
        saved.Validate(_aiStack!, _packageIdleSource!.Form);
        _packageIdles!.Restore(saved.Collection);
        if (_aiReferenceState?.IdleRequests is null)
            _idleReplays.Restore(saved.Cooldowns.ToDictionary(value => value.Idle, value => value.Remaining));
        _packageIdleError = saved.Error;
    }
}
