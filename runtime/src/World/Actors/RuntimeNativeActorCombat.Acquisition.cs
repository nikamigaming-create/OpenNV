using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private object? _lastAcquisition;
    internal sealed class DetectionNotResidentException() : NotSupportedException("Detection observer is not yet resident.");

    private bool TryAcquireThreat(RuntimeNativePlayer? player)
    {
        _detectRange = DetectionRange();
        var warningDistance = _threat!.WarningDistance(_skeleton.UnitsToMetres);
        var candidateDistance = Math.Max(_detectRange, warningDistance);
        var maximumDistanceSquared = candidateDistance * candidateDistance;
        var candidates = new List<(FalloutFormKey Reference, RuntimeNativeActorCombat? Actor, float DistanceSquared)>();
        foreach (var candidate in CombatActors)
        {
            if (candidate == this || candidate.Dead || candidate._state.EssentialKnockout is not null || !candidate.EffectiveEnabled ||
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
        var letsPass = Routine?.NoWarning == true;
        // Eligibility comes from the winning actor and faction state, including
        // script changes. Nearest noticed eligibility is a deterministic initial
        // selection policy; retail threat weighting remains a separate owner.
        var decisions = new List<object>();
        var selected = false;
        foreach (var candidate in candidates.OrderBy(value => value.DistanceSquared)
                     .ThenBy(value => value.Reference.ToString(), StringComparer.Ordinal))
        {
            var relation = _world.ActorRelation(_state.Reference, candidate.Reference);
            var (initiates, warns) = _threat!.AcquisitionAt(relation, candidate.DistanceSquared,
                _detectRange, _skeleton.UnitsToMetres);
            warns &= !letsPass;
            var eligible = initiates || warns;
            bool? noticed = eligible ? Perceives(candidate.Actor, player) : null;
            decisions.Add(new { reference = candidate.Reference, candidate.DistanceSquared, relation, eligible, noticed, warns });
            if (noticed != true) continue;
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
            boundary = "source-faction-and-aggression-eligibility;nearest-noticed-selection;retail-threat-priority-unmatched"
        };
        return _state.Engagement is not null;
    }
}
