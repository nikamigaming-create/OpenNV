using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>What somebody at peace does about a shot or a noise whose cause they do not see: weapon in hand they go there, look round, and go back.</summary>
internal sealed partial class RuntimeNativeActorCombat
{
    // How long they look one way before they turn to another.
    private const double TurnEvery = 2;
    private float _lookTurn;
    private double _lookClock, _sinceHeard;
    private bool _staysPut;

    /// <summary>Lets be heard what this one does.</summary>
    private void MakeNoise(int level)
    {
        var at = _actor.GlobalPosition / _skeleton.UnitsToMetres;
        _world.Noises.Make(_state.Reference, at.X, -at.Z, at.Y, level, true);
    }

    private int WeaponLoudness => _world.Loudness(_enemyWeapon?.Form, _enemyWeapon is null ? (byte)0 : _state.Inventory?.Contents.WeaponModMask(_enemyWeapon.Form) ?? 0);

    private Vector3 NoisePlace(FalloutNoise noise) => new Vector3(noise.X, noise.Z, -noise.Y) * _skeleton.UnitsToMetres;

    private bool Hears(FalloutNoise noise)
    {
        if (noise.Cell is { } cell && !_world.SameTravelRegion(cell, _world.Placement(_state.Reference).Cell)) return false;
        var place = NoisePlace(noise);
        var distance = _actor.GlobalPosition.DistanceTo(place) / _skeleton.UnitsToMetres;
        var outdoors = _context?.Player()?.Outdoors == true;
        var perception = _world.ActorValue(_state.Reference, "perception");
        var rules = _world.DetectionRules;
        return rules.Hears(distance, outdoors, perception, Asleep, true, noise.Level) &&
            (rules.Hears(distance, outdoors, perception, Asleep, false, noise.Level) || OpenTo(place + Vector3.Up * _radius));
    }

    // Nothing solid between these ears and a spot; people in between do not count.
    private bool OpenTo(Vector3 spot)
    {
        using var query = NativeRays.Between(InteractionOrigin, spot, _mask, CollisionRids);
        using var hit = _actor.GetWorld3D().DirectSpaceState.IntersectRay(query);
        return hit.Count == 0 || hit["collider"].AsGodotObject() is Node collider && Find(collider) is not null || hit["position"].AsVector3().DistanceTo(spot) < 1;
    }

    /// <summary>Takes note of what was to be heard since the last time, and goes to look if it is worth it.</summary>
    private void Listen(RuntimeNativePlayer? player)
    {
        // On the way already, one more shot in the same fight does not turn them at once.
        if (_state.Investigation is not null && (_sinceHeard += LookEvery) < 1) return;
        _sinceHeard = 0;
        var last = _heard;
        _heard = _world.Noises.Order;
        if (last == _heard || _staysPut || Routine?.NoCombatAlert == true || _state.AggroWarning is not null || _threat is not { Aggression: > 0, Confidence: > 0 } || Harmless || Following || Asleep ||
            _context!.DialogueBusy?.Invoke(_state.Reference) == true) return;
        var self = _records.RuntimeFormKey(0x14);
        foreach (var noise in _world.Noises.Since(last))
        {
            // A trap has no side.
            if (noise.Maker == _state.Reference || FalloutActorEngagement.IsActorAttacker(_records, noise.Maker) && _world.ActorRelation(_state.Reference, noise.Maker) >= 2 || !Hears(noise)) continue;
            // Whoever is seen to have made it needs no looking for.
            var maker = noise.Maker == self ? null : CombatActor(noise.Maker);
            if (noise.AtMaker && (noise.Maker == self || maker is not null) && Perceives(maker, player)) continue;
            var place = Place(Floor(NoisePlace(noise)) ?? NoisePlace(noise));
            GD.Print($"OPENNV_NOISE_HEARD reference={_state.Reference} maker={noise.Maker} level={noise.Level} metres={_actor.GlobalPosition.DistanceTo(NoisePlace(noise)):0.0}");
            if (_state.Investigation is null) Cry("NormalToAlert", noise.Maker, 2);
            _state.Investigation = _state.Investigation?.Turns(noise.Maker, place) ?? new(noise.Maker, place);
            _lookClock = 0;
            return;
        }
    }

    private void AdvanceInvestigation(RuntimeNativePlayer? player, double delta)
    {
        if (_state.Investigation is not { } search) return;
        try { Investigate(search, player, delta); }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException or IOException)
        {
            // Whoever cannot do this goes on with what they did, and is not asked again.
            _staysPut = true;
            _state.EndInvestigation();
            GD.PushError($"OPENNV_NOISE_SEARCH_UNBOUND reference={_state.Reference} {error.Message}");
        }
    }

    private void Investigate(FalloutInvestigation search, RuntimeNativePlayer? player, double delta)
    {
        var maker = CombatActor(search.Maker);
        var place = Place(search.Place);
        var offset = place - _actor.GlobalPosition;
        var stuck = search.OnTheWay > TurnEvery && _routeError is not null && _routeFailures > 1 && _pursuitPath.Length == 0;
        var there = stuck || offset.Length() <= AtTheSpot;
        var (next, over) = search.Advance(delta, there, FalloutSearchPatience.Read(_records));
        if (over || _context!.DialogueBusy?.Invoke(_state.Reference) == true || (_lookClock -= delta) <= 0 && search.Looking > 0 && (search.Maker == _records.RuntimeFormKey(0x14) || maker is not null) && Perceives(maker, player))
        {
            Cry("AlertToNormal", null, 1);
            _state.EndInvestigation();
            return;
        }
        PrepareReadiness();
        StopPackageMotion();
        _enemyObject?.Root.Show();
        Vector3? destination = null;
        if (!there && search.Looking == 0)
        {
            // Whoever guards a post does not leave it for a noise.
            var guard = GuardPursuitRange();
            var goal = guard is { } area ? area.Limit(_actor.GlobalPosition, place) : place;
            if (goal is { } way) destination = PursuitTarget(way, delta, _radius * 2);
            if (guard is { } boundary && destination is { } waypoint) destination = boundary.Limit(_actor.GlobalPosition, waypoint);
        }
        else RetireUnusedPursuitSearch();
        var clip = destination.HasValue ? Clip(_movementPath, true) : _combatIdle!;
        if (destination is { } toward) TurnToward(toward, delta, stationary: false);
        else if (search.Looking == 0) TurnToward(place, delta);
        else
        {
            if (_lookClock <= 0)
            {
                _lookClock = TurnEvery;
                _lookTurn = Mathf.Tau * Moods.Randf();
            }
            TurnToward(_actor.GlobalPosition + new Vector3(MathF.Cos(_lookTurn), 0, MathF.Sin(_lookTurn)), delta);
        }
        Activity.SetAlerted(true);
        Activity.SetCombat(false);
        Activity.SetWeaponDrawn(_enemyWeapon is not null);
        Activity.SetMovement(running: destination.HasValue, sneaking: false);
        MoveActor(destination.HasValue ? clip.RootDisplacement(search.Seconds, next.Seconds) : Vector3.Zero, delta, destination);
        foreach (var key in clip.Events.Crossed(search.Seconds, next.Seconds, search.Seconds == 0)) _enemySounds!.Dispatch(key);
        PublishCombatPose(clip, clip.Time(next.Seconds), next.Seconds);
        var p = _actor.GlobalPosition;
        var q = _actor.GlobalBasis.Orthonormalized().GetRotationQuaternion();
        _state.Investigation = next with { Position = [p.X, p.Y, p.Z], Rotation = [q.X, q.Y, q.Z, q.W] };
    }

    // The weapon and the ways of moving with it are the same as in a fight, and stay ready for one.
    private void PrepareReadiness()
    {
        if (_engagementPrepared && !_engagementFleePrepared) return;
        if (_engagementPrepared) RetireCombatWeaponPresentation();
        _engagementPrepared = false;
        PrepareEngagement();
        _engagementPrepared = true;
        _engagementFleePrepared = false;
        _state.CaptureEngagement = CaptureEngagement;
    }

    private void StopLooking()
    {
        RetireDisplacedPursuit();
        Activity.SetAlerted(false);
        Activity.SetWeaponDrawn(false);
        Activity.SetMovement(false, false);
        if (_actor is CharacterBody3D body) body.Velocity = Vector3.Zero;
        _previousKnockbackVertical = 0;
        if (_actor is RuntimeNativeCreature creature) creature.ResumePackagesAfterCombat();
    }
}
