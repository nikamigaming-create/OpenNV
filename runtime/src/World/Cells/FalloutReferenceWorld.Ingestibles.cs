using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Cells;

internal sealed record FalloutActorIngestiblesSnapshot(IReadOnlyList<FalloutIngestibleActiveEffect> Effects,
    string? Failure = null)
{
    internal FalloutActorIngestiblesSnapshot Copy() => new(Effects.ToArray(), Failure);
    internal static void Validate(FalloutActorIngestiblesSnapshot state)
    {
        FalloutPlayerIngestibles.Validate(new(state.Effects));
        if (state.Failure is not null && string.IsNullOrWhiteSpace(state.Failure))
            throw new InvalidDataException("Actor ingestible failure is empty.");
    }
}

internal sealed partial class FalloutReferenceWorld
{
    private Func<bool>? _readHardcore;
    internal bool PlayerHardcore => (_readHardcore ?? throw new NotSupportedException("Actor ingestible conditions have no session difficulty owner."))();
    internal void BindHardcore(Func<bool> read)
    {
        ArgumentNullException.ThrowIfNull(read);
        if (_readHardcore is not null) throw new InvalidOperationException("Actor hardcore conditions are already bound.");
        _readHardcore = read;
    }
    private readonly Dictionary<FalloutFormKey, FalloutIngestible> _actorIngestibles = [];
    private FalloutIngestible ActorIngestible(FalloutFormKey item)
    {
        if (!_actorIngestibles.TryGetValue(item, out var source))
            _actorIngestibles.Add(item, source = FalloutIngestible.ReadAny(records, item));
        return source;
    }

    internal bool ActorMayEatWorldFood(FalloutFormKey actorReference, FalloutFormKey foodReference)
    {
        var actor = Actor(actorReference);
        var food = Get(foodReference);
        if (!CanActivate(foodReference) || IsDead(actorReference) || !IsActorFood(food.Base)) return false;
        if (food.Script is not null) throw new NotSupportedException("Scripted food acquisition requires its activation event owner.");
        var ownership = Ownership(foodReference);
        if (ownership.Global is not null) throw new NotSupportedException("Conditional food ownership requires its live global access owner.");
        if (ownership.Owner is not { } owner) return true;
        if (owner == actorReference || owner == actor.Base) return true;
        var declaration = records.GetEffective(owner);
        if (declaration.Signature == "FACT")
            return ActorFactions(actorReference).GetValueOrDefault(owner, (sbyte)-1) >= Math.Max(0, ownership.FactionRank ?? 0);
        return false;
    }

    internal FalloutIngestibleUse PrepareActorIngestible(FalloutFormKey reference, FalloutFormKey item,
        int level, FalloutGlobalState? globals, bool hardcore, FalloutFormKey? worldFood = null)
    {
        if (records.RuntimeFormId(reference) == 0x14)
            throw new InvalidOperationException("The engine player has its own ingestible owner.");
        var actor = Actor(reference);
        var health = Health(reference);
        if (!IsEnabled(reference) || IsDead(reference) || actor.Ingestibles?.Failure is { })
            throw new InvalidOperationException("Actor cannot begin ingesting in its current state.");
        var source = ActorIngestible(item);
        // Only the player gets hooked on anything. Poison is for blades.
        if (source.Effects.Count > 0 && source.Effects.All(effect => (effect.Flags & 5) == 5))
            throw new NotSupportedException($"Actor ingestible {item} is a poison, which nobody takes.");
        var inventory = Inventory(reference, level, globals).Contents;
        FalloutReferenceInstance? food = null;
        if (worldFood is { } foodReference)
        {
            if (!ActorMayEatWorldFood(reference, foodReference)) throw new InvalidOperationException("World food is not available to this actor.");
            food = Get(foodReference);
            var count = records.GetEffective(foodReference).ReadSubrecords().Where(field => field.Signature == "XCNT").ToArray();
            if (food.Base != item || count.Length > 1 || count.Length == 1 &&
                (count[0].Data.Length != 4 || BinaryPrimitives.ReadInt32LittleEndian(count[0].Data.Span) != 1))
                throw new NotSupportedException("World food needs its exact single-reference consumption owner.");
        }
        else if (inventory.Item(item) is not { Count: > 0 }) throw new InvalidOperationException("Actor inventory contains no selected food.");
        var effects = source.Effects.Where(effect => FalloutCondition.AllPass(effect.Conditions, condition =>
            condition.RunOn == 0 ? condition.Function switch
            {
                47 when condition.Argument2 == 0 => (float)FalloutInventoryItemCounts.Count(records, inventory, condition.FormArgument1),
                586 when condition.Argument1 == 0 && condition.Argument2 == 0 => hardcore ? 1 : 0,
                449 when condition.Argument2 == 0 => AcquiredPerks(reference).Contains(condition.FormArgument1) ? 1 : 0,
                _ => Ask(condition)
            } : Ask(condition), evaluateRunOn: ActorEffectCondition is not null)).ToArray();
        float Ask(FalloutCondition condition) => (ActorEffectCondition ?? throw new NotSupportedException("Actor ingestible condition is unbound."))(reference, condition);
        var beforeValues = new Dictionary<string, FalloutActorValue>(actor.ActorValues);
        var beforeInjury = actor.Injury!;
        var before = actor.Ingestibles;
        var (afterValues, afterInjury, after) = StageActorEffects(actor, source, effects, null, level, globals);
        var scripts = PrepareActorScripts(reference, reference, source, effects);
        var revision = inventory.Revision;
        var used = false;
        return new(source.Sound, () =>
        {
            if (used || inventory.Revision != revision || !ReferenceEquals(actor.Injury, beforeInjury) ||
                !ReferenceEquals(actor.Ingestibles, before) ||
                !actor.ActorValues.OrderBy(row => row.Key).SequenceEqual(beforeValues.OrderBy(row => row.Key)) ||
                worldFood is { } current && !ActorMayEatWorldFood(reference, current))
                throw new InvalidOperationException("Prepared actor ingestion is stale or already consumed.");
            used = true;
            using var transaction = new FalloutInventoryChangeLease(() =>
            {
                PublishActorIngestibleValues(actor, afterValues);
                actor.Injury = afterInjury;
                actor.Ingestibles = after;
                if (food is not null) food.Taken = true;
            }, () =>
            {
                PublishActorIngestibleValues(actor, beforeValues);
                actor.Injury = beforeInjury;
                actor.Ingestibles = before;
                if (food is not null) food.Taken = false;
            });
            if (worldFood is null) inventory.ConsumeOne(item, transaction); else inventory.ConsumeWorldItem(transaction);
            EndActor(actor, null, level, globals);
            scripts?.Invoke();
            return new(item, true, health.Current, afterValues["health"].Current);
        });
    }

    /// <summary>Answers for the effects on somebody what depends on the world. Without it only what they carry themselves is known.</summary>
    internal Func<FalloutFormKey, FalloutCondition, float>? ActorEffectCondition { get; set; }
    /// <summary>Readies the effects on somebody that are scripts: on whom, from whom, of what, and which.</summary>
    internal Func<FalloutFormKey, FalloutFormKey, FalloutIngestible, IReadOnlyList<FalloutIngestibleEffect>, Action>? ActorEffectScripts { get; set; }

    private Action? PrepareActorScripts(FalloutFormKey actor, FalloutFormKey caster, FalloutIngestible source, IReadOnlyList<FalloutIngestibleEffect> effects)
    {
        var scripts = effects.Where(effect => effect.Archetype == 1 && effect.Script is not null).ToArray();
        return scripts.Length == 0 ? null : (ActorEffectScripts ?? throw new NotSupportedException("Effect scripts on people have no running game."))(actor, caster, source, scripts);
    }

    /// <summary>What a hit, a blast or a spell does to somebody over time, or at once.</summary>
    internal Action PrepareActorReceived(FalloutFormKey reference, FalloutFormKey caster, FalloutIngestible source,
        IReadOnlyList<FalloutIngestibleEffect> effects, int level, FalloutGlobalState? globals)
    {
        var actor = Actor(reference);
        _ = Health(reference);
        if (IsDead(reference) || !IsEnabled(reference)) throw new InvalidOperationException("Effect target is not a living enabled actor.");
        _actorIngestibles.TryAdd(source.Form, FalloutIngestible.ReadAny(records, source.Form));
        var scripts = PrepareActorScripts(reference, caster, source, effects);
        _ = StageActorEffects(actor, source, effects, caster, level, globals);
        return () =>
        {
            if (IsDead(reference) || !IsEnabled(reference)) return;
            var (values, injury, after) = StageActorEffects(actor, source, effects, caster, level, globals);
            PublishActorIngestibleValues(actor, values);
            actor.Injury = injury;
            actor.Ingestibles = after;
            EndActor(actor, caster, level, globals);
            if (!IsDead(reference)) scripts?.Invoke();
        };
    }

    // Somebody whom an effect leaves nothing of dies the way anybody does, by whoever brought it on them.
    private void EndActor(FalloutReferenceInstance actor, FalloutFormKey? killer, int level, FalloutGlobalState? globals)
    {
        if (actor.ActorValues.TryGetValue("health", out var health) && health.Current <= 0 && !IsDead(actor.Reference)) KillActor(actor.Reference, killer, Math.Max(1, level), globals);
    }

    /// <summary>What lasting effects now add to a value of somebody that has no store of its own.</summary>
    internal float ActorTimed(FalloutFormKey reference, int value)
    {
        var scripted = FalloutActorValue.IsMade(value) ? Scripted(reference, value) : 0;
        if (Actor(reference).Ingestibles is not { Effects.Count: > 0 } active) return scripted;
        return scripted + active.Effects.Sum(timer => ActorIngestible(timer.Item).Effects[timer.Index] is { } effect && effect.Value == value && FalloutIngestibleApplications.Lasting(effect) && !Stored(value) ? timer.Magnitude : 0);
    }

    /// <summary>Whether somebody placed in the world has not been taken out of it for good.</summary>
    internal bool StillThere(FalloutFormKey reference) => _instances.TryGetValue(reference, out var known) ? !known.Deleted : records.TryGetEffective(reference, out _);

    /// <summary>Whether something taken or received, or one effect of it, is still at work on somebody.</summary>
    internal bool ActorHolds(FalloutFormKey reference, FalloutFormKey form, bool effect) => Get(reference).Ingestibles is { } active &&
        active.Effects.Any(timer => effect ? ActorIngestible(timer.Item).Effects[timer.Index].Form == form : timer.Item == form);

    internal bool ActorParalysed(FalloutFormKey reference) => ActorTimed(reference, 47) + PerkModifiers(reference).Where(effect => effect.ActorValue == 47).Sum(effect => effect.Amount) > 0;

    private static bool Stored(int value) => value is >= 5 and <= 11 or >= 32 and <= 45;

    private (Dictionary<string, FalloutActorValue> Values, FalloutActorInjury Injury, FalloutActorIngestiblesSnapshot After) StageActorEffects(FalloutReferenceInstance actor,
        FalloutIngestible source, IReadOnlyList<FalloutIngestibleEffect> effects, FalloutFormKey? caster, int level, FalloutGlobalState? globals)
    {
        var values = new Dictionary<string, FalloutActorValue>(actor.ActorValues);
        var injury = actor.Injury!;
        var active = actor.Ingestibles?.Effects.ToList() ?? [];
        foreach (var effect in effects)
        {
            if (effect.Archetype == 1 || FalloutIngestibleApplications.OnlyWords(effect)) continue;
            FalloutIngestibleApplications.Validate(effect);
            var magnitude = FalloutIngestibleApplications.Magnitude(records, source, effect,
                value => value is 18 or 19 or 20 or >= 52 and <= 61 ? ActorResistance(actor.Reference, value, level, globals) :
                    ActorValue(actor.Reference, FalloutActorValue.SourceSlot(value)), player: false);
            var lasting = FalloutIngestibleApplications.Lasting(effect);
            if (effect.Archetype == 33) continue; // Seeing stars is the player's own trouble.
            if (effect.EffectiveDuration == 0)
            {
                if (!lasting) ApplyActorIngestibleIncrement(actor.Reference, values, ref injury, effect, magnitude);
                continue;
            }
            if (lasting)
            {
                // Taken again, it starts over.
                foreach (var old in active.Where(old => old.Item == source.Form && old.Index == effect.Index).ToArray())
                {
                    active.Remove(old);
                    if (Stored(effect.Value)) Modify(actor, values, effect.Value, -old.Magnitude);
                }
                if (Stored(effect.Value)) Modify(actor, values, effect.Value, magnitude);
            }
            active.Add(new(source.Form, effect.Index, source.Hash, effect.Hash, magnitude, 0, effect.EffectiveDuration, caster));
        }
        return (values, injury, new(active.ToArray()));
    }

    private void Modify(FalloutReferenceInstance actor, Dictionary<string, FalloutActorValue> values, int value, float magnitude)
    {
        var slot = FalloutActorValue.SourceSlot(value);
        var previous = values.GetValueOrDefault(slot, new(SourceActorValue(actor, slot)));
        var changed = previous with { Temporary = previous.Temporary + magnitude };
        if (!changed.IsFinite) throw new InvalidDataException("Actor ingestible modifier is not finite.");
        values[slot] = changed;
    }

    private static void PublishActorIngestibleValues(FalloutReferenceInstance actor, Dictionary<string, FalloutActorValue> values)
    {
        actor.ActorValues.Clear();
        foreach (var (key, value) in values) actor.ActorValues.Add(key, value);
    }

    private void ApplyActorIngestibleIncrement(FalloutFormKey reference, Dictionary<string, FalloutActorValue> values,
        ref FalloutActorInjury injury, FalloutIngestibleEffect effect, float amount)
    {
        if (effect.ActorValue == 54)
        {
            var previous = values.GetValueOrDefault("radiationrads", new(0));
            var radiation = previous.Current - amount;
            if (!float.IsFinite(radiation)) throw new InvalidDataException("Actor radiation overflowed.");
            values["radiationrads"] = previous with
            { Damage = Math.Max(0, radiation) - previous.Base - previous.Permanent - previous.Temporary };
            return;
        }
        var value = effect.Archetype == 35 ? 0 : effect.ActorValue;
        if (Stored(value) || value == 22)
        {
            var slot = FalloutActorValue.SourceSlot(value);
            var stored = values.GetValueOrDefault(slot, new(SourceActorValue(Actor(reference), slot)));
            values[slot] = stored with { Damage = amount < 0 ? stored.Damage + amount : Math.Max(stored.Damage, Math.Min(0, stored.Damage + amount)) };
            return;
        }
        if (value is >= 25 and <= 31)
        {
            var whole = values["health"];
            injury = injury with
            {
                LimbDamage = FalloutAnatomicalActorValues.Change(BodyParts(reference), value, whole.Base + whole.Permanent + whole.Temporary, injury.LimbDamage,
                amount < 0 ? FalloutActorValueOperation.Damage : FalloutActorValueOperation.Restore, Math.Abs(amount)) ?? injury.LimbDamage
            };
            return;
        }
        // Thirst, hunger, tiredness and action points are kept only for the player.
        if (value is 12 or 73 or 74 or 75) return;
        if (value is not (16 or 0)) throw new NotSupportedException($"Actor value {value} has no owner to change it for others than the player.");
        var health = values["health"];
        var maximum = health.Base + health.Permanent + health.Temporary;
        if (!float.IsFinite(amount) || !float.IsFinite(maximum) || maximum <= 0)
            throw new InvalidDataException("Actor ingestible increment has no health to work on.");
        var changed = value == 0 ? health : health with { Damage = Math.Clamp(health.Damage + amount, -maximum, 0) };
        if (!changed.IsFinite) throw new InvalidDataException("Actor ingestible health is not finite.");
        values["health"] = changed;
        if (effect.Archetype is not (34 or 35)) return;
        var limbs = new Dictionary<byte, float>(injury.LimbDamage);
        foreach (var part in BodyParts(reference).Parts.Where(part => part.ActorValue is >= 25 and <= 30 && part.HealthPercent > 0))
        {
            var capacity = health.Base * part.HealthPercent / 100;
            limbs[part.Type] = Math.Clamp(limbs.GetValueOrDefault(part.Type) - capacity * amount / 100, 0, capacity);
        }
        injury = injury with { LimbDamage = limbs };
    }

    private readonly FalloutAbilityModifiers _ingestibleAbilities = new(records);
    private float ActorResistance(FalloutFormKey reference, int value, int level, FalloutGlobalState? globals)
    {
        if (value == 18) return Defense(reference, level, globals ?? throw new NotSupportedException("Protection has no global state.")).Resistance;
        var actor = Actor(reference);
        var from = value == 19 ? "fAVDPoisonResistEndurance" : "fAVDRadResistEndurance";
        var resistance = value is not (19 or 20) ? 0 : (ActorValue(reference, "endurance") + records.NumericSettings.Float(from + "Offset")) * records.NumericSettings.Float(from + "Mult");
        resistance += ActorTimed(reference, value);
        var effects = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(actor.Base), 8, actor.Templates);
        foreach (var field in effects.ReadSubrecords().Where(field => field.Signature == "SPLO"))
        {
            if (field.Data.Length != 4) throw new InvalidDataException("Actor resistance ability identity is invalid.");
            var form = effects.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
            if (form is { } spell) Add(spell);
        }
        foreach (var armor in EquippedArmor(reference, level, globals))
        {
            var form = records.GetEffective(armor);
            foreach (var field in form.ReadSubrecords().Where(field => field.Signature == "EITM"))
            {
                if (field.Data.Length != 4) throw new InvalidDataException("Armor resistance effect identity is invalid.");
                var enchantment = form.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span));
                if (enchantment is { } spell) Add(spell);
            }
        }
        foreach (var modifier in PerkModifiers(reference).Where(effect => effect.ActorValue == value)) Apply(modifier);
        return float.IsFinite(resistance) ? resistance : throw new InvalidDataException("Actor radiation resistance is not finite.");

        void Add(FalloutFormKey spell)
        {
            if (!_ingestibleAbilities.TryGetConstantModifiers(spell, out var modifiers)) return;
            foreach (var modifier in modifiers.Where(effect => effect.ActorValue == value)) Apply(modifier);
        }
        void Apply(FalloutAbilityModifier modifier)
        {
            if (modifier.Conditions.Count != 0 && !(ActorEffectCondition is { } ask && FalloutCondition.AllPass(modifier.Conditions, condition => ask(reference, condition), evaluateRunOn: true))) return;
            resistance += modifier.Amount;
        }
    }

    internal void ValidateActorIngestibles(FalloutFormKey reference, FalloutActorIngestiblesSnapshot state)
    {
        var actor = Actor(reference);
        FalloutActorIngestiblesSnapshot.Validate(state);
        if (state.Effects.Count > 0 && (actor.Injury is null || !actor.ActorValues.ContainsKey("health")))
            throw new InvalidDataException("Actor ingestible effects have no retained health/injury owner.");
        foreach (var timer in state.Effects)
        {
            var source = ActorIngestible(timer.Item);
            if (timer.Index >= source.Effects.Count || source.Hash != timer.ItemHash || source.Effects[timer.Index].Hash != timer.EffectHash ||
                source.Effects[timer.Index].EffectiveDuration != timer.Duration ||
                Math.Sign(timer.Magnitude) != 0 && Math.Sign(timer.Magnitude) != ((source.Effects[timer.Index].Flags & 4) == 0 ? 1 : -1))
                throw new InvalidDataException("Actor ingestible receipt differs from winning source effects.");
            var effect = source.Effects[timer.Index];
            FalloutIngestibleApplications.Validate(effect);
            if (FalloutIngestibleApplications.Lasting(effect) && Stored(effect.Value) && !actor.ActorValues.ContainsKey(FalloutActorValue.SourceSlot(effect.Value)))
                throw new InvalidDataException("Actor ingestible modifier has no retained value pool.");
        }
    }

    internal void ValidateEatProgress(FalloutFormKey reference, FalloutActorEatProgress meal)
    {
        _ = Actor(reference);
        meal.Validate();
        if (ActorIngestible(meal.Item).Hash != meal.ItemSha256 || !IsActorFood(meal.Item))
            throw new InvalidDataException("Retained Eat item differs from its source food.");
        if (meal.WorldReference is { } food && Get(food).Base != meal.Item)
            throw new InvalidDataException("Retained world food differs from its source reference.");
        if (meal.Idle is { } idle)
        {
            var record = records.GetEffective(idle);
            if (record.Signature != "IDLE" || !Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(record.ReadData()))
                .Equals(meal.IdleSha256, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Retained Eat IDLE differs from its winning source.");
            FalloutActorIdleObjectBinding.ValidateSources(records, FalloutActorIdleSource.Resolve(records, record), meal.Objects);
        }
    }

    internal void AdvanceActorIngestibles(double seconds, int level = 1, FalloutGlobalState? globals = null)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (seconds == 0) return;
        foreach (var actor in _actorInstances.Where(actor => actor.Ingestibles is { Failure: null, Effects.Count: > 0 }).ToArray())
        {
            if (IsDead(actor.Reference)) continue;
            var before = actor.Ingestibles!;
            try
            {
                var values = new Dictionary<string, FalloutActorValue>(actor.ActorValues);
                var injury = actor.Injury!;
                var next = new List<FalloutIngestibleActiveEffect>();
                foreach (var timer in before.Effects)
                {
                    var effect = ActorIngestible(timer.Item).Effects[timer.Index];
                    var elapsed = Math.Min(timer.Duration, timer.Elapsed + seconds);
                    if (FalloutIngestibleApplications.Lasting(effect))
                    {
                        if (elapsed == timer.Duration && Stored(effect.Value)) Modify(actor, values, effect.Value, -timer.Magnitude);
                    }
                    else ApplyActorIngestibleIncrement(actor.Reference, values, ref injury, effect, timer.Magnitude * (float)(elapsed - timer.Elapsed));
                    if (elapsed < timer.Duration) next.Add(timer with { Elapsed = elapsed });
                }
                PublishActorIngestibleValues(actor, values);
                actor.Injury = injury;
                actor.Ingestibles = new(next.ToArray());
                EndActor(actor, before.Effects.LastOrDefault(timer => timer.Caster is not null)?.Caster, level, globals);
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException or InvalidOperationException)
            { actor.Ingestibles = before with { Failure = error.Message }; }
        }
    }
}
