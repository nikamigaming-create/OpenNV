using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private FalloutBodyPartData? _harmedBody;

    /// <summary>What a blow costs the player's body once armour has stopped its part, and what it does to that armour.</summary>
    private void SufferBlow(float amount, float faced, float limb, FalloutWeaponDamage damage, byte part)
    {
        if (_scripts.References is { } world) amount = world.Arrives(amount, damage.By, PlayerKey, damage.With, damage.Blasted, SourcePlayerLevel, _globals);
        // Nobody is quite defenceless while an aimed volley plays and they cannot move.
        if (_player.VatsExecuting) amount *= _pluginStack.NumericSettings.Float("fVATSPlayerDamageMult");
        _harmedBody ??= FalloutBodyPartData.Read(_pluginStack.GetEffective(_pluginStack.RuntimeFormKey(0x1d)));
        var suffered = FalloutHitRules.PlayerSuffers(_pluginStack, _harmedBody, amount, damage.Whole ? null : part, limb);
        _vitals.Damage(suffered.Health, suffered.Limbs);
        if (!damage.Blasted) WearPlayerArmor(part, faced);
    }

    private void WearPlayerArmor(byte part, float faced)
    {
        try
        {
            var worn = _inventory.Equipped.Select(_pluginStack.RuntimeFormKey).Where(key => _pluginStack.GetEffective(key).Signature == "ARMO");
            if (FalloutArmorWear.Struck(_pluginStack, _inventory, worn, part, faced) is not { } piece) return;
            _inventory.Publish([piece]);
            // What has fallen to pieces is worn no longer.
            if (FalloutWeaponCondition.SelectedCondition(piece) <= 0) _ = _inventory.Unequip(_pluginStack, piece.FormKey);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
        { GD.PushError("OPENNV_ARMOR_WEAR_UNBOUND player " + error.Message); }
    }
}
