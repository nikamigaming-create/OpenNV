using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed partial class FalloutPlayerSkills
{
    internal static string SkillName(FalloutPluginStack records, FalloutNativeSkillIdentity skill)
    {
        var record = records.GetEffective(records.RuntimeFormKey(skill.RuntimeFormId));
        if (record.Signature != "AVIF") throw new InvalidDataException("Skill identity is not AVIF.");
        return FalloutNativeTagSkillResolver.ActorValueName(records, skill);
    }
    private readonly FalloutPluginStack _records;
    private readonly Func<FalloutNativeSpecialState> _special;
    private readonly FalloutPlayerActorValues? _actorValues;
    private readonly (int Value, string Name, string Setting, int Attribute)[] _skills;
    private readonly Func<string, bool> _tagged;
    private readonly Func<IReadOnlyList<FalloutNativeTraitIdentity>> _traits;
    private readonly FalloutGlobalState? _globals;
    private readonly FalloutPlayerInventory _inventory;
    private readonly FalloutAbilityModifiers _abilities;
    private readonly FalloutFormKey _actor;
    private readonly Func<FalloutFormKey> _race;
    private readonly Func<bool> _hardcore;
    private readonly Func<IReadOnlyList<FalloutFormKey>> _acquiredPerks;
    private readonly Dictionary<(FalloutFormKey Form, string Field), FalloutFormKey[]> _links = [];
    private readonly HashSet<int> _evaluating = [];
    private long _weightRevision = -1;
    private long _weightQuestObjectRevision = -1;
    private bool _weightHardcore, _weightLighter;
    private float _carriedWeight;
    internal Func<float>? HealthPercentage { get; set; }

    internal FalloutPlayerSkills(FalloutPluginStack records, Func<FalloutNativeSpecialState> special, Func<string, bool> tagged,
        Func<IReadOnlyList<FalloutNativeTraitIdentity>> traits, FalloutGlobalState? globals, FalloutPlayerInventory inventory,
        FalloutFormKey actor, Func<FalloutFormKey> race, Func<bool> hardcore, Func<IReadOnlyList<FalloutFormKey>>? acquiredPerks = null,
        FalloutPlayerActorValues? actorValues = null)
    {
        _records = records;
        _special = special;
        _tagged = tagged;
        _traits = traits;
        _globals = globals;
        _inventory = inventory;
        _abilities = new(records);
        _actor = actor;
        _race = race;
        _hardcore = hardcore;
        _acquiredPerks = acquiredPerks ?? (() => []);
        _actorValues = actorValues;
        _skills = [.. FalloutNativeTagSkillResolver.UsesFallout3Skills(records) ? FalloutActorSkills.Fallout3 : FalloutActorSkills.NewVegas];
    }

    internal float Value(string name)
    {
        if (name.Equals("CarryWeight", StringComparison.OrdinalIgnoreCase)) return Value(13);
        if (name.Equals("InventoryWeight", StringComparison.OrdinalIgnoreCase)) return Value(46);
        if (name.Equals("RadResist", StringComparison.OrdinalIgnoreCase) || name.Equals("RadiationResist", StringComparison.OrdinalIgnoreCase)) return Value(20);
        if (name.Equals("SpeedMult", StringComparison.OrdinalIgnoreCase)) return Value(21);
        if (name.Equals("IgnoreCrippledLimbs", StringComparison.OrdinalIgnoreCase)) return Value(72);
        if (name.Equals("UnarmedDamage", StringComparison.OrdinalIgnoreCase)) return Value(56);
        var attribute = FalloutNativeVigorResolver.AttributeNames.ToList().FindIndex(value => value.Equals(name, StringComparison.OrdinalIgnoreCase));
        if (attribute >= 0) return Value(attribute + 5);
        var skill = _skills.SingleOrDefault(skill => skill.Name.Equals(name, StringComparison.OrdinalIgnoreCase));
        if (skill.Name is not null) return Value(skill.Value);
        return OpenNV.Runtime.Content.Definitions.FalloutActorValueNames.TryParse(name, out var other) ? Value((int)other) : throw new NotSupportedException($"Player value {name} is unbound.");
    }

    internal float Value(int value)
    {
        SynchronizeAbilityScripts();
        if (_actorValues is not null && FalloutPlayerActorValues.HasPool(value))
            return value is >= 5 and <= 11 ? _actorValues.ReadBoundedCurrent(value) : _actorValues.ReadCurrent(value);
        if (_skills.Any(skill => skill.Value == value)) return Math.Clamp(ReadSkill(value, FalloutActorValueRead.Current), 0, 100);
        if (!_evaluating.Add(value)) throw new NotSupportedException("Actor ability conditions have a recursive value dependency.");
        try
        {
            if (value == 46)
            {
                var lighter = PerkEntries.Any(entry => entry.Entry == (byte)FalloutPerkPoint.LightItems && entry.Value > 0);
                if (_weightLighter != lighter || _weightRevision != _inventory.Revision || _weightQuestObjectRevision != _records.QuestObjects.Revision || _weightHardcore != _hardcore())
                {
                    _carriedWeight = _inventory.Items.Sum(item => item.RecordType == "WEAP"
                        ? _inventory.Instances(item.FormKey).Sum(instance => Carried(_records, FalloutWeaponModifications.Weight(
                            _records, item.FormKey, instance.Extra.WeaponMods, Weight(item)), lighter) * instance.Extra.Count)
                        : Carried(_records, Weight(item), lighter) * item.Count);
                    _weightLighter = lighter;
                    if (!float.IsFinite(_carriedWeight)) throw new InvalidDataException("Carried weight exceeds finite storage.");
                    _weightRevision = _inventory.Revision;
                    _weightHardcore = _hardcore();
                    _weightQuestObjectRevision = _records.QuestObjects.Revision;
                }
                return _carriedWeight;
            }
            if (value is 13 or 56)
            {
                var basis = value == 13
                    ? (float)(Setting("fAVDCarryWeightsBase") + (double)Value(5) * Setting("fAVDCarryWeightMult"))
                    : (float)(Setting("fAVDUnarmedDamageBase") + (double)Value(45) * Setting("fAVDUnarmedDamageMult"));
                var amount = (float)((double)basis + (_actorValues?.Added(value) ?? 0) + Modifiers(value, FalloutActorValuePool.Temporary).Sum(effect => effect.Amount) +
                    Modifiers(value, FalloutActorValuePool.Permanent).Sum(effect => effect.Amount) +
                    Modifiers(value, FalloutActorValuePool.Damage).Sum(effect => effect.Amount));
                return float.IsFinite(amount) ? amount : throw new InvalidDataException("Player derived value is not finite.");
            }
            // What nothing else keeps is made of the body it belongs to, and of all that works on it.
            double made = value switch
            {
                >= 5 and <= 11 => _special().Values[value - 5],
                14 => Setting("fAVDCritLuckBase") + (double)Value(11) * Setting("fAVDCritLuckMult"),
                17 => Setting("fAVDMeleeDamageStrengthOffset") + (double)Value(5) * Setting("fAVDMeleeDamageStrengthMult"),
                19 => (Value(7) + (double)Setting("fAVDPoisonResistEnduranceOffset")) * Setting("fAVDPoisonResistEnduranceMult"),
                20 => (Value(7) + (double)Setting("fAVDRadResistEnduranceOffset")) * Setting("fAVDRadResistEnduranceMult"),
                >= 25 and <= 31 => Limbs?.Invoke(value) ?? 100,
                73 or 74 or 75 => Needs?.Invoke(value) ?? 0,
                12 or 15 or 16 or 18 or >= 47 and <= 53 or 55 or >= 57 and <= 71 or 76 => 0,
                _ => throw new NotSupportedException($"Player value {value} is unbound."),
            };
            made += FalloutPlayerActorValues.IsMade(value) ? _actorValues?.Added(value) ?? 0 : 0;
            foreach (var pool in new[] { FalloutActorValuePool.Permanent, FalloutActorValuePool.Temporary, FalloutActorValuePool.Damage })
                foreach (var effect in Modifiers(value, pool)) made += effect.Amount;
            return value switch { >= 5 and <= 11 => (float)Math.Clamp(made, 1, 10), 19 or 20 => (float)Math.Clamp(made, 0, 100), _ => (float)made };
        }
        finally { _evaluating.Remove(value); }
    }

    internal IReadOnlyList<FalloutAbilityModifier> Modifiers(int actorValue, FalloutActorValuePool pool)
    {
        List<FalloutAbilityModifier>? found = null;
        foreach (var form in ConstantEffects())
        {
            var changes = OwnedModifiers(form);
            for (var index = 0; index < changes.Count; index++)
                if (changes[index] is var effect && effect.ActorValue == actorValue && effect.Pool == pool && Applies(effect.Conditions)) (found ??= []).Add(effect);
        }
        if (pool == FalloutActorValuePool.Temporary) foreach (var effect in TimedNow(actorValue)) (found ??= []).Add(effect);
        return found ?? (IReadOnlyList<FalloutAbilityModifier>)[];
    }

    private IEnumerable<FalloutAbilityModifier> TimedNow(int actorValue) => (Timed?.Invoke(actorValue) ?? []).Where(effect => Applies(effect.Conditions));

    /// <summary>All that works on a value at once, whichever way it does.</summary>
    internal float Extra(int actorValue) => ConstantEffects().SelectMany(OwnedModifiers).Where(effect => effect.ActorValue == actorValue && Applies(effect.Conditions))
        .Concat(TimedNow(actorValue)).Sum(effect => effect.Amount);

    /// <summary>What has been taken or received and still works on a value.</summary>
    internal Func<int, IEnumerable<FalloutAbilityModifier>>? Timed { get; set; }
    /// <summary>The lasting states of the body: thirst, hunger, tiredness, radiation, doing without something.</summary>
    internal Func<IEnumerable<FalloutFormKey>>? States { get; set; }
    /// <summary>How whole a part of the body is, out of a hundred.</summary>
    internal Func<int, float>? Limbs { get; set; }
    /// <summary>How thirsty, hungry or tired the player is.</summary>
    internal Func<int, float>? Needs { get; set; }
    /// <summary>Answers the questions about the world on which an ability may depend.</summary>
    internal Func<FalloutCondition, float>? World { get; set; }

    /// <summary>What everything lasting gives the player every second, or takes.</summary>
    internal IReadOnlyList<FalloutAbilityModifier> SteadyChanges() => ConstantEffects().SelectMany(_abilities.Steady).Where(effect => Applies(effect.Conditions)).ToArray();

    private bool Applies(IReadOnlyList<FalloutCondition> conditions) => conditions.Count == 0 || FalloutCondition.AllPass(conditions, Condition, evaluateRunOn: World is not null);

    private IEnumerable<FalloutFormKey> Perks => _traits().Select(trait => _records.RuntimeFormKey(trait.RuntimeFormId)).Concat(_acquiredPerks()).Distinct();
    /// <summary>How far the player has come with a perk; a trait has one rank.</summary>
    internal Func<FalloutFormKey, int>? PerkRank { get; set; }
    private int RankOf(FalloutFormKey perk) => Math.Max(1, PerkRank?.Invoke(perk) ?? 1);
    internal IReadOnlyList<FalloutPerkEntry> PerkEntries => Perks.SelectMany(perk => _abilities.Perk(perk, RankOf(perk)).Entries).ToArray();

    internal IReadOnlyList<FalloutPerkAction> PerkActions => Perks.SelectMany(perk => _abilities.PerkActions(perk, RankOf(perk))).ToArray();

    internal bool HasPerk(FalloutFormKey form)
    {
        if (_records.GetEffective(form).Signature != "PERK") throw new InvalidDataException("HasPerk target is not PERK.");
        return Perks.Contains(form);
    }

    /// <summary>What scripts have given or taken from the effects somebody always has.</summary>
    internal Func<IEnumerable<FalloutFormKey>, IEnumerable<FalloutFormKey>>? Granted { get; set; }

    private IEnumerable<FalloutFormKey> ConstantEffects() => (OwnConstantEffects() is var own && Granted is { } granted ? granted(own) : own).Concat(States?.Invoke() ?? []);

    private readonly List<(FalloutFormKey Form, int Rank)> _ownSources = [], _ownAsked = [];
    private FalloutFormKey[]? _own;
    /// <summary>What race, perks and clothes give all the time. Every value of the player asks for it many times a frame, so it is only put together
    /// again once one of those has changed.</summary>
    private FalloutFormKey[] OwnConstantEffects()
    {
        _ownAsked.Clear();
        _ownAsked.Add((_race(), 0));
        foreach (var trait in _traits())
        {
            var perk = _records.RuntimeFormKey(trait.RuntimeFormId);
            _ownAsked.Add((perk, RankOf(perk)));
        }
        foreach (var perk in _acquiredPerks()) _ownAsked.Add((perk, RankOf(perk)));
        foreach (var worn in _inventory.Equipped) _ownAsked.Add((_records.RuntimeFormKey(worn), -1));
        if (_own is { } known && System.Runtime.InteropServices.CollectionsMarshal.AsSpan(_ownAsked).SequenceEqual(System.Runtime.InteropServices.CollectionsMarshal.AsSpan(_ownSources))) return known;
        var made = GatherConstantEffects().ToArray();
        _ownSources.Clear();
        _ownSources.AddRange(_ownAsked);
        return _own = made;
    }

    private IEnumerable<FalloutFormKey> GatherConstantEffects() =>
        Links(_actor, "SPLO").Concat(Links(_race(), "SPLO"))
            .Concat(Perks.SelectMany(perk => _abilities.Perk(perk, RankOf(perk)).Spells)).Distinct()
            .Concat(_inventory.Equipped.Select(_records.RuntimeFormKey).Where(form => _records.GetEffective(form).Signature == "ARMO")
                .SelectMany(form => Links(form, "EITM")));

    private FalloutFormKey[] Links(FalloutFormKey form, string name)
    {
        if (_links.TryGetValue((form, name), out var cached)) return cached;
        var record = _records.GetEffective(form);
        if (name == "SPLO" && record.Signature is "NPC_" or "CREA") record = FalloutActorTemplateOwner.Resolve(_records, record, 8);
        var result = record.ReadSubrecords().Where(field => field.Signature == name).Select(field =>
        {
            if (field.Data.Length != 4) throw new InvalidDataException($"Actor effect {form}/{name} extent is invalid.");
            return record.Plugin.AdjustOptionalFormId(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
        }).Where(form => form is not null).Select(form => form!.Value).ToArray();
        _links.Add((form, name), result);
        return result;
    }

    /// <summary>What a thing weighs for somebody who packs small things well.</summary>
    internal static float Carried(FalloutPluginStack records, float weight, bool lighter) => lighter && weight <= records.NumericSettings.Float("fPackRatThreshold")
        ? weight * records.NumericSettings.Float("fPackRatModifier") : weight;

    private float Weight(FalloutCampaignItem item)
    {
        if (_records.QuestObjects.IsQuestObject(item.FormKey)) return 0;
        if (item.RecordType != "AMMO") return item.Weight ??
            (item.RecordType == "NOTE" ? 0 : throw new NotSupportedException($"Inventory weight is unbound for {item.FormKey}."));
        if (!_hardcore()) return 0;
        var data = _records.GetEffective(item.FormKey).ReadSubrecords().Single(field => field.Signature == "DAT2").Data;
        if (data.Length is not (12 or 20)) throw new NotSupportedException("Ammunition weight layout is unbound.");
        var weight = System.Buffers.Binary.BinaryPrimitives.ReadSingleLittleEndian(data.Span[8..]);
        return float.IsFinite(weight) && weight >= 0 ? weight : throw new InvalidDataException("Ammunition weight is invalid.");
    }

    private float Condition(FalloutCondition condition) => condition.RunOn != 0
        ? World?.Invoke(condition) ?? throw new NotSupportedException($"Ability condition run-on {condition.RunOn} is unbound.") : condition.Function switch
        {
            74 => (_globals ?? throw new InvalidOperationException("Ability has no global state owner.")).Get(condition.FormArgument1),
            14 => FalloutPlayerActorValues.HasPool(checked((int)condition.Argument1)) && _actorValues is not null
                ? _actorValues.ReadCurrent(checked((int)condition.Argument1)) : Value(checked((int)condition.Argument1)),
            431 => HealthPercentage?.Invoke() ?? 1.0f,
            _ => World?.Invoke(condition) ?? throw new NotSupportedException($"Ability condition {condition.Owner.FormKey}/{condition.Function} is unbound.")
        };
    private float Setting(string name) => FalloutGameSettingFloats.Read(_records, name);
}
