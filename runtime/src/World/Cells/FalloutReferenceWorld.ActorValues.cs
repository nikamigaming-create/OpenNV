using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using System.Buffers.Binary;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    private FalloutReferenceInstance Actor(FalloutFormKey reference)
    {
        var instance = Get(reference);
        if (records.GetEffective(instance.Base).Signature is not ("NPC_" or "CREA"))
            throw new InvalidDataException($"Actor value target {reference} is not an actor.");
        // A script may name somebody whom no cell has shown yet. Who they are out of their list is settled then, once, and kept.
        if (instance.Templates is null && Selecting is { } level && !_selecting)
        {
            _selecting = true;
            try { InitializeActorTemplates(reference, level.Level(), level.Globals); }
            finally { _selecting = false; }
        }
        return instance;
    }

    /// <summary>Whether something placed in the world is somebody, person or creature.</summary>
    internal bool IsPerson(FalloutFormKey reference) => records.TryGetEffective(Get(reference).Base, out var source) && source.Signature is "NPC_" or "CREA";

    private bool _selecting;
    // Who somebody out of a list is, settled now where it was not yet.
    private FalloutActorTemplateSelection? Settled(FalloutReferenceInstance instance)
    {
        if (instance.Templates is null && Selecting is not null && !_selecting) _ = Actor(instance.Reference);
        return instance.Templates;
    }

    /// <summary>What settles who somebody from a levelled list is: how far the player has come, and the numbers that weigh the lists.</summary>
    internal (Func<int> Level, FalloutGlobalState? Globals)? Selecting { get; set; }

    internal float ActorValue(FalloutFormKey reference, string name) => ActorValue(reference, name, FalloutActorValueRead.Current);

    internal float ActorValue(FalloutFormKey reference, string name, FalloutActorValueRead read)
    {
        if (name.Equals("health", StringComparison.OrdinalIgnoreCase)) return Select(Health(reference), read);
        var actor = Actor(reference);
        if (LimbActorValue(name) is { } limb)
        {
            return read == FalloutActorValueRead.Current ? LimbCondition(reference, limb) : Select(LimbValue(reference, limb) ?? FalloutAnatomicalActorValues.Whole, read);
        }
        var slot = FalloutActorValue.SourceSlot(name);
        if (read == FalloutActorValueRead.Current && FalloutActorValue.SourceIndex(slot) is var made && FalloutActorValue.IsMade(made)) return MadeValue(reference, made);
        if (slot == "fatigue" && actor.ActorValues.TryGetValue(slot, out var fatigue))
            actor.ActorValues[slot] = fatigue with { Base = SourceActorValue(actor, slot) };
        return Select(actor.ActorValues.GetValueOrDefault(slot, new(SourceActorValue(actor, slot))), read);
    }

    /// <summary>What scripts have made of a limb for good, or nothing while it is as it was born.</summary>
    internal FalloutActorValue? LimbValue(FalloutFormKey reference, int limb) => Actor(reference).ActorValues.GetValueOrDefault(FalloutActorValueNames.Name((FalloutActorValueId)limb));

    /// <summary>The health that a body's limbs have their shares of.</summary>
    private float LimbHealth(FalloutFormKey reference) => Health(reference) is var health ? Math.Max(1, health.Base + health.Permanent + health.Temporary) : 1;

    /// <summary>How whole a limb is, out of a hundred.</summary>
    internal float LimbCondition(FalloutFormKey reference, int limb) =>
        BodyParts(reference).LimbCondition(limb, LimbHealth(reference), Actor(reference).Injury?.LimbDamage, LimbValue(reference, limb));

    internal int CrippledLegs(FalloutFormKey reference) =>
        BodyParts(reference).CrippledMobilityCount(LimbHealth(reference), Actor(reference).Injury?.LimbDamage, limb => LimbValue(reference, limb));

    // What a script has added to a value that is made of others.
    private float Scripted(FalloutFormKey reference, int value) => Actor(reference).ActorValues.GetValueOrDefault(FalloutActorValueNames.Name((FalloutActorValueId)value))?.Current ?? 0;

    private float MadeValue(FalloutFormKey reference, int value)
    {
        var level = Selecting?.Level() ?? 1;
        var globals = Selecting?.Globals;
        return value switch
        {
            13 => records.NumericSettings.Float("fAVDCarryWeightsBase") + ActorValue(reference, "strength") * records.NumericSettings.Float("fAVDCarryWeightMult") + ActorResistance(reference, value, level, globals),
            14 => ActorCriticalChance(reference),
            17 or 56 => StrikingValue(reference, value),
            76 => Defense(reference, level, globals ?? throw new NotSupportedException("Protection has no global state.")).Threshold,
            _ => ActorResistance(reference, value, level, globals),
        };
    }

    private static float Select(FalloutActorValue value, FalloutActorValueRead read) => read switch
    {
        FalloutActorValueRead.Base => value.Base,
        FalloutActorValueRead.Permanent => value.Base + value.Permanent,
        FalloutActorValueRead.Current => value.Current,
        _ => throw new ArgumentOutOfRangeException(nameof(read)),
    };

    /// <summary>The player's level that somebody whose own goes with it is measured by: as it is now, wherever they are. Zones bound what the levelled lists give, not this.</summary>
    private int? PlayerLevelFor(FalloutReferenceInstance actor) => Selecting?.Level() ?? actor.Templates?.Level;

    private int _followedLevel;
    /// <summary>The player has come further, or been set back: whoever goes with them has other health and skills, and keeps their wounds and what scripts gave them.</summary>
    internal void FollowPlayerLevel()
    {
        if (Selecting?.Level() is not { } level || level == _followedLevel) return;
        var before = _followedLevel;
        _followedLevel = level;
        _healthSources.Clear();
        foreach (var actor in _actorInstances.ToArray())
        {
            if (actor.ActorValues.Count == 0 || actor.Injury?.Dead == true || (before == 0 ? actor.Templates?.Level : before) is not { } old || old == level) continue;
            try
            {
                foreach (var (slot, pool) in actor.ActorValues.ToArray())
                {
                    var health = slot == "health";
                    if (!health && FalloutActorValue.SourceIndex(slot) is not (>= 32 and <= 45)) continue;
                    var then = health ? FalloutActorHealthSource.Read(records, actor.Base, actor.Templates, old).Health : SourceActorValue(actor, slot, old);
                    if (pool.Base != then) continue; // a script has set it
                    var changed = pool with { Base = health ? HealthSource(actor.Reference).Health : SourceActorValue(actor, slot) };
                    // Nobody dies of the player's having become less.
                    if (health && changed.Current <= 0) changed = changed with { Damage = 1 - (changed.Base + changed.Permanent + changed.Temporary) };
                    actor.ActorValues[slot] = changed;
                }
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException)
            { Console.WriteLine($"OPENNV_ACTOR_LEVEL_DIVERGENCE reference={actor.Reference} {error.Message}"); }
        }
    }

    private float SourceActorValue(FalloutReferenceInstance actor, string slot, int? playerLevel = null)
    {
        playerLevel ??= PlayerLevelFor(actor);
        var index = FalloutActorValue.SourceIndex(slot);
        if (FalloutActorAiData.Contains((FalloutActorValueId)index))
            return FalloutActorAiData.Read(records, actor.Base, actor.Templates).Value((FalloutActorValueId)index);
        if (index == 23) return FalloutKarmaSource.Read(records, actor.Base, actor.Templates).Initial;
        if (index == 54) return 0; // Accumulated radiation starts in an empty engine value pool.
        if (index == 22) return FalloutActorFatigueSource.Actor(records, actor.Base, actor.Templates,
            ActorValue(actor.Reference, "endurance", FalloutActorValueRead.Permanent), playerLevel);
        // How many action points a body has whole comes of its agility, as with the player.
        if (index == 12) return records.NumericSettings.Float("fAVDActionPointsBase") + ActorValue(actor.Reference, "agility", FalloutActorValueRead.Permanent) * records.NumericSettings.Float("fAVDActionPointsMult");
        if (index < 0) return 0; // Declared user slots have zero initial pools.
        var source = FalloutActorTemplateOwner.Resolve(records, records.GetEffective(actor.Base), 2, actor.Templates);
        if (index == (int)FalloutActorValueId.SpeedMult)
        {
            var configuration = source.ReadSubrecords().Single(field => field.Signature == "ACBS").Data.Span;
            if (configuration.Length != 24) throw new InvalidDataException("Actor speed multiplier ACBS extent is invalid.");
            return BinaryPrimitives.ReadUInt16LittleEndian(configuration[14..]);
        }
        if (index is not (>= 5 and <= 11 or >= 32 and <= 45)) return 0; // what only gear, perks and effects ever give
        var data = source.ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span;
        if (source.Signature == "NPC_")
        {
            if (data.Length != 11) throw new InvalidDataException("NPC actor-value DATA extent is invalid.");
            if (index is >= 5 and <= 11) return data[index - 1];
            if (FalloutActorSkills.AtLevel(records, source, FalloutActorTemplateOwner.Resolve(records, records.GetEffective(actor.Base), 1, actor.Templates), index, playerLevel) is { } worked) return worked;
            var skills = source.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span;
            if (skills.Length != 28) throw new InvalidDataException("NPC actor-value skill extent is invalid.");
            return (byte)(skills[index - 32] + skills[index - 32 + 14]); // What was set by hand is kept beside what was worked out.
        }
        if (source.Signature != "CREA" || data.Length != 17) throw new InvalidDataException("Creature actor-value DATA extent is invalid.");
        if (index is >= 5 and <= 11) return data[index + 5];
        // One number for every way of fighting. New Vegas has no big guns of their own, and a beast is no hand at anything else.
        return index is 34 or 35 or 38 or 41 or 45 || index == 33 && records.IsStandaloneFallout3 ? data[1] : 0;
    }

    private static int? LimbActorValue(string name) => FalloutBodyPartData.LimbActorValue(name);

    internal FalloutActorThreat ActorThreat(FalloutFormKey reference, FalloutActorThreat? source = null)
    {
        var actor = Actor(reference);
        source ??= FalloutActorThreat.Read(records, actor.Base, actor.Templates);
        return source with
        {
            Aggression = Value(FalloutActorValueId.Aggression, source.Aggression, 3),
            Confidence = ScriptFact(FalloutScriptFactKind.ForceFlee, reference) is not null ? (byte)0 : Value(FalloutActorValueId.Confidence, source.Confidence, 4),
            Energy = Value(FalloutActorValueId.Energy, source.Energy, byte.MaxValue),
            Assistance = Value(FalloutActorValueId.Assistance, source.Assistance, 2),
        };

        byte Value(FalloutActorValueId id, byte original, byte maximum)
        {
            var value = actor.ActorValues.TryGetValue(FalloutActorValueNames.Name(id), out var pool) ? pool.Current : original;
            if (!float.IsFinite(value) || value != MathF.Truncate(value) || value < 0 || value > maximum)
                throw new NotSupportedException($"AI behavior for {id} value {value} is not qualified.");
            return (byte)value;
        }
    }

    internal void ResetHealth(FalloutFormKey reference)
    {
        var health = Health(reference);
        if (IsDead(reference)) return; // It heals; it does not bring anybody back.
        var actor = Actor(reference);
        actor.ActorValues["health"] = health with { Damage = 0 };
        if (actor.Injury is { } injury) actor.Injury = injury with { LimbDamage = new Dictionary<byte, float>() };
    }

    internal void RestoreActorValue(FalloutFormKey reference, string name, float value)
    {
        if (!float.IsFinite(value) || value < 0) throw new InvalidDataException("Actor restore amount is invalid.");
        var actor = Actor(reference);
        if (name.Equals("health", StringComparison.OrdinalIgnoreCase))
        {
            var health = Health(reference);
            if (IsDead(reference)) return;
            actor.ActorValues["health"] = health with { Damage = Math.Min(0, health.Damage + value) };
        }
        else if (LimbActorValue(name) is { } limb)
        {
            var whole = LimbHealth(reference);
            var injury = actor.Injury!;
            var damage = FalloutAnatomicalActorValues.Change(BodyParts(reference), limb, whole,
                injury.LimbDamage, FalloutActorValueOperation.Restore, value);
            actor.Injury = injury with { LimbDamage = damage ?? injury.LimbDamage };
        }
        else
        {
            var slot = FalloutActorValue.SourceSlot(name);
            var previous = actor.ActorValues.GetValueOrDefault(slot, new(SourceActorValue(actor, slot)));
            if (slot == "fatigue") previous = previous with { Base = SourceActorValue(actor, slot) };
            actor.ActorValues[slot] = FalloutActorValueCommands.Apply(previous,
                FalloutActorValueOperation.Restore, value, previous.Current);
        }
    }

    internal bool IsUnconscious(FalloutFormKey reference) => Actor(reference).Unconscious;
    internal void SetUnconscious(FalloutFormKey reference, bool unconscious) => Actor(reference).Unconscious = unconscious;
    internal void SetRestrained(FalloutFormKey reference, bool restrained) => Actor(reference).Restrained = restrained;
    internal void SetPlayerTeammate(FalloutFormKey reference, bool teammate) => Actor(reference).PlayerTeammate = teammate;

    internal void ChangeActorValue(FalloutFormKey reference, string name, string operation, double argument)
    {
        var instance = Actor(reference);
        (operation, argument) = FalloutActorValueCommands.Directed(operation, argument);
        var value = (float)FalloutActorValueCommands.Argument(operation, argument);
        var kind = FalloutActorValueCommands.Operation(operation) ?? throw new NotSupportedException($"Actor value operation {operation} is unbound.");
        if (name.Equals("karma", StringComparison.OrdinalIgnoreCase)) return;
        if (name.Equals("fatigue", StringComparison.OrdinalIgnoreCase) && kind == FalloutActorValueOperation.SetBase)
            throw new NotSupportedException("Fatigue BASE writes require their derived-value override owner.");
        if (kind == FalloutActorValueOperation.Restore)
        {
            RestoreActorValue(reference, name, value);
            return;
        }
        if (LimbActorValue(name) is { } limb)
        {
            if (kind != FalloutActorValueOperation.Damage)
            {
                instance.ActorValues[FalloutActorValue.SourceSlot(limb)] = FalloutAnatomicalActorValues.Set(LimbValue(reference, limb), kind, value, LimbCondition(reference, limb));
                return;
            }
            var whole = LimbHealth(reference);
            var injury = instance.Injury!;
            var damage = FalloutAnatomicalActorValues.Change(BodyParts(reference), limb, whole,
                injury.LimbDamage, kind, value);
            instance.Injury = injury with { LimbDamage = damage ?? injury.LimbDamage };
            return;
        }
        var slot = FalloutActorValueNames.Parse(name) == FalloutActorValueId.Health
            ? "health" : FalloutActorValue.SourceSlot(name);
        FalloutActorValue previous = slot == "health" ? Health(reference) :
            instance.ActorValues.TryGetValue(slot, out var retained) ? retained : new(SourceActorValue(instance, slot));
        if (slot == "fatigue") previous = previous with { Base = SourceActorValue(instance, slot) };
        var changed = slot == "fatigue" && kind == FalloutActorValueOperation.Damage
            ? FalloutFatigue.Damage(records, previous, value)
            // A value made of others has no level of its own to force; it is given the difference.
            : FalloutActorValueCommands.Apply(previous, kind, value, kind == FalloutActorValueOperation.ForceCurrent && FalloutActorValue.IsMade((int)FalloutActorValueNames.Parse(slot)) ? ActorValue(reference, slot) : previous.Current);
        if (slot == "health" && instance.Injury?.Dead == true) return; // the dead stay as they are
        if (slot == "health" && changed.Current <= 0)
        {
            KillActor(reference, null, 1);
            return;
        }
        instance.ActorValues[slot] = changed;
    }

    internal void AdvanceActorFatigue(double seconds)
    {
        foreach (var actor in _actorInstances)
        {
            if (actor.Injury?.Dead == true || !actor.ActorValues.TryGetValue("fatigue", out var previous)) continue;
            previous = previous with { Base = SourceActorValue(actor, "fatigue") };
            actor.ActorValues["fatigue"] = FalloutFatigue.Advance(records, previous, seconds);
        }
    }

    internal Action PrepareActorTouchEnchantment(FalloutFormKey reference, FalloutIngestible source,
        Func<FalloutCondition, float> condition)
    {
        var actor = Actor(reference);
        if (!IsEnabled(reference) || IsDead(reference)) throw new InvalidOperationException("Enchantment target is not a living enabled actor.");
        var before = new Dictionary<string, FalloutActorValue?>();
        var after = FalloutInstantTouchEffects.Prepare(records, source, value =>
        {
            var slot = FalloutActorValue.SourceSlot(value);
            before.TryAdd(slot, actor.ActorValues.GetValueOrDefault(slot));
            var basis = SourceActorValue(actor, slot);
            return actor.ActorValues.GetValueOrDefault(slot, new(basis)) with { Base = basis };
        }, condition);
        return () =>
        {
            if (IsDead(reference) || !IsEnabled(reference)) return;
            if (before.Any(pair => actor.ActorValues.GetValueOrDefault(pair.Key) != pair.Value))
                throw new InvalidOperationException("Delivered actor enchantment has a stale value baseline.");
            foreach (var (value, pool) in after) actor.ActorValues[FalloutActorValue.SourceSlot(value)] = pool;
        };
    }
}
