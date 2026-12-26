using System.Buffers.Binary;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutAbilityModifier(FalloutFormKey Spell, FalloutFormKey Effect, int ActorValue,
    float Amount, IReadOnlyList<FalloutCondition> Conditions, FalloutActorValuePool Pool = FalloutActorValuePool.Temporary);
internal sealed record FalloutAbilityMarker(FalloutFormKey Spell, FalloutFormKey Effect, int EffectOrdinal);
internal sealed record FalloutAbilityScript(FalloutFormKey Spell, FalloutFormKey Effect, FalloutFormKey Script,
    IReadOnlyList<FalloutCondition> Conditions, int EffectOrdinal = 0);
internal sealed record FalloutPerkEntry(byte Entry, byte Function, float Value, IReadOnlyList<FalloutCondition> Conditions,
    IReadOnlyDictionary<byte, IReadOnlyList<FalloutCondition>>? ConditionGroups = null, int SourceIndex = -1, byte Priority = 0)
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
    private readonly Dictionary<FalloutFormKey, IReadOnlyList<FalloutAbilityModifier>> _steady = [];
    private readonly Dictionary<(FalloutFormKey Form, int Rank), IReadOnlyList<FalloutPerkAction>> _actions = [];
    private readonly Dictionary<FalloutFormKey, IReadOnlyList<FalloutAbilityScript>> _scripts = [];
    private readonly Dictionary<(FalloutFormKey Form, int Rank), (FalloutFormKey[] Spells, FalloutPerkEntry[] Entries)> _perks = [];

    internal IReadOnlyList<FalloutAbilityModifier> Spell(FalloutFormKey form) => Spell(form, null);

    internal IReadOnlyList<FalloutAbilityModifier> Spell(FalloutFormKey form, IFalloutAbilityScriptLifetime? lifecycle)
    {
        var result = ConstantModifiers(form);
        if (_scripts[form].Count != 0)
            (lifecycle ?? throw new NotSupportedException($"Ability {form} requires its script lifecycle owner."))
                .RequireStarted(form, _scripts[form]);
        return result;
    }

    internal IReadOnlyList<FalloutAbilityMarker> Markers(FalloutFormKey form)
    {
        _ = ConstantModifiers(form);
        return _markers[form];
    }

    /// <summary>What an effect that is always there gives a value every second, or takes from it.</summary>
    internal IReadOnlyList<FalloutAbilityModifier> Steady(FalloutFormKey form)
    {
        _ = ConstantModifiers(form);
        return _steady[form];
    }

    /// <summary>What a perk lets one do to things and people, or what it leaves on the dead.</summary>
    internal IReadOnlyList<FalloutPerkAction> PerkActions(FalloutFormKey form, int rank = 1)
    {
        _ = Perk(form, rank);
        return _actions[(form, rank)];
    }

    /// <summary>Whether a spell on somebody's list works all the time, instead of being cast now and then.</summary>
    internal bool Lasts(FalloutFormKey form) => records.GetEffective(form) is { Signature: "SPEL" } source &&
        source.ReadSubrecords().FirstOrDefault(field => field.Signature == "SPIT").Data is { Length: >= 4 } data &&
        BinaryPrimitives.ReadUInt32LittleEndian(data.Span) is 1 or 4 or 10;

    internal IReadOnlyList<FalloutAbilityScript> Scripts(FalloutFormKey form)
    {
        _ = ConstantModifiers(form);
        return _scripts[form];
    }

    internal bool TryGetConstantModifiers(FalloutFormKey form, out IReadOnlyList<FalloutAbilityModifier> modifiers)
    {
        modifiers = [];
        if (_spells.TryGetValue(form, out var cached))
        {
            modifiers = cached;
            return true;
        }
        if (!records.TryGetEffective(form, out var source) || source.Signature is not ("SPEL" or "ENCH"))
            return false;
        var fields = source.ReadSubrecords().ToArray();
        var declarationFields = fields.Where(field => field.Signature == (source.Signature == "SPEL" ? "SPIT" : "ENIT")).ToArray();
        if (declarationFields.Length != 1 || declarationFields[0].Data.Length != 16) return false;
        var declaration = declarationFields[0].Data.Span;
        // Abilities, illnesses and what comes of doing without something: all of them last until they are taken away.
        var type = BinaryPrimitives.ReadUInt32LittleEndian(declaration);
        if (source.Signature == "SPEL" ? type is not (1 or 4 or 10) : type != 3) return false;
        var steady = new List<FalloutAbilityModifier>();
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
            if (archetype == 1 && group.All(field => field.Signature is "EFIT" or "CTDA"))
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
                else if (BinaryPrimitives.ReadUInt32LittleEndian(definition[8..]) == 0)
                    markers.Add(new(form, effect.FormKey, ordinal));
                else return false;
                index = end - 1;
                continue;
            }
            if (archetype is 0 or 11 or 12 or 13 or 24 or 34 or 35 or 36 && group.All(field => field.Signature is "EFIT" or "CTDA"))
            {
                // How long is written on some, and means nothing on what does not end.
                var value = archetype switch { 11 => 48, 12 => 49, 13 => 50, 24 => 47, 36 => 51, _ => BinaryPrimitives.ReadInt32LittleEndian((flags & 0x180000) != 0 ? data[16..] : definition[68..]) };
                var magnitude = (flags & 0x100) != 0 ? 0 : BinaryPrimitives.ReadUInt32LittleEndian(data);
                if (magnitude == 0 && archetype is 11 or 24 or 36) magnitude = 1;
                var conditions = group.Where(field => field.Signature == "CTDA").Select(field => FalloutCondition.Read(source, field.Data.Span)).ToArray();
                var amount = (flags & 4) == 0 ? magnitude : -(float)magnitude;
                // For the player, an unconditional Recover ability changes the
                // permanent pool. Conditional abilities, apparel and illnesses change the
                // temporary pool. Without Recover the change goes on every second.
                if (value < 0 && archetype == 0) markers.Add(new(form, effect.FormKey, ordinal));
                else if (archetype is 0 or 34 or 35 && (flags & 2) == 0) steady.Add(new(form, effect.FormKey, value, amount, conditions));
                else result.Add(new(form, effect.FormKey, value, amount, conditions,
                    source.Signature == "SPEL" && type == 4 && conditions.Length == 0 ? FalloutActorValuePool.Permanent : FalloutActorValuePool.Temporary));
            }
            else return false;
            index = end - 1;
        }
        _markers.Add(form, markers);
        _scripts.Add(form, scripts);
        _steady.Add(form, steady);
        _spells.Add(form, result);
        modifiers = result;
        return true;
    }

    internal IReadOnlyList<FalloutAbilityModifier> ConstantModifiers(FalloutFormKey form)
    {
        if (TryGetConstantModifiers(form, out var modifiers) && (modifiers.Count > 0 || _scripts[form].Count > 0 || _markers[form].Count > 0 || _steady[form].Count > 0))
            return modifiers;
        var source = records.GetEffective(form);
        if (source.Signature is not ("SPEL" or "ENCH")) throw new InvalidDataException("Constant actor effect is neither SPEL nor ENCH.");
        var fields = source.ReadSubrecords().ToArray();
        var declaration = fields.Single(field => field.Signature == (source.Signature == "SPEL" ? "SPIT" : "ENIT")).Data.Span;
        if (declaration.Length != 16 || (source.Signature == "SPEL" ? BinaryPrimitives.ReadUInt32LittleEndian(declaration) is not (1 or 4 or 10) : BinaryPrimitives.ReadUInt32LittleEndian(declaration) != 3))
            throw new NotSupportedException($"Actor effect {form} requires a timed/scripted effect owner.");
        if (!_scripts.ContainsKey(form))
            throw new NotSupportedException($"Ability {form} contains an effect without its source/runtime owner.");
        if (modifiers.Count == 0 && _scripts[form].Count == 0 && _markers[form].Count == 0)
            throw new InvalidDataException($"Ability {form} has no effects.");
        return modifiers;
    }

    /// <summary>The quest stages that a perk sets when somebody is given it.</summary>
    internal static IEnumerable<(FalloutFormKey Quest, short Stage)> PerkStages(FalloutPluginRecord perk, int rank = 1)
    {
        var fields = perk.ReadSubrecords().ToArray();
        for (var index = 0; index + 1 < fields.Length; index++)
            if (fields[index].Signature == "PRKE" && fields[index].Data.Span[0] == 0 && fields[index].Data.Span[1] == rank - 1 && fields[index + 1] is { Signature: "DATA", Data.Length: 8 } entry)
                yield return (perk.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(entry.Data.Span)), entry.Data.Span[4]);
    }

    /// <summary>What a perk gives at a rank. Each rank says all that holds at it, in the place of the one before.</summary>
    internal (FalloutFormKey[] Spells, FalloutPerkEntry[] Entries) Perk(FalloutFormKey form, int rank = 1)
    {
        if (rank < 1) throw new InvalidDataException("A perk that is had has a rank of one or more.");
        if (_perks.TryGetValue((form, rank), out var cached)) return Project(cached);
        var source = records.GetEffective(form);
        if (source.Signature != "PERK") throw new InvalidDataException("Acquired perk is not PERK.");
        var fields = source.ReadSubrecords().ToArray();
        var spells = new List<FalloutFormKey>();
        var entries = new List<FalloutPerkEntry>();
        var actions = new List<FalloutPerkAction>();
        var sourceIndex = 0;
        for (var index = 0; index < fields.Length; index++)
        {
            if (fields[index].Signature != "PRKE") continue;
            var header = fields[index].Data.Span;
            if (header.Length != 3) throw new InvalidDataException("Perk entry header extent is invalid.");
            var end = Array.FindIndex(fields, index + 1, field => field.Signature == "PRKF");
            if (end < 0 || fields[end].Data.Length != 0 || fields[(index + 1)..end].Any(field => field.Signature == "PRKE")) throw new InvalidDataException("Perk entry is unterminated.");
            // What belongs to another rank does not count now, but keeps its number for SetPerkEntryValue.
            if (header[1] != rank - 1)
            {
                ++sourceIndex;
                index = end;
                continue;
            }
            var group = fields[(index + 1)..end];
            // One shipped perk has an entry with nothing written in it.
            if (group.Length == 0)
            {
                ++sourceIndex;
                index = end;
                continue;
            }
            var data = group.Single(field => field.Signature == "DATA").Data.Span;
            if (header[0] == 1 && data.Length == 4 && group.Length == 1)
                spells.Add(source.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(data)));
            else if (header[0] == 2 && data.Length == 3)
            {
                var type = group.SingleOrDefault(field => field.Signature == "EPFT").Data.Span;
                var parameter = group.SingleOrDefault(field => field.Signature == "EPFD").Data.Span;
                // Two kinds of entry are not a number: something left on the dead, and something to do with a thing or a body.
                if (type.Length == 1 && type[0] is 3 or 4)
                {
                    actions.Add(FalloutPerkAction.Read(source, data[0], group, sourceIndex));
                    ++sourceIndex;
                    index = end;
                    continue;
                }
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
                        // A tab that is opened again goes on where it stopped.
                        _ = conditions.TryAdd(tab, []);
                    }
                    else if (field.Signature == "CTDA")
                    {
                        if (!conditions.TryGetValue(tab, out var list)) conditions.Add(tab, list = []);
                        list.Add(FalloutCondition.Read(source, field.Data.Span));
                    }
                }
                entries.Add(new(data[0], data[1], value, conditions.GetValueOrDefault((byte)0) ?? [],
                    conditions.ToDictionary(pair => pair.Key, pair => (IReadOnlyList<FalloutCondition>)pair.Value.ToArray()), sourceIndex, header[2]));
            }
            // The first kind sets a quest going when the perk is given; that is done where it is given.
            else if (header[0] == 0 && data.Length == 8) { }
            else throw new NotSupportedException($"Perk {form} entry type {header[0]} is unbound.");
            ++sourceIndex;
            index = end;
        }
        var result = (spells.ToArray(), entries.ToArray());
        _perks.Add((form, rank), result);
        _actions.Add((form, rank), actions);
        return Project(result);

        (FalloutFormKey[] Spells, FalloutPerkEntry[] Entries) Project((FalloutFormKey[] Spells, FalloutPerkEntry[] Entries) source) =>
            !records.PerkParameters.HasOverrides(form) ? source : (source.Spells, source.Entries.Select(entry => entry with
            { Value = records.PerkParameters.Get(form, (uint)entry.SourceIndex) }).ToArray());
    }
}
