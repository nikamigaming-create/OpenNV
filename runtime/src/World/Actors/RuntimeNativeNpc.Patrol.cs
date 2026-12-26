using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private FalloutPatrolRoute? _patrol;
    private FalloutPatrolProgress? _patrolProgress;
    private bool _patrolRestored;
    private string? _patrolStatus;
    private (Vector3 Authored, Vector3 Floor)? _patrolDestination;

    private void BeginPatrol(FalloutPluginRecord package)
    {
        var route = FalloutPatrolRoute.Read(_aiStack!, package, Appearance.Reference!.Value);
        _packageEvents!.Change(_packageIdleSource);
        _patrol = route;
        _patrolProgress = null;
        _patrolRestored = false;
        _patrolDestination = null;
        _aiPackage = package;
        _packageIdles = null;
        GD.Print($"OPENNV_NATIVE_PATROL_READY reference={Appearance.Reference} package={package.FormKey} points={route.Points.Count} circular={route.Circular} repeat={route.Repeatable}");
    }

    private double _unhurried;

    public override void _PhysicsProcess(double delta)
    {
        if (!NativeActorPace.Due(this, Combat, ref _unhurried, ref delta)) return;
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.NpcPackages);
        Combat?.StopPackageMotion();
        if (Combat?.Dead == true || Combat?.OwnsPose == true || Combat?.Restrained == true)
        {
            InterruptSandboxFurniture();
            InterruptSleepFurniture();
            InterruptEatFurniture();
            InterruptSandboxMarker();
            return;
        }
        if (_sandboxPackage is not null || _pendingCurrentLocationSandbox is not null)
        {
            AdvanceSandbox(delta);
            return;
        }
        if (_sleepPackage is not null || _pendingCurrentLocationSleep is not null)
        {
            AdvanceSleep(delta);
            return;
        }
        if (_eatPackage is not null || _pendingCurrentLocationEat is not null)
        {
            AdvanceEat(delta);
            return;
        }
        if (_findFurniture is not null) AdvanceFindFurniture(delta);
        if (_furnitureApproaching)
        {
            AdvanceFurnitureApproach(delta);
            return;
        }
        if (_guardPackage is not null)
        {
            AdvanceGuard(delta);
            return;
        }
        if (_followPackage is not null)
        {
            AdvanceFollow(delta);
            return;
        }
        if (_dialogueNativeMovement)
        {
            AdvanceDialogueTarget(delta);
            return;
        }
        if (_nativeMarkerTravel is not null || _pendingCurrentLocationTravel is not null)
        {
            AdvanceMarkerTravel(delta);
            return;
        }
        if (_editorTravel is not null)
        {
            AdvanceEditorTravel(delta);
            return;
        }
        if (_escortPackage is not null)
        {
            AdvanceEscort(delta);
            return;
        }
        if (_patrol is not { } route || Combat is null || _aiError is not null || Combat.OwnsPose ||
            !Combat.PackageMovementReady || _conversationTarget is not null) return;
        try
        {
            Vector3 PositionOf(FalloutPatrolPoint point) => GetParent<Node3D>().ToGlobal(
                new Vector3(point.Position[0], point.Position[2], -point.Position[1]) * Skeleton.UnitsToMetres);
            if (!_patrolRestored)
            {
                _patrolRestored = true;
                _patrolProgress = Combat.PackageMotion?.Package == route.Package ? Combat.PackageMotion.Patrol : null;
                if (_patrolProgress is not null) route.Validate(_patrolProgress);
                else _patrolProgress = route.Start(point => _aiWorld!.SameTravelRegion(_aiWorld.Placement(point.Reference).Cell, _aiCell!.Cell.FormKey)
                    ? GlobalPosition.DistanceSquaredTo(PositionOf(point)) : float.PositiveInfinity);
                if (_patrolProgress.Arrived) StartPatrolIdles(route.Points[_patrolProgress.Index], restoring: true);
            }
            var progress = _patrolProgress!;
            var point = route.Points[progress.Index];
            if (AdvancePackagePortal(_aiWorld!.Placement(point.Reference).Cell, route.Running, delta, () => Combat.SetPatrolProgress(progress)))
            {
                _patrolStatus = "source-door-leg";
                return;
            }
            var reference = _aiCell!.References.SingleOrDefault(value => value.FormKey == point.Reference);
            if (reference is null)
            {
                _patrolStatus = "waiting-for-marker-residency";
                return;
            }
            var local = _referenceTransform!(reference);
            var target = GetParent<Node3D>().ToGlobal(local.Origin);
            // Markers are often authored above the walkway. Resolve their
            // destination on source NAVM once, while native collision still
            // owns every movement step and the final supported arrival.
            if (_patrolDestination is not { } previous || !previous.Authored.IsEqualApprox(target))
                _patrolDestination = (target, Combat.ProjectPackageDestination(target));
            target = _patrolDestination.Value.Floor;
            // Source radius applies at every point. A zero radius still needs
            // an explicit native tolerance; never compare only X/Z on a bridge.
            var radius = Math.Max(route.Radius * Skeleton.UnitsToMetres, point.Reach);
            Combat.AdvancePackageMotion(_aiPackage!, target, radius, route.Running, delta, route.WeaponDrawn, requireArrivalHeight: true);
            var reached = IsOnFloor() && GlobalPosition.DistanceTo(target) <= radius + .1f;
            var next = route.Advance(progress, reached, delta);
            if (!progress.Arrived && next.Arrived)
            {
                if (point.Arrival is { } program)
                {
                    if (ExecutePackageEvent is { } execute) execute(program, Appearance.Reference!.Value);
                    else program.RequireEmptyScript();
                }
                if (point.ArrivalIdle is { } idle) PlayIdle(_aiStack!, idle, "patrol-arrival");
                StartPatrolIdles(point);
                GD.Print($"OPENNV_NATIVE_PATROL_ARRIVAL reference={Appearance.Reference} marker={point.Reference} wait={point.WaitSeconds:R}");
            }
            if (next.Arrived && point.FaceHeading && !Combat.LooksWithBody) Combat.FacePackageDirection(-(GetParent<Node3D>().GlobalBasis * local.Basis.Z), delta);
            if (next.Index != progress.Index || progress.Arrived && !next.Arrived)
            {
                CancelIdle();
                _packageIdles = null;
            }
            _patrolProgress = next;
            Combat.SetPatrolProgress(next);
            _patrolStatus = next.Complete ? "complete" : next.Arrived ? "waiting" : "travelling";
            if (next.Complete)
            {
                _packageEvents!.Complete();
                if (_aiWorld?.ScriptPackageDone(Appearance.Reference!.Value, _packageEvents.Active?.Form, _packageEvents.Done) == true) return;
                // A still-valid nonrepeatable package starts again after its
                // end event. Its source schedule is separately admitted.
                _patrolProgress = route.Start(_ => 0);
                Combat.SetPatrolProgress(_patrolProgress);
                _packageEvents.Change(null);
                _packageEvents.Change(_packageIdleSource);
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or IOException)
        {
            Combat.StopPackageMotion();
            _aiError = error.Message;
            _failedPackage = _aiPackage?.FormKey;
            GD.PushError($"OPENNV_NATIVE_PATROL_DIVERGENCE reference={Appearance.Reference}: {_aiError}");
        }
    }

    private void StartPatrolIdles(FalloutPatrolPoint point, bool restoring = false)
    {
        if (point.Idles is { } source)
        {
            // Finish() must advance the same cursor that selected the pose.
            // A new arrival at the same point starts a fresh collection.
            var queued = _queuedIdleRequest?.Collection;
            var current = _currentIdleRequest?.Collection;
            _packageIdles = restoring && queued?.Source.Form == source.Form ? queued
                : restoring && current?.Source.Form == source.Form ? current
                : new(source, _idleReplays, idle => _idleConditions!.AllPass(idle, EvaluateAiCondition), Combat!.PackageRandom);
        }
        _packageIdleError = null;
    }
}
