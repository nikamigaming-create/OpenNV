using System.Buffers.Binary;
using System.Security.Cryptography;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutIngestibleEffect(int Index, FalloutFormKey Form, string Hash,
    uint Archetype, int ActorValue, uint Flags, float Magnitude, uint Duration,
    uint Area, uint Range, bool AdditionalPresentation, IReadOnlyList<FalloutCondition> Conditions, int Resistance = -1, FalloutFormKey? Script = null)
{
    internal uint EffectiveDuration => (Flags & 0x80) == 0 ? Duration : 0;
    internal int DeclaredActorValue { get; init; }
    /// <summary>The value that this works on. Some kinds of effect have one of their own, whatever is written beside them.</summary>
    internal int Value => Archetype switch { 11 => 48, 12 => 49, 13 => 50, 24 => 47, 36 => 51, _ => ActorValue };
}
internal sealed record FalloutIngestible(FalloutFormKey Form, string Hash, byte Flags,
    FalloutFormKey? Script, FalloutFormKey? Withdrawal, float AddictionChance,
    FalloutFormKey? Sound, IReadOnlyList<FalloutIngestibleEffect> Effects)
{
    internal byte? EnchantmentFlags { get; init; }
    internal static FalloutIngestible Read(FalloutPluginStack records, FalloutFormKey form)
    {
        var record = records.GetEffective(form);
        if (record.Signature is not ("ALCH" or "INGR")) throw new InvalidDataException("Consumed item is not an ingestible or ingredient.");
        var fields = record.ReadSubrecords().ToArray();
        var header = fields.Single(field => field.Signature == "ENIT").Data.Span;
        if (header.Length != (record.Signature == "INGR" ? 8 : 20))
            throw new NotSupportedException("Ingestible ENIT has an unsupported declaration extent.");
        if (record.Signature == "INGR" && (header[4] & ~3) != 0)
            throw new NotSupportedException("Ingredient flags require their additional source behavior owner.");
        var chance = record.Signature == "INGR" ? 0 : BinaryPrimitives.ReadSingleLittleEndian(header[12..]);
        if (!float.IsFinite(chance) || chance < 0) throw new InvalidDataException("Ingestible addiction chance is invalid.");
        var script = fields.SingleOrDefault(field => field.Signature == "SCRI").Data;
        if (script.Length is not (0 or 4)) throw new InvalidDataException("Ingestible script link is invalid.");
        return new(form, HashOf(record), header[4], script.IsEmpty ? null :
            record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(script.Span)),
            record.Signature == "INGR" ? null : record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(header[8..])), chance,
            record.Signature == "INGR" ? null : record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(header[16..])), ReadEffects(records, record, fields));
    }

    /// <summary>Reads what can be taken, received or be hit with, whichever of them it is.</summary>
    internal static FalloutIngestible ReadAny(FalloutPluginStack records, FalloutFormKey form) => records.GetEffective(form).Signature switch
    { "SPEL" => ReadActorEffect(records, form), "ENCH" => ReadWeaponEnchantment(records, form), _ => Read(records, form) };

    // Actor effects and consumables share EFID/EFIT/MGEF declarations, but
    // actor effects do not carry ALCH skill scaling or consume an inventory item.
    internal static FalloutIngestible ReadActorEffect(FalloutPluginStack records, FalloutFormKey form)
    {
        var record = records.GetEffective(form);
        if (record.Signature != "SPEL") throw new InvalidDataException("Actor effect is not SPEL.");
        var fields = record.ReadSubrecords().ToArray();
        var declarations = fields.Where(field => field.Signature == "SPIT").ToArray();
        if (declarations.Length != 1 || declarations[0].Data.Length != 16)
            throw new InvalidDataException("Actor effect needs one 16-byte SPIT declaration.");
        var header = declarations[0].Data.Span;
        // What somebody receives works the same for a spell, an illness, a power or a poison; the flags are about aiming it at others.
        if (BinaryPrimitives.ReadUInt32LittleEndian(header) is not (<= 5 or 10))
            throw new NotSupportedException("Actor effect is of a type that no game has.");
        var effects = ReadEffects(records, record, fields);
        if (effects.Count == 0) throw new InvalidDataException("Actor effect has no source effects.");
        return new(form, HashOf(record), 0, null, null, 0, null, effects);
    }

    internal static FalloutIngestible ReadWeaponEnchantment(FalloutPluginStack records, FalloutFormKey form)
    {
        var record = records.GetEffective(form);
        if (record.Signature != "ENCH") throw new NotSupportedException("Touch delivery requires a weapon ENCH declaration.");
        var fields = record.ReadSubrecords().ToArray();
        var declarations = fields.Where(field => field.Signature == "ENIT").ToArray();
        if (declarations.Length != 1 || declarations[0].Data.Length != 16)
            throw new InvalidDataException("Weapon enchantment requires one 16-byte ENIT.");
        if (BinaryPrimitives.ReadUInt32LittleEndian(declarations[0].Data.Span) != 2)
            throw new NotSupportedException("Touch delivery requires the weapon enchantment type.");
        var effects = ReadEffects(records, record, fields);
        if (effects.Count == 0) throw new InvalidDataException("Weapon enchantment has no source effects.");
        var flags = declarations[0].Data.Span[12];
        if ((flags & ~7) != 0) throw new NotSupportedException("Weapon enchantment has unbound source flags.");
        return new(form, HashOf(record), 0, null, null, 0, null, effects) { EnchantmentFlags = flags };
    }

    private static IReadOnlyList<FalloutIngestibleEffect> ReadEffects(FalloutPluginStack records,
        FalloutPluginRecord record, FalloutPluginSubrecord[] fields)
    {
        var effects = new List<FalloutIngestibleEffect>();
        for (var index = 0; index < fields.Length; index++)
        {
            if (fields[index].Signature != "EFID") continue;
            if (fields[index].Data.Length != 4) throw new InvalidDataException("Ingestible EFID extent is invalid.");
            var named = record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(fields[index].Data.Span));
            // Numbers below 0x800 are the program's own. Every chem still names one there that no file has, works on no value (-1) and
            // was once the craving, which the chem's own withdrawal has since taken over. It does nothing.
            if (named.ObjectId < 0x800 && !records.TryGetEffective(named, out _)) continue;
            var effect = records.GetEffective(named);
            if (effect.Signature != "MGEF") throw new InvalidDataException("Ingestible effect is not MGEF.");
            var end = index + 1;
            while (end < fields.Length && fields[end].Signature != "EFID") end++;
            var group = fields[(index + 1)..end];
            var data = group.Single(field => field.Signature == "EFIT").Data.Span;
            var definitionData = effect.ReadSubrecords().Single(field => field.Signature == "DATA").Data;
            var definition = definitionData.Span;
            if (data.Length != 20 || definition.Length != 72)
                throw new NotSupportedException("Ingestible effect requires EFIT(20)/MGEF DATA(72).");
            if (group.Any(field => field.Signature is not ("EFIT" or "CTDA")))
                throw new NotSupportedException("Ingestible effect has an unbound script/data extension.");
            var flags = BinaryPrimitives.ReadUInt32LittleEndian(definition);
            var archetype = BinaryPrimitives.ReadUInt32LittleEndian(definition[64..]);
            var script = archetype == 1 ? effect.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(definition[8..])) : null;
            var presentation = archetype != 1 && BinaryPrimitives.ReadUInt32LittleEndian(definition[8..]) != 0 ||
                BinaryPrimitives.ReadUInt16LittleEndian(definition[20..]) != 0 ||
                new[] { 24, 32, 36, 40, 44, 48, 52 }.Any(offset =>
                    BinaryPrimitives.ReadUInt32LittleEndian(definitionData.Span[offset..]) != 0) ||
                effect.ReadSubrecords().Any(field => field.Signature == "MODL" && field.Data.Span.IndexOfAnyExcept((byte)0) >= 0);
            effects.Add(new(effects.Count, effect.FormKey, HashOf(effect), BinaryPrimitives.ReadUInt32LittleEndian(definition[64..]),
                BinaryPrimitives.ReadInt32LittleEndian((flags & 0x180000) != 0 ? data[16..] : definition[68..]), flags,
                BinaryPrimitives.ReadUInt32LittleEndian(data), BinaryPrimitives.ReadUInt32LittleEndian(data[8..]),
                BinaryPrimitives.ReadUInt32LittleEndian(data[4..]), BinaryPrimitives.ReadUInt32LittleEndian(data[12..]), presentation,
                group.Where(field => field.Signature == "CTDA").Select(field => FalloutCondition.Read(record, field.Data.Span)).ToArray(),
                BinaryPrimitives.ReadInt32LittleEndian(definition[16..]), script)
            { DeclaredActorValue = BinaryPrimitives.ReadInt32LittleEndian(data[16..]) });
            index = end - 1;
        }
        return effects;
    }

    private static string HashOf(FalloutPluginRecord record) => Convert.ToHexString(SHA256.HashData(record.ReadData()));
}
