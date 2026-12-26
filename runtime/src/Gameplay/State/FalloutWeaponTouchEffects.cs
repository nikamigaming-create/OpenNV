using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

// WEAP EITM is delivered by an actual contact, with the victim as CTDA
// subject and the attacker as target. Tooltip-only declarations have no
// runtime effect; their editor names are not a gameplay dispatch table.
internal static class FalloutWeaponTouchEffects
{
    internal static FalloutIngestible? Read(FalloutPluginStack records, FalloutFormKey weapon)
    {
        var record = records.GetEffective(weapon);
        if (record.Signature != "WEAP") throw new InvalidDataException("Weapon effect delivery requires WEAP.");
        var fields = record.ReadSubrecords().Where(field => field.Signature == "EITM").ToArray();
        if (fields.Length == 0) return null;
        if (fields.Length != 1 || fields[0].Data.Length != 4)
            throw new InvalidDataException("Weapon object effect requires one four-byte EITM.");
        var form = record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(fields[0].Data.Span));
        return form is { } source ? FalloutIngestible.ReadWeaponEnchantment(records, source) : null;
    }

    internal static FalloutIngestible Select(FalloutIngestible source, Func<FalloutCondition, float> condition)
    {
        var effects = source.Effects.Where(effect => (effect.Flags & 0x2000) == 0 &&
            FalloutCondition.AllPass(effect.Conditions, condition, evaluateRunOn: true)).ToArray();
        // Select before admission: a robot-only script is not an active effect
        // on a creature. Admit the complete active set before any AV mutation.
        foreach (var effect in effects)
        {
            if (effect.Archetype != 1) FalloutIngestibleApplications.Validate(effect);
            if (!float.IsFinite(effect.Magnitude) || effect.Magnitude < 0)
                throw new InvalidDataException("Weapon touch effect magnitude is invalid.");
        }
        return source with { Effects = effects.Select(effect => effect with { Conditions = [] }).ToArray() };
    }

    /// <summary>Harm that is done at once and that nothing weakens. It goes the way of any other wound; everything else is received as an effect.</summary>
    internal static bool Wound(FalloutIngestibleEffect effect) => effect is { Archetype: 0, ActorValue: 16, EffectiveDuration: 0, Resistance: -1 } && (effect.Flags & 6) == 4;

    internal static float HealthDamage(FalloutIngestible selected)
    {
        var amount = selected.Effects.Where(Wound).Sum(effect => (effect.Flags & 0x100) == 0 ? effect.Magnitude : 0);
        return float.IsFinite(amount) && amount >= 0 ? amount :
            throw new InvalidDataException("Weapon effect health damage exceeds finite storage.");
    }

    internal static FalloutIngestible Rest(FalloutIngestible selected) => selected with { Effects = selected.Effects.Where(effect => !Wound(effect)).ToArray() };
}
