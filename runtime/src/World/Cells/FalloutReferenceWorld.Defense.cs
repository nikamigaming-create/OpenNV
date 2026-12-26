using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal enum FalloutArmorShown { None, Holds, Pierced }

internal readonly record struct FalloutActorDefense(float Threshold, float Resistance)
{
    internal float Absorb(FalloutPluginStack records, float damage, IReadOnlyList<FalloutAmmoEffect>? ammoEffects = null)
    {
        var threshold = Threshold;
        var resistance = Resistance;
        if (ammoEffects is not null)
            foreach (var effect in ammoEffects)
            {
                if (effect.Type == FalloutAmmoEffect.DamageResistance) resistance = effect.Apply(resistance);
                else if (effect.Type == FalloutAmmoEffect.DamageThreshold) threshold = effect.Apply(threshold);
            }
        var maximum = FalloutGameSettingFloats.Read(records, "fMaxArmorRating");
        var resisted = damage * (1 - Math.Clamp(resistance, 0, maximum) / 100);
        // Standalone Fallout 3 armor carries DR only. Threshold and its
        // minimum damage fraction belong to the New Vegas ruleset (incl. TTW).
        if (records.IsStandaloneFallout3) return Math.Max(0, resisted);
        return Math.Max(Least(records, damage, ammoEffects), resisted - Math.Max(0, threshold));
    }

    // Armor always lets a share through, taken of the blow before the ammunition has its say.
    private static float Least(FalloutPluginStack records, float damage, IReadOnlyList<FalloutAmmoEffect>? ammoEffects) =>
        FalloutAmmoEffect.DamageScale(ammoEffects) is > 0 and var scale ? damage / scale * FalloutGameSettingFloats.Read(records, "fMinDamMultiplier") : 0;

    /// <summary>What armor makes of a blow, as New Vegas shows it: stopped as far as armor ever can, got through by ammunition made for it, or neither.</summary>
    internal FalloutArmorShown Shown(FalloutPluginStack records, float damage, IReadOnlyList<FalloutAmmoEffect>? ammoEffects = null)
    {
        if (records.IsStandaloneFallout3 || Threshold <= 0 || damage <= 0) return FalloutArmorShown.None;
        var threshold = Threshold;
        foreach (var effect in ammoEffects ?? []) if (effect.Type == FalloutAmmoEffect.DamageThreshold) threshold = effect.Apply(threshold);
        if (threshold >= damage - Least(records, damage, ammoEffects)) return FalloutArmorShown.Holds;
        return threshold < Threshold ? FalloutArmorShown.Pierced : FalloutArmorShown.None;
    }
}

internal sealed partial class FalloutReferenceWorld
{
    private readonly FalloutActorDefenseResolver _actorDefense = new(records);
    /// <summary>What the armor of whoever the player struck last made of it.</summary>
    internal (FalloutFormKey Struck, FalloutArmorShown Armor, long Blow) LastArmorStruck { get; set; }
    internal FalloutActorDefense Defense(FalloutFormKey reference, int level, FalloutGlobalState globals)
    {
        var actor = Actor(reference);
        var equipped = EquippedArmor(reference, level, globals);
        var result = _actorDefense.Read(actor.Base, actor.Inventory!.Contents, equipped, actor.Templates);
        // DamageResist is AV18; AV12 is ActionPoints and cannot add armor.
        foreach (var effect in PerkModifiers(reference).Where(effect => effect.ActorValue is 18 or 76))
        {
            if (effect.Conditions.Count != 0 && !(ActorEffectCondition is { } ask && FalloutCondition.AllPass(effect.Conditions, value => ask(reference, value), evaluateRunOn: true))) continue;
            result = effect.ActorValue == 76 ? result with { Threshold = result.Threshold + effect.Amount } : result with { Resistance = result.Resistance + effect.Amount };
        }
        return result with { Threshold = result.Threshold + ActorTimed(reference, 76), Resistance = result.Resistance + ActorTimed(reference, 18) };
    }
}

internal sealed class FalloutActorDefenseResolver(FalloutPluginStack records)
{
    private readonly Dictionary<FalloutFormKey, FalloutActorDefense> _defenseSources = [];
    private readonly Dictionary<FalloutFormKey, FalloutArmorDefense> _armorDefense = [];
    private readonly Dictionary<FalloutFormKey, FalloutActorDefense> _armorEffects = [];
    private readonly FalloutAbilityModifiers _defenseAbilities = new(records);

    internal FalloutActorDefense Read(FalloutFormKey actor, FalloutPlayerInventory inventory, IReadOnlyList<FalloutFormKey> equipped,
        FalloutActorTemplateSelection? selection = null)
    {
        var effects = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(actor), 8, selection);
        if (!_defenseSources.TryGetValue(effects.FormKey, out var source))
        {
            var threshold = 0f;
            var resistance = 0f;
            foreach (var field in effects.ReadSubrecords().Where(field => field.Signature == "SPLO"))
            {
                if (field.Data.Length != 4) throw new InvalidDataException("Actor ability identity extent is invalid.");
                var spell = effects.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
                if (spell is null) continue;
                if (!_defenseAbilities.TryGetConstantModifiers(spell.Value, out var modifiers)) continue;
                foreach (var effect in modifiers)
                {
                    if (effect.ActorValue is not (18 or 76)) continue;
                    if (effect.Conditions.Count != 0) continue; // Whoever knows the world adds what depends on it.
                    if (effect.ActorValue == 76) threshold += effect.Amount; else resistance += effect.Amount;
                }
            }
            source = new(threshold, resistance);
            _defenseSources.Add(effects.FormKey, source);
        }
        var armorThreshold = 0f;
        var armorResistance = 0f;
        foreach (var key in equipped)
        {
            if (!_armorDefense.TryGetValue(key, out var armor))
                _armorDefense.Add(key, armor = FalloutArmorDefense.Read(records.GetEffective(key)));
            var item = inventory.Item(key)!;
            var condition = FalloutWeaponCondition.SelectedCondition(item);
            var factor = FalloutArmorDefense.ConditionShare(records, condition);
            armorThreshold += armor.Threshold * factor;
            armorResistance += armor.Resistance * factor;
            if (!_armorEffects.TryGetValue(key, out var modifiers))
            {
                var armorRecord = records.GetEffective(key);
                var threshold = 0f;
                var resistance = 0f;
                foreach (var field in armorRecord.ReadSubrecords().Where(field => field.Signature == "EITM"))
                {
                    if (field.Data.Length != 4) throw new InvalidDataException("Armor effect identity extent is invalid.");
                    var form = armorRecord.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
                    if (form is null) continue;
                    if (!_defenseAbilities.TryGetConstantModifiers(form.Value, out var armorModifiers)) continue;
                    foreach (var effect in armorModifiers)
                    {
                        if (effect.ActorValue is not (18 or 76)) continue;
                        if (effect.Conditions.Count != 0) continue;
                        if (effect.ActorValue == 76) threshold += effect.Amount; else resistance += effect.Amount;
                    }
                }
                modifiers = new(threshold, resistance);
                _armorEffects.Add(key, modifiers);
            }
            armorThreshold += modifiers.Threshold;
            armorResistance += modifiers.Resistance;
        }
        return new(source.Threshold + armorThreshold, source.Resistance + armorResistance);
    }
}
