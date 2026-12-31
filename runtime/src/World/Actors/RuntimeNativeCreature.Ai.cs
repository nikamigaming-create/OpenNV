using Procedure = OpenNV.Runtime.Content.Definitions.FalloutAiProcedure;
using Function = OpenNV.Runtime.Content.Definitions.FalloutConditionFunction;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeCreature
{
    private const string CreatureEatCaptureBlocker = "Creature Eat awaits its first native motion observation.";
    private const string DialogueCaptureBlocker = "Dialogue package continuation has no cold restoration owner.";
    private FalloutPluginStack? _aiRecords;
    private FalloutQuestState? _aiQuests;
    private FalloutGameTime? _aiClock;
    private FalloutGlobalState? _aiGlobals;
    private FalloutFormKey? _failedPackage;
    private FalloutScheduleTime? _aiScheduleTime;
    private FalloutReferenceWorld? _aiWorld;
    private FalloutReferenceInstance? _aiState;
    private Func<FalloutFormKey?>? _currentPackageQuery;
    private Func<FalloutActorLastIdleRequest?>? _lastIdleRequestQuery;
    private Func<int>? _sittingQuery;
    private Func<FalloutActorPackageAssignment?>? _packageAssignmentCapture;
    private FalloutPluginRecord? _aiPackage;
    private const string FollowCaptureBlocker = "Follow lifecycle awaits its first native motion observation.";
    private FalloutFollowPackage? _followPackage;
    private string? _followOwnedBlocker;
    private FalloutGuardPackage? _guardPackage;
    private FalloutTravelProgress? _guardProgress;
    internal (FalloutGuardPackage Source, FalloutTravelProgress Progress)? GuardCombatSource =>
        _guardPackage is { ContinueCombat: true } source && _guardProgress is { } progress ? (source, progress) : null;
    private FalloutSandboxPackage? _sandboxPackage;
    private FalloutWanderProgress? _sandboxWander;
    private FalloutDialoguePackage? _dialoguePackage;
    private FalloutPackageEvents? _packageEvents;
    private FalloutActorDeferredPackageContinuation? _incomingResidentProcedure;
    private bool _dialogueRequested;
    private bool _initialPackageSelected;
    private bool _packageSelectionAttempted;
    private long _packageSelectionAttempts;
    private bool _evaluateRequested = true;
    private double _packageClock;
    private long _aiQuestRevision = -1;
    private string? _aiError;
    private FalloutFormKey? _waitingForTarget;
    /// <summary>Begins the conversation, or says no while somebody it needs is still talking.</summary>
    internal Func<FalloutDialoguePackage, Action, bool>? BeginPackageDialogue { get; set; }
    private readonly NativeFollowGap _followGap = new();
    internal bool FollowingPlayer => _aiError is null && _followPackage is { } follow && follow.Target == _aiRecords?.RuntimeFormKey(0x14);
    internal void StepBack(Vector3 spot) => _followGap.StepBack(spot);
    private bool StealthyWithPlayer => FollowingPlayer && _aiState?.PlayerTeammate == true && Combat?.PackagePlayer?.Activity.Sneaking == true;
    internal object AiState => new
    {
        package = _aiPackage?.FormKey.ToString(),
        failedSelection = _failedPackage?.ToString(),
        selectionAttempts = _packageSelectionAttempts,
        follow = _followPackage,
        followTraversal = _followPackage is { AllowSwimming: true } or { AllowFalls: true }
            ? "grounded-only;swim-and-fall-routes-unbound" : null,
        accompanyPortal = new
        {
            door = _accompanyDoor?.ToString(),
            requested = _accompanyPortalRequested,
            transferred = _accompanyPortalTransferred,
            wait = _accompanyPortalWait
        },
        dialogue = _dialoguePackage,
        dialogueRequested = _dialogueRequested,
        motion = _aiState?.PackageMotion,
        travel = TravelState,
        eat = _creatureEatPackage is null ? null : new { source = _creatureEatPackage, progress = _creatureEatProgress, retiring = _creatureEatRetiring },
        findFood = _findFoodPackage is null ? null : new { source = _findFoodPackage, progress = _findFoodProgress },
        guard = _guardPackage is null ? null : new { source = _guardPackage, progress = _guardProgress },
        sandbox = _sandboxPackage is null ? null : new { source = _sandboxPackage, wander = _sandboxWander, dialogue = Combat?.SandboxObservation },
        patrol = PatrolState,
        eventIdle = _aiState?.PackageIdle,
        packageStarts = _aiState?.PackageStarts,
        packageEvents = _packageEvents is null ? null : new
        {
            _packageEvents.Done,
            _packageEvents.Revision,
            _packageEvents.LastEvent,
            _packageEvents.Error
        },
        waitingForTarget = _waitingForTarget?.ToString(),
        error = _aiError,
        scheduleTime = _aiScheduleTime,
        evaluationPolicy = "hour-changes-and-ten-second-poll;retail-cadence-unmatched"
    };

    internal void ConfigureAi(FalloutPluginStack records, FalloutQuestState quests, FalloutReferenceWorld world,
        FalloutGameTime? clock = null, FalloutGlobalState? globals = null,
        Func<FalloutFormKey, FalloutFormKey, double>? itemCount = null)
    {
        _aiRecords = records;
        _aiQuests = quests;
        _aiWorld = world;
        _aiClock = clock;
        _aiGlobals = globals;
        _aiItemCount = itemCount;
        _aiState = world.Get(Appearance.Reference!.Value);
        _sharedConditions = null;
        // Others may ask before the body stands in the world: then it has noticed nobody yet.
        _aiState.QueryNativeCondition = _nativeConditionQuery = condition => condition.Kind == Function.GetDetected && !IsInsideTree() ? 0 : EvaluateNativeCondition(condition);
        world.BindActorAlert(Appearance.Reference!.Value, Activity);
        _aiState.QueryCurrentPackage = _currentPackageQuery = () => _aiPackage?.FormKey;
        _aiState.QueryLastIdleRequest = _lastIdleRequestQuery = () => _aiState.LastIdleRequest;
        _aiState.QuerySitting = _sittingQuery = () => _aiState.FurnitureContinuation is null ? 0 :
            throw new NotSupportedException("Creature furniture continuation has no physical sitting owner.");
        _packageEvents = new(DispatchPackageEvent);
        // BindNative may consume a no-predecessor boundary. Retain its proof
        // until the first resident procedure admission, never as motion.
        _incomingResidentProcedure = _aiState.DeferredPackageContinuation;
        if (_aiState.PendingSandboxStart is { } pendingSandbox)
        {
            world.UnloadedPackages?.BindNative(Appearance.Reference!.Value, _packageEvents);
            RestorePendingSandboxStart(pendingSandbox);
        }
        else if (_aiState.SandboxAdmissionFailure is { } stoppedAdmission)
        {
            world.UnloadedPackages?.BindNative(Appearance.Reference!.Value, _packageEvents);
            RestoreSandboxAdmissionFailure(stoppedAdmission);
        }
        else if (_aiState.SandboxMotionFailure is { } stoppedSandbox)
        {
            world.UnloadedPackages?.BindNative(Appearance.Reference!.Value, _packageEvents);
            RestoreSandboxMotionFailure(stoppedSandbox);
        }
        else if (world.UnloadedPackages is { } unloaded)
            unloaded.BindNative(Appearance.Reference!.Value, _packageEvents);
        else if (_aiState.DeferredPackageContinuation is { } deferred)
            deferred.BindNative(records, _aiState, _packageEvents);
        _aiState.CapturePackageAssignment = _packageAssignmentCapture = () => _initialPackageSelected
            ? FalloutActorPackageAssignment.Capture(records, _packageEvents) : _aiState.PackageAssignment;
        BindCreatureMarker();
        RestoreEventIdle();
        RestoreScriptIdle();
        BindScriptIdleCapture();
        BindSandboxMotionFailureCapture();
        BindSandboxAdmissionCapture();
        BindPendingSandboxStartCapture();
        _sandboxAdmissionConfigurationComplete = true;
    }

    internal void EvaluatePackages(bool reset)
    {
        if (_aiRecords is null) throw new NotSupportedException("Creature has no package owner.");
        if (_aiState?.ScriptError is { } error) throw new NotSupportedException(error);
        if (SandboxMotionError is { } stopped) throw new NotSupportedException(stopped);
        if (SandboxAdmissionError is { } admission) throw new NotSupportedException(admission);
        _aiError = null;
        // Script evaluation may precede native enable/materialization in the
        // same source event. Evaluate on the next resident physics step.
        _evaluateRequested = true;
    }

    internal void ResumePackagesAfterCombat()
    {
        // An external EVP still reports a retained source refusal. Ending an
        // unrelated engagement returns to that stopped owner without replaying
        // selection or promoting its existing failure into a combat failure.
        if (SandboxMotionError is not null || SandboxAdmissionError is not null) return;
        EvaluatePackages(false);
    }

    private bool _sourceBindingsRetired;
    public override void _ExitTree() => RetireSourceBindings();

    internal void RetireSourceBindings()
    {
        if (_sourceBindingsRetired) return;
        Exception? retirementFailure = null;
        var detachedAdmission = HasDetachedSandboxAdmission || HasDetachedPendingSandboxStart;
        // Only the body that stands in the world speaks for its creature; one that never got there leaves it as it was.
        var speaks = IsInsideTree() && !detachedAdmission && _packageEvents is not null && _aiState is { } creature && ReferenceEquals(creature.QueryCurrentPackage, _currentPackageQuery);
        if (detachedAdmission) ReleaseDetachedSandboxAdmissionBindings();
        else
        {
            try { RetirePendingSandboxStartCapture(); }
            catch (Exception error) { retirementFailure = error; }
            try { RetireCreatureMarker(); }
            catch (Exception error) { retirementFailure ??= error; }
            try { RetireScriptIdleCapture(); }
            catch (Exception error) { retirementFailure ??= error; }
            try { RetireSandboxMotionFailureCapture(); }
            catch (Exception error) { retirementFailure ??= error; }
            try { RetireSandboxAdmissionCapture(); }
            catch (Exception error) { retirementFailure ??= error; }
        }
        if (detachedAdmission) ReleasePendingSandboxStartCapture();
        _sourceBindingsRetired = true;
        if (_aiState is { } state && ReferenceEquals(state.QueryCurrentPackage, _currentPackageQuery))
        {
            try
            {
                if (!detachedAdmission && _packageEvents is not null)
                    _aiWorld?.UnloadedPackages?.Retain(Appearance.Reference!.Value, _packageEvents);
            }
            catch (Exception error) { retirementFailure ??= error; }
            finally
            {
                state.QueryCurrentPackage = null;
                if (ReferenceEquals(state.QueryNativeCondition, _nativeConditionQuery)) state.QueryNativeCondition = null;
                if (ReferenceEquals(state.QueryLastIdleRequest, _lastIdleRequestQuery)) state.QueryLastIdleRequest = null;
                if (ReferenceEquals(state.QuerySitting, _sittingQuery)) state.QuerySitting = null;
                if (ReferenceEquals(state.CapturePackageAssignment, _packageAssignmentCapture)) state.CapturePackageAssignment = null;
            }
        }
        if (speaks && (retirementFailure is null || FalloutReferenceWorld.RoutineFault(retirementFailure)))
        {
            if (_aiWorld!.PutAway(Appearance.Reference!.Value, retirementFailure?.Message) is { } reason)
                GD.Print($"OPENNV_NATIVE_ROUTINE_ANEW actor={Appearance.Reference} reason={reason}");
        }
        else if (retirementFailure is not null)
            throw new InvalidOperationException("Creature source retirement could not retain its continuation.", retirementFailure);
    }

    internal void RestoreSourceBindings()
    {
        if (!IsInsideTree() || _sourceBindingsRetired || _aiState is not { } state ||
            state.QueryCurrentPackage is not null && !ReferenceEquals(state.QueryCurrentPackage, _currentPackageQuery)) return;
        state.QueryCurrentPackage ??= _currentPackageQuery;
        state.QueryLastIdleRequest ??= _lastIdleRequestQuery;
        state.QueryNativeCondition ??= _nativeConditionQuery;
        state.QuerySitting ??= _sittingQuery;
        state.CapturePackageAssignment ??= _packageAssignmentCapture;
        state.CanCaptureSandboxMarker ??= _markerReady;
        state.CaptureSandboxMarker ??= _markerCapture;
        state.RetireMarkerApproach ??= _markerRelocation;
        RebindSandboxAdmissionCapture();
        state.CanCapturePendingSandboxStart ??= _pendingSandboxReady;
        state.CapturePendingSandboxStart ??= _pendingSandboxCapture;
        Combat?.RestoreSourceBindings();
    }

    private Func<FalloutFormKey, FalloutFormKey, double>? _aiItemCount;

    internal float PackageCondition(FalloutCondition condition) =>
        SharedConditions.Evaluate(condition, new(Appearance?.Reference,
            LinkedReference: _aiWorld is null ? null : _aiWorld.GetLinkedRef));

    private float EvaluateNativeCondition(FalloutConditionQuery condition) => condition.Kind switch
    {
        Function.GetArmorRating => (Combat ?? throw new NotSupportedException("Armor rating has no live equipment owner.")).ScriptArmorRating,
        Function.GetDetected => Combat?.Detects(condition.FormArgument1) == true ? 1 : 0,
        Function.IsSwimming => Activity.Swimming ? 1 : 0,
        Function.GetForceHitReaction => Activity.ForceHitReaction ? 1 : 0,
        Function.GetDialogueEmotion => !_dialogueRequested &&
            !(_aiWorld ?? throw new NotSupportedException("Dialogue emotion has no speech process owner.")).IsTalking(
                _aiState?.Reference ?? throw new NotSupportedException("Dialogue emotion has no placed actor."))
            ? -1 : throw new NotSupportedException("Active creature dialogue emotion requires its response-validity process owner."),
        Function.GetCurrentAIProcedure => Combat?.ScriptCombatProcedure ?? Combat?.ScriptEatProcedure ??
            (_findFoodPackage is not null ? CurrentFindFoodProcedure : (int?)null) ??
            (_creatureEatPackage is not null ? _creatureEatProgress?.Creature?.Arrived == true ? 10 : 0 : (int?)null) ??
            (_sandboxPackage is not null ? Combat?.ScriptSandboxProcedure ?? FalloutSandboxProcedure.Read(0, null) :
                _followPackage is { } follower ? (int)(follower.Accompany ? Procedure.Accompany : Procedure.Follow) :
                _guardPackage is not null ? (int)Procedure.Guard :
                _travelPackage is not null ? CurrentTravelProcedure :
                _aiPackage is not null && _packageEvents?.Done == true ? (int)Procedure.Done : 0),
        Function.IsMoving => Combat?.PackageMoving == true ? 1 : 0,
        Function.GetAttacked => Activity.Attacked ? 1 : 0,
        Function.GetPlantedExplosive => Activity.PlantedExplosive ? 1 : 0,
        Function.GetHitLocation => (Combat ?? throw new NotSupportedException("Hit-location query has no actor process owner.")).CurrentHitLocation,
        Function.GetAlerted => Activity.Alerted ? 1 : 0,
        Function.IsWeaponOut => Activity.WeaponDrawn ? 1 : 0,
        Function.GetKnockedState => (_aiWorld ?? throw new NotSupportedException("Knockdown query has no reference world."))
            .GetKnockedState(Appearance?.Reference ?? throw new NotSupportedException("Knockdown query has no placed actor.")),
        Function.GetCurrentAIPackage => Combat?.ScriptCombatPackage ??
            FalloutPackageData.CurrentAiPackageCode(_aiPackage is null ? null : FalloutPackageData.Read(_aiPackage).Procedure),
        Function.GetEquipped => (Combat ?? throw new NotSupportedException("Creature equipment has no live owner.")).PackageIsEquipped(condition.FormArgument1) ? 1 : 0,
        Function.IsWeaponInList => (Combat ?? throw new NotSupportedException("Creature equipment has no live owner."))
            .PackageWeaponInList(_aiRecords ?? throw new NotSupportedException("Weapon list has no source owner."), condition.FormArgument1) ? 1 : 0,
        Function.IsSneaking => Activity.Sneaking || Appearance.Reference is { } self && _aiWorld?.ForcedSneak(self) == true ? 1 : 0,
        Function.IsRunning => Activity.Running ? 1 : 0,
        _ => throw new NotSupportedException($"Creature condition {condition.Owner.FormKey}/{condition.Function} has no native owner."),
    };
    private int PackageSitting(FalloutFormKey subject)
    {
        var records = _aiRecords ?? throw new NotSupportedException("Creature sitting query has no source owner.");
        return records.RuntimeFormId(subject) == 0x14
            ? (Combat?.PackagePlayer ?? throw new NotSupportedException("Creature player sitting query has no native furniture owner.")).SittingState
            : (_aiWorld ?? throw new NotSupportedException("Creature sitting query has no shared reference world.")).GetSitting(subject);
    }

    private bool IsFirstResidentProcedureAdmission(FalloutPluginRecord record)
    {
        var incoming = _incomingResidentProcedure;
        return incoming is not null && incoming.Reference == Appearance.Reference && incoming.Assignment == _aiState!.PackageAssignment &&
            incoming.Assignment.Package == record.FormKey && _packageEvents!.Active?.Form == record.FormKey &&
            !_packageEvents.Done && _packageEvents.Revision == incoming.Revision &&
            _packageEvents.LastEvent == "POBA" && _packageEvents.LastPackage == record.FormKey;
    }

    private void SelectPackage(bool forced)
    {
        var previousFailure = _failedPackage;
        _failedPackage = null;
        var retained = !_initialPackageSelected ? _aiState!.PackageMotion : null;
        var assignedMotion = retained is not null && _aiState!.PackageAssignment?.Package == retained.Package &&
            _aiState.DeferredPackageContinuation?.RetainedAssignment is null;
        var restoreTravel = assignedMotion && retained!.Travel is not null;
        var restoreGuard = assignedMotion && retained!.Guard is not null;
        var restoreEat = assignedMotion && retained!.EatPackage?.Creature is not null;
        var restoreFindFood = assignedMotion && retained!.FindFood is not null;
        var restoreSandbox = assignedMotion && (retained!.Wander is not null || retained.Sandbox is not null);
        var restoreAccompany = assignedMotion && retained!.AccompanyPortal is not null;
        var retainedSource = assignedMotion ? _aiRecords!.GetEffective(retained!.Package) : null;
        var restoreFollow = retainedSource is not null && _aiState!.PackageAssignment is { Done: false } &&
            FalloutPackageData.Read(retainedSource).Procedure is 1 or 7;
        if (restoreFollow) FalloutFollowContinuation.ValidateMotion(retainedSource!, retained!);
        // A retired package may retain its last physical pose. That motion is
        // not an active assignment and must not restart its procedure on load.
        var restorePatrol = assignedMotion && retained!.Patrol is not null;
        var deferred = !_initialPackageSelected && _aiState!.DeferredPackageContinuation?.RetainedAssignment is not null
            ? _aiState.DeferredPackageContinuation : null;
        var selected = deferred is not null ? _aiRecords!.GetEffective(deferred.Assignment.Package) :
            restoreTravel || restoreGuard || restoreAccompany || restoreFollow || restorePatrol || restoreSandbox || restoreEat || restoreFindFood ? _aiRecords!.GetEffective(retained!.Package) :
            _aiWorld!.HandedPackage(Appearance.Reference!.Value, _packageEvents?.Active?.Form, _packageEvents?.Done == true) ??
            FalloutAiPackages.Select(_aiRecords!, Appearance.Creature, PackageCondition, _aiState!.Templates, _aiClock,
                evaluateRunOn: true,
                eligible: package => _aiWorld!.PackageEligible(Appearance.Reference!.Value, package, _aiClock,
                    _aiPackage?.FormKey, _packageEvents?.Done == true));
        if (_creatureEatPackage is { } activeEat && selected?.FormKey != activeEat.Form)
        {
            if (!activeEat.TimedMustCompleteExpired(_aiPackage!, CreatureEatHour(), _creatureEatProgress!.Creature!.StartedHour)) return;
            if (EatIdleActive)
            {
                _creatureEatRetiring = true;
                _evaluateRequested = true;
                return;
            }
        }
        if (_aiError is not null && selected is not null && previousFailure == selected.FormKey)
        {
            _failedPackage = previousFailure;
            return;
        }
        // Explicit EVP still forces a fresh source selection, as it does for NPCs.
        if (_aiError is null && !forced && selected?.FormKey != _aiPackage?.FormKey && StaysWhilePlayerIsNear) return;
        _aiError = null;
        if (_aiPackage?.FormKey == selected?.FormKey && !(selected is not null && _followPackage is null && FalloutPackageData.Read(selected).Procedure is 1 or 7))
        {
            if (_patrol is { } route && _patrolProgress?.Complete == true && _packageEvents?.Done == true)
            {
                _patrolProgress = route.Start(_ => 0);
                Combat!.SetPatrolProgress(_patrolProgress);
                _packageEvents.Change(null);
                _packageEvents.Change(FalloutScriptPackage.Read(selected!));
            }
            return;
        }
        if (_markerTarget is not null)
        {
            if (MarkerIdleActive)
            {
                _evaluateRequested = true;
                return;
            }
            ReleaseCreatureMarker();
        }
        _aiState!.PendingSandboxStart = null;
        _failedPackage = selected?.FormKey;
        var source = selected is null ? null : FalloutScriptPackage.Read(selected);
        FalloutFollowPackage? follow = null;
        FalloutDialoguePackage? dialogue = null;
        FalloutEatPackage? eat = null;
        FalloutFindFoodPackage? findFood = null;
        FalloutTravelPackage? travel = null;
        FalloutGuardPackage? guard = null;
        FalloutSandboxPackage? sandbox = null;
        FalloutPatrolRoute? patrol = null;
        if (source is not null && !FalloutPackageEnding.EndedUnseen(_aiRecords!, _aiWorld!, _aiState!, selected!, _packageEvents))
        {
            if (source.Procedure == 0 && FalloutFindFoodPackage.Qualifies(selected!)) findFood = FalloutFindFoodPackage.Read(selected!);
            else if (source.Procedure == 1) follow = FalloutFollowContinuation.ReadResident(selected!).ResolveTarget(() => _aiWorld!.GetLinkedRef(Appearance.Reference!.Value),
                kind => _aiWorld!.PackagePlace(Appearance.Reference!.Value, 4, kind));
            else if (source.Procedure == 7)
            {
                follow = FalloutFollowContinuation.ReadResident(selected!).ResolveTarget(() => _aiWorld!.GetLinkedRef(Appearance.Reference!.Value),
                kind => _aiWorld!.PackagePlace(Appearance.Reference!.Value, 4, kind));
            }
            else if (source.Procedure == 3 && FalloutEatPackage.CreatureEats(selected!)) eat = FalloutEatPackage.Read(selected!, creature: true);
            else if (FalloutTravelPackage.Carries(source.Procedure, creature: true)) travel = FalloutTravelPackage.Read(selected!);
            else if (source.Procedure == 14) guard = FalloutGuardPackage.Read(selected!);
            else if (source.Sandboxes)
            {
                sandbox = FalloutSandboxPackage.Read(selected!);
            }
            else if (source.Procedure == 13) patrol = ReadPatrol(selected!);
            else if (source.Procedure == 15)
            {
                dialogue = FalloutDialoguePackage.Read(selected!);
                if (source.LocationType is not null || selected!.ReadSubrecords().Any(field => field.Signature == "PLD2"))
                    FalloutPackageParts.Report(source.Form, "where a creature waits or is met to talk");
            }
            else throw new NotSupportedException($"Creature package {source.Form} procedure {source.Procedure} is unbound.");
        }
        if (follow?.Target == Appearance.Reference!.Value) follow = null;
        if (follow is not null) NativeActorFollowTarget.ValidateReference(_aiRecords!, follow.Target);
        else if (source?.Procedure is 1 or 7) FalloutPackageParts.Report(source.Form, "following somebody who is not there");
        var restoredDialogue = assignedMotion && dialogue?.Type == 1 && retained is { DialogueCompleted: true } motion && motion.Package == source!.Form;
        if (findFood is not null) BeginFindFood(selected!, findFood, restoreFindFood);
        else
        {
            _findFoodPackage = null;
            _findFoodProgress = null;
        }
        if (eat is not null) BeginCreatureEat(selected!, eat, restoreEat);
        else
        {
            _creatureEatPackage = null;
            _creatureEatProgress = null;
            _creatureEatRetiring = false;
        }
        if (travel is not null) BeginTravel(selected!, restoreTravel);
        else
        {
            _travelPackage = null;
            _travelProgress = null;
            _travelDestination = null;
        }
        if (guard is not null)
        {
            var progress = restoreGuard ? retained!.Guard! : guard.Start(_aiRecords!, _aiWorld!, Appearance.Reference!.Value);
            guard.Validate(_aiRecords!, _aiWorld!, Appearance.Reference!.Value, progress);
            if (progress.Cell != _aiWorld!.Placement(Appearance.Reference!.Value).Cell)
                throw new NotSupportedException("Guard requires its other-cell route owner.");
            _guardPackage = guard;
            _guardProgress = progress;
            _aiState!.ProcedureCaptureBlocker = restoreGuard ? null : FalloutScriptPackage.NotSetOutBlocker;
        }
        else
        {
            _guardPackage = null;
            _guardProgress = null;
        }
        _sandboxPackage = sandbox;
        _sandboxWander = sandbox is not null && restoreSandbox ? retained!.Wander : null;
        if (sandbox?.LocationType == 2)
        {
            var actor = Appearance.Reference!.Value;
            if (restoreSandbox)
                _ = _aiWorld!.ActorPackageStartLocation(actor) ??
                    throw new InvalidDataException("Restored current-location Sandbox has no actor start location.");
            else
            {
                if (!IsInsideTree()) throw new NotSupportedException("Current-location Sandbox needs its live native start pose.");
                _aiWorld!.CaptureActorPackageStartLocation(actor, Skeleton.UnitsToMetres);
            }
        }
        if (_sandboxWander is not null) _aiWorld!.ValidatePackageWander(Appearance.Reference!.Value, _sandboxWander);
        if (patrol is not null) BeginPatrol(patrol, restorePatrol);
        else
        {
            _patrol = null;
            _patrolProgress = null;
            _patrolDestination = null;
        }
        _incomingResidentProcedure = null;
        _initialPackageSelected = true;
        if (restoreTravel || restoreGuard || restoreAccompany || restoreFollow || restorePatrol || restoreSandbox || restoreEat || restoreFindFood || restoredDialogue)
            _packageEvents!.Restore(source!, restoreFollow ? _aiState!.PackageAssignment!.Done :
                restorePatrol ? _aiState!.PackageAssignment?.Done == true :
                restoreFindFood ? _findFoodProgress!.Phase == FalloutFindFoodPhase.Done :
                restoreGuard || restoreAccompany || restoreSandbox || restoreEat ? false : restoreTravel ? _travelProgress!.Complete && (_travelPackage!.EndsOnArrival || _aiState!.PackageAssignment!.Done) : true);
        else _packageEvents!.Change(source);
        ClearFollowCaptureBlocker();
        _actorPackagePortal?.Retire();
        _aiPackage = selected;
        _followPackage = follow;
        _dialoguePackage = dialogue;
        _dialogueRequested = restoredDialogue;
        _actorPackagePortal = null;
        _accompanyPlaybackWait = null;
        if (travel is null && guard is null && patrol is null)
            _aiState!.ProcedureCaptureBlocker = dialogue is not null && !restoredDialogue ? DialogueCaptureBlocker : null;
        if (eat is not null && !restoreEat) _aiState!.ProcedureCaptureBlocker = CreatureEatCaptureBlocker;
        if (findFood is not null && !restoreFindFood) _aiState!.ProcedureCaptureBlocker = FindFoodCaptureBlocker;
        if (follow is not null && !restoreFollow)
        {
            _followOwnedBlocker = FollowCaptureBlocker;
            _aiState!.ProcedureCaptureBlocker = _followOwnedBlocker;
        }
        if (sandbox is not null && !restoreSandbox)
            _aiState!.ProcedureCaptureBlocker = FalloutSandboxPackage.CaptureBlockerPrefix + "awaiting first native movement observation.";
        if (deferred is null && !restoredDialogue && _aiState!.PackageMotion is { DialogueCompleted: true } previousMotion)
            _aiState.PackageMotion = previousMotion with { DialogueCompleted = false };
        if (deferred is not null && _aiState!.ProcedureCaptureBlocker is null)
            _aiState.ProcedureCaptureBlocker = FalloutUnloadedActorPackages.ContinuationBlocker;
        if (restoreTravel || restoreEat || restoreFindFood) _evaluateRequested = true;
        _failedPackage = null;
        GD.Print($"OPENNV_CREATURE_PACKAGE reference={Appearance.Reference} package={source?.Form} procedure={source?.Procedure}");
    }

    private void RefuseFollowWait(string reason)
    {
        _waitingForTarget = _followPackage!.Target;
        _followOwnedBlocker = $"Follow has no qualified current waiting-motion continuation: {reason}.";
        _aiState!.ProcedureCaptureBlocker = _followOwnedBlocker;
    }

    private void ClearFollowCaptureBlocker()
    {
        if (_followOwnedBlocker is { } owned && _aiState!.ProcedureCaptureBlocker == owned)
            _aiState.ProcedureCaptureBlocker = null;
        _followOwnedBlocker = null;
    }

    internal Func<FalloutFormKey, Node3D?>? ResolvePackageTarget { get; set; }

    private Node3D? TargetNode(FalloutFormKey target)
    {
        if (target == _aiRecords!.RuntimeFormKey(0x14))
            return Combat!.PackagePlayer is { CollisionResident: true } player ? player : null;
        if (_aiRecords.GetEffective(target).Signature is not ("ACHR" or "ACRE"))
            throw new NotSupportedException($"Package target {target} has no actor target owner.");
        if (!_aiWorld!.IsEnabled(target)) return null;
        if (ResolvePackageTarget is { } resolve) return resolve(target);
        var node = GetParent()?.GetChildren().OfType<Node3D>().SingleOrDefault(node =>
            node is RuntimeNativeCreature creature && creature.Appearance.Reference == target ||
            node is RuntimeNativeNpc npc && npc.Appearance.Reference == target);
        return node;
    }

    private double _unhurried;

    public override void _PhysicsProcess(double delta)
    {
        if (!NativeActorPace.Due(this, Combat, ref _unhurried, ref delta)) return;
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.CreaturePackages);
        Combat?.StopPackageMotion();
        _waitingForTarget = null;
        if (_markerTarget is not null && Combat?.Dead == true) ReleaseCreatureMarker();
        if (ScriptIdleActive && !AmbientIdleActive && !EatIdleActive && !MarkerIdleActive)
        {
            if (_patrolProgress is { Arrived: true }) _patrolIdleSeconds += delta;
            ObserveScriptIdleInterruption();
            return;
        }
        if (SandboxMotionError is not null) return;
        if (SandboxAdmissionError is not null || HasDetachedSandboxAdmission || HasDetachedPendingSandboxStart) return;
        if (_aiRecords is null || Combat is null || Combat.OwnsPose ||
            !Combat.PackageMovementReady || _conversationTarget is not null) return;
        if (_aiState?.ScriptError is { } scriptError)
        {
            _aiError = scriptError;
            return;
        }
        var selecting = false;
        try
        {
            _packageClock -= delta;
            var scheduleTime = _aiClock?.ScheduleTime();
            if (scheduleTime is { } moment) scheduleTime = moment with { Hour = MathF.Floor(moment.Hour) };
            // FNV Patrol retains its procedure until completion or an explicit
            // EVP request. An arrival result changing a quest variable must not
            // consume the marker's remaining wait/heading through polling.
            var patrolHolding = _content.Game == RuntimeLiveContentSource.FalloutNewVegasGame &&
                _patrol is not null && _patrolProgress?.Complete != true && !_evaluateRequested;
            if (!_packageSelectionAttempted || !PackageEndIdlePending && !(_travelPackage?.MustReach == true && _travelProgress?.Complete == false) &&
                !patrolHolding &&
                (_evaluateRequested || _packageClock <= 0 || _aiWorld!.ScriptPackageDone(Appearance.Reference!.Value, _packageEvents?.Active?.Form, _packageEvents?.Done == true) || scheduleTime != _aiScheduleTime || _aiQuestRevision != _aiQuests!.ProgressRevision))
            {
                var forced = _evaluateRequested;
                _evaluateRequested = false;
                _packageClock = 10;
                _aiScheduleTime = scheduleTime;
                _aiQuestRevision = _aiQuests!.ProgressRevision;
                // A failed first selection still used this evaluation window.
                // Keep cold continuation separate: it is consumed only after
                // a successful selection. Explicit requests and changed inputs
                // may retry immediately; an unchanged failure waits for polling.
                _packageSelectionAttempted = true;
                ++_packageSelectionAttempts;
                selecting = true;
                using (OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.CreaturePackageSelection))
                    SelectPackage(forced);
                selecting = false;
            }
            if (_aiError is not null || _evaluateRequested || Combat.OwnsPose) return;
            if (_findFoodPackage is not null) AdvanceFindFood(delta);
            else if (_creatureEatPackage is not null) AdvanceCreatureEat(delta);
            else if (_travelPackage is not null)
            {
                using var scope = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.CreatureTravel);
                AdvanceTravel(delta);
            }
            else if (_sandboxPackage is { } sandbox)
            {
                using var scope = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.CreatureSandbox);
                _sandboxWander = Combat.AdvanceSandboxWander(_aiPackage!, sandbox, _sandboxWander, delta, this);
                if (_aiState!.ProcedureCaptureBlocker != FalloutActorPendingSandboxStart.CaptureBlocker)
                    _aiState.PendingSandboxStart = null;
            }
            else if (_patrol is not null)
            {
                using var scope = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.CreaturePatrol);
                AdvancePatrol(delta);
            }
            else if (_guardPackage is { } guard)
                _guardProgress = Combat.AdvanceGuard(_aiPackage!, guard, _guardProgress!, delta);
            else if (_followPackage is { } follow)
            {
                if (_aiWorld!.ToldToWait(Appearance.Reference!.Value, follow.Form))
                {
                    Combat.StopPackageMotion();
                    return;
                }
                if (!_aiWorld.IsEnabled(follow.Target))
                {
                    RefuseFollowWait("waiting-for-enabled-target");
                    return;
                }
                if (follow.Target == _aiRecords.RuntimeFormKey(0x14) && Combat.PackagePlayerCell is null)
                {
                    RefuseFollowWait("waiting-for-player-cell-owner");
                    return;
                }
                if (AdvanceAccompanyPortal(follow, delta))
                {
                    ClearFollowCaptureBlocker();
                    return;
                }
                var target = NativeActorFollowTarget.Node(_aiRecords!, _aiWorld!, Combat, follow.Target, ResolvePackageTarget);
                var plan = target is null ? NativeActorFollowTarget.RetainedPlan(_aiWorld!, follow, this, Skeleton.UnitsToMetres) :
                    NativeActorFollowTarget.Plan(follow, GlobalPosition, target, Skeleton.UnitsToMetres);
                if (target is null && plan is null)
                {
                    RefuseFollowWait("waiting-for-qualified-target-process");
                    return;
                }
                if (plan is not { } wanted)
                {
                    RefuseFollowWait("waiting-for-leader-destination");
                    return;
                }
                var movement = NativeActorFollowTarget.Next(_followGap, GlobalPosition, wanted, follow, Skeleton.UnitsToMetres, delta);
                Combat.AdvancePackageMotion(_aiPackage!, movement.Destination, movement.Distance,
                    movement.Running, delta, requireArrivalHeight: true, sneaking: StealthyWithPlayer);
                ClearFollowCaptureBlocker();
            }
            else if (_dialoguePackage is { } dialogue && !_dialogueRequested)
            {
                var targetNode = TargetNode(dialogue.Target);
                if (targetNode is null)
                {
                    _waitingForTarget = dialogue.Target;
                    return;
                }
                var target = targetNode.GlobalPosition;
                var distance = dialogue.ActivationDistance * Skeleton.UnitsToMetres;
                Combat.AdvancePackageMotion(_aiPackage!, target, distance, dialogue.Running, delta, dialogue.WeaponDrawn, requireArrivalHeight: true);
                if (GlobalPosition.DistanceTo(target) <= distance && IsOnFloor() && Combat.PackagePlayer?.ModalInput != true)
                {
                    _dialogueRequested = true;
                    var begun = (BeginPackageDialogue ?? throw new NotSupportedException("Creature dialogue has no conversation owner."))
                        (dialogue, () =>
                        {
                            if (!IsInstanceValid(this) || !IsInsideTree() || !ReferenceEquals(_dialoguePackage, dialogue)) return;
                            if (dialogue.Type == 1) Combat.CompleteDialoguePackage();
                            _packageEvents!.Complete();
                            _evaluateRequested = true;
                            if (ReferenceEquals(_dialoguePackage, dialogue) && _packageEvents.Done &&
                                _aiState!.ProcedureCaptureBlocker == DialogueCaptureBlocker)
                                _aiState.ProcedureCaptureBlocker = null;
                        });
                    if (!begun) _dialogueRequested = false;
                }
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or FileNotFoundException)
        {
            var changed = _aiError != error.Message;
            _aiError = error.Message;
            if (_guardPackage is not null) _guardProgress = Combat.PackageMotion?.Guard ?? _guardProgress;
            if (_findFoodPackage is not null) _aiState!.ProcedureCaptureBlocker = FindFoodFailureBlocker + error.Message;
            if (_sandboxPackage is not null)
            {
                _aiState!.PendingSandboxStart = null;
                _aiState!.ProcedureCaptureBlocker = FalloutSandboxPackage.CaptureBlockerPrefix + error.Message;
            }
            if (!selecting && _sandboxPackage is not null && error is FalloutSandboxMotionException stopped &&
                stopped.Package == _aiPackage?.FormKey)
                _sandboxMotionException = stopped;
            if (!selecting && _sandboxPackage is not null && error is FalloutSandboxAdmissionException admission &&
                admission.Package == _aiPackage?.FormKey && _sandboxWander is null && _aiState!.PackageMotion is null)
                _sandboxAdmissionFailure = admission;
            if (!selecting)
            {
                _failedPackage = _aiPackage?.FormKey;
                if (_followPackage is not null)
                {
                    _followOwnedBlocker = error.Message;
                    _aiState!.ProcedureCaptureBlocker = _followOwnedBlocker;
                }
            }
            if (changed) GD.PushError($"OPENNV_CREATURE_AI_DIVERGENCE reference={Appearance.Reference}: {_aiError}");
        }
    }
}
