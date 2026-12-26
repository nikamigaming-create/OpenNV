using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

// An IDLM is a reserved destination, not a random ambient clip. The creature
// uses its own movement controller and its own skeleton's IDLE request clock.
internal sealed partial class RuntimeNativeCreature : INativeSandboxActivityOwner
{
    private const string MarkerIdleOwner = "sandbox-marker";
    private readonly FalloutSandboxIdleSelection _markerSelection = new();
    private FalloutIdleConditions? _idleConditions;
    private FalloutFormKey? _markerTarget;
    private FalloutIdleCollection? _markerSource;
    private FalloutSandboxMarkerPhase _markerPhase;
    private int? _observedMarkerPhase;
    private Vector3? _markerFloor;
    private Func<bool>? _markerReady;
    private Func<FalloutActorSandboxMarkerContinuation?>? _markerCapture;
    private Action? _markerRelocation;
    private bool MarkerIdleActive => ScriptIdleActive && _aiState?.CreatureScriptIdle?.Owner == MarkerIdleOwner;

    bool INativeSandboxActivityOwner.Supports(FalloutSandboxActivity activity) =>
        activity == FalloutSandboxActivity.IdleMarker;

    bool INativeSandboxActivityOwner.ReleaseForReselection(FalloutSandboxActivityProgress activity)
    {
        if (MarkerIdleActive) return false;
        ReleaseCreatureMarker();
        return true;
    }

    void INativeSandboxActivityOwner.Advance(FalloutPluginRecord package, FalloutSandboxPackage source,
        FalloutSandboxActivityProgress activity, double delta)
    {
        var target = activity.Target ?? throw new InvalidDataException("Creature IDLM activity has no target.");
        var world = _aiWorld!;
        var state = _aiState!;
        var combat = Combat!;
        var records = _aiRecords!;
        if (_markerTarget is null)
        {
            var collection = FalloutIdleCollection.Read(records.GetEffective(world.Get(target).Base));
            if (!world.ReserveIdleMarker(target, 0, state.Reference, world.IdleMarkerOccupied))
                throw new InvalidOperationException("Creature IDLM lost its reservation before approach.");
            _markerSource = collection;
            _markerTarget = target;
            _markerPhase = FalloutSandboxMarkerPhase.Approach;
            state.ProcedureCaptureBlocker = FalloutActorSandboxMarkerContinuation.CaptureBlocker;
        }
        if (_markerTarget != target || !world.OwnsIdleMarker(target, 0, state.Reference))
            throw new InvalidOperationException("Creature IDLM changed its reserved target.");
        if (activity.NativePhase == 1 && !ScriptIdleActive) combat.ObserveSandboxPhase(2);
        if (_markerPhase is FalloutSandboxMarkerPhase.Dispatch or FalloutSandboxMarkerPhase.Playback)
        {
            _observedMarkerPhase = RuntimeNativeNpc.ObserveSandboxMarkerNativePhase(_observedMarkerPhase,
                combat.PackageMoving || combat.PackageRoutePending, _markerSelection.SelectedIdle is not null);
            if (_observedMarkerPhase is { } phase) combat.ObserveSandboxPhase(phase);
        }
        if (_markerPhase == FalloutSandboxMarkerPhase.Approach)
        {
            var marker = world.Placement(target);
            if (world.TravelRegion(marker.Cell) != world.TravelRegion(world.Placement(state.Reference).Cell))
                throw new NotSupportedException("Creature IDLM requires a cross-region approach.");
            var parent = GetParent<Node3D>();
            var position = parent.ToGlobal(new Vector3(marker.Position[0], marker.Position[2],
                -marker.Position[1]) * Skeleton.UnitsToMetres);
            var tolerance = 10 * Skeleton.UnitsToMetres;
            var difference = GlobalPosition - position;
            if (difference.X * difference.X + difference.Z * difference.Z > tolerance * tolerance ||
                Math.Abs(difference.Y) > 100 * Skeleton.UnitsToMetres)
            {
                var arrival = _markerFloor ??= combat.ProjectPackageDestination(position);
                combat.AdvancePackageMotion(package, arrival, tolerance, source.Running, delta,
                    source.WeaponDrawn, requireArrivalHeight: false);
                return;
            }
            var rotation = marker.RotationRadians;
            var basis = GamebryoCoordinate.ConvertReferenceEuler(new(rotation[0], rotation[1], rotation[2]), 1);
            var heading = -(parent.GlobalBasis * basis.Z).Normalized();
            var facing = -GlobalBasis.Z.Normalized();
            var yaw = Mathf.Wrap(Mathf.Atan2(facing.X, facing.Z) - Mathf.Atan2(heading.X, heading.Z), -Mathf.Pi, Mathf.Pi);
            if (Math.Abs(yaw) > .1f)
            {
                combat.FacePackageDirection(heading, delta);
                return;
            }
            combat.StopPackageMotion();
            combat.AdvancePackageMotion(package, GlobalPosition, 0, false, 0, source.WeaponDrawn);
            _markerPhase = FalloutSandboxMarkerPhase.Readiness;
        }

        if (ScriptIdleActive || _eventIdleClock is not null) return;
        if (_markerPhase is FalloutSandboxMarkerPhase.Readiness or FalloutSandboxMarkerPhase.Playback)
        {
            _observedMarkerPhase ??= 2;
            _markerPhase = FalloutSandboxMarkerPhase.Dispatch;
            return;
        }
        var sourceIdles = _markerSource!;
        var replay = (state.AmbientIdle ??= new()).Replay;
        var eligible = sourceIdles.Idles.Where(idle => replay.CanSelect(idle) && CreatureIdleEligible(idle)).ToArray();
        _markerSelection.TrySelect(sourceIdles.IdleFlags, eligible, state.SoundRandom.NextUInt32, idle =>
        {
            state.SandboxIdleSelection = _markerSelection.Capture();
            PlayCreatureIdle(records, records.GetEffective(idle), MarkerIdleOwner);
            _markerPhase = FalloutSandboxMarkerPhase.Playback;
            GD.Print($"OPENNV_CREATURE_MARKER_START reference={state.Reference} marker={target} idle={idle}");
        });
    }

    private bool CreatureIdleEligible(FalloutFormKey idle) => (_idleConditions ??= new(_aiRecords!)).AllPass(idle,
        condition => condition.Kind == Content.Definitions.FalloutConditionFunction.GetRandomPercent
            ? FalloutSharedUnsignedRandom.Process.NextBounded(100) : PackageCondition(condition));

    private void ReleaseCreatureMarker()
    {
        if (_markerTarget is not { } target) return;
        var state = _aiState!;
        _aiWorld!.ReleaseIdleMarker(target, 0, state.Reference);
        _markerTarget = null;
        _markerSource = null;
        _markerFloor = null;
        _observedMarkerPhase = null;
        state.SandboxMarker = null;
        if (state.ProcedureCaptureBlocker == FalloutActorSandboxMarkerContinuation.CaptureBlocker)
            state.ProcedureCaptureBlocker = null;
    }

    private void BindCreatureMarker()
    {
        var state = _aiState!;
        if (state.SandboxIdleSelection is { } selection) _markerSelection.Restore(selection);
        if (state.SandboxMarker is { } saved)
        {
            var records = _aiRecords!;
            saved.Validate(records, _aiWorld!, state);
            if (!_aiWorld!.OwnsIdleMarker(saved.Marker, 0, state.Reference))
                throw new InvalidDataException("Restored creature has no IDLM reservation.");
            _aiPackage = records.GetEffective(saved.Package);
            _sandboxPackage = FalloutSandboxPackage.Read(_aiPackage);
            saved.Assignment.Bind(records, _packageEvents!);
            _packageEvents!.RestoreHistory(saved.EventRevision, saved.LastEvent, saved.LastPackage);
            _initialPackageSelected = _packageSelectionAttempted = true;
            _evaluateRequested = false;
            _packageClock = saved.PollRemaining;
            _aiScheduleTime = saved.ScheduleTime;
            _aiQuestRevision = _aiQuests!.ProgressRevision;
            Activity.Restore(saved.Activity);
            _markerTarget = saved.Marker;
            _markerSource = FalloutIdleCollection.Read(records.GetEffective(saved.Source));
            _observedMarkerPhase = saved.NativePhase;
            _markerPhase = saved.Phase;
            _markerFloor = saved.Floor is { } floor ? new(floor[0], floor[1], floor[2]) : null;
            GD.Print($"OPENNV_CREATURE_MARKER_RESTORE reference={state.Reference} marker={saved.Marker} phase={saved.Phase}");
        }
        state.CanCaptureSandboxMarker = _markerReady = CanCaptureCreatureMarker;
        state.CaptureSandboxMarker = _markerCapture = CaptureCreatureMarker;
        state.RetireMarkerApproach = _markerRelocation = () =>
        {
            if (_markerTarget is null || _markerPhase != FalloutSandboxMarkerPhase.Approach || _aiPackage is null)
                throw new InvalidOperationException("Creature has no live marker approach.");
            Combat?.RetirePackageMotionNavigation(_aiPackage.FormKey);
            ReleaseCreatureMarker();
            _evaluateRequested = true;
        };
    }

    private bool CanCaptureCreatureMarker() => _markerTarget is { } target && _aiError is null &&
        _aiState is { } state && state.PackageMotion?.Sandbox?.Target == target &&
        state.ProcedureCaptureBlocker == FalloutActorSandboxMarkerContinuation.CaptureBlocker &&
        _packageEvents is { Active: not null, Done: false, Error: null } &&
        _aiWorld!.OwnsIdleMarker(target, 0, state.Reference);

    private FalloutActorSandboxMarkerContinuation? CaptureCreatureMarker()
    {
        if (_markerTarget is not { } target) return null;
        if (!CanCaptureCreatureMarker()) throw new NotSupportedException("Creature marker approach is incomplete.");
        var events = _packageEvents!;
        var records = _aiRecords!;
        string Signature(FalloutFormKey form) => FalloutActorFurnitureContinuation.RecordHash(records.GetEffective(form));
        // A clip can finish between physics and rendering. Do not manufacture
        // a still-active sequence when saving on that boundary.
        var phase = _markerPhase == FalloutSandboxMarkerPhase.Playback && !MarkerIdleActive
            ? FalloutSandboxMarkerPhase.Readiness : _markerPhase;
        return new(FalloutActorPackageAssignment.Capture(records, events)!, events.Revision, events.LastEvent,
            events.LastPackage, events.LastPackage is { } last ? Signature(last) : null, _aiState!.SoundRandom.State,
            Math.Max(0, _packageClock), _aiScheduleTime, _aiPackage!.FormKey, Activity.Capture(), null,
            target, _markerSource!.Form, Signature(_markerSource.Form), phase,
            _markerFloor is { } floor ? [floor.X, floor.Y, floor.Z] : null, NativePhase: _observedMarkerPhase);
    }

    private void RetireCreatureMarker()
    {
        if (_aiState is not { } state || !ReferenceEquals(state.CaptureSandboxMarker, _markerCapture)) return;
        try
        {
            if (state.Injury?.Dead == true) ReleaseCreatureMarker();
            if (CaptureCreatureMarker() is { } saved)
            {
                state.SandboxMarker = saved;
                state.PackageAssignment = saved.Assignment;
            }
        }
        finally
        {
            state.CaptureSandboxMarker = null;
            if (ReferenceEquals(state.CanCaptureSandboxMarker, _markerReady)) state.CanCaptureSandboxMarker = null;
            if (ReferenceEquals(state.RetireMarkerApproach, _markerRelocation)) state.RetireMarkerApproach = null;
        }
    }
}
