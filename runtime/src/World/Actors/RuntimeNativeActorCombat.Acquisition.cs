using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private object? _lastAcquisition;
    internal sealed class DetectionNotResidentException() : NotSupportedException("Detection observer is not yet resident.");

    private float DetectionRange()
    {
        var range = FalloutGameSettingFloats.Read(_records, "fSneakMaxDistance") * _skeleton.UnitsToMetres;
        if (!float.IsFinite(range) || range <= 0) throw new InvalidDataException("Actor detection distance is invalid.");
        return range;
    }

    // Use the same resident actor, body sight test and distance as visual
    // acquisition. Detection is independent of hostility and never starts
    // combat. A pending sound event by itself says nothing about visibility.
    internal bool Detects(FalloutFormKey target)
    {
        if (Dead || !EffectiveEnabled || _state.Unconscious) return false;
        if (_context is null || !_actor.IsInsideTree() || !_context.Resident(_actor.GlobalPosition))
            throw new DetectionNotResidentException();
        var range = DetectionRange();
        if (target == _records.RuntimeFormKey(0x14))
        {
            var player = _context.Player() ?? throw new NotSupportedException("Detection has no published player.");
            if (!player.CollisionResident) throw new NotSupportedException("Player detection needs resident collision.");
            range *= player.Visibility?.Invoke() ?? 1;
            return _context.Vitals().HitPoints > 0 && range > 0 &&
                _actor.GlobalPosition.DistanceSquaredTo(player.GlobalPosition) <= range * range &&
                CanSeePoint(player.CombatTargetPoint, null);
        }
        var seen = CombatActors.SingleOrDefault(actor => actor._state.Reference == target) ??
            throw new NotSupportedException($"No resident detection target for {target}.");
        if (seen == this || seen.Dead || !seen.EffectiveEnabled) return false;
        if (!_context.Resident(seen._actor.GlobalPosition)) throw new NotSupportedException("Detection target needs resident collision.");
        return _actor.GlobalPosition.DistanceSquaredTo(seen._actor.GlobalPosition) <= range * range &&
            CanSeePoint(seen.BodyTargetPoint(), seen);
    }

    private bool TryAcquireThreat(RuntimeNativePlayer? player)
    {
        _detectRange = DetectionRange();
        var warningDistance = _threat!.WarningDistance(_skeleton.UnitsToMetres);
        var candidateDistance = Math.Max(_detectRange, warningDistance);
        var maximumDistanceSquared = candidateDistance * candidateDistance;
        var candidates = new List<(FalloutFormKey Reference, RuntimeNativeActorCombat? Actor, float DistanceSquared)>();
        foreach (var candidate in CombatActors)
        {
            if (candidate == this || candidate.Dead || !candidate.EffectiveEnabled ||
                !_context!.Resident(candidate._actor.GlobalPosition)) continue;
            var distance = _actor.GlobalPosition.DistanceSquaredTo(candidate._actor.GlobalPosition);
            if (distance <= maximumDistanceSquared) candidates.Add((candidate._state.Reference, candidate, distance));
        }
        if (player is { CollisionResident: true } && _context!.Vitals().HitPoints > 0)
        {
            var distance = _actor.GlobalPosition.DistanceSquaredTo(player.GlobalPosition);
            var seen = player.Visibility?.Invoke() ?? 1;
            if (seen > 0 && distance <= maximumDistanceSquared * seen * seen) candidates.Add((_records.RuntimeFormKey(0x14), null, distance));
        }
        // Eligibility comes from the winning actor and faction state, including
        // script changes. Nearest visible eligibility is a deterministic initial
        // selection policy; retail threat weighting remains a separate owner.
        var decisions = new List<object>();
        var selected = false;
        foreach (var candidate in candidates.OrderBy(value => value.DistanceSquared)
                     .ThenBy(value => value.Reference.ToString(), StringComparer.Ordinal))
        {
            var relation = _world.ActorRelation(_state.Reference, candidate.Reference);
            var (initiates, warns) = _threat!.AcquisitionAt(relation, candidate.DistanceSquared,
                _detectRange, _skeleton.UnitsToMetres);
            var eligible = initiates || warns;
            bool? visible = eligible ? CanSeePoint(candidate.Actor?.BodyTargetPoint() ?? player!.CombatTargetPoint, candidate.Actor) : null;
            decisions.Add(new { reference = candidate.Reference, candidate.DistanceSquared, relation, eligible, visible, warns });
            if (visible != true) continue;
            if (!PackageAllowsUnprovokedCombat()) continue;
            selected = true;
            _relation = relation;
            if (initiates || candidate.DistanceSquared <= warningDistance * warningDistance / 4)
            {
                _state.AggroWarning = null;
                _state.Engagement = new(candidate.Reference);
            }
            else if (_state.AggroWarning?.Target != candidate.Reference)
            {
                _state.AggroWarning = new(candidate.Reference, RemainingSeconds: WarningInterval);
            }
            break;
        }
        if (!selected) ClearRadiusWarning();
        _lastAcquisition = new
        {
            radius = candidateDistance,
            detectionDistance = _detectRange,
            warningDistance,
            candidates = candidates.Count,
            decisions,
            selected = _state.Engagement?.Target,
            warning = _state.AggroWarning,
            boundary = "source-faction-and-aggression-eligibility;nearest-visible-selection;retail-threat-priority-unmatched"
        };
        return _state.Engagement is not null;
    }
}
