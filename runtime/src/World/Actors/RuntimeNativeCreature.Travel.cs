using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeCreature
{
    private FalloutTravelPackage? _travelPackage;
    private FalloutTravelProgress? _travelProgress;
    private Vector3? _travelDestination;
    private int CurrentTravelProcedure => _aiError is null && _travelPackage is { } source &&
        source.Form == _aiPackage?.FormKey && _travelProgress is { } progress
        ? progress.Complete ? 17 : 0
        : 0; // not yet under way
    private object? TravelState => _travelPackage is null ? null : new
    {
        source = _travelPackage,
        progress = _travelProgress,
        endpoint = _travelDestination is { } point ? new[] { point.X, point.Y, point.Z } : null,
        endIdlePending = PackageEndIdlePending,
        unbound = _travelPackage.AllowFalls
            ? new[] { "fall-route-expansion", "retail-arrival-and-transition-timing" }
            : new[] { "retail-arrival-and-transition-timing" }
    };

    private void BeginTravel(FalloutPluginRecord package, bool restored)
    {
        var source = FalloutTravelPackage.Read(package);
        if (source.LocationType == FalloutTravelPackage.Found) source = source with { LocationType = 0, Reference = source.Place(_aiWorld!, Appearance.Reference!.Value) };
        var retained = restored ? _aiState!.PackageMotion?.Travel : null;
        if (source.LocationType == 2 && (retained is null || _aiState!.PackageStartLocation is null))
        {
            if (!IsInsideTree()) throw new NotSupportedException("Current-location Travel needs its live native start pose.");
            _aiWorld!.CaptureActorPackageStartLocation(Appearance.Reference!.Value, Skeleton.UnitsToMetres);
        }
        var progress = retained ?? source.Start(_aiRecords!, _aiWorld!, Appearance.Reference!.Value);
        source.Validate(_aiRecords!, _aiWorld!, Appearance.Reference!.Value, progress);
        var arrivedThroughPortal = progress.PortalArrival is not null;
        if (arrivedThroughPortal) progress = progress with { PortalArrival = null };
        _travelPackage = source;
        _travelProgress = progress;
        _travelDestination = null;
        _aiState!.ProcedureCaptureBlocker = retained is null || arrivedThroughPortal ? "Travel has started without its first native motion observation." : null;
    }

    /// <summary>Where a journey goes on to that no fight interrupts, and whether a door stands there.</summary>
    internal (Vector3 To, float Radius, bool Door)? RoadInCombat()
    {
        if (_aiError is not null || _travelPackage is not { ContinueCombat: true } source || source.Form != _aiPackage?.FormKey || _travelProgress is not { Complete: false } progress) return null;
        if (PackagePortal.Approach(progress.Cell) is { } door) return (door, Combat!.PackageActivationRange * .75f, true);
        var authored = GetParent<Node3D>().ToGlobal(new Vector3(progress.Location[0], progress.Location[2], -progress.Location[1]) * Skeleton.UnitsToMetres);
        return (_travelDestination ??= Combat!.ProjectPackageDestination(authored), Math.Max(source.Radius * Skeleton.UnitsToMetres, SafeMargin * 8), false);
    }

    private void AdvanceTravel(double delta)
    {
        var source = _travelPackage!;
        var progress = _travelProgress!;
        if (source.LocationType is not (2 or 3) && !progress.Complete)
        {
            var current = source.Start(_aiRecords!, _aiWorld!, Appearance.Reference!.Value);
            if (current.Cell != progress.Cell || !current.Location.SequenceEqual(progress.Location))
            {
                progress = current;
                _travelDestination = null;
            }
        }
        _travelProgress = progress;
        // A completed Travel retains its arrival/end continuation, not an
        // unfinished portal leg. The portal owner deliberately rejects it.
        if (!progress.Complete && AdvancePackagePortal(progress.Cell, source.Running, source.Sneaking, delta, () => Combat!.SetTravelProgress(progress))) return;
        var authored = GetParent<Node3D>().ToGlobal(new Vector3(progress.Location[0], progress.Location[2], -progress.Location[1]) * Skeleton.UnitsToMetres);
        var destination = _travelDestination ??= Combat!.ProjectPackageDestination(authored);
        var radius = Math.Max(source.Radius * Skeleton.UnitsToMetres, SafeMargin * 8);
        Combat!.AdvancePackageMotion(_aiPackage!, progress.Complete ? GlobalPosition : destination,
            progress.Complete ? 0 : radius, source.Running, delta, source.WeaponDrawn, requireArrivalHeight: true, sneaking: source.Sneaking);
        var arrived = !progress.Complete && IsOnFloor() && GlobalPosition.DistanceTo(destination) <= radius;
        if (arrived) progress = progress with { Complete = true };
        _travelProgress = progress;
        Combat.SetTravelProgress(progress);
        _aiState!.ProcedureCaptureBlocker = null;
        // Arrival is retained before any embedded end result or idle executes.
        // A failure keeps that consumed prefix with the reference script owner.
        if (progress.Complete && !source.EndsOnArrival)
        {
            if (!_packageEvents!.Done && Combat.AdvanceDeed(_aiPackage!, source, delta)) _packageEvents.Complete();
        }
        else if (arrived)
        {
            _packageEvents!.Complete();
            if (!PackageEndIdlePending && source.OncePerDay) _evaluateRequested = true;
        }
    }
}
