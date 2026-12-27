using Procedure = OpenNV.Runtime.Content.Definitions.FalloutAiProcedure;
using Function = OpenNV.Runtime.Content.Definitions.FalloutConditionFunction;
using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private FalloutPluginStack? _aiStack;
    private FalloutActorTemplateSelection? _templates;
    private FalloutQuestState? _questState;
    private FalloutGameTime? _aiClock;
    private FalloutGlobalState? _aiGlobals;
    private FalloutScheduleTime? _aiScheduleTime;
    private double _aiPollRemaining;
    private FalloutFormKey? _failedPackage;
    private FalloutCellScene? _aiCell;
    private FalloutReferenceWorld? _aiWorld;
    private FalloutReferenceInstance? _aiReferenceState;
    private Func<FalloutFormKey?>? _currentPackageQuery;
    private Func<FalloutActorLastIdleRequest?>? _lastIdleRequestQuery;
    private Func<int>? _sittingQuery;
    private Func<int>? _sleepingQuery;
    private Func<FalloutActorPackageAssignment?>? _packageAssignmentCapture;
    internal void UpdateResidentScene(FalloutCellScene cell) => _aiCell = cell;
    private Func<FalloutPlacedReference, Transform3D>? _referenceTransform;
    private FalloutPluginRecord? _aiPackage;
    private FalloutFurnitureIdleTree? _furnitureIdles;
    private FalloutFurnitureSeat? _seat;
    private FalloutFormKey? _furnitureReference;
    private long _aiQuestRevision = -1;
    private string? _aiError;
    private int _sitting;
    private FalloutScriptPackage? _packageIdleSource;
    private FalloutPackageEvents? _packageEvents;
    private IdleRequest? _packageChangeIdle;
    internal Action<FalloutPackageEvent, FalloutFormKey>? ExecutePackageEvent { get; set; }
    private FalloutIdleCollectionPlayback? _packageIdles;
    private FalloutIdleConditions? _idleConditions;
    private IReadOnlyDictionary<FalloutFormKey, sbyte> _factions = new Dictionary<FalloutFormKey, sbyte>();
    private Func<IReadOnlyDictionary<FalloutFormKey, sbyte>>? _liveFactions;
    private string? _packageIdleError;
    private readonly FalloutSoundRandomState _aiRandom = new(BitConverter.ToUInt64(System.Security.Cryptography.RandomNumberGenerator.GetBytes(sizeof(ulong))));
    private FalloutPluginRecord? _pendingPackage;
    internal FalloutActorActivityState Activity { get; } = new();
    internal bool WeaponDrawn => Activity.WeaponDrawn;
    private long _aiActivityRevision = -1;
    internal string? PackageIdleError => _packageIdleError;
    internal string? PackageEventError => _packageEvents?.Error;
    internal string? AiError => _aiError;
    private int FurniturePhase => _sitting == 1 ? 3 : _sitting;
    internal int SittingState => _seat?.Sleeping == true ? 0 : FurniturePhase;
    internal int SleepingState => _seat?.Sleeping == true ? FurniturePhase : 0;
    internal FalloutFormKey? CurrentFurniture => _sitting is 1 or 2 or 4 ? _furnitureReference : null;
    internal bool Traveling => _travelActive || (_furnitureApproaching || _escortPackage is not null || _followPackage is not null || _editorTravel is not null || _dialogueNativeMovement) && Combat?.PackageMoving == true;
    internal FalloutFormKey? CurrentPackage => _sourceSelectionKnown ? _selectedSourcePackage : _aiPackage?.FormKey;

    // These are script-visible engine procedure codes. The currently owned
    // travel procedure ends on arrival; furniture exit has its own transition.
    private int CurrentAiProcedure => Combat?.ScriptCombatProcedure ?? Combat?.ScriptEatProcedure ?? (_requestedSelection is not null || _aiError is not null
        ? _packageEvents?.Done == true ? (int)Procedure.Done : 0 // about to begin, or standing where the routine left them
        : _sandboxPackage is not null ? CurrentSandboxAiProcedure
        : _sitting is 1 or 2 && _seat?.Sleeping == false ? (int)Procedure.Sitting
        : _sitting == 2 ? (int)Procedure.Sleep
        : _followPackage is { } follower ? _followStatus == "source-door-leg" ? (int)Procedure.Travel :
            (int)(follower.Accompany ? Procedure.Accompany : Procedure.Follow)
        : _guardPackage is not null ? (int)Procedure.Guard
        : _pendingCurrentLocationSleep is not null ? 0
        : _sleepPackage is not null ? _sitting == 1 && _seat?.Sleeping == true ? 8 :
            0
        : _eatPackage is not null ? CurrentEatAiProcedure
        : _escortPackage is not null ? _escortProgress?.Complete == true ? 17 : _escortStatus switch
        {
            "ApproachTarget" => 19,
            "WaitForTarget" or "waiting-for-target-residency" => 3,
            _ => 12,
        } : _aiPackage is null ? 0 : _sitting == 4 ? 21 : _travelActive || _editorTravelProgress is { Complete: false } ? 0 : 17);

    private int CurrentSandboxAiProcedure
    {
        get
        {
            var activity = Combat?.CurrentSandboxActivity;
            if (activity?.NativePhase is 0 or 1) return FalloutSandboxProcedure.Read(activity.NativePhase.Value, activity.Activity);
            if (_furnitureSandboxActivity && _seat is { } seat && _sitting == 1)
                return FalloutSandboxProcedure.Read(3, seat.Sleeping ? FalloutSandboxActivity.Sleep : FalloutSandboxActivity.Furniture);
            if (activity?.NativePhase is { } phase) return FalloutSandboxProcedure.Read(phase, activity.Activity);
            if (AdmittedSandboxMarkerProcedure is { } markerProcedure) return markerProcedure;
            // An accepted legacy Wander handler proves the unconditional
            // phase-three transition, independently of its arrival status.
            if (activity?.Activity == FalloutSandboxActivity.Wander && Combat?.PackageMotion?.Wander is not null)
                return FalloutSandboxProcedure.Read(3, activity.Activity);
            if (activity is null && (_pendingSandboxAwaitingFirstMotion || _pendingCurrentLocationSandbox is not null))
                return FalloutSandboxProcedure.Read(0, null);
            return FalloutSandboxProcedure.Read(0, null); // between two things to do
        }
    }

    private int? AdmittedSandboxMarkerProcedure => _sandboxMarker is not null &&
        _sandboxMarkerNativePhase is 2 or 3 && _sandboxMarkerPhase is FalloutSandboxMarkerPhase.Readiness or
            FalloutSandboxMarkerPhase.Dispatch or FalloutSandboxMarkerPhase.Playback
        ? SandboxMarkerProcedure(_sandboxMarkerNativePhase.Value) : null;

    internal static int SandboxMarkerProcedure(int nativePhase) => nativePhase switch
    {
        2 => 0,
        3 => 46,
        _ => throw new NotSupportedException("Sandbox marker has no admitted native procedure phase.")
    };

    internal static int SandboxFurnitureProcedure(int sitting, bool sleeping, bool activityReselectionExit)
    {
        // Sandbox phase three reports its selected activity, independently of
        // the PACK type and GetSitting. Occupation proves that phase; entry can
        // still begin in phase two until the next process update observes it.
        if (sitting == 1 && !activityReselectionExit) return sleeping ? 8 : 48;
        // Activity reselection resets the source data phase to one before its
        // handler requests Get Up. Its retained exit cause proves that phase;
        // leaving for a different parent package has a separate owner.
        if (sitting == 4 && activityReselectionExit) return 21;
        throw new NotSupportedException("Sandbox furniture procedure requires an admitted occupied or activity-reselection exit phase.");
    }

    private int CurrentAiPackage => Combat?.ScriptCombatPackage ?? (_requestedSelection is not null || _aiError is not null
        ? throw new NotSupportedException("Current AI package code has no admitted native continuation.")
        : FalloutPackageData.CurrentAiPackageCode(_packageIdleSource?.Procedure));


    // Diagnostics may observe an unqualified owner without granting a value
    // to scripts, package conditions or capture admission.
    internal static (int? Value, string? Error) ObserveProcedureDiagnostic(Func<int> query)
    {
        try { return (query(), null); }
        catch (Exception error) when (error is NotSupportedException or InvalidOperationException or IOException)
        {
            return (null, error.Message);
        }
    }

    internal object AiState
    {
        get
        {
            var procedure = ObserveProcedureDiagnostic(() => CurrentAiProcedure);
            return new
            {
                retainedPackageMotion = Combat?.PackageMotion,
                follow = FollowState,
                package = _aiPackage?.FormKey.ToString(),
                selectedPackage = CurrentPackage?.ToString(),
                evaluationPending = _requestedSelection is not null,
                pendingSelectionCaptureReady = CanCapturePendingSelection(),
                furniture = _furnitureReference?.ToString(),
                marker = _seat?.MarkerId,
                sandboxMarker = _sandboxMarker is { } selectedMarker ? new
                {
                    reference = selectedMarker.ToString(),
                    phase = _sandboxMarkerPhase.ToString(),
                    nativePhase = _sandboxMarkerNativePhase,
                    procedure = AdmittedSandboxMarkerProcedure,
                    selectedIdle = _sandboxIdleSelection.SelectedIdle?.ToString()
                } : null,
                sitting = SittingState,
                sleeping = SleepingState,
                dailyWindow = _aiReferenceState?.SandboxDailyWindow,
                furniturePhase = _furnitureApproaching ? "approaching" : _sitting switch
                {
                    1 => "occupied",
                    2 => "entering",
                    4 => "exiting",
                    _ => "none",
                },
                furnitureInitialPlacement = _furnitureInitialPlacement,
                findFurniture = _findFurniture,
                pendingPackage = _pendingPackage?.FormKey.ToString(),
                packageEvents = _packageEvents is null ? null : new
                {
                    package = _packageEvents.Active?.Form.ToString(),
                    _packageEvents.Done,
                    _packageEvents.Revision,
                    _packageEvents.LastEvent,
                    lastPackage = _packageEvents.LastPackage?.ToString(),
                    _packageEvents.Error,
                },
                randomState = _aiRandom.State.ToString("x16", System.Globalization.CultureInfo.InvariantCulture),
                randomOwner = "opennv-authoritative-retail-stream-unmatched",
                activity = new
                {
                    Activity.Alerted,
                    Activity.Attacked,
                    Activity.WeaponDrawn,
                    Activity.Running,
                    Activity.Sneaking,
                    Activity.InCombat,
                    Activity.Revision,
                },
                factions = _factions.Select(value => new { faction = value.Key.ToString(), rank = value.Value }).ToArray(),
                currentProcedure = procedure.Value,
                currentProcedureError = procedure.Error,
                navigation = TravelState,
                escort = EscortState,
                editorTravel = EditorTravelState,
                patrol = _patrol is null ? null : new { source = _patrol.SourceSha256, points = _patrol.Points.Count, progress = _patrolProgress, status = _patrolStatus },
                guard = _guardPackage is null ? null : new { source = _guardPackage, progress = _guardProgress },
                dialoguePackage = _dialoguePackage is null ? null : new
                {
                    source = _dialoguePackage,
                    requested = _dialoguePackageRequested,
                    waitReached = _dialogueWaitReached,
                    nativeTargetMovement = _dialogueNativeMovement,
                    unbound = new[] { "package-camera-zoom", "package-head-target-priority", "pre-conversation-target-movement" }
                },
                idleCollection = _packageIdleSource is null ? null : new
                {
                    source = _packageIdleSource.Form.ToString(),
                    flags = _packageIdleSource.IdleFlags,
                    timer = _packageIdleSource.IdleTimer,
                    idles = _packageIdleSource.Idles.Select(value => value.ToString()).ToArray(),
                    owner = _packageIdleSource.Idles.Count == 0 ? "empty-source-collection" : "source-collection-clock",
                    conditions = "candidate-then-source-parents",
                    lastConditionDecision = _idleConditions?.LastDecision is not { } decision ? null : new
                    {
                        candidate = decision.Candidate.ToString(),
                        decision.Eligible,
                        stoppedAt = decision.StoppedAt?.ToString(),
                        decision.ConditionsEvaluated,
                    },
                    waitSeconds = _packageIdles?.WaitSeconds,
                    complete = _packageIdles?.Complete,
                    cursor = _packageIdles?.Cursor,
                    error = _packageIdleError,
                },
                error = _aiError,
                stoppedSandboxAdmissionCaptureReady = CanCaptureSandboxAdmissionFailure(),
                stoppedSandboxAdmissionStage = _sandboxAdmissionFailure is null ? null : _sandboxAdmissionFailure.UnchosenMeal is not null
                    ? "selected-activity-before-meal-choice" : "candidate-admission-before-first-activity",
                stoppedBindingCaptureReady = CanCaptureBindingFailure(),
                stoppedBindingCapture = _selectionCaptureBlocker is null ? null : new
                {
                    finiteSoundReady = CanCaptureBindingFailure(allowFiniteSoundWait: true),
                    referenceBlockerBound = _aiReferenceState?.ProcedureCaptureBlocker == _selectionCaptureBlocker,
                    failedPackage = _failedPackage?.ToString(),
                    failedPackageIsSelected = _failedPackage == _selectedSourcePackage,
                    activePackage = _aiPackage?.FormKey.ToString(),
                    hasIdleSource = _packageIdleSource is not null,
                    hasIdleCollection = _packageIdles is not null,
                    activeAnimation = _animation is not null,
                    independentIdleCaptureReady = _animation is null || CanCaptureStoppedIndependentIdle(),
                    independentIdleFiniteCaptureReady = _animation is null || CanCaptureStoppedIndependentIdle(allowFiniteSoundWait: true),
                    idleOwner = _idleOwner,
                    idlePlaybackComplete = _idlePlayback?.Complete,
                    activeAnimationObjects = _animationObjects.Count,
                    animationObjectsCaptureReady = CanCaptureIdleObjects(),
                    hasAnimationWeapon = Combat?.AnimationWeapon is not null,
                    responseIdleActive = _responseIdleActive,
                    pendingTravelArrival = _travelProgress?.ArrivalPending,
                    conversationTarget = _conversationTarget?.ToString(),
                    animationError = AnimationError,
                    baseResource = _baseClock.Resource
                },
                stoppedPoseCapture = _selectionCaptureBlocker is null ? null : ReadStoppedPoseCaptureDiagnostic(),
                scheduleTime = _aiScheduleTime,
                evaluationPolicy = "quest-activity-hour-changes-and-ten-second-poll;retail-cadence-unmatched",
                referencePackageEventOwner = _aiWorld is null ? "unbound-no-reference-world" : "shared-reference-world",
                unbound = new[] { "retail-navigation-timing", "furniture-entry-script-procedure-code", "furniture-idle-variations", "idle-internal-loop-counts", "head-eye-aiming", "actor-save-restoration", "combat-event-dispatch" },
            };
        }
    }

    internal void ConfigureAi(FalloutPluginStack stack, FalloutQuestState quests, FalloutCellScene cell,
        Func<FalloutPlacedReference, Transform3D> referenceTransform,
        Func<IReadOnlyDictionary<FalloutFormKey, sbyte>>? factions = null,
        FalloutGameTime? clock = null, FalloutGlobalState? globals = null, FalloutReferenceWorld? world = null,
        Func<FalloutFormKey, FalloutFormKey, double>? itemCount = null)
    {
        _aiStack = stack;
        _sharedConditions = null;
        _idleConditions = new(stack);
        _factions = FalloutAiPackages.ReadFactions(stack, Appearance.Npc, _templates);
        _liveFactions = factions;
        _questState = quests;
        _aiClock = clock;
        _aiGlobals = globals;
        _aiCell = cell;
        _aiWorld = world;
        _aiItemCount = itemCount;
        _bindingInitialBase = true;
        if (world is not null)
        {
            world.InitializeSourceCorpse(Appearance.Reference!.Value);
            _aiReferenceState = world.Get(Appearance.Reference!.Value);
            _restoringIdleRequests = _aiReferenceState.IdleRequests is not null;
            if (_aiReferenceState.SandboxAdmissionFailure is not null)
                _sandboxAdmissionStaging = new(_aiReferenceState);
            world.BindActorAlert(Appearance.Reference!.Value, Activity);
            _baseClock = PreparePendingSandboxStartClock() ?? _sandboxAdmissionStaging?.Clock ?? _aiReferenceState.Animation;
            _aiReferenceState.QueryCurrentPackage = _currentPackageQuery = () => CurrentPackage;
            // Others may ask before the body stands in the world: then it has noticed nobody yet.
            _aiReferenceState.QueryNativeCondition = _nativeConditionQuery = condition => condition.Kind == Function.GetDetected && !IsInsideTree() ? 0 : EvaluateOwnAiCondition(condition);
            _aiReferenceState.QueryLastIdleRequest = _lastIdleRequestQuery = () => _aiReferenceState.LastIdleRequest;
            _aiReferenceState.QuerySitting = _sittingQuery = () => SittingState;
            _aiReferenceState.QuerySleeping = _sleepingQuery = () => SleepingState;
        }
        _referenceTransform = referenceTransform;
        _packageEvents = new(DispatchPackageEvent);
        if (world?.UnloadedPackages is { } unloaded)
            unloaded.BindNative(Appearance.Reference!.Value, _packageEvents);
        else if (_aiReferenceState?.DeferredPackageContinuation is { } deferred)
            deferred.BindNative(stack, _aiReferenceState, _packageEvents);
        else if (_aiReferenceState?.PendingSandboxStart is { } pendingStart)
            pendingStart.RestoreEvents(stack, _aiReferenceState, _packageEvents);
        else if (_aiReferenceState?.SandboxAdmissionFailure is null &&
            _aiReferenceState?.PackageAssignment is { } retained && _aiReferenceState.PackageMotion?.Package != retained.Package)
            retained.Bind(stack, _packageEvents);
        RestoreMarkerTravelLifecycleBeforeSelection();
        if (_aiReferenceState is { } packageState)
            packageState.CapturePackageAssignment = _packageAssignmentCapture = () => FalloutActorPackageAssignment.Capture(stack, _packageEvents);
        BindFailureCapture();
        BindSandboxAdmissionCapture();
        BindSelectionFailureCapture();
        BindPendingSelectionCapture();
        BindPendingSandboxStartCapture();
        BindFurnitureCapture();
        BindIdleRequestCapture();
        BindSandboxMarkerCapture();
        BindDialogueCapture();
        var bindingFailure = _aiReferenceState?.PackageBindingFailure;
        if (bindingFailure is not null) RestoreBindingFailure(bindingFailure);
        // A stationary, unarmed actor owns its source movement-group idle
        // independently of package selection. An unsupported package must not
        // erase that motion owner and leave the skeleton in its bind pose.
        if (_aiReferenceState?.SandboxAdmissionFailure is { } sandboxAdmission)
        {
            PlayLocomotion(false);
            RestoreSandboxAdmissionFailure(sandboxAdmission);
        }
        else if (_aiReferenceState?.PendingSandboxStart is { } pendingSandbox)
        {
            PlayLocomotion(false);
            RestorePendingSandboxStart(pendingSandbox);
        }
        else if (_aiReferenceState?.PendingPackageSelection is { } pendingSelection)
        {
            PlayLocomotion(false);
            RestorePendingSelection(pendingSelection);
        }
        else if (_aiReferenceState?.SelectionFailure is { } selectionFailure)
        {
            PlayLocomotion(false);
            RestoreSelectionFailure(selectionFailure);
        }
        else if (_aiReferenceState?.SandboxMarker is { } marker)
        {
            PlayLocomotion(false);
            RestoreSandboxMarker(marker);
        }
        else if (_aiReferenceState?.FurnitureContinuation is { } furniture) RestoreFurnitureContinuation(furniture);
        else if (_aiReferenceState?.DialogueContinuation is { } dialogue)
        {
            PlayLocomotion(false);
            RestoreDialogueContinuation(dialogue);
        }
        else
        {
            PlayLocomotion(moving: bindingFailure?.MovingBasePose == true);
            if (bindingFailure is null || !HasIndependentStoppedPose) AdvanceAi(initializing: true);
        }
        if (bindingFailure is not null && _aiError is not null)
        {
            _aiPollRemaining = bindingFailure.PollRemaining;
            _aiScheduleTime = bindingFailure.ScheduleTime;
        }
        _bindingInitialBase = false;
        RestorePackageBaseClockBinding();
        _baseClock.Bind(_baseResource, _baseHash);
        ResumeBaseClock();
        _restoringIdleRequests = false;
        if (_aiReferenceState?.IdleRequests is { } idleRequests) RestoreIdleRequestContinuation(idleRequests);
        else if (bindingFailure?.IndependentIdle is { } independentIdle) RestoreStoppedIndependentIdle(independentIdle);
        foreach (var input in _deferredIdleInputs.ToArray())
            PlayIdle(input.Stack, input.Form, input.Owner, input.Saved, input.CompletePose);
        _deferredIdleInputs.Clear();
        if (_outgoingIdles.Count != 0 || _idleEaseIn is not null) PublishIdleRequestLayers();
        else if (_animation is { } overlay && _baseAnimation is { } baseAnimation)
            RuntimeNativeNifAnimation.ApplyLayers((baseAnimation, _baseAnimationSeconds), (overlay, _animationSeconds));
        if (bindingFailure is not null) PublishFace();
        BindHeadTrackingPersistence();
        CompleteSandboxAdmissionStaging();
    }

    private void RestoreMarkerTravelLifecycleBeforeSelection()
    {
        var state = _aiReferenceState;
        if (state is null || state.PackageAssignment is not { } assignment ||
            state.PackageMotion?.Package != assignment.Package || _packageEvents is not { Active: null }) return;
        var package = _aiStack!.GetEffective(assignment.Package);
        if (package.Signature != "PACK") return;
        var declaration = FalloutScriptPackage.Read(package);
        if (declaration.Procedure is 1 or 7 && state.FurnitureContinuation is null)
        {
            FalloutFollowContinuation.BindAccepted(_aiStack!, package, assignment, state.PackageMotion!, _packageEvents!);
            return;
        }
        if (declaration.Procedure == 3 && state.FurnitureContinuation is null && state.PackageMotion?.EatPackage is { } eating)
        {
            FalloutEatPackage.Read(package).Validate(_aiStack!, _aiWorld!, Appearance.Reference!.Value, eating);
            assignment.Bind(_aiStack!, _packageEvents!);
            return;
        }
        if (declaration.Procedure == 4 && state.FurnitureContinuation is null && state.PackageMotion?.Sleep is { } sleep)
        {
            _ = FalloutPackageTravelGoal.Read(_aiStack!, _aiWorld!, Appearance.Reference!.Value, package, sleep);
            assignment.Bind(_aiStack!, _packageEvents!);
            return;
        }
        if (declaration.Procedure == 13 && state.FurnitureContinuation is null && state.PackageMotion?.Patrol is { } patrol)
        {
            FalloutPatrolRoute.Read(_aiStack!, package, Appearance.Reference!.Value).Validate(patrol);
            assignment.Bind(_aiStack!, _packageEvents!);
            return;
        }
        if (declaration.Procedure != 6 || declaration.LocationType is not (0 or 2)) return;
        if (declaration.LocationType == 0 && _aiStack.GetEffective(_aiWorld!.Get(declaration.LocationReference!.Value).Base).Signature == "FURN" &&
            state.PackageMotion?.Travel is null) return;
        _ = FalloutPackageTravelGoal.Read(_aiStack!, _aiWorld!, Appearance.Reference!.Value, package);
        assignment.Bind(_aiStack!, _packageEvents!);
    }

    private void DispatchPackageEvent(FalloutScriptPackage package, string kind)
    {
        // The source process marks the actual actor before executing its PACK
        // result. Its attached script consumes these marks in declaration order
        // on the normal source frame, including events produced before 3D binds.
        if (_aiWorld is { } world)
        {
            if (kind == "POBA") world.MarkPackageStart(Appearance.Reference!.Value, _aiStack!.GetEffective(package.Form), _aiClock);
            world.PackageEvents.Mark(Appearance.Reference!.Value, package.Form, kind switch
            {
                "POBA" => FalloutReferencePackageEventKind.Start,
                "POEA" => FalloutReferencePackageEventKind.Done,
                "POCA" => FalloutReferencePackageEventKind.Change,
                _ => throw new InvalidDataException("Package lifecycle event kind is unknown."),
            });
        }
        try { DispatchPackageActions(package, kind); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or FileNotFoundException)
        {
            // An unsupported embedded result cannot release the attached actor
            // script's suffix. Keep the same source fault with the world owner,
            // even if this actor's native presentation is later evicted.
            if (_aiWorld is { } failedWorld)
                failedWorld.Get(Appearance.Reference!.Value).ScriptError ??= $"Package {kind} {package.Form}: {error.Message}";
            throw;
        }
    }

    private void DispatchPackageActions(FalloutScriptPackage package, string kind)
    {
        var changeIdle = _packageChangeIdle;
        _packageChangeIdle = null;
        if ((package.Flags & FalloutScriptPackage.DoorFlags) != 0)
        {
            var doors = _aiWorld ?? throw new NotSupportedException("Package door actions have no reference world.");
            if (kind == "POEA") doors.RequirePackageDoorActions(Appearance.Reference!.Value, package, "PLDT");
            doors.RequirePackageDoorActions(Appearance.Reference!.Value, package, kind);
        }
        // Result scripts precede the event's topic and idle. An unsupported
        // reached effect keeps this event failed, rather than replaying it.
        if (package.EventPrograms.GetValueOrDefault(kind) is { } program)
        {
            if (ExecutePackageEvent is { } execute) execute(program, Appearance.Reference!.Value);
            else
            {
                var commands = FalloutHeadTrackingPrograms.Bind(program.Source,
                    new(_aiStack!, program.Package, program.Package, program.Fields), Appearance.Reference).ToDictionary(command => command.Line);
                var index = 0;
                program.ExecuteScript(line =>
                {
                    if (!commands.TryGetValue(index++, out var command))
                        throw new NotSupportedException($"Package event command is unbound: {line}");
                    ApplyBoundHeadTrackingCommand(command);
                });
            }
        }
        if (package.Events.GetValueOrDefault(kind) is { } idle)
        {
            // POCA and the next POBA can name the same clip at the same boundary.
            // Both programs run. Preserve the live instance and its timed keys
            // only if neither the script nor a later selection superseded it.
            var live = _queuedIdleRequest ?? _currentIdleRequest;
            if (changeIdle is null || !ReferenceEquals(changeIdle, live) ||
                !FalloutIdleTransition.ContinuesPackageIdle(kind, changeIdle.Idle, idle,
                    changeIdle.State, changeIdle.SequenceState, _idlePlayback?.Complete == true))
                PlayIdle(_aiStack!, idle, "package-event");
            if (kind == "POCA" && !_restoringIdleRequests)
                _packageChangeIdle = _queuedIdleRequest ?? _currentIdleRequest;
        }
        GD.Print($"OPENNV_NATIVE_PACKAGE_EVENT reference={Appearance.Reference} package={package.Form} event={kind} owner=actor-procedure");
    }

    private double PreparePackageIdle(double delta)
    {
        if (_animation is not null || _responseIdleActive || _packageIdles is null || _packageIdleError is not null ||
            _aiError is not null || _sitting is 2 or 4 || _travelActive || _escortPackage is not null && _escortProgress?.Complete != true ||
            _patrol is not null && _patrolProgress?.Arrived != true ||
            _editorTravel is not null && _editorTravelProgress?.Complete != true) return delta;
        var remaining = _packageIdles.AdvanceWait(delta);
        try
        {
            if (_packageIdles.Select() is not { } idle) return remaining;
            PlayIdle(_aiStack!, idle, "package-idle");
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            _packageIdleError = error.Message;
            GD.PushError($"OPENNV_NATIVE_PACKAGE_IDLE_DIVERGENCE reference={Appearance.Reference}: {error.Message}");
        }
        return remaining;
    }

    private void AdvanceAi(bool initializing = false, double delta = 0)
    {
        if (_aiStack is null || _questState is null) return;
        if (Combat?.Dead == true || _aiWorld?.IsDead(Appearance.Reference!.Value) == true) return;
        if (_seatLeft) LeaveSeatBehind();
        if (NpcDialogueActive?.Invoke() == true) return;
        _aiPollRemaining -= delta;
        if (_furniturePendingSelection is not null && _sitting is 2 or 4 && _requestedSelection is null) return;
        if (_sandboxMarkerPendingSelection is not null && _requestedSelection is null) return;
        var scheduleTime = _aiClock?.ScheduleTime();
        if (scheduleTime is { } moment) scheduleTime = moment with { Hour = MathF.Floor(moment.Hour) };
        if (_requestedSelection is null && _furniturePendingSelection is null && _aiQuestRevision == _questState.ProgressRevision && _aiActivityRevision == Activity.Revision &&
            _aiScheduleTime == scheduleTime && _aiPollRemaining > 0 &&
            _aiWorld?.ScriptPackageDone(Appearance.Reference!.Value, _packageEvents?.Active?.Form, _packageEvents?.Done == true) != true) return;
        _aiQuestRevision = _questState.ProgressRevision;
        _aiActivityRevision = Activity.Revision;
        _aiScheduleTime = scheduleTime;
        _aiPollRemaining = 10;
        FalloutPluginRecord? selected = null;
        var acceptedSelection = _requestedSelection ?? _furniturePendingSelection;
        var forced = acceptedSelection?.Forced == true;
        try
        {
            // Whoever found nothing to do where they stand is asked again: a dealer begins once there is somebody to deal to.
            if (_sitting == 1 && _furnitureClip is { Standing: true } && !ReadFurnitureClip(1).Standing) StartFurnitureAnimation();
            var candidate = acceptedSelection ?? (initializing ? SelectAtBinding() : SelectSourcePackage());
            if (candidate is null)
            {
                BlockSelectionCapture("Actor package selection awaits a resident sight check.");
                return;
            }
            var selection = ReconcileRestoredPackageSelection(candidate, forced);
            _requestedSelection = null;
            _furniturePendingSelection = null;
            if (_aiReferenceState is { } requestedState) requestedState.PendingPackageSelection = null;
            selected = selection.Record;
            _selectedSourcePackage = selected?.FormKey;
            _sourceSelectionKnown = true;
            if (!forced && _aiError is not null && selected is not null && _failedPackage == selected.FormKey) return;
            // Same-cell continuation holds the actual healthy procedure and
            // consumed lifecycle. Explicit EVP and failed owners may retire it.
            if (_aiError is null && !forced && selected?.FormKey != _aiPackage?.FormKey && StaysWhilePlayerIsNear)
            {
                _selectedSourcePackage = _aiPackage!.FormKey;
                return;
            }
            if (_aiReferenceState is not null) ClearBindingFailure();
            ClearSandboxAdmissionFailure();
            // A failed procedure cannot freeze a later eligible package. Event
            // errors retain their separate exactly-once failure latch.
            _aiError = null;
            _failedPackage = null;
            if (_aiPackage?.FormKey == selected?.FormKey)
            {
                if (FollowsNobody) BeginFollow(selected!, false);
                return;
            }
            if (BeginSandboxMarkerPackageExit(selection with { Forced = forced })) return;
            if (_nativeMarkerTravel is { } markerTravel && _nativeMarkerTravelProgress is { } markerProgress &&
                markerTravel.RetainsSelection(markerProgress.Complete, near: false, forced) &&
                selected?.FormKey != markerTravel.Form)
            {
                _selectedSourcePackage = markerTravel.Form;
                return;
            }
            if (!forced && _editorTravel is { MustComplete: true } && _editorTravelProgress?.Complete != true)
            {
                // Told to finish the way home first: nothing else is taken up before that.
                _selectedSourcePackage = _editorTravel.Form;
                return;
            }
            if (_sitting is 2 or 4)
            {
                _pendingPackage = selected;
                if (_furnitureSandboxActivity || _sleepPackage is not null || _eatPackage is not null)
                {
                    _furniturePendingSelection = selection with { Forced = forced };
                    if (_furnitureSandboxActivity && _sitting == 4) _sandboxFurniturePackageExit = true;
                }
                return;
            }
            if (_sitting == 1 && selected is not null && RetainFurniturePackage(selected)) return;
            if (_aiPackage is not null)
            {
                if (_seat is not null && !_furnitureApproaching)
                {
                    _pendingPackage = selected;
                    if (_furnitureSandboxActivity || _sleepPackage is not null || _eatPackage is not null) _furniturePendingSelection = selection with { Forced = forced };
                    CancelIdle();
                    _sandboxFurniturePackageExit = _furnitureSandboxActivity;
                    _furnitureOccupied = Transform;
                    _sitting = 4;
                    StartFurnitureAnimation();
                    return;
                }
                CancelIdle();
                _packageChangeIdle = null;
                _packageEvents!.Change(null);
                Combat?.RetirePackageMotionNavigation(_aiPackage.FormKey);
                ClearSandboxMarker();
                ClearPendingSandboxStart(clearBlocker: true);
                _aiPackage = null;
                _packageIdleSource = null;
                _packageIdles = null;
                BreakOffTravel();
                ClearFurniture();
                _findFurniture = null;
                if (_aiReferenceState?.ProcedureCaptureBlocker == FindFurnitureCaptureBlocker)
                    _aiReferenceState.ProcedureCaptureBlocker = null;
                ClearDialoguePackage();
                ClearFollow();
                ClearPackagePortal();
                _patrol = null;
                _patrolProgress = null;
                _guardPackage = null;
                _guardProgress = null;
                if (_aiReferenceState?.ProcedureCaptureBlocker == FalloutGuardPackage.CaptureBlocker)
                    _aiReferenceState.ProcedureCaptureBlocker = null;
                _sandboxPackage = null;
                _sandboxWander = null;
                _pendingCurrentLocationSandbox = null;
                _sleepPackage = null;
                _sleepProgress = null;
                _sleepBeds = null;
                _pendingCurrentLocationSleep = null;
                CancelProcedureIdle("eat");
                _eatPackage = null;
                _eatProgress = null;
                _pendingCurrentLocationEat = null;
                if (_aiReferenceState?.ProcedureCaptureBlocker?.StartsWith(FalloutSandboxPackage.CaptureBlockerPrefix, StringComparison.Ordinal) == true)
                    _aiReferenceState.ProcedureCaptureBlocker = null;
                if ((_escortPackage is not null || _editorTravel is not null) && _aiWorld is { } escortWorld)
                    escortWorld.Get(Appearance.Reference!.Value).ProcedureCaptureBlocker = null;
                _escortPackage = null;
                _escortProgress = null;
                _escortDestination = null;
                _escortStatus = null;
                _editorTravel = null;
                _editorTravelProgress = null;
                _editorTravelDestination = null;
                _editorTravelStatus = null;
                _nativeMarkerTravel = null;
                _nativeMarkerTravelProgress = null;
                _nativeMarkerTravelDestination = null;
                _nativeMarkerTravelRestored = false;
                _pendingCurrentLocationTravel = null;
                if (_aiReferenceState?.ProcedureCaptureBlocker == MarkerTravelCaptureBlocker)
                    _aiReferenceState.ProcedureCaptureBlocker = null;
            }
            if (selected is null) return;
            _packageIdleSource = selection.Declaration!;
            _packageIdles = CreatePackageIdles(_packageIdleSource);
            if (EndedUnseen(selected))
            {
                _aiPackage = selected;
                return;
            }
            if (_packageIdleSource.Procedure == 0 && FalloutFindPackage.SeeksFurniture(_aiStack!, selected))
            {
                BeginFindFurniture(selected);
                return;
            }
            if (_packageIdleSource.Sandboxes)
            {
                BeginSandbox(selected, initializing);
                return;
            }
            if (_packageIdleSource.Procedure is 1 or 7)
            {
                BeginFollow(selected, initializing);
                return;
            }
            if (_packageIdleSource.Procedure == 2)
            {
                BeginEscort(selected, initializing);
                return;
            }
            if (_packageIdleSource.Procedure == 4)
            {
                BeginSleep(selected, initializing);
                return;
            }
            if (_packageIdleSource.Procedure == 3)
            {
                BeginEat(selected, initializing);
                return;
            }
            if (_packageIdleSource.Procedure == 13)
            {
                BeginPatrol(selected);
                return;
            }
            if (_packageIdleSource.Procedure == 14)
            {
                BeginGuard(selected, initializing);
                return;
            }
            if (_packageIdleSource is { Procedure: 6, LocationType: 3 or null })
            {
                BeginEditorTravel(selected, initializing);
                return;
            }
            if (FalloutTravelPackage.Carries(_packageIdleSource.Procedure, creature: false))
            {
                var goal = FalloutPackageTravelGoal.Read(_aiStack!, _aiWorld!, Appearance.Reference!.Value, selected);
                if (goal.Furniture is { } seat) BeginFurnitureTravel(selected, seat, initializing);
                else BeginMarkerTravel(selected, initializing, goal);
                return;
            }
            if (_packageIdleSource.Procedure == 15)
            {
                FalloutPlacedReference? wait = null;
                if (_packageIdleSource.LocationType is not null)
                {
                    if (!FalloutDialoguePackage.SupportsWait(_packageIdleSource))
                        throw new NotSupportedException($"PACK {selected.FormKey} requires its dialogue location owner.");
                    if (_packageIdleSource.LocationType == 0)
                        wait = _aiCell!.References.SingleOrDefault(value => value.FormKey == _packageIdleSource.LocationReference) ??
                            throw new NotSupportedException($"PACK {selected.FormKey} dialogue wait location is outside the active cell.");
                }
                BeginDialoguePackage(selected, wait, initializing);
                return;
            }
            throw new NotSupportedException($"PACK {selected.FormKey} procedure {_packageIdleSource.Procedure} has no owner for a person.");
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException or InvalidOperationException)
        {
            InterruptSandboxFurniture();
            var changed = _aiError != error.Message;
            _aiError = error.Message;
            _failedPackage = selected?.FormKey;
            BlockSelectionCapture($"Actor package procedure remains unbound: {error.Message}");
            if (changed) GD.PushError($"OPENNV_NATIVE_AI_DIVERGENCE reference={Appearance.Reference}: {error.Message}");
        }
        finally
        {
            _packageChangeIdle = null;
            if (_sourceSelectionKnown && _requestedSelection is null && _aiError is null && _pendingPackage is null &&
                _aiPackage?.FormKey == _selectedSourcePackage) ClearSelectionCapture();
        }
    }

    internal float EvaluateAiCondition(FalloutCondition condition) =>
        SharedConditions.Evaluate(condition, new(Appearance?.Reference, LinkedReference: _aiWorld is null ? null : _aiWorld.GetLinkedRef));

    private bool AsksAbout(FalloutConditionQuery condition, FalloutFormKey? held) => FalloutFormList.Means(
        _aiStack ?? throw new NotSupportedException("AI furniture query has no source owner."), condition.FormArgument1, held, _aiWorld?.FormLists);

    private int PackageSitting(FalloutFormKey subject)
    {
        var records = _aiStack ?? throw new NotSupportedException("AI sitting query has no source owner.");
        return records.RuntimeFormId(subject) == 0x14
            ? (Combat?.PackagePlayer ?? throw new NotSupportedException("AI player sitting query has no native furniture owner.")).SittingState
            : (_aiWorld ?? throw new NotSupportedException("AI sitting query has no shared reference world.")).GetSitting(subject);
    }

    private float EvaluateOwnAiCondition(FalloutConditionQuery condition) => condition.Kind switch
    {
        Function.GetArmorRating => (Combat ?? throw new NotSupportedException("Armor rating has no live equipment owner.")).ScriptArmorRating,
        Function.GetDetected => Combat?.Detects(condition.FormArgument1) == true ? 1 : 0,
        Function.IsSwimming => Activity.Swimming ? 1 : 0,
        Function.GetForceHitReaction => Activity.ForceHitReaction ? 1 : 0,
        Function.GetDialogueEmotion => _conversationTarget is null && !_responseIdleActive &&
            !(_aiWorld ?? throw new NotSupportedException("Dialogue emotion has no speech process owner.")).IsTalking(
                Appearance.Reference ?? throw new NotSupportedException("Dialogue emotion has no placed actor."))
            ? -1 : throw new NotSupportedException("Active dialogue emotion requires its response-validity process owner."),
        Function.IsMoving => _travelActive || Combat?.PackageMoving == true ? 1 : 0,
        Function.GetAttacked => Activity.Attacked ? 1 : 0,
        Function.GetPlantedExplosive => Activity.PlantedExplosive ? 1 : 0,
        Function.GetHitLocation => (Combat ?? throw new NotSupportedException("Hit-location query has no actor process owner.")).CurrentHitLocation,
        Function.GetAlerted => Activity.Alerted ? 1 : 0,
        Function.IsWeaponOut => WeaponDrawn ? 1 : 0,
        Function.GetKnockedState => (_aiWorld ?? throw new NotSupportedException("Knockdown query has no reference world."))
            .GetKnockedState(Appearance?.Reference ?? throw new NotSupportedException("Knockdown query has no placed actor.")),
        Function.GetWeaponAnimType => Combat?.ScriptWeaponAnimationType ?? FalloutWeaponPresentation.BareHands,
        Function.GetCurrentAIPackage => CurrentAiPackage,
        Function.GetCurrentAIProcedure => CurrentAiProcedure,
        Function.GetFurnitureMarkerID => _seat?.MarkerId ?? 0,
        Function.IsCurrentFurnitureRef => AsksAbout(condition, CurrentFurniture) ? 1 : 0,
        Function.IsCurrentFurnitureObj => AsksAbout(condition, _seat?.Furniture) ? 1 : 0,
        Function.GetEquipped => (Combat ?? throw new NotSupportedException("AI equipment has no live owner.")).PackageIsEquipped(condition.FormArgument1) ? 1 : 0,
        Function.IsWeaponInList => (Combat ?? throw new NotSupportedException("AI equipment has no live owner."))
            .PackageWeaponInList(_aiStack ?? throw new NotSupportedException("Weapon list has no source owner."), condition.FormArgument1) ? 1 : 0,
        Function.IsSneaking => Activity.Sneaking || Appearance.Reference is { } self && _aiWorld?.ForcedSneak(self) == true ? 1 : 0,
        Function.IsRunning => Activity.Running ? 1 : 0,
        Function.IsPC1stPerson => 0, // An NPC is never the player first-person camera owner.
        _ => throw new NotSupportedException($"AI condition {condition.Owner.FormKey}/{condition.Function} has no native owner."),
    };
}
