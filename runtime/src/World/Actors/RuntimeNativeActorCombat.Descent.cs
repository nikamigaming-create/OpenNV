using Godot;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>
/// Somebody who starts on a counter or a piece of furniture stands off the walking map, so no way begins where they are. They get down first
/// and look for their way from the floor.
/// </summary>
internal sealed partial class RuntimeNativeActorCombat
{
    private Vector3[]? _descentPath;
    private int _descents;
    private bool Descending => _descentPath is not null && ReferenceEquals(_descentPath, _pursuitPath);

    /// <summary>After a way could not be found from here: gets down to the walking map, when that is what is missing.</summary>
    private void BeginDescent(Vector3 target, float stoppingDistance)
    {
        if (_routeDoor is not null || _mover?.IsOnFloor() != true || OnWalkingMap(_actor.GlobalPosition)) return;
        var context = _context!;
        var deepest = NativeActorNavigationHeight.MaximumPlaneDelta * _skeleton.UnitsToMetres;
        if (NativeCapsuleNavigation.FindDescent(_mover, target, context.StepHeight, deepest, context.Resident,
                landing => LeadsOn(landing, target, stoppingDistance)) is not { } floor) return;
        _pursuitPath = _descentPath = [floor];
        _pursuitCursor = 0;
        _routeFacingPending = true;
        _routeStall = 0;
        _waypointDistance = float.PositiveInfinity;
        _descents++;
    }

    private bool OnWalkingMap(Vector3 point)
    {
        try
        {
            return _context!.Route(point, point) is { Length: > 0 } route &&
                route[^1] is var floor && Math.Abs(floor.Y - point.Y) < NativeCapsuleNavigation.SourceHeightTolerance &&
                new Vector2(floor.X - point.X, floor.Z - point.Z).Length() <= _radius;
        }
        catch (InvalidOperationException) { return false; }
    }

    private bool LeadsOn(Vector3 landing, Vector3 target, float stoppingDistance)
    {
        try
        {
            if (!OnWalkingMap(landing)) return false;
            return _context!.RouteRegion is { } region
                ? region(landing, target, _state.Engagement is not null ? stoppingDistance : 0).CorridorFloor?.Invoke(landing) == true
                : _context.Route(landing, target).Length != 0;
        }
        catch (InvalidOperationException) { return false; }
    }

    /// <summary>The spot below that is being made for. Once they stand there, or can get no nearer, an ordinary way is looked for again.</summary>
    private Vector3? AdvanceDescent()
    {
        var stuck = _routeStall >= .75;
        if (!stuck && _pursuitCursor < _pursuitPath.Length) return _pursuitPath[_pursuitCursor];
        if (!stuck && !_mover!.IsOnFloor()) return null;
        _pursuitPath = [];
        _descentPath = null;
        _pursuitCursor = 0;
        _routeStall = 0;
        _waypointDistance = float.PositiveInfinity;
        if (stuck) return null;
        _routeError = null;
        _routeFailures = 0;
        _routeClock = 0;
        return null;
    }
}
