using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

/// <summary>When somebody has a reason to open their mouth.</summary>
internal sealed partial class RuntimeNativeActorCombat
{
    private static readonly RandomNumberGenerator Moods = new();
    private FalloutFormKey? _foeBefore;
    private bool _warnedBefore, _useless, _fledBefore;
    private readonly HashSet<FalloutFormKey> _mourned = [];
    private float _healthBefore = 1;
    private double _nextCry, _nextHello = Moods.RandfRange(0, 4), _nextChatter = Moods.RandfRange(5, 60), _nextLook;

    private bool Cry(string occasion, FalloutFormKey? target, int weight) => _world.Shout?.Invoke(_state.Reference, occasion, target, weight) == true;

    private double Between(string name) => Moods.RandfRange(_records.NumericSettings.Float(name + "MinElapsedTime"), _records.NumericSettings.Float(name + "MaxElapsedTime"));

    /// <summary>What a blow makes of whoever it lands on, and of their friends.</summary>
    private void CryOut(FalloutFormKey attacker, bool died, bool crippled, bool knocked)
    {
        if (died)
        {
            Cry("Death", attacker, 4);
            var friend = CombatActors.Where(other => other != this && !other.Dead && other._actor.GlobalPosition.DistanceSquaredTo(_actor.GlobalPosition) < 400 &&
                    _world.ActorRelation(other._state.Reference, _state.Reference) >= 2)
                .MinBy(other => other._actor.GlobalPosition.DistanceSquaredTo(_actor.GlobalPosition));
            friend?.Cry("DeathResponse", _state.Reference, 2);
            return;
        }
        var health = _world.Health(_state.Reference);
        var left = health.Current / Math.Max(1, health.Base + health.Permanent + health.Temporary);
        var before = _healthBefore;
        _healthBefore = left;
        if (crippled && Cry("Crippled", attacker, 3) || knocked && Cry("KnockedBack", attacker, 3) || before > .25f && left <= .25f && Cry("HealthQuarter", attacker, 3) ||
            before > .5f && left <= .5f && Cry("HealthHalf", attacker, 3)) return;
        // A scratch is not worth a word, and the odds of one grow with what the blow took.
        var share = before - left;
        var lost = share * Math.Max(1, health.Base + health.Permanent + health.Temporary);
        if (share > _records.NumericSettings.Float("fCombatSpeakHitThreshold") && Moods.Randf() < lost * _records.NumericSettings.Float("fCombatSpeakHitChance")) Cry("Hit", attacker, 2);
    }

    private void AdvanceShouts(RuntimeNativePlayer? player, double delta)
    {
        if (_world.Shout is null || player is null || Dead) return;
        var foe = _state.Engagement?.Target;
        var warned = _state.AggroWarning is not null;
        if (foe != _foeBefore)
        {
            if (foe is { } found && _foeBefore is null)
            {
                Cry(_warnedBefore ? "AlertToCombat" : "NormalToCombat", found, 2);
                _nextCry = Between("fCombatDialogueAttack");
                CombatActors.FirstOrDefault(other => other != this && other._state.Engagement?.Target == found && other._actor.GlobalPosition.DistanceSquaredTo(_actor.GlobalPosition) < 400)
                    ?.Cry("StartCombatResponse", _state.Reference, 1);
            }
            else if (foe is null && _foeBefore is not null && _gaveUp) Cry("LostToNormal", null, 2);
            else if (foe is null && _foeBefore is { } lost) Cry(lost == _records.RuntimeFormKey(0x14) ? _context!.Vitals().HitPoints <= 0 ? "CombatToNormal" : "CombatToLost" :
                _world.IsDead(lost) ? "CombatToNormal" : "CombatToLost", lost, 2);
            _foeBefore = foe;
        }
        if (warned != _warnedBefore)
        {
            _warnedBefore = warned;
            if (warned)
            {
                if (!Cry("GuardTrespass", _state.AggroWarning!.Target, 2)) Cry("NormalToAlert", _state.AggroWarning!.Target, 2);
            }
            else if (foe is null) Cry("AlertToNormal", null, 1);
        }
        var flees = foe is not null && _state.Engagement?.Action == "flee";
        if (flees != _fledBefore)
        {
            _fledBefore = flees;
            if (flees && Cry("Flee", foe, 3)) return;
        }
        if (foe is { } enemy)
        {
            if ((_nextCry -= delta) > 0) return;
            _nextCry = Between("fCombatDialogueAttack");
            Cry(flees ? "Flee" : Astray ? "LostIdle" : "Attack", enemy, 1);
            return;
        }
        if (warned && (_nextCry -= delta) <= 0)
        {
            _nextCry = Between("fCombatDialogueAttack");
            Cry("AlertIdle", _state.AggroWarning!.Target, 1);
        }
        if (warned || (_nextLook -= delta) > 0) return;
        _nextLook = .4;
        _nextHello -= .4;
        _nextChatter -= .4;
        var away = player.GlobalPosition - _actor.GlobalPosition;
        var near = away.Length();
        if (near > 20 || player.ModalInput || _world.GetSleeping(_state.Reference) != 0) return;
        var ahead = -_actor.GlobalBasis.Z;
        // A body lying in sight is remarked on once by whoever comes across it.
        var body = CombatActors.FirstOrDefault(other => other != this && other.Dead && !_mourned.Contains(other._state.Reference) &&
            other._actor.GlobalPosition.DistanceSquaredTo(_actor.GlobalPosition) < 64 && ahead.Dot(other._actor.GlobalPosition - _actor.GlobalPosition) > 0);
        if (body is not null && _mourned.Add(body._state.Reference) && Cry("Corpse", body._state.Reference, 1)) return;
        if (_nextHello <= 0 && near <= Math.Max(1.5f, _records.NumericSettings.Float("fAIMinGreetingDistance") * _skeleton.UnitsToMetres) && ahead.Dot(away) > 0)
        {
            // Whoever has greeted the player does not do it again for as long as the game says; whoever has nothing to say is asked again soon.
            _nextHello = Cry("HELLO", _records.RuntimeFormKey(0x14), 1) ? Math.Max(5, _records.NumericSettings.Float("fAIGreetingTimer")) : 2;
            return;
        }
        if (_nextChatter > 0) return;
        _nextChatter = Moods.RandfRange(_records.NumericSettings.Float("fIdleChatterCommentTimer"), _records.NumericSettings.Float("fIdleChatterCommentTimerMax"));
        var fight = CombatActors.FirstOrDefault(other => other != this && !other.Dead && other._state.Engagement is not null && other._actor.GlobalPosition.DistanceSquaredTo(_actor.GlobalPosition) < 900);
        if (fight is not null) Cry("ObserveCombat", fight._state.Reference, 1); else Cry("IdleChatter", null, 0);
    }
}
