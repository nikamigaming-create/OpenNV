using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private RuntimeNativeActorCombat? _opponent;
    private IEnumerable<RuntimeNativeActorCombat> CombatActors
    {
        get
        {
            var nodes = _actor.GetTree().GetNodesInGroup(CombatActorsGroup);
            using var lifetime = (Godot.Collections.Array)nodes;
            foreach (var node in nodes)
                if (node is RuntimeNativeActorCombat actor && ReferenceEquals(actor._world, _world) &&
                    ReferenceEquals(actor._context, _context) && !actor.IsQueuedForDeletion()) yield return actor;
        }
    }

    /// <summary>Where the foe is, as far as this one knows.</summary>
    private Vector3 TargetPosition(RuntimeNativePlayer? player) => Astray && _spotSource is not null ? _spot : ActualTargetPosition(player);
    private Vector3 ActualTargetPosition(RuntimeNativePlayer? player) => _opponent?._actor.GlobalPosition ?? player!.GlobalPosition;
    private float TargetRadius(RuntimeNativePlayer? player) => _opponent?._radius ?? player!.CombatRadius;
    private float TargetMeleeExtent(RuntimeNativePlayer? player) => _opponent?.MeleeSurfaceExtent ?? player!.CombatMeleeExtent;
    private float TargetHealth(RuntimeNativePlayer? player) => _opponent is { } actor
        ? _world.Health(actor._state.Reference).Current : _context!.Vitals().ExactHitPoints;
    private Vector3 TargetPoint(RuntimeNativePlayer? player) => _opponent?.BodyTargetPoint() ?? player!.CombatTargetPoint;

    private Vector3 BodyTargetPoint()
    {
        var part = _world.BodyParts(_state.Reference).Parts.Single(value => value.Type == 0);
        return BodyPartTargetPoint(part);
    }

    private Vector3 BodyPartTargetPoint(FalloutBodyPart part)
    {
        // BPNT is the aiming target. BPNN can be a broad damage-region root
        // (for humanoid torso it is Bip01, below the visible chest).
        var bone = _skeleton.BoneIndex(string.IsNullOrEmpty(part.Target) ? part.Node : part.Target);
        if (bone < 0) throw new NotSupportedException($"Combat part {part.Type} has no source target bone.");
        return (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(bone)).Origin;
    }

    private object ObserveBodyTarget()
    {
        try
        {
            var part = _world.BodyParts(_state.Reference).Parts.Single(value => value.Type == 0);
            var position = BodyTargetPoint();
            return new
            {
                reference = _state.Reference.ToString(),
                partType = part.Type,
                node = string.IsNullOrEmpty(part.Target) ? part.Node : part.Target,
                position = new[] { position.X, position.Y, position.Z },
                regions = _world.BodyParts(_state.Reference).Parts.Select(value =>
                {
                    var target = BodyPartTargetPoint(value);
                    return new
                    {
                        partType = value.Type,
                        actorValue = value.ActorValue,
                        healthPercent = value.HealthPercent,
                        node = string.IsNullOrEmpty(value.Target) ? value.Node : value.Target,
                        position = new[] { target.X, target.Y, target.Z }
                    };
                }).ToArray(),
                owner = "source-BPNT-current-skeleton-pose",
                error = (string?)null
            };
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            return new { reference = _state.Reference.ToString(), owner = "source-BPNT-current-skeleton-pose", error = error.Message };
        }
    }

    private bool ResolveTarget(RuntimeNativePlayer? player)
    {
        var target = _state.Engagement!.Target;
        _opponent = target == _records.RuntimeFormKey(0x14) ? null :
            CombatActors.SingleOrDefault(actor => actor._state.Reference == target);
        if (_opponent is null && target != _records.RuntimeFormKey(0x14)) return false;
        if (_opponent is null && player is not { CollisionResident: true }) return false;
        if (_opponent is { } resident && !_context!.Resident(resident._actor.GlobalPosition)) return false;
        // Whoever lies knocked out is let be.
        if ((_opponent is { } actor && (actor.Dead || actor._state.EssentialKnockout is not null || !_world.IsEnabled(target))) || TargetHealth(player) <= 0)
        {
            EndEngagement();
            return false;
        }
        return true;
    }

    private void EndEngagement()
    {
        RetireUnusedPursuitSearch();
        // The target's authoritative departure ends this successful pursuit.
        // Do not leave its completed waypoints masquerading as package motion;
        // unresolved door actions and route failures retain their owners.
        if (_routeDoor is null && _routeError is null && _coarseRouteError is null)
        {
            _pursuitPath = [];
            _pursuitCursor = 0;
        }
        CaptureEngagement();
        _state.Engagement = null; ForgetFight();
        Activity.SetCombat(false); Activity.SetAlerted(false); Activity.SetWeaponDrawn(false);
        Activity.SetMovement(false, false);
        if (_actor is CharacterBody3D body) body.Velocity = Vector3.Zero;
        _previousKnockbackVertical = 0;
        _context?.DispatchEvent?.Invoke(_state.Reference, "OnCombatEnd");
        if (_actor is RuntimeNativeCreature creature) creature.ResumePackagesAfterCombat();
    }

    private void StopCombat()
    {
        ClearRadiusWarning();
        _routeSearch?.Dispose(); _routeSearch = null;
        _pursuitPath = []; _pursuitCursor = 0; _routeDoor = null;
        _routeClock = 0; _routeFailures = 0; _routeError = null;
        _opponent = null;
        EndEngagement();
    }

    private bool Following => _actor is RuntimeNativeNpc { FollowsPackageTarget: true } or RuntimeNativeCreature { FollowsPackageTarget: true };

    private bool TryCompanionCombat()
    {
        // A companion stands by the player against whoever has already gone for them: that is defence, whatever its package says of starting fights.
        if (!_state.PlayerTeammate || !Following && !PackageAllowsUnprovokedCombat()) return false;
        var playerKey = _records.RuntimeFormKey(0x14);
        var target = CombatActors.Where(actor => actor != this && !actor.Dead && actor.EffectiveEnabled && actor._state.EssentialKnockout is null && !actor._state.PlayerTeammate &&
                (actor._state.Engagement?.Target == playerKey ||
                 actor._state.Engagement is { } engagement && CombatActors.Any(friend => friend._state.Reference == engagement.Target && friend._state.PlayerTeammate)))
            .OrderBy(actor => actor._actor.GlobalPosition.DistanceSquaredTo(_actor.GlobalPosition)).FirstOrDefault();
        if (target is null) return false;
        var threat = CurrentThreat();
        if (_actor.GlobalPosition.DistanceTo(target._actor.GlobalPosition) > ThreatRadius(threat) ||
            !CanSeePoint(target.BodyTargetPoint(), target)) return false;
        if (!PackageAllowsUnprovokedCombat()) return false;
        _state.Engagement = new(target._state.Reference);
        _assistsReceived++;
        return true;
    }

    private bool CanSeeTarget(RuntimeNativePlayer? player) => !Astray && CanSeePoint(TargetPoint(player), _opponent);

    private int SightBone()
    {
        if (_actor is RuntimeNativeNpc) return _skeleton.BoneIndex("Bip01 Head");
        var parts = _world.BodyParts(_state.Reference).Parts;
        return _skeleton.BoneIndex((parts.SingleOrDefault(part => part.Type == 1) ?? parts.Single(part => part.Type == 0)).Node);
    }

    internal Vector3 DialogueTargetPoint
    {
        get
        {
            var bone = SightBone();
            if (bone < 0) throw new NotSupportedException("Dialogue actor has no source sight bone.");
            var position = (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(bone)).Origin;
            // A body-part node can be the accumulation root at the floor.
            // In that case frame the posed meshes attached to the part.
            // This is a camera target only. Sight and hits retain their own rays.
            if (_actor is RuntimeNativeCreature creature &&
                (_skeleton.Node.GetBoneParent(bone) < 0 || Math.Abs(position.Y - creature.GlobalPosition.Y) < .01f))
            {
                var bounds = creature.CurrentBoneWorldBound(_content, bone) ?? creature.CurrentWorldBound(_content);
                return new Vector3(bounds.Center.X, bounds.Center.Y, bounds.Center.Z);
            }
            return position;
        }
    }

    private bool CanSeePoint(Vector3 target, RuntimeNativeActorCombat? actor)
    {
        var head = SightBone();
        if (head < 0) throw new NotSupportedException("Actor sight requires its source head bone.");
        var eye = (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(head)).Origin;
        using var query = PhysicsRayQueryParameters3D.Create(eye, target, _mask, new(CollisionRids));
        using var hit = _actor.GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (hit.Count == 0) return true;
        if (hit["collider"].AsGodotObject() is not Node collider) return false;
        // A sight ray ends inside the target's physical body. That first
        // contact is visibility, including when the target is the player.
        // Other actors and world contacts still occlude the target.
        if (actor is not null) return Find(collider) == actor;
        return _context?.Player() is { } player && (collider == player || player.IsAncestorOf(collider));
    }

    internal Vector3 InteractionOrigin
    {
        get
        {
            if (_actor is RuntimeNativeNpc npc)
                return npc.HeadTargetPoint ?? throw new NotSupportedException("NPC portal activation has no source head pose.");
            var head = SightBone();
            if (head < 0) throw new NotSupportedException("Actor sight requires its source head bone.");
            return (_skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(head)).Origin;
        }
    }

    private Node? TargetContact(Vector3 origin)
    {
        if (_opponent is null) return null;
        using var query = PhysicsRayQueryParameters3D.Create(origin, _opponent.BodyTargetPoint(), _mask | _layer, new(CollisionRids));
        query.CollideWithAreas = true;
        query.HitFromInside = true;
        using var hit = _actor.GetWorld3D().DirectSpaceState.IntersectRay(query);
        return hit.Count != 0 && hit["collider"].AsGodotObject() is Node collider && Find(collider) == _opponent ? collider : null;
    }

    private string? _friendlySpreadBlocker;

    private bool FriendlyInsideSpread(RuntimeNativePlayer? player, Vector3 origin, Vector3 target, float launchExtentRadians)
    {
        _friendlySpreadBlocker = null;
        if (!float.IsFinite(launchExtentRadians)) throw new InvalidDataException("Friendly spread extent is invalid.");
        if (launchExtentRadians == 0) return false;
        var displacement = target - origin;
        var length = displacement.Length();
        var halfAngle = MathF.Abs(launchExtentRadians);
        if (halfAngle >= MathF.PI / 2) { _friendlySpreadBlocker = "unbounded-spread"; return true; }
        const int sides = 16;
        // Circumscribe the complete possible source spread, before drawing any
        // shot randomness or consuming ammunition. The native actor volumes
        // decide overlap; a clear center ray alone cannot protect a nearby ally.
        var radius = length * MathF.Tan(halfAngle) / MathF.Cos(MathF.PI / sides);
        using var cone = new ConvexPolygonShape3D
        {
            Points = Enumerable.Range(0, sides).Select(index => new Vector3(
                radius * MathF.Cos(index * MathF.Tau / sides), radius * MathF.Sin(index * MathF.Tau / sides), -length))
                .Prepend(Vector3.Zero).ToArray()
        };
        var direction = displacement.Normalized();
        using var query = new PhysicsShapeQueryParameters3D
        {
            Shape = cone,
            Transform = new(Basis.LookingAt(direction, MathF.Abs(direction.Dot(Vector3.Up)) < .99f ? Vector3.Up : Vector3.Right), origin),
            // World geometry has its own muzzle-line test. Including it in
            // this bounded actor query can fill every result with scenery
            // and incorrectly hold all shots in a densely built cell.
            CollisionMask = _layer | (player?.CollisionLayer ?? 0),
            CollideWithAreas = true,
            Exclude = new(CollisionRids)
        };
        var contacts = _actor.GetWorld3D().DirectSpaceState.IntersectShape(query, 128);
        if (contacts.Count == 128) { _friendlySpreadBlocker = "contact-query-saturated"; return true; }
        foreach (var hit in contacts)
        {
            if (hit["collider"].AsGodotObject() is not Node collider) continue;
            if (player is not null && (collider == player || player.IsAncestorOf(collider)) && _state.PlayerTeammate)
            { _friendlySpreadBlocker = "player"; return true; }
            var other = Find(collider);
            if (other is null || other == this || other == _opponent || other.Dead || !_world.IsEnabled(other._state.Reference)) continue;
            if (_state.PlayerTeammate && other._state.PlayerTeammate || _world.ActorRelation(_state.Reference, other._state.Reference) >= 2)
            { _friendlySpreadBlocker = other._state.Reference.ToString(); return true; }
        }
        return false;
    }
}
