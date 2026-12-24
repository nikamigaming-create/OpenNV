using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    internal FalloutFormKey TouchEffectTarget => _state.Reference;
    internal Godot.Node3D TouchEffectBody => _actor;
    internal void ReceiveHostileTouch(FalloutFormKey attacker) => Provoke(attacker);

    private string? _weaponTouchError;

    internal Action PrepareTouchHealthDamage(float amount, FalloutFormKey attacker, int level, FalloutGlobalState globals)
    {
        if (!float.IsFinite(amount) || amount < 0) throw new InvalidDataException("Touch health magnitude is invalid.");
        var torso = _world.BodyParts(_state.Reference).Parts.Single(part => part.Type == 0);
        _ = _world.Health(_state.Reference);
        var used = false;
        return () =>
        {
            if (used) throw new InvalidOperationException("Touch health delivery was already consumed.");
            used = true;
            if (Dead || !EffectiveEnabled || amount == 0) return;
            if (amount >= _world.Health(_state.Reference).Current) PrepareDeath();
            var hit = _world.DamageActor(_state.Reference, attacker, torso.Type, amount, 0, level, globals, healthOnly: true);
            if (hit.Died) BeginDeath();
            else if (hit.HealthDamage > 0)
            {
                Provoke(attacker);
                RequestHitReaction(hit, -1);
            }
        };
    }

    private void ReceiveWeaponTouchEffects(FalloutFormKey attacker, FalloutFormKey weapon, int level, FalloutGlobalState globals)
    {
        try
        {
            if (Dead) return;
            // People fight on while the player is between two places. Nobody can weigh an effect before the game is up.
            if ((_context?.Effects?.Invoke() ?? _context?.Player()) is not { } player) return;
            Receive(player.SelectWeaponTouchEffects(_state.Reference, attacker, weapon));
            if (!Dead && _records.RuntimeFormId(attacker) == 0x14 && player.TakeWeaponPoison?.Invoke(weapon) is { } poison)
                Receive(player.SelectDeliveredTouchEffects(_state.Reference, attacker, poison));

            void Receive(FalloutIngestible? selected)
            {
                if (selected is null || selected.Effects.Count == 0) return;
                var health = PrepareTouchHealthDamage(FalloutWeaponTouchEffects.HealthDamage(selected), attacker, level, globals);
                var values = FalloutWeaponTouchEffects.Rest(selected);
                var apply = values.Effects.Count == 0 ? null : player.PrepareTouchEnchantment(_state.Reference, attacker, values);
                health();
                if (!Dead) apply?.Invoke();
                if (!Dead && selected.Effects.Any(effect => (effect.Flags & 1) != 0)) ReceiveHostileTouch(attacker);
            }
            _weaponTouchError = null;
        }
        catch (Exception error)
        {
            // The ordinary weapon hit has already been consumed and recorded.
            // Retain a distinct effect error; never retry the damage transaction.
            _weaponTouchError = error.Message;
            Godot.GD.PushError($"OPENNV_WEAPON_TOUCH_UNBOUND target={_state.Reference} caster={attacker} weapon={weapon} {error.Message}");
        }
    }
}
