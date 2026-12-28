using System.Numerics;

namespace OpenNV.Runtime.Gameplay.Bots;

internal sealed record BotObservation(string Scene, Vector3 Position, Vector3 Camera, Vector3 Forward,
    Vector3 Target, Vector3 Aim, string? AimedReference, bool Paused, bool MovementEnabled,
    bool LookingEnabled, bool Resident, string? Blocker, string InteractionState, bool TravelReady = false,
    BotDoorObservation? Door = null, long ProgressRevision = 0, string ActiveMenus = "", int ControlMask = 0,
    bool ModalInput = false, bool Loading = false, string? ExecutionFault = null, bool Defeated = false,
    BotCombatObservation? Combat = null, bool InteractionPending = false, bool SpeechActive = false,
    bool FurnitureActive = false, int FurniturePhase = 0, bool TargetHit = false, bool ClearShot = false,
    string? StandingFault = null);

internal sealed record BotDoorObservation(bool Open, bool Moving, bool Pending, string? Error = null);

internal sealed record BotNavigationRoute(IReadOnlyList<Vector3> Waypoints, Vector3 RequestedEndpoint,
    Vector3 ProjectedEndpoint, bool ReachesProjectedEndpoint, string? SourceIdentity = null, float ProjectionRadiusMeters = 0,
    string? RequiredDoor = null, BotNavigationRefinement? Refinement = null, Action<Vector3>? ObserveArrival = null,
    bool Searching = false);

internal sealed record BotNavigationRefinement(string Scope, Vector3 Target, float ArrivalRadiusMeters,
    string SourceSha256, BotNavigationProjection? Projection = null);

internal sealed record BotNavigationProjection(Vector3 Requested, Vector3 Selected, float Radius, Vector3 Accepted);
internal readonly record struct BotPlanningProgress(long Search, long Steps);

// Goals use source references. Travel may approach an authored exterior object
// before it streams in, but arrival still requires its live presentation.
// Navigation and scene queries stay with the engine; steering is reusable C#.
internal sealed partial class ReactiveReferenceBot
{
    internal static Action<string>? Log { get; set; }
    internal const float ControlWaitLimitSeconds = 30;
    private readonly Func<string, BotObservation> _observe;
    private readonly Func<Vector3, Vector3, float, BotNavigationRoute> _route;
    private readonly Func<Vector3, Vector3, Vector3, float, float, BotNavigationRoute?>? _approachRoute;
    private readonly Action? _cancelRoute;
    private readonly Func<BotPlanningProgress?>? _planningProgress;
    private readonly Action<SteeringIntent, bool> _input;
    private readonly ReactiveSteering _steering = new();
    private IReadOnlyList<Vector3>? _path;
    private BotNavigationRoute? _navigation;
    private BotObservation? _observation;
    private string? _reference, _goalReference, _scene, _interactionBefore;
    private long _progressRevisionBefore;
    private string _mode = "interact";
    private string _phaseField = "idle";
    private string _phase
    {
        get => _phaseField;
        set
        {
            if (_phaseField != value)
            {
                _phaseField = value;
                Log?.Invoke($"OPENNV_REFERENCE_BOT phase={_phaseField} ref={_reference} mode={_mode}");
            }
        }
    }
    private string? _error;
    private Vector3 _plannedTarget;
    private const float PassedEndRadius = .2f;
    private Vector3 _segmentStart;
    private Vector3? _motionPosition;
    private int _waypoint, _replans, _movingTargetReplans;
    private int _obstructionReplans, _endpointReplans, _progressWaypoint = -1;
    private float _elapsed, _stalled, _waiting, _endpointAiming, _distance = 1.5f, _approachDistance = 1.5f;
    private float _goalNoClosingSeconds, _bestGoalDistance;
    private BotPlanningProgress? _lastPlanningProgress;
    private float _planningIdleSeconds;
    private string? _goalProgressReference;
    private float _projectionRadius = 2, _arrivalRadius, _bestWaypointDistance, _segmentStartDistance;
    private float _motionlessSeconds;
    private float _controlWaitSeconds;
    private string? _controlWaitReason;
    private readonly record struct GameplayProgress(string Scene, long QuestRevision, string ActiveMenus, int ControlMask,
        bool MovementEnabled, bool LookingEnabled, bool ModalInput);
    private GameplayProgress? _progress;
    private sealed record RouteRequest(Vector3 Start, Vector3 Endpoint, Vector3 Target);
    private RouteRequest? _request;
    private string? _routeDoor, _resumeMode;
    private bool Shooting => _mode == "shoot";
    internal BotCampaignSkill CampaignSkill => new(_reference is not null, _phase, _error, _failureKind);
    /// <summary>What it is about, and what it waits for when it stands still.</summary>
    internal string Doing => _reference is null ? "" : _controlWaitReason is { } reason && _phase == "waiting-for-player-control" ? $"{_phase}: {reason}" : _phase;
    internal object State => new
    {
        phase = _phase,
        reference = _goalReference,
        active = _reference is not null,
        mode = _mode,
        routeDoor = _routeDoor,
        scene = _scene,
        elapsedSeconds = _elapsed,
        goalNoClosingSeconds = _goalNoClosingSeconds,
        waypoint = _waypoint,
        waypoints = _path?.Count ?? 0,
        replans = _replans,
        obstructionReplans = _obstructionReplans,
        endpointReplans = _endpointReplans,
        movingTargetReplans = _movingTargetReplans,
        stalledSeconds = _stalled,
        motionlessSeconds = _motionlessSeconds,
        controlWaitSeconds = _controlWaitSeconds,
        controlWaitLimitSeconds = ControlWaitLimitSeconds,
        controlWaitReason = _controlWaitReason,
        interactionPending = _observation?.InteractionPending ?? false,
        progress = _progress,
        requestedDistanceMeters = _distance,
        approachDistanceMeters = _approachDistance,
        targetDistanceMeters = _observation is { } observed ? Vector3.Distance(observed.Position, observed.Target) : (float?)null,
        targetFlatDistanceMeters = _observation is { } flat ? FlatDistance(flat.Position, flat.Target) : (float?)null,
        navigation = _navigation is { } navigation ? new
        {
            navigation.SourceIdentity,
            requestedEndpoint = Coordinates(navigation.RequestedEndpoint),
            projectedEndpoint = Coordinates(navigation.ProjectedEndpoint),
            segmentEndpoint = Coordinates(navigation.Waypoints[^1]),
            navigation.ReachesProjectedEndpoint,
            navigation.ProjectionRadiusMeters,
            refinement = navigation.Refinement is { } refinement ? new
            {
                refinement.Scope,
                target = Coordinates(refinement.Target),
                refinement.ArrivalRadiusMeters,
                refinement.SourceSha256,
                projection = refinement.Projection is { } projection ? new
                {
                    requested = Coordinates(projection.Requested),
                    selected = Coordinates(projection.Selected),
                    projection.Radius,
                    accepted = Coordinates(projection.Accepted)
                } : null
            } : null,
            projectionDistanceMeters = Vector3.Distance(navigation.RequestedEndpoint, navigation.ProjectedEndpoint),
            projectedEndpointDistanceMeters = _observation is { } current ? Vector3.Distance(current.Position, navigation.ProjectedEndpoint) : (float?)null,
            segmentEndpointDistanceMeters = _observation is { } position ? FlatDistance(position.Position, navigation.Waypoints[^1]) : (float?)null,
            segmentStartDistanceMeters = _segmentStartDistance,
            segmentMovementMeters = _observation is { } moved ? Vector3.Distance(_segmentStart, moved.Position) : (float?)null,
            segmentArrivalRadiusMeters = _arrivalRadius,
            plannedTarget = Coordinates(_plannedTarget),
            targetMovementMeters = _observation is { } target ? Vector3.Distance(target.Target, _plannedTarget) : (float?)null
        } : null,
        error = _error,
        failureKind = _failureKind,
        combatTakeover = _combatTakeover,
        pauseAfter = _pauseAfter,
        minimumCombatHitPoints = _minimumCombatHitPoints,
        maximumCombatSimulationSeconds = _maximumCombatSimulationSeconds,
        combatSimulationSeconds = _combatSimulationSeconds,
        combatPhysicsSample = _combatPhysicsSample,
        combatPolicyStop = _combatPolicyStop,
        combat = _combat?.State,
        combatObservation = _combatObservation?.State,
        skills = _combatSkills.State,
        coverage = "ordinary source-reference navigation/activation and bounded receipt-verified single-ray combat; campaign curriculum, other weapon families and retail tactics unbound"
    };

    internal ReactiveReferenceBot(Func<string, BotObservation> observe,
        Func<Vector3, Vector3, float, BotNavigationRoute> route, Action<SteeringIntent, bool> input,
        Func<Vector3, Vector3, Vector3, float, float, BotNavigationRoute?>? approachRoute = null, Action? cancelRoute = null,
        VerifiedBotSkillLibrary? skills = null, Action? persistSkills = null, Func<BotPlanningProgress?>? planningProgress = null)
    {
        _observe = observe;
        _route = route;
        _input = input;
        _approachRoute = approachRoute;
        _cancelRoute = cancelRoute;
        _combatSkills = skills ?? new();
        _persistSkills = persistSkills;
        _planningProgress = planningProgress;
    }

    internal void Start(string? reference, string mode, float distance, bool combatTakeover = true, bool pauseAfter = true,
        float? minimumCombatHitPoints = null, float? maximumCombatSimulationSeconds = null)
    {
        ValidateCombatLimits(mode, minimumCombatHitPoints, maximumCombatSimulationSeconds);
        if ((mode != "combat" && string.IsNullOrWhiteSpace(reference)) || mode is not ("interact" or "approach" or "follow" or "travel" or "combat" or "shoot") ||
            !float.IsFinite(distance) || distance is < .5f or > 20)
            throw new ArgumentException("Bot goal requires interact/approach/follow/travel/shoot with a source reference, or combat with an optional source threat; distance is 0.5-20 metres.");
        Stop();
        _goalReference = string.IsNullOrWhiteSpace(reference) ? null : reference;
        _reference = _goalReference ?? CombatObservationIdentity;
        _mode = mode;
        _distance = _approachDistance = distance;
        _phase = "observing";
        _combat = null;
        _combatFeedbackPublished = false;
        _combatCount = 0;
        _combatRetryPosition = null;
        _phaseBeforeCombat = null;
        _combatTakeover = combatTakeover;
        _pauseAfter = pauseAfter;
        _combatObservation = null;
        _failureKind = null;
        _minimumCombatHitPoints = minimumCombatHitPoints;
        _maximumCombatSimulationSeconds = maximumCombatSimulationSeconds;
        _combatSimulationSeconds = 0;
        _combatPolicySample = _combatPhysicsSample = -1;
        _combatPolicyStop = null;
        _combatSessionBinding = null;
        _combatSessionScene = null;
        _terminalInputReleased = false;
        _elapsed = _stalled = _waiting = _endpointAiming = 0;
        _goalNoClosingSeconds = 0;
        _bestGoalDistance = float.PositiveInfinity;
        _goalProgressReference = null;
        _lastPlanningProgress = null;
        _planningIdleSeconds = 0;
        _replans = _obstructionReplans = _endpointReplans = _movingTargetReplans = 0;
        _error = null;
        _navigation = null;
        _observation = null;
        _projectionRadius = 2;
        _progressWaypoint = -1;
        _motionPosition = null;
        _motionlessSeconds = 0;
        _controlWaitSeconds = 0;
        _controlWaitReason = null;
        _progress = null;
        _progressRevisionBefore = 0;
    }

    internal void Stop(bool pauseAfter = false)
    {
        if (pauseAfter)
        {
            try { _combatObservation = _observe(CombatObservationIdentity).Combat; }
            catch (Exception error) when (error is InvalidOperationException or IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException or KeyNotFoundException or System.Text.Json.JsonException)
            {
                _combatObservation = null;
                _error = "Stop protection observation failed: " + error.Message;
            }
        }
        _combat?.Cancel("Ordinary bot input yielded or stopped.");
        try
        {
            if (_reference is not null || pauseAfter) ReleaseBotControls(pauseAfter);
        }
        finally
        {
            _routeDoor = _resumeMode = null;
            _reference = null;
            _path = null;
            _scene = null;
            _interactionBefore = null;
            _steering.Reset();
            _phase = "stopped";
            CancelRoute();
        }
        PublishCombatFeedback();
    }

    internal void Tick(float seconds)
    {
        if (_reference is null) return;
        try
        {
            if (!float.IsFinite(seconds) || seconds <= 0) throw new ArgumentException("Bot frame duration must be finite and positive.");
            var state = _observe(_mode == "combat" || _combat?.Active == true ? CombatObservationIdentity : _reference);
            _combatObservation = state.Combat;
            if (TickCombat(state, seconds)) return;
            if (state.ExecutionFault is { } fault) throw new InvalidOperationException("Gameplay execution stopped: " + fault);
            if (state.Defeated) throw new InvalidOperationException("Player died; load an earlier save to continue the ordinary goal.");
            if (!Finite(state.Position) || !Finite(state.Target)) throw new ArgumentException("Bot observation has a nonfinite position or target.");
            _observation = state;
            var progress = new GameplayProgress(state.Scene, state.ProgressRevision, state.ActiveMenus, state.ControlMask,
                state.MovementEnabled, state.LookingEnabled, state.ModalInput);
            if (_progress != progress || state.SpeechActive)
            {
                _progress = progress;
                _controlWaitSeconds = 0;
            }
            // A real interaction may open a paused menu. Observe its outcome
            // before suspending clocks, without treating a delivery as success.
            if (_phase == "awaiting-interaction" && (state.InteractionState != _interactionBefore || state.ProgressRevision != _progressRevisionBefore))
            {
                Complete("interaction-observed");
                return;
            }
            if (state.Paused || state.Loading)
            {
                CancelRoute();
                _path = null;
                _input(default, false);
                _steering.Reset();
                if (_phase is not ("awaiting-interaction" or "awaiting-route-door"))
                    _phase = state.Loading ? "loading" : "paused";
                _motionPosition = state.Position;
                _motionlessSeconds = 0;
                return;
            }
            _elapsed += seconds;
            var bound = _mode is "travel" or "follow" or "shoot" or "combat" ? 900 : 180;
            var planning = _phase == "planning" && _request is not null ? _planningProgress?.Invoke() : null;
            if (planning is { } current && current.Steps > 0 &&
                (_lastPlanningProgress is not { } previousSearch || current.Search != previousSearch.Search || current.Steps > previousSearch.Steps))
                _planningIdleSeconds = 0;
            else _planningIdleSeconds += seconds;
            _lastPlanningProgress = planning;
            // Query liveness describes scheduler work, not goal progress.
            // Keep observing it while the independent no-closing clock runs.
            var planningAdvancing = planning is not null && _planningIdleSeconds < 10;
            if (_mode is "interact" or "travel" or "approach")
            {
                if (_goalProgressReference != _reference)
                {
                    _goalProgressReference = _reference;
                    _bestGoalDistance = float.PositiveInfinity;
                    _goalNoClosingSeconds = 0;
                }
                var distance = Vector3.Distance(state.Position, state.Target);
                if (distance < _bestGoalDistance - .5f)
                {
                    _bestGoalDistance = distance;
                    _goalNoClosingSeconds = 0;
                }
                else _goalNoClosingSeconds += seconds;
            }
            else _goalNoClosingSeconds += seconds;
            if (_elapsed > bound && _goalNoClosingSeconds > bound)
                throw new InvalidOperationException($"Goal exceeded its execution bound without observed closing progress. Native planning advancing={planningAdvancing}.");
            if (_routeDoor is not null)
            {
                var door = state.Door ?? throw new InvalidOperationException("Route door lost its resident source motion owner.");
                if (door.Error is not null) throw new InvalidOperationException(door.Error);
                if (door.Open && !door.Moving && !door.Pending)
                {
                    _reference = _goalReference;
                    _mode = _resumeMode!;
                    _routeDoor = _resumeMode = null;
                    _approachDistance = _distance;
                    _projectionRadius = 2;
                    _endpointReplans = _obstructionReplans = 0;
                    Replan("replanning-after-door");
                    return;
                }
                if (_phase == "awaiting-route-door" || door.Moving || door.Pending)
                {
                    _input(default, false);
                    _waiting += seconds;
                    if (_waiting > 8) throw new InvalidOperationException("Ordinary route-door activation did not produce a settled open source door.");
                    return;
                }
            }
            if (_phase == "awaiting-interaction")
            {
                _input(default, false);
                Log?.Invoke($"OPENNV_DEBUG_AWAITING ref={_reference} waiting={_waiting:F2} statePR={state.ProgressRevision} beforePR={_progressRevisionBefore} stateIS={state.InteractionState} beforeIS={_interactionBefore} speechActive={state.SpeechActive} pending={state.InteractionPending}");
                if (state.InteractionState != _interactionBefore || state.ProgressRevision != _progressRevisionBefore)
                {
                    Complete("interaction-observed");
                    return;
                }
                // The exact activation-owned furniture reservation can still
                // be approaching its source entry marker. Keep the global goal
                // clock running, but do not time out this living owner as a
                // no-op. Losing the reservation starts a fresh response bound.
                if (state.InteractionPending || state.SpeechActive)
                {
                    _waiting = 0;
                    return;
                }
                _waiting += seconds;
                if (_waiting > 3) throw new InvalidOperationException("Activation had no observed gameplay response.");
                return;
            }
            if (state.FurnitureActive && _phase != "awaiting-interaction")
            {
                if (state.FurniturePhase == 3 && _phase != "exiting-furniture")
                {
                    CancelRoute();
                    _path = null;
                    _steering.Reset();
                    _input(default, true);
                    _phase = "exiting-furniture";
                    _waiting = 0;
                    return;
                }
                _input(default, false);
                if (state.SpeechActive) _waiting = 0;
                else _waiting += seconds;
                if (_waiting > 5) throw new InvalidOperationException("Player furniture exit did not finish within 5 seconds.");
                return;
            }
            if (_phase == "exiting-furniture")
            {
                _phase = "observing";
                _waiting = 0;
            }
            if (state.ModalInput || !state.MovementEnabled || !state.LookingEnabled ||
                !(state.Resident || _mode == "travel" && state.TravelReady))
            {
                CancelRoute();
                _path = null;
                _input(default, false);
                _steering.Reset();
                _controlWaitReason = state.ModalInput ? "modal input is held" : !state.MovementEnabled ? "source movement is disabled" :
                    !state.LookingEnabled ? "source looking is disabled" : "the source target or collision is not resident";
                _phase = "waiting-for-player-control";
                _controlWaitSeconds += seconds;
                if (_controlWaitSeconds > ControlWaitLimitSeconds)
                    throw new InvalidOperationException($"No quest, objective, menu, scene or control progress for {ControlWaitLimitSeconds} seconds while {_controlWaitReason}.");
                _motionPosition = state.Position;
                _motionlessSeconds = 0;
                return;
            }
            _controlWaitSeconds = 0;
            _controlWaitReason = null;
            if (_scene != state.Scene)
            {
                CancelRoute();
                _scene = state.Scene;
                _path = null;
                _stalled = _endpointAiming = 0;
                _projectionRadius = 2;
                _endpointReplans = 0;
            }

            // A thing to walk up to needs floor beside it; a thing to shoot at only needs to be hit.
            if (state.StandingFault is { } standing && !Shooting) throw new NotSupportedException(standing);
            var offset = state.Target - state.Position;
            offset.Y = 0;
            // Route waypoints have a 20 cm arrival radius. Use that same
            // tolerance at the requested standoff instead of stopping just
            // short and subsequently declaring the completed route blocked.
            var near = Vector3.Distance(state.Target, state.Position) <= _approachDistance +
                (_phase == "following-at-distance" ? .3f : Math.Min(.2f, _approachDistance * .25f)) ||
                Shooting && state.ClearShot;
            if (near && !state.Resident)
            {
                _input(default, false);
                _steering.Reset();
                _phase = "waiting-for-target-residency";
                _waiting += seconds;
                if (_waiting > 15) throw new InvalidOperationException("Destination reached but source reference presentation was not admitted.");
                return;
            }
            var aim = state.Aim;
            var move = !near;
            if (near && _request is not null) CancelRoute();
            // A live ordinary activation ray is authoritative even when a
            // reference origin or its projected standoff lies farther away.
            if (_mode == "interact" && state.AimedReference == _reference)
            {
                if (state.SpeechActive)
                {
                    WaitForSpeech();
                    return;
                }
                CancelRoute();
                _interactionBefore = state.InteractionState;
                _progressRevisionBefore = state.ProgressRevision;
                _phase = _routeDoor is null ? "awaiting-interaction" : "awaiting-route-door";
                _waiting = 0;
                _input(default, true);
                return;
            }
            if (_mode == "shoot")
            {
                if (state.TargetHit)
                {
                    Complete("target-already-hit");
                    return;
                }
                if (state.SpeechActive)
                {
                    WaitForSpeech();
                    return;
                }
            }
            if (move)
            {
                // Travel and interaction references can move too. Execute one
                // collision-checked segment before refreshing their target;
                // observed final arrival still checks the live reference below.
                var movingTarget = _mode is "approach" or "follow" or "shoot" or "travel" or "interact";
                if (_path is not null && !movingTarget && Vector3.Distance(state.Target, _plannedTarget) > .4f)
                {
                    CancelRoute();
                    _path = null;
                    _projectionRadius = 2;
                    _endpointReplans = 0;
                }
                if (_path is null)
                {
                    if (_request is { } pending && (Vector3.Distance(pending.Start, state.Position) > .2f ||
                        !movingTarget && Vector3.Distance(pending.Target, state.Target) > .4f)) CancelRoute();
                    if (_request is { } outlived && LeftBehind(outlived, state.Target))
                    {
                        CancelRoute();
                        _projectionRadius = 2;
                        _endpointReplans = 0;
                    }
                    _request ??= new(state.Position, state.Target - (offset.Length() > .001f ? Vector3.Normalize(offset) * _approachDistance : Vector3.Zero), state.Target);
                    var request = _request;
                    var destination = request.Endpoint;
                    var navigation = _approachRoute is not null
                        ? _approachRoute(request.Start, destination, request.Target, _projectionRadius, _approachDistance)
                        : _route(request.Start, destination, _projectionRadius);
                    // The door that is to be opened is no obstacle on the way to itself.
                    var doorIsTheGoal = navigation?.RequiredDoor is { } met && (_routeDoor is not null || met == _reference);
                    if (navigation is null || navigation.Searching && doorIsTheGoal)
                    {
                        _input(default, false);
                        _steering.Reset();
                        _phase = "planning";
                        _motionPosition = state.Position;
                        _motionlessSeconds = _stalled = 0;
                        return;
                    }
                    if (navigation.Waypoints.Count == 0) throw new InvalidOperationException("Navigation returned no route.");
                    if (!Finite(navigation.RequestedEndpoint) || !Finite(navigation.ProjectedEndpoint) || navigation.Waypoints.Any(point => !Finite(point)))
                        throw new InvalidOperationException("Navigation returned a nonfinite endpoint or waypoint.");
                    if (Vector3.Distance(navigation.RequestedEndpoint, destination) > .001f)
                        throw new InvalidOperationException("Navigation returned a route for another requested endpoint.");
                    CancelRoute();
                    if (navigation.RequiredDoor is { } requiredDoor)
                    {
                        if (doorIsTheGoal)
                            throw new InvalidOperationException("Route door has no executable ordinary activation approach.");
                        _routeDoor = requiredDoor;
                        _resumeMode = _mode;
                        _reference = requiredDoor;
                        _mode = "interact";
                        _approachDistance = 2;
                        _projectionRadius = 2;
                        _waiting = 0;
                        Replan("approaching-route-door");
                        return;
                    }
                    _navigation = navigation;
                    _path = navigation.Waypoints;
                    _plannedTarget = request.Target;
                    _waypoint = 0;
                    _replans++;
                    _segmentStart = state.Position;
                    _segmentStartDistance = FlatDistance(state.Position, _path[^1]);
                    // A short segment must close most of its own distance;
                    // a fixed 20 cm tolerance can consume it before any input.
                    _arrivalRadius = Math.Clamp(_segmentStartDistance * .25f, _mode == "follow" ? .2f : .02f, .2f);
                    _progressWaypoint = -1;
                    _endpointAiming = 0;
                }
                // A waypoint on another floor is not observed movement. Match
                // the native source-height admission used by route planning.
                while (_waypoint < _path.Count && Reached(state.Position, _path) &&
                    MathF.Abs(state.Position.Y - _path[_waypoint].Y) < .6f) _waypoint++;
                if (_waypoint == _path.Count)
                {
                    if (!_navigation!.ReachesProjectedEndpoint)
                    {
                        if (_segmentStartDistance <= _arrivalRadius)
                        {
                            ReplanObstruction("segment already inside its arrival radius without closing the route");
                            return;
                        }
                        // Only the next segment is capsule-verified. Replan
                        // from observed arrival before entering that corridor.
                        // An actual completed segment is progress; failures at
                        // earlier, different obstacles are not consecutive.
                        if (_segmentStartDistance - FlatDistance(state.Position, _path[^1]) > .1f)
                            _obstructionReplans = 0;
                        Replan("replanning-segment");
                        return;
                    }
                    if (Vector3.Distance(state.Target, _plannedTarget) > .01f)
                    {
                        // A reached standoff can become stale before the
                        // moving reference crosses the coarse replan threshold.
                        // Its new goal needs a new route, not tighter projection.
                        var closing = _segmentStartDistance - FlatDistance(state.Position, _path[^1]);
                        if (closing > .002f) _obstructionReplans = 0;
                        else if (FlatDistance(_navigation.RequestedEndpoint, _navigation.ProjectedEndpoint) > .2f)
                        {
                            // A live target may drift while the search projects
                            // its requested standoff back onto the player's
                            // current floor. Repeating the same broad projection
                            // cannot close that gap; retain the bounded endpoint
                            // refinement even though the target also moved.
                            _movingTargetReplans++;
                            ReplanEndpoint(false);
                            return;
                        }
                        else if (++_obstructionReplans > 3)
                            throw new InvalidOperationException("Moving target replans made no capsule closing progress.");
                        _movingTargetReplans++;
                        _endpointReplans = 0;
                        _projectionRadius = 2;
                        Replan("replanning-moving-target");
                        return;
                    }
                    _navigation.ObserveArrival?.Invoke(state.Position);
                    // A projected NAVM endpoint is not target-range arrival.
                    // Try the real interaction ray from this supported floor,
                    // then tighten source projection if it cannot reach.
                    move = false;
                    _endpointAiming += seconds;
                    if (_mode != "interact" || _endpointAiming > 3)
                    {
                        ReplanEndpoint(false);
                        return;
                    }
                }
                else
                {
                    aim = _path[_waypoint];
                    aim.Y = state.Camera.Y - .08f;
                }
            }
            else if (_mode == "interact")
            {
                if (!state.SpeechActive) _endpointAiming += seconds;
                if (_endpointAiming > 3)
                {
                    // Standoff is an initial aiming position, not proof that
                    // the ordinary ray reaches the object's real geometry.
                    ReplanEndpoint(true);
                    return;
                }
            }
            else if (_mode == "follow")
            {
                // Following at distance is an observed arrival. Resume from
                // the next live target position instead of an old route end.
                CancelRoute();
                _path = null;
                _projectionRadius = 2;
                _endpointReplans = _obstructionReplans = 0;
            }
            // Route waypoints and closing progress belong to the player root.
            // A third-person camera can be metres behind that root; steering
            // from it keeps driving past a reached waypoint or orbiting it.
            // Retain eye height for pitch and the actual view for target aim.
            var steeringOrigin = move ? new Vector3(state.Position.X, state.Camera.Y, state.Position.Z) : state.Camera;
            var intent = _steering.Step(steeringOrigin, state.Forward, aim, move, seconds);
            if (!move) intent = intent with { AimAt = state.Aim };
            if (intent.Forward)
            {
                var remaining = FlatDistance(state.Position, _path![_waypoint]);
                var closingTolerance = Math.Clamp(_arrivalRadius * .01f, .0005f, .002f);
                if (_progressWaypoint != _waypoint || remaining < _bestWaypointDistance - closingTolerance)
                {
                    _progressWaypoint = _waypoint;
                    _bestWaypointDistance = remaining;
                    _stalled = 0;
                }
                else _stalled += seconds;
                // Moving targets may invalidate waypoints more frequently than
                // the stall interval. Keep a motion observation across replans.
                if (_motionPosition is not { } previous || Vector3.Distance(previous, state.Position) > .001f)
                {
                    _motionPosition = state.Position;
                    _motionlessSeconds = 0;
                }
                else _motionlessSeconds += seconds;
            }
            else
            {
                _stalled = _motionlessSeconds = 0;
                _motionPosition = state.Position;
            }
            if (_stalled > .7f || _motionlessSeconds > .7f)
            {
                ReplanObstruction(state.Blocker ?? "no capsule closing progress");
                return;
            }
            if (_mode == "shoot")
            {
                if (_phase == "firing-at-target")
                {
                    _waiting += seconds;
                    if (state.TargetHit || state.ProgressRevision != _progressRevisionBefore)
                    {
                        Complete("target-shot");
                        return;
                    }
                    if (_waiting > 1.5f)
                    {
                        _phase = "aiming";
                        _waiting = 0;
                    }
                }
                if (move)
                {
                    _phase = "approaching";
                    _input(intent, false);
                    return;
                }
                CancelRoute();
                var weaponDrawn = state.Combat?.Weapon?.Drawn == true;
                if (!weaponDrawn)
                {
                    _waiting += seconds;
                    _phase = "drawing-weapon";
                    if (_waiting > .5f)
                    {
                        _waiting = 0;
                        _input(intent with { Combat = new BotCombatInput(Fire: true) }, false);
                    }
                    else _input(intent, false);
                    return;
                }
                if (state.Combat?.Weapon is { Loaded: 0, Reserve: > 0 })
                {
                    _waiting += seconds;
                    _phase = "reloading";
                    if (_waiting > 1.0f)
                    {
                        _waiting = 0;
                        _input(intent with { Combat = new BotCombatInput(Reload: true) }, false);
                    }
                    else _input(intent, false);
                    return;
                }
                var aimDirection = Vector3.Normalize(state.Aim - state.Camera);
                var alignment = Vector3.Dot(state.Forward, aimDirection);
                var aimed = state.AimedReference == _reference || alignment > 0.998f;
                if (aimed && _phase != "firing-at-target")
                {
                    _waiting += seconds;
                    _phase = "aiming";
                    if (_waiting > .3f)
                    {
                        _waiting = 0;
                        _progressRevisionBefore = state.ProgressRevision;
                        _phase = "firing-at-target";
                        _input(intent with { Combat = new BotCombatInput(Fire: true) }, false);
                        return;
                    }
                }
                _input(intent, false);
                return;
            }
            _phase = move ? "approaching" : !near ? "aiming-at-projected-endpoint" : _mode == "follow" ? "following-at-distance" : "aiming";
            if (near && _mode is "approach" or "travel") Complete("arrival-observed");
            else _input(intent, false);
        }
        catch (Exception error) when (error is InvalidOperationException or IOException or UnauthorizedAccessException or InvalidDataException or ArgumentException or NotSupportedException or KeyNotFoundException or System.Text.Json.JsonException)
        {
            Fail(error.Message, error.Message.StartsWith("Bot skill evidence persistence failed:", StringComparison.Ordinal) ? "evidence-store" :
                error is IOException or UnauthorizedAccessException ? "input-adapter" :
                error is NotSupportedException or InvalidDataException or KeyNotFoundException ||
                error.Message.StartsWith("Gameplay execution stopped:", StringComparison.Ordinal) ? "engine-owner" : "bot-policy");
        }
    }

    internal void Fail(string error, string kind = "bot-policy")
    {
        _error = error;
        _failureKind = kind;
        _combat?.Abort(kind, error);
        _reference = null;
        _path = null;
        _steering.Reset();
        _phase = "blocked";
        try { ReleaseTerminalInput(_pauseAfter && (_combat is not null || _mode == "combat")); }
        catch (Exception release) when (release is IOException or InvalidOperationException or NotSupportedException or System.Text.Json.JsonException)
        { _error += "; input release failed (device lease expires): " + release.Message; }
        try { PublishCombatFeedback(); }
        catch (Exception persistence) when (persistence is IOException or UnauthorizedAccessException or InvalidOperationException or InvalidDataException or System.Text.Json.JsonException)
        { _error += "; skill evidence persistence failed: " + persistence.Message; }
        try { CancelRoute(); }
        catch (Exception cancellation) when (cancellation is IOException or InvalidOperationException or NotSupportedException or ArgumentException)
        { _error += "; route cancellation failed: " + cancellation.Message; }
    }

    private void CancelRoute()
    {
        _request = null;
        _cancelRoute?.Invoke();
    }
    private void Complete(string phase)
    {
        CancelRoute();
        ReleaseTerminalInput(_pauseAfter);
        _reference = null;
        _path = null;
        _steering.Reset();
        _phase = phase;
    }
    private void WaitForSpeech()
    {
        CancelRoute();
        _input(default, false);
        _steering.Reset();
        _stalled = 0;
        _phase = "waiting-for-speech";
    }
    private void Replan(string phase)
    {
        CancelRoute();
        _path = null;
        _input(default, false);
        _steering.Reset();
        _stalled = _endpointAiming = 0;
        _phase = phase;
    }
    private void ReplanEndpoint(bool closer)
    {
        if (++_endpointReplans > 3)
            throw new InvalidOperationException("Navigation endpoint cannot reach the requested target after bounded closing replans.");
        if (closer) _approachDistance *= .5f;
        // Only the room sideways shrinks. The floor may lie well below a raised
        // object, and that height must not use up the room to stand beside it.
        var floorOffset = _navigation is { } navigation ? navigation.RequestedEndpoint.Y - navigation.ProjectedEndpoint.Y : 0;
        var sideways = 2 * MathF.Pow(.25f, _endpointReplans);
        _projectionRadius = new Vector2(sideways, floorOffset).Length();
        Replan("replanning-endpoint");
    }
    private void ReplanObstruction(string reason)
    {
        _input(default, false);
        _motionlessSeconds = 0;
        if (++_obstructionReplans > 3)
            throw new InvalidOperationException("Navigation obstructed after bounded replans: " + reason);
        Replan("replanning-obstruction");
    }
    private bool Reached(Vector3 position, IReadOnlyList<Vector3> path)
    {
        var distance = FlatDistance(position, path[_waypoint]);
        if (_waypoint < path.Count - 1) return distance <= .4f;
        return distance <= _arrivalRadius || distance <= PassedEndRadius && WalkedPastEnd(position, path);
    }
    // One running step can be longer than a short leg's arrival radius, so the
    // end also counts as reached when the player has just walked past it.
    private bool WalkedPastEnd(Vector3 position, IReadOnlyList<Vector3> path)
    {
        var legStart = path.Count > 1 ? path[^2] : _segmentStart;
        var leg = path[^1] - legStart;
        var beyond = position - path[^1];
        return leg.X * beyond.X + leg.Z * beyond.Z > 0;
    }
    // Small steps leave a long search useful. Once the target has gone further
    // than the whole way to it, the search answers where it used to be.
    private static bool LeftBehind(RouteRequest request, Vector3 target) =>
        Vector3.Distance(request.Target, target) > Vector3.Distance(request.Start, request.Target);
    private static bool Finite(Vector3 value) => float.IsFinite(value.X) && float.IsFinite(value.Y) && float.IsFinite(value.Z);
    private static float[] Coordinates(Vector3 value) => [value.X, value.Y, value.Z];
    private static float FlatDistance(Vector3 a, Vector3 b) => new Vector2(a.X - b.X, a.Z - b.Z).Length();
}
