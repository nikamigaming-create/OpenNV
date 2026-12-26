using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>Weighs now and then who is winning. Whoever sees too little left on their own side runs, and stays away for a while.</summary>
internal sealed partial class RuntimeNativeActorCombat
{
    private double _untilWeighed;
    private bool _outmatched, _weighing;
    private double _shaken;

    private bool Flees => _threat!.Confidence == FalloutCourage.Cowardly || _outmatched;

    private double Strength()
    {
        var health = _world.Health(_state.Reference);
        return FalloutCourage.Strength(_world.ActorLevel(_state.Reference), health.Current, health.Base + health.Permanent + health.Temporary);
    }

    private double PlayerStrength()
    {
        var vitals = _context!.Vitals();
        return FalloutCourage.Strength(_context.Level(), vitals.ExactHitPoints, vitals.MaximumHitPoints);
    }

    private void WeighFight(RuntimeNativePlayer? player, double delta)
    {
        var every = _records.NumericSettings.Float("fCombatThreatRatioUpdateTime");
        if (!_weighing)
        {
            // Whoever has just run from a fight goes on running when they are found again.
            _weighing = true;
            _untilWeighed = every;
            _outmatched = (_state.Engagement!.Action == "flee" || _shaken > 0) && _threat!.Confidence is not (FalloutCourage.Cowardly or FalloutCourage.Foolhardy);
            _shaken = 0;
        }
        if ((_untilWeighed -= delta) > 0) return;
        _untilWeighed = every;
        var confidence = _threat!.Confidence;
        if (confidence is FalloutCourage.Cowardly or FalloutCourage.Foolhardy || !CanRun)
        {
            _outmatched = false;
            return;
        }
        var self = _records.RuntimeFormKey(0x14);
        var target = _state.Engagement!.Target;
        var radius = _records.NumericSettings.Float("fCombatFleeTargetGatherRadius") * _skeleton.UnitsToMetres;
        double own = Strength(), theirs = target == self ? PlayerStrength() : _opponent!.Strength();
        // The player counts for those who follow them, and for those whom they attack together with their followers.
        if (player is { CollisionResident: true } && target != self && player.GlobalPosition.DistanceTo(_actor.GlobalPosition) <= radius)
            if (_state.PlayerTeammate) own += PlayerStrength(); else if (_opponent!._state.PlayerTeammate) theirs += PlayerStrength();
        foreach (var other in CombatActors)
        {
            if (other == this || other == _opponent || other.Dead || !other.EffectiveEnabled || other._state.Engagement is not { } fight || other._state.EssentialKnockout is not null ||
                other._actor.GlobalPosition.DistanceTo(_actor.GlobalPosition) > radius) continue;
            if (_state.PlayerTeammate && other._state.PlayerTeammate || fight.Target == target && _world.ActorRelation(_state.Reference, other._state.Reference) != 1) own += other.Strength();
            else if (fight.Target == _state.Reference || other._state.PlayerTeammate && (target == self || _opponent!._state.PlayerTeammate)) theirs += other.Strength();
        }
        var runs = FalloutCourage.Runs(_records, confidence, own, theirs);
        if (runs != _outmatched) GD.Print($"OPENNV_COMBAT_WEIGHED reference={_state.Reference} confidence={confidence} own={own:0.0} theirs={theirs:0.0} flees={runs}");
        _outmatched = runs;
    }

    // What is bolted down has nowhere to go.
    private bool CanRun => _movementPath.Length != 0 && !_movementPath.EndsWith("mtidle.kf", StringComparison.OrdinalIgnoreCase) && !HeldStill;

    private void ForgetFight()
    {
        if (_outmatched) _shaken = _records.NumericSettings.Float("fCombatFleeWaitTime");
        _outmatched = _weighing = false;
        _struckBy = null;
        _spotSource = null;
        _sinceLooked = LookEvery;
    }
}
