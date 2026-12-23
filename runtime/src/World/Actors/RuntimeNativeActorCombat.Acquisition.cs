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
                CanSeePoint(player.CombatTargetPoint, null) && NoticesCrouched(player);
        }
        var seen = CombatActors.SingleOrDefault(actor => actor._state.Reference == target) ??
            throw new NotSupportedException($"No resident detection target for {target}.");
        if (seen == this || seen.Dead || !seen.EffectiveEnabled) return false;
        if (!_context.Resident(seen._actor.GlobalPosition)) throw new NotSupportedException("Detection target needs resident collision.");
        return _actor.GlobalPosition.DistanceSquaredTo(seen._actor.GlobalPosition) <= range * range &&
            CanSeePoint(seen.BodyTargetPoint(), seen);
    }

    internal FalloutFormKey Who => _state.Reference;
    internal bool FightsPlayer => _state.Engagement?.Target == _records.RuntimeFormKey(0x14);
    internal bool WarnsPlayer => _state.AggroWarning?.Target == _records.RuntimeFormKey(0x14);

    /// <summary>Everybody near who sees the player at this moment.</summary>
    internal static IReadOnlyList<RuntimeNativeActorCombat> Onlookers(SceneTree tree, FalloutFormKey player)
    {
        var nodes = tree.GetNodesInGroup(CombatActorsGroup); using var lifetime = (Godot.Collections.Array)nodes;
        return [.. nodes.OfType<RuntimeNativeActorCombat>().Where(actor => !actor.IsQueuedForDeletion() && actor.Notices(player))];
    }

    private bool Notices(FalloutFormKey target)
    {
        try { return _world.GetSleeping(_state.Reference) < 3 && Detects(target); }
        catch (NotSupportedException) { return false; }
    }

    /// <summary>Whether a blow from somebody would come out of nowhere.</summary>
    private bool Unaware(FalloutFormKey attacker)
    {
        if (Dead || _state.Engagement is not null) return false;
        try { return !Detects(attacker); }
        catch (NotSupportedException) { return false; }
    }

    // Whoever goes crouched is noticed by how good they are at it, how far off they are, whether they stand in front,
    // how light it is there and what noise they make.
    private bool NoticesCrouched(RuntimeNativePlayer player)
    {
        if (!player.Activity.Sneaking) return true;
        float Setting(string name) => _records.NumericSettings.Float(name);
        var toward = player.GlobalPosition - _actor.GlobalPosition; var distance = toward.Length();
        var reach = DetectionRange() * (player.Outdoors ? Setting("fSneakExteriorDistanceMult") : 1);
        var near = MathF.Pow(Math.Max(0, (reach - distance) / reach), Setting("fSneakDistanceAttenuationExponent"));
        var ahead = -_actor.GlobalBasis.Z; ahead.Y = 0; toward.Y = 0;
        var seen = toward.LengthSquared() < .0001f || Mathf.RadToDeg(ahead.AngleTo(toward)) < Setting("fDetectionViewCone") / 2;
        var perception = Setting("fSneakPerceptionSkillMin") + (Setting("fSneakPerceptionSkillMax") - Setting("fSneakPerceptionSkillMin")) *
            Math.Clamp(_world.ActorValue(_state.Reference, "perception"), 0, 10) / 10;
        var score = Setting("fSneakBaseValue") + Setting("fSneakSkillMult") * (perception * near - Math.Clamp(player.SneakSkill, 0, 100));
        if (_state.AggroWarning is not null) score += Setting("fSneakSkillMult") * perception * near * Setting("fSneakAlertMod");
        if (seen) score += near * Setting("fSneakLightMult") * player.LightOnPlayer;
        var speed = new Vector2(player.Velocity.X, player.Velocity.Z).Length();
        if (speed > .05f)
            score += near * (seen ? 1 : Setting("fSneakSoundLosMult")) * Setting("fSneakSoundsMult") * Setting("fSneakBootWeightBase") *
                (player.Running && !player.RunsSilently ? Setting("fSneakRunningMult") : 1) + (player.Running && !player.RunsSilently && seen ? near * 100 * Setting("fSneakLightRunMult") : 0);
        return score >= Setting("fSneakSeenMin");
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
            if (visible != true || candidate.Actor is null && !NoticesCrouched(player!)) continue;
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
