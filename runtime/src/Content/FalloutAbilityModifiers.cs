using System.Buffers.Binary;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutAbilityModifier(FalloutFormKey Spell, FalloutFormKey Effect, int ActorValue,
    float Amount, IReadOnlyList<FalloutCondition> Conditions, FalloutActorValuePool Pool = FalloutActorValuePool.Temporary);
internal sealed record FalloutAbilityMarker(FalloutFormKey Spell, FalloutFormKey Effect, int EffectOrdinal);
internal sealed record FalloutAbilityScript(FalloutFormKey Spell, FalloutFormKey Effect, FalloutFormKey Script,
    IReadOnlyList<FalloutCondition> Conditions, int EffectOrdinal = 0);
internal sealed record FalloutPerkEntry(byte Entry, byte Function, float Value, IReadOnlyList<FalloutCondition> Conditions,
    IReadOnlyDictionary<byte, IReadOnlyList<FalloutCondition>>? ConditionGroups = null, int SourceIndex = -1)
{
    internal void RequireActorConditionScope()
    {
        if (ConditionGroups?.Any(group => group.Key != 0 && group.Value.Count != 0) == true)
            throw new NotSupportedException($"Perk entry {Entry} requires weapon/target condition evaluation.");
    }
}

// Constant source abilities are evaluated against live state. Conditional
// modifiers are not baked into SPECIAL or saved a second time as base values.
internal sealed class FalloutAbilityModifiers(FalloutPluginStack records)
{
    private readonly Dictionary<FalloutFormKey, IReadOnlyList<FalloutAbilityModifier>> _spells = [];
    private readonly Dictionary<FalloutFormKey, IReadOnlyList<FalloutAbilityMarker>> _markers = [];
    private readonly Dictionary<FalloutFormKey, IReadOnlyList<FalloutAbilityScript>> _scripts = [];
    private readonly Dictionary<FalloutFormKey, (FalloutFormKey[] Spells, FalloutPerkEntry[] Entries)> _perks = [];

    internal IReadOnlyList<FalloutAbilityModifier> Spell(FalloutFormKey form) => Spell(form, null);

    internal IReadOnlyList<FalloutAbilityModifier> Spell(FalloutFormKey form, IFalloutAbilityScriptLifetime? lifecycle)
    {
        var result = ConstantModifiers(form);
        if (_scripts[form].Count != 0)
            (lifecycle ?? throw new NotSupportedException($"Ability {form} requires its script lifecycle owner."))
                .RequireStarted(form, _scripts[form]);
        return result;
    }

    internal IReadOnlyList<FalloutAbilityMarker> Markers(FalloutFormKey form) { _ = ConstantModifiers(form); return _markers[form]; }

    internal IReadOnlyList<FalloutAbilityScript> Scripts(FalloutFormKey form) { _ = ConstantModifiers(form); return _scripts[form]; }

    internal bool TryGetConstantModifiers(FalloutFormKey form, out IReadOnlyList<FalloutAbilityModifier> modifiers)
    {
        modifiers = [];
        if (_spells.TryGetValue(form, out var cached)) { modifiers = cached; return true; }
        if (!records.TryGetEffective(form, out var source) || source.Signature is not ("SPEL" or "ENCH"))
            return false;
        var fields = source.ReadSubrecords().ToArray();
        var declarationFields = fields.Where(field => field.Signature == (source.Signature == "SPEL" ? "SPIT" : "ENIT")).ToArray();
        if (declarationFields.Length != 1 || declarationFields[0].Data.Length != 16) return false;
        var declaration = declarationFields[0].Data.Span;
        if (BinaryPrimitives.ReadUInt32LittleEndian(declaration) != (source.Signature == "SPEL" ? 4u : 3u))
            return false;
        var result = new List<FalloutAbilityModifier>();
        var scripts = new List<FalloutAbilityScript>();
        var markers = new List<FalloutAbilityMarker>();
        var effectOrdinal = 0;
        for (var index = 0; index < fields.Length; index++)
        {
            if (fields[index].Signature != "EFID") continue;
            var ordinal = effectOrdinal++;
            var effectId = fields[index].Data.Span;
            if (effectId.Length != 4) return false;
            var effectForm = source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(effectId));
            if (effectForm is null || !records.TryGetEffective(effectForm.Value, out var effect)) return false;
            var end = index + 1;
            while (end < fields.Length && fields[end].Signature != "EFID") end++;
            var group = fields[(index + 1)..end];
            var efitFields = group.Where(field => field.Signature == "EFIT").ToArray();
            if (efitFields.Length != 1 || efitFields[0].Data.Length != 20 || effect.Signature != "MGEF") return false;
            var data = efitFields[0].Data.Span;
            var defFields = effect.ReadSubrecords().Where(field => field.Signature == "DATA").ToArray();
            if (defFields.Length != 1 || defFields[0].Data.Length != 72) return false;
            var definition = defFields[0].Data.Span;
            var flags = BinaryPrimitives.ReadUInt32LittleEndian(definition);
            var archetype = BinaryPrimitives.ReadUInt32LittleEndian(definition[64..]);
            if (archetype == 1 && group.All(field => field.Signature is "EFIT" or "CTDA") &&
                BinaryPrimitives.ReadUInt32LittleEndian(data[4..]) == 0 && BinaryPrimitives.ReadUInt32LittleEndian(data[8..]) == 0 &&
                BinaryPrimitives.ReadUInt32LittleEndian(data[12..]) == 0)
            {
                var scriptId = effect.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(definition[8..]));
                if (scriptId is not null && records.TryGetEffective(scriptId.Value, out var scpt) && scpt.Signature == "SCPT")
                {
                    scripts.Add(new(form, effect.FormKey, scriptId.Value, group.Where(field => field.Signature == "CTDA")
                        .Select(field => FalloutCondition.Read(source, field.Data.Span)).ToArray(), ordinal));
                }
                // A zero self effect with an explicitly empty script slot
                // has an effect identity but no SCPT to schedule. Keep it
                // distinct from a missing nonzero link or an empty ability.
                else if (source.Signature == "SPEL" && BinaryPrimitives.ReadUInt32LittleEndian(definition[8..]) == 0 &&
                    (flags & 0x380) == 0x380 && group.Length == 1 && BinaryPrimitives.ReadUInt32LittleEndian(data) == 0 &&
                    BinaryPrimitives.ReadInt32LittleEndian(data[16..]) == -1)
                    markers.Add(new(form, effect.FormKey, ordinal));
                else return false;
                index = end - 1;
                continue;
            }
            if (archetype == 0 && (flags & 2) != 0 && group.All(field => field.Signature is "EFIT" or "CTDA") &&
                BinaryPrimitives.ReadUInt32LittleEndian(data[4..]) == 0 && BinaryPrimitives.ReadUInt32LittleEndian(data[8..]) == 0 &&
                BinaryPrimitives.ReadUInt32LittleEndian(data[12..]) == 0)
            {
                var value = BinaryPrimitives.ReadInt32LittleEndian((flags & 0x180000) != 0 ? data[16..] : definition[68..]);
                var magnitude = BinaryPrimitives.ReadUInt32LittleEndian(data);
                var conditions = group.Where(field => field.Signature == "CTDA").Select(field => FalloutCondition.Read(source, field.Data.Span)).ToArray();
                // For the player, an unconditional Recover ability changes the
                // permanent pool. Conditional abilities and apparel change the
                // temporary pool. Non-Recover lifecycle effects remain unbound.
                result.Add(new(form, effect.FormKey, value, (flags & 4) == 0 ? magnitude : -(float)magnitude, conditions,
                    source.Signature == "SPEL" && conditions.Length == 0 ? FalloutActorValuePool.Permanent : FalloutActorValuePool.Temporary));
            }
            else return false;
            index = end - 1;
        }
        _markers.Add(form, markers);
        _scripts.Add(form, scripts);
        _spells.Add(form, result);
        modifiers = result;
        return true;
    }

    internal IReadOnlyList<FalloutAbilityModifier> ConstantModifiers(FalloutFormKey form)
    {
        if (TryGetConstantModifiers(form, out var modifiers) && (modifiers.Count > 0 || _scripts[form].Count > 0 || _markers[form].Count > 0))
            return modifiers;
        var source = records.GetEffective(form);
        if (source.Signature is not ("SPEL" or "ENCH")) throw new InvalidDataException("Constant actor effect is neither SPEL nor ENCH.");
        var fields = source.ReadSubrecords().ToArray();
        var declaration = fields.Single(field => field.Signature == (source.Signature == "SPEL" ? "SPIT" : "ENIT")).Data.Span;
        if (declaration.Length != 16 || BinaryPrimitives.ReadUInt32LittleEndian(declaration) != (source.Signature == "SPEL" ? 4 : 3))
            throw new NotSupportedException($"Actor effect {form} requires a timed/scripted effect owner.");
        if (!_scripts.ContainsKey(form))
            throw new NotSupportedException($"Ability {form} contains an effect without its source/runtime owner.");
        if (modifiers.Count == 0 && _scripts[form].Count == 0 && _markers[form].Count == 0)
            throw new InvalidDataException($"Ability {form} has no effects.");
        return modifiers;
    }

    /// <summary>The quest stages that a perk sets when somebody is given it.</summary>
    internal static IEnumerable<(FalloutFormKey Quest, short Stage)> PerkStages(FalloutPluginRecord perk)
    {
        var fields = perk.ReadSubrecords().ToArray();
        for (var index = 0; index + 1 < fields.Length; index++)
            if (fields[index].Signature == "PRKE" && fields[index].Data.Span[0] == 0 && fields[index + 1] is { Signature: "DATA", Data.Length: 8 } entry)
                yield return (perk.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(entry.Data.Span)), entry.Data.Span[4]);
    }

    internal (FalloutFormKey[] Spells, FalloutPerkEntry[] Entries) Perk(FalloutFormKey form)
    {
        if (_perks.TryGetValue(form, out var cached)) return Project(cached);
        var source = records.GetEffective(form);
        if (source.Signature != "PERK") throw new InvalidDataException("Acquired perk is not PERK.");
        var fields = source.ReadSubrecords().ToArray();
        var spells = new List<FalloutFormKey>(); var entries = new List<FalloutPerkEntry>();
        var sourceIndex = 0;
        for (var index = 0; index < fields.Length; index++)
        {
            if (fields[index].Signature != "PRKE") continue;
            var header = fields[index].Data.Span;
            if (header.Length != 3) throw new InvalidDataException("Perk entry header extent is invalid.");
            var end = Array.FindIndex(fields, index + 1, field => field.Signature == "PRKF");
            if (end < 0 || fields[end].Data.Length != 0 || fields[(index + 1)..end].Any(field => field.Signature == "PRKE")) throw new InvalidDataException("Perk entry is unterminated.");
            // Actor storage currently admits the first acquired rank only.
            // Future-rank declarations are not active first-rank effects; keep
            // their original ordinal for live SetPerkEntryValue addressing.
            if (header[1] != 0)
            {
                ++sourceIndex;
                index = end;
                continue;
            }
            var group = fields[(index + 1)..end];
            var data = group.Single(field => field.Signature == "DATA").Data.Span;
            if (header[0] == 1 && data.Length == 4 && group.Length == 1)
                spells.Add(source.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(data)));
            else if (header[0] == 2 && data.Length == 3)
            {
                var type = group.SingleOrDefault(field => field.Signature == "EPFT").Data.Span;
                var parameter = group.SingleOrDefault(field => field.Signature == "EPFD").Data.Span;
                if (type.Length != 1 || type[0] != 1 || parameter.Length != 4 || data[2] == 0 ||
                    group.Any(field => field.Signature is not ("DATA" or "EPFT" or "EPFD" or "CTDA" or "PRKC")))
                    throw new NotSupportedException($"Perk {form} entry {data[0]} requires its condition/parameter owner.");
                var value = BinaryPrimitives.ReadSingleLittleEndian(parameter);
                if (!float.IsFinite(value)) throw new InvalidDataException("Perk value is not finite.");
                var conditions = new Dictionary<byte, List<FalloutCondition>>();
                byte tab = 0;
                foreach (var field in group)
                {
                    if (field.Signature == "PRKC")
                    {
                        if (field.Data.Length != 1 || field.Data.Span[0] >= data[2])
                            throw new InvalidDataException("Perk condition tab is outside its declared extent.");
                        tab = field.Data.Span[0];
                        if (!conditions.TryAdd(tab, [])) throw new InvalidDataException("Perk condition tab repeats.");
                    }
                    else if (field.Signature == "CTDA")
                    {
                        if (!conditions.TryGetValue(tab, out var list)) conditions.Add(tab, list = []);
                        list.Add(FalloutCondition.Read(source, field.Data.Span));
                    }
                }
                entries.Add(new(data[0], data[1], value, conditions.GetValueOrDefault((byte)0) ?? [],
                    conditions.ToDictionary(pair => pair.Key, pair => (IReadOnlyList<FalloutCondition>)pair.Value.ToArray()), sourceIndex));
            }
            // The first kind sets a quest going when the perk is given; that is done where it is given.
            else if (header[0] == 0 && data.Length == 8) { }
            else throw new NotSupportedException($"Perk {form} entry type {header[0]} is unbound.");
            ++sourceIndex;
            index = end;
        }
        var result = (spells.ToArray(), entries.ToArray());
        _perks.Add(form, result);
        return Project(result);

        (FalloutFormKey[] Spells, FalloutPerkEntry[] Entries) Project((FalloutFormKey[] Spells, FalloutPerkEntry[] Entries) source) =>
            !records.PerkParameters.HasOverrides(form) ? source : (source.Spells, source.Entries.Select(entry => entry with
            { Value = records.PerkParameters.Get(form, (uint)entry.SourceIndex) }).ToArray());
    }
}
