using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private sealed class RouteDoor(NativeNavigationContact contact, FalloutFormKey reference, bool portal)
    {
        internal NativeNavigationContact Contact { get; } = contact;
        internal FalloutFormKey Reference { get; } = reference;
        internal bool Portal { get; } = portal;
        internal bool Requested;
        internal double Seconds;
        internal string? Error;
    }
    private RouteDoor? _routeDoor;
    internal bool AutomaticIdleRequestReady => _routeDoor is null;
    internal Vector3? PackagePortalContact(FalloutFormKey door) =>
        _routeDoor is { Portal: true } route && route.Reference == door && route.Contact.Reference == door &&
        GodotObject.InstanceFromId(route.Contact.Collider) is CollisionObject3D collider &&
        GodotObject.IsInstanceValid(collider) && collider.IsInsideTree() && route.Contact.Point.IsFinite()
            ? route.Contact.Point : null;
    internal bool PackagePortalContactInReach(FalloutFormKey door) =>
        PackagePortalContact(door) is { } point && InteractionOrigin.DistanceSquaredTo(point) <=
            PackageActivationRange * PackageActivationRange;
    private int _doorActivations;
    internal object DoorNavigationObservation => new
    {
        reference = _routeDoor?.Reference.ToString(),
        portal = _routeDoor?.Portal,
        collider = _routeDoor?.Contact.Collider,
        requested = _routeDoor?.Requested,
        seconds = _routeDoor?.Seconds,
        error = _routeDoor?.Error,
        activations = _doorActivations,
        routeError = _routeError,
        movement = _movementBlock,
        step = _stepBlock,
        waypoints = _pursuitPath.Length,
        cursor = _pursuitCursor,
        waypoint = _pursuitCursor < _pursuitPath.Length ? _pursuitPath[_pursuitCursor].ToString() : null,
        forward = (-_actor.GlobalBasis.Orthonormalized().Z).ToString(),
        headingScale = _pathHeadingMotionScale,
        facing = _routeFacingPending,
        turning = _routeTurning,
        stall = _routeStall,
        approach = _routeDoor is null ? null : ContactObservation(_routeDoor.Contact),
        corridorContact = ContactObservation(_routeProbe?.CorridorContact),
        rejectedContact = ContactObservation(_routeProbe?.RejectedContact),
        rejectedContacts = _routeProbe?.RejectedContacts.Select(ContactObservation).ToArray(),
        rejectedEdges = _routeProbe?.RejectedEdges,
        boundary = "exact-corridor-contact;ordinary-door-animation-or-matching-XTEL-parent-activation;retail-reach-timing-unmatched"
    };
    private static object? ContactObservation(NativeNavigationContact? contact) => contact is null ? null : new
    {
        collider = contact.Collider,
        shape = contact.Shape,
        reference = contact.Reference?.ToString(),
        colliderPath = GodotObject.InstanceFromId(contact.Collider) is Node node && node.IsInsideTree() ? node.GetPath().ToString() : null,
        from = new[] { contact.From.X, contact.From.Y, contact.From.Z },
        desired = new[] { contact.Desired.X, contact.Desired.Y, contact.Desired.Z },
        point = new[] { contact.Point.X, contact.Point.Y, contact.Point.Z },
        normal = new[] { contact.Normal.X, contact.Normal.Y, contact.Normal.Z }
    };

    private void ResetDoorNavigation()
    {
        _routeDoor = null;
        _routeProbe = null;
        _pursuitPath = [];
        _pursuitCursor = 0;
        _routeClock = 0;
    }

    private void BeginDoorNavigation()
    {
        if (_context?.RouteDoor is null || _routeProbe is not { RejectedContact: { } contact } probe) return;
        var door = _context.RouteDoor(_state.Reference, contact.Collider, false);
        if (door.Reference is not { } reference) return;
        _routeDoor = new(contact, reference, door.Portal) { Error = door.Error };
        _pursuitPath = door.Error is null ? probe.Approach : [];
        _pursuitCursor = 0;
        _waypointDistance = float.PositiveInfinity;
        _routeStall = 0;
        _routeError = door.Error;
        _routeFacingPending = true;
        if (door.Portal && door.Error is null)
            GD.Print($"OPENNV_NATIVE_PORTAL_APPROACH reference={_state.Reference} door={reference} waypoints={_pursuitPath.Length} owner=collision-validated-parent-package-approach");
    }

    private bool RetireStalledApproach(RouteDoor procedure)
    {
        // Only a failed, unrequested physical approach is a disposable query.
        // A source-binding fault or an admitted door event retains its owner.
        if (!ReferenceEquals(_routeDoor, procedure) || procedure.Requested ||
            procedure.Error is not null || _routeSearch is not null) return false;
        if (procedure.Portal &&
            (_state.PackageMotion?.Travel is not { Complete: false, PortalDoor: { } door } || door != procedure.Reference))
            return false;
        _routeError = procedure.Portal ? "NPC cannot reach the collision-validated portal approach." :
            "NPC cannot reach the collision-validated route-door approach.";
        _routeFailures = Math.Min(4, _routeFailures + 1);
        _routeClock = .5 * _routeFailures;
        _routeDoor = null;
        _pursuitPath = [];
        _pursuitCursor = 0;
        _routeStall = 0;
        _waypointDistance = float.PositiveInfinity;
        InvalidatePackageRouteReceipt();
        return true;
    }

    // Returns ownership while approaching, awaiting the source event/motion,
    // or retaining a refusal. A request is never interpreted as open collision.
    // A blocked route gives us a door identity, never permission to use it.
    // Re-trace from the actor's live sight origin to the actual door surface.
    // A sliding door can have separate upper and lower collision bodies and
    // its source pivot can be well beyond the usable face.
    private ulong? ReachOrdinaryDoor(RouteDoor door)
    {
        if (door.Portal || _mover?.IsOnFloor() != true || _context?.CollisionReference is not { } resolve ||
            _context.ActivationDistanceMeters is not > 0 || !door.Contact.Point.IsFinite()) return null;
        var origin = InteractionOrigin;
        var offset = door.Contact.Point - origin;
        var range = PackageActivationRange;
        if (offset.X * offset.X + offset.Z * offset.Z > (range + _radius) * (range + _radius)) return null;
        var excluded = new Godot.Collections.Array<Rid>(CollisionRids);
        using var owner = (Godot.Collections.Array)excluded;
        using var query = NativeRays.Between(origin, door.Contact.Point,
            _mover.CollisionMask | _mover.CollisionLayer, NativeHold.Keep(excluded));
        query.CollideWithAreas = true;
        query.HitBackFaces = false;
        var space = _mover.GetWorld3D().DirectSpaceState;
        for (var ray = 0; ray < 3; ++ray)
        {
            var aim = ray == 0 ? offset : ray == 1 ? new Vector3(offset.X, 0, offset.Z) :
                -new Vector3(door.Contact.Normal.X, 0, door.Contact.Normal.Z);
            if (aim.LengthSquared() < .000001f) continue;
            query.To = origin + aim.Normalized() * range;
            using var hit = space.IntersectRay(query);
            if (hit.TryGetValue("collider", out var value) && value.AsGodotObject() is Node contact &&
                resolve(contact.GetInstanceId()) == door.Reference &&
                hit["position"].AsVector3().DistanceSquaredTo(origin) <= range * range)
                return contact.GetInstanceId();
        }
        return null;
    }

    private bool AdvanceDoorNavigation(double delta)
    {
        var procedure = _routeDoor!;
        var door = _context!.RouteDoor!(_state.Reference, procedure.Contact.Collider, false);
        if (door.Reference != procedure.Reference || door.Portal != procedure.Portal || door.Error is not null)
            procedure.Error ??= door.Error ?? "Route door collision lost its resident source binding.";
        if (procedure.Portal)
        {
            if (procedure.Error is not null)
            {
                _routeError = procedure.Error;
                _pursuitPath = [];
                return true;
            }
            if (_pursuitCursor < _pursuitPath.Length && _routeStall >= .75)
            {
                if (!RetireStalledApproach(procedure))
                {
                    procedure.Error = _routeError = "NPC cannot reach the collision-validated portal approach.";
                    _pursuitPath = [];
                }
            }
            // Walk only the capsule-validated prefix up to the portal contact.
            // Its owning Travel/Eat/Sleep procedure checks actual interaction
            // reach and visibility each frame and commits the normal source
            // activation. Never wait for an XTEL door to animate open, or
            // manufacture an ordinary-door activation/completion here.
            return true;
        }
        if (door.Open && !door.Moving && !door.Pending && door.Error is null)
        {
            ResetDoorNavigation();
            return false; // A fresh capsule route must still prove clearance.
        }
        if (procedure.Error is not null)
        {
            _routeError = procedure.Error;
            _pursuitPath = [];
            return true;
        }
        if (!procedure.Requested && !door.Pending && !door.Moving && ReachOrdinaryDoor(procedure) is { } collider)
        {
            door = _context.RouteDoor(_state.Reference, collider, true);
            if (door.Error is not null || !door.Admitted)
            {
                procedure.Error = door.Error ?? "NPC route-door activation was not admitted.";
                return true;
            }
            procedure.Requested = true;
            procedure.Seconds = 0;
            _doorActivations++;
            _pursuitPath = [];
            _pursuitCursor = 0;
            _routeStall = 0;
            return true;
        }
        if (_pursuitCursor < _pursuitPath.Length)
        {
            if (_routeStall >= .75 && !door.Moving && !door.Pending && !RetireStalledApproach(procedure))
                procedure.Error = "NPC cannot reach the collision-validated route-door approach.";
            return true;
        }
        if (!procedure.Requested)
        {
            if (door.Pending || door.Moving)
            {
                procedure.Seconds += delta;
                if (procedure.Seconds > 8) procedure.Error = "The route door's existing activation or source motion did not settle within the bounded wait.";
                return true;
            }
            // Repeat the physical contact at the actual controller position.
            // The saved search contact alone never authorizes a remote action.
            var contact = NativeCapsuleNavigation.FirstCorridorContact(_mover!, _actor.GlobalPosition, [procedure.Contact.Desired]);
            var offset = procedure.Contact.Desired - _actor.GlobalPosition;
            offset.Y = 0;
            if (contact is null || contact.Collider != procedure.Contact.Collider &&
                _context.CollisionReference?.Invoke(contact.Collider) != procedure.Reference || offset.Length() > _radius * 3)
            {
                procedure.Error = "Route-door contact changed before the NPC reached activation range.";
                return true;
            }
            door = _context.RouteDoor(_state.Reference, contact.Collider, true);
            procedure.Requested = true;
            procedure.Seconds = 0;
            if (door.Admitted) _doorActivations++;
            if (door.Error is not null) procedure.Error = door.Error;
        }
        procedure.Seconds += delta;
        if (procedure.Seconds > 8)
        {
            // It did not open for them, as a door with a script of its own may decide. They look for a way again after a while.
            GD.Print($"OPENNV_NATIVE_DOOR_REFUSED actor={_state.Reference} door={procedure.Reference}");
            ResetDoorNavigation();
            InvalidatePackageRouteReceipt();
            _routeError = "The route door did not open.";
            _routeClock = NativeActorPackagePortal.RefusedDoorSeconds;
        }
        return true;
    }
}
