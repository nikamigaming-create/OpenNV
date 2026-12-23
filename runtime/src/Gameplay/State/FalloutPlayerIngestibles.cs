using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutIngestibleActiveEffect(FalloutFormKey Item, int Index, string ItemHash,
    string EffectHash, float Magnitude, double Elapsed, double Duration);
internal sealed record FalloutIngestiblesSnapshot(IReadOnlyList<FalloutIngestibleActiveEffect> Effects,
    IReadOnlyList<FalloutIngestibleScriptReceipt>? ScriptReceipts = null);
internal sealed record FalloutIngestibleUseResult(FalloutFormKey Item, bool Consumed, float HealthBefore, float HealthAfter);
internal sealed record FalloutIngestibleUse(FalloutFormKey? Sound, Func<FalloutIngestibleUseResult> Commit);

// The same item transaction and gameplay clock serve flat and wrist UI input.
// Timers store magnitudes selected at consumption, never recomputed on reload.
internal sealed class FalloutPlayerIngestibles(FalloutPluginStack records, FalloutPlayerInventory inventory,
    FalloutPlayerVitals vitals, FalloutBodyPartData bodyParts, Func<int, float> actorValue,
    Func<FalloutFormKey, bool> hasPerk, Func<bool> hardcore, FalloutPlayerActorValues? pools = null)
{
    private readonly Dictionary<FalloutFormKey, FalloutIngestible> _definitions = [];
    private readonly List<FalloutIngestibleActiveEffect> _active = [];
    private readonly List<FalloutIngestibleScriptReceipt> _scriptReceipts = [];
    private bool _executingScript;
    internal FalloutIngestiblesSnapshot Capture() => !_executingScript
        ? new(_active.ToArray(), _scriptReceipts.ToArray())
        : throw new NotSupportedException("Ingestible script invocation cannot be captured before its transaction completes.");

    internal void RequireFatigueKnockoutEffects()
    {
        if (_executingScript) throw new NotSupportedException("Player knockout cannot qualify an executing ingestible script.");
        foreach (var active in _active)
        {
            var effect = Definition(active.Item).Effects.Single(value => value.Index == active.Index);
            if (effect.Archetype != 0 || effect.ActorValue == 47)
                throw new NotSupportedException("Player knockout ingestible requires its active paralysis/effect owner.");
        }
    }
    private FalloutIngestible Definition(FalloutFormKey form)
    {
        if (!_definitions.TryGetValue(form, out var value))
            _definitions.Add(form, value = records.GetEffective(form).Signature switch
            {
                "ALCH" or "INGR" => FalloutIngestible.Read(records, form),
                "SPEL" => FalloutIngestible.ReadActorEffect(records, form),
                _ => throw new InvalidDataException("Active effect source is neither ingestible, ingredient nor SPEL.")
            });
        return value;
    }

    internal FalloutIngestibleUse Prepare(FalloutFormKey form) => Prepare(form, consume: true);
    internal FalloutIngestibleUse Prepare(FalloutFormKey form, int variant, long expectedRevision) =>
        Prepare(form, consume: true, variant, expectedRevision);

    // Callers must establish the source and delivery of the actor effect;
    // this owns its selected value changes and their cold continuation only.
    internal FalloutIngestibleUse PrepareActorEffect(FalloutFormKey form) => Prepare(form, consume: false);

    private FalloutIngestibleUse Prepare(FalloutFormKey form, bool consume, int? variant = null, long? expectedRevision = null)
    {
        if (variant is { } selectedVariant)
        {
            if (!consume || inventory.Revision != expectedRevision)
                throw new InvalidOperationException("Selected Aid inventory revision is stale.");
            if (selectedVariant < 0 || selectedVariant >= inventory.Instances(form).Count)
                throw new InvalidOperationException("Selected Aid instance is no longer available.");
        }
        if (consume && inventory.Item(form) is not { Count: > 0 }) throw new InvalidOperationException("Consumed item is absent from inventory.");
        if (vitals.State.HitPoints == 0) throw new InvalidOperationException("A dead player cannot receive an effect.");
        var signature = records.GetEffective(form).Signature;
        if (consume ? signature is not ("ALCH" or "INGR") : signature != "SPEL")
            throw new InvalidDataException("Effect delivery differs from its source record type.");
        var source = Definition(form);
        if ((source.Flags & ~7) != 0 || source.Script is not null || source.AddictionChance != 0)
            throw new NotSupportedException($"Ingestible {form} requires its flags, script or addiction owner.");
        if (source.Effects.Count > 0 && source.Effects.All(effect => (effect.Flags & 5) == 5))
            throw new NotSupportedException("Poison application requires its equipped-weapon owner.");
        var selected = source.Effects.Where(effect => FalloutCondition.AllPass(effect.Conditions, Condition)).ToArray();
        var programs = selected.Where(effect => effect.Archetype == 1)
            .Select(effect => (Effect: effect, Program: new FalloutInstantIngestibleScript(records, effect))).ToArray();
        if (programs.Length != 0 && (!consume || selected.Any(effect => effect.Archetype != 1)))
            throw new NotSupportedException("Actor/mixed script effects require their ordered staged lifecycle owner.");
        var scriptInputs = new Dictionary<int, float>();
        float ReadScriptValue(int value)
        {
            if (scriptInputs.TryGetValue(value, out var known)) return known;
            var current = actorValue(value);
            if (!float.IsFinite(current)) throw new InvalidDataException("Ingestible script AV input is not finite.");
            scriptInputs.Add(value, current); return current;
        }
        if (programs.Length != 0)
        {
            // Settle actual read owners before capturing the transaction's AV/
            // vitals baseline. Preparation never invokes a script on live state.
            var preview = inventory.PrepareScriptStage();
            foreach (var (_, program) in programs) _ = program.Execute(preview, ReadScriptValue);
        }
        var before = vitals.State;
        var after = before;
        var timers = new List<FalloutIngestibleActiveEffect>();
        var modifiers = new Dictionary<int, float>();
        var scripts = new List<(FalloutIngestibleEffect Effect, FalloutInstantIngestibleScript Program)>();
        var beforePools = pools?.Capture();
        foreach (var effect in selected)
        {
            if (effect.Archetype == 1)
            {
                if (!consume) throw new NotSupportedException("Actor-effect script delivery requires its separate actor lifecycle owner.");
                scripts.Add((effect, programs.Single(value => value.Effect.Index == effect.Index).Program));
                continue;
            }
            ValidateEffect(effect);
            var magnitude = FalloutIngestibleApplications.Magnitude(records, source, effect, actorValue);
            if (FalloutIngestibleApplications.Reversible(effect))
                modifiers[effect.ActorValue] = modifiers.GetValueOrDefault(effect.ActorValue) + magnitude;
            else if (effect.EffectiveDuration == 0) after = Apply(after, effect, magnitude);
            else timers.Add(new(form, effect.Index, source.Hash, effect.Hash, magnitude, 0, effect.EffectiveDuration));
            if (FalloutIngestibleApplications.Reversible(effect))
                timers.Add(new(form, effect.Index, source.Hash, effect.Hash, magnitude, 0, effect.EffectiveDuration));
        }
        if (scripts.Count != 0 && selected.Any(effect => effect.Archetype != 1))
            throw new NotSupportedException("Mixed scripted/value ingestibles require ordered staged actor-value effects.");
        foreach (var (value, amount) in modifiers)
            if (!float.IsFinite(amount) || !float.IsFinite(pools!.ReadCurrent(value) + amount))
                throw new InvalidDataException("Ingestible modifier exceeds its actor-value pool.");
        after.Validate();
        var revision = inventory.Revision;
        if (expectedRevision is { } requestedRevision && revision != requestedRevision)
            throw new InvalidOperationException("Selected Aid inventory changed during preparation.");
        var activeBefore = _active.ToArray();
        var scriptsBefore = _scriptReceipts.ToArray();
        var used = false;
        return new(source.Sound, () =>
        {
            if (scriptInputs.Any(input => actorValue(input.Key) != input.Value))
                throw new InvalidOperationException("Prepared ingestible script AV input changed.");
            if (used || consume && inventory.Revision != revision || !ReferenceEquals(vitals.State, before) ||
                !_active.SequenceEqual(activeBefore) || !_scriptReceipts.SequenceEqual(scriptsBefore) ||
                beforePools is not null && !pools!.Capture().Values.OrderBy(row => row.Key).SequenceEqual(beforePools.Values.OrderBy(row => row.Key)))
                throw new InvalidOperationException("Prepared Aid use is stale or already committed.");
            used = true;
            var scriptResults = new List<FalloutIngestibleScriptReceipt>();
            void StageScripts(FalloutPlayerInventory staged)
            {
                if (_executingScript) throw new InvalidOperationException("Ingestible script transactions cannot interleave.");
                _executingScript = true;
                try
                {
                    foreach (var (effect, program) in scripts)
                    {
                        var locals = program.Execute(staged, value => scriptInputs.TryGetValue(value, out var input) ? input :
                            throw new InvalidOperationException("Staged script reached an unprepared actor value."));
                        scriptResults.Add(new(checked((long)scriptsBefore.Length + scriptResults.Count + 1), form,
                            effect.Index, source.Hash, effect.Hash, program.Script, program.Hash, locals));
                    }
                }
                finally { _executingScript = false; }
            }
            var effectsStarted = false;
            var transaction = new FalloutInventoryChangeLease(() =>
            {
                // Inventory preparation/presentation leases run before this
                // boundary. They cannot invalidate and then be overwritten by
                // the older prepared vitals/effect snapshot.
                if (scriptInputs.Any(input => actorValue(input.Key) != input.Value) ||
                    !ReferenceEquals(vitals.State, before) || !_active.SequenceEqual(activeBefore) ||
                    !_scriptReceipts.SequenceEqual(scriptsBefore) ||
                    beforePools is not null && !pools!.Capture().Values.OrderBy(row => row.Key)
                        .SequenceEqual(beforePools.Values.OrderBy(row => row.Key)))
                    throw new InvalidOperationException("Prepared Aid effect state changed during inventory publication.");
                effectsStarted = true;
                foreach (var (value, amount) in modifiers) pools!.AddModifier(value, FalloutActorValuePool.Temporary, amount);
                vitals.Publish(after);
                _active.AddRange(timers);
                _scriptReceipts.AddRange(scriptResults);
            }, () =>
            {
                // A refusal before our first write does not own or roll back
                // changes made by another callback. Its lease owns that state.
                if (!effectsStarted) return;
                if (beforePools is not null) pools!.Restore(beforePools);
                vitals.Publish(before);
                _active.Clear(); _active.AddRange(activeBefore);
                _scriptReceipts.Clear(); _scriptReceipts.AddRange(scriptsBefore);
            });
            if (consume) inventory.ConsumeOne(form, transaction, variant, revision, scripts.Count == 0 ? null : StageScripts);
            else
            {
                using (transaction) { transaction.Commit(); transaction.Complete(); }
            }
            return new(form, consume, before.ExactHitPoints, after.ExactHitPoints);
        });
    }

    /// <summary>Whether something taken, or one effect of it, is still at work.</summary>
    internal bool Holds(FalloutFormKey form, bool effect) => _active.Any(timer => effect
        ? Definition(timer.Item).Effects.Any(value => value.Index == timer.Index && value.Form == form) : timer.Item == form);

    /// <summary>Ends what something taken is still doing, or everything when nothing is named.</summary>
    internal void Dispel(FalloutFormKey? item) => Advance(0, timer => item is null || timer.Item == item);

    internal void Advance(double seconds) => Advance(seconds, null);

    private void Advance(double seconds, Func<FalloutIngestibleActiveEffect, bool>? ended)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (seconds == 0 && ended is null || _active.Count == 0 || vitals.State.HitPoints == 0) return;
        var before = vitals.State;
        var state = before;
        var beforePools = pools?.Capture();
        var expired = new Dictionary<int, float>();
        var next = new List<FalloutIngestibleActiveEffect>();
        foreach (var timer in _active)
        {
            var effect = Definition(timer.Item).Effects[timer.Index];
            var over = ended?.Invoke(timer) == true;
            var elapsed = over ? timer.Duration : Math.Min(timer.Duration, timer.Elapsed + seconds);
            if (FalloutIngestibleApplications.Reversible(effect))
            {
                if (elapsed == timer.Duration)
                    expired[effect.ActorValue] = expired.GetValueOrDefault(effect.ActorValue) - timer.Magnitude;
            }
            else if (!over) state = Apply(state, effect, timer.Magnitude * (float)(elapsed - timer.Elapsed));
            if (elapsed < timer.Duration) next.Add(timer with { Elapsed = elapsed });
        }
        state.Validate();
        try
        {
            foreach (var (value, magnitude) in expired) pools!.AddModifier(value, FalloutActorValuePool.Temporary, magnitude);
            vitals.Publish(state);
        }
        catch
        {
            if (beforePools is not null) pools!.Restore(beforePools);
            vitals.Publish(before); throw;
        }
        _active.Clear(); _active.AddRange(next);
    }

    internal void Restore(FalloutIngestiblesSnapshot snapshot)
    {
        if (_active.Count != 0 || _scriptReceipts.Count != 0) throw new InvalidOperationException("Ingestible restoration needs a fresh owner.");
        Validate(snapshot);
        foreach (var timer in snapshot.Effects)
        {
            var source = Definition(timer.Item);
            if (timer.Index >= source.Effects.Count || timer.ItemHash != source.Hash ||
                timer.EffectHash != source.Effects[timer.Index].Hash || timer.Duration != source.Effects[timer.Index].EffectiveDuration ||
                Math.Sign(timer.Magnitude) != 0 && Math.Sign(timer.Magnitude) != ((source.Effects[timer.Index].Flags & 4) == 0 ? 1 : -1))
                throw new InvalidDataException("Saved ingestible effect differs from its winning source.");
            ValidateEffect(source.Effects[timer.Index]);
        }
        foreach (var receipt in snapshot.ScriptReceipts ?? [])
        {
            var source = Definition(receipt.Item);
            if (receipt.EffectOrdinal >= source.Effects.Count || source.Hash != receipt.ItemHash)
                throw new InvalidDataException("Saved ingestible script differs from its source item.");
            var effect = source.Effects[receipt.EffectOrdinal];
            var program = new FalloutInstantIngestibleScript(records, effect);
            if (effect.Hash != receipt.EffectHash || program.Script != receipt.Script || program.Hash != receipt.ScriptHash)
                throw new InvalidDataException("Saved ingestible script differs from its winning MGEF/SCPT.");
            program.ValidateLocals(receipt.Locals);
        }
        // Completed Start invocations are receipts, never replayed on restore.
        _active.AddRange(snapshot.Effects);
        _scriptReceipts.AddRange(snapshot.ScriptReceipts ?? []);
    }

    internal static void Validate(FalloutIngestiblesSnapshot snapshot)
    {
        if (snapshot.ScriptReceipts?.Where((receipt, index) => receipt is null || receipt.Generation != index + 1L ||
            receipt.Item.ObjectId == 0 || receipt.Script.ObjectId == 0 || receipt.EffectOrdinal < 0 ||
            new[] { receipt.ItemHash, receipt.EffectHash, receipt.ScriptHash }.Any(hash =>
                hash is not { Length: 64 } || !hash.All(Uri.IsHexDigit)) || receipt.Locals is null).Any() == true)
            throw new InvalidDataException("Saved ingestible script receipts are invalid.");
        if (snapshot.Effects is null || snapshot.Effects.Any(effect => effect is null || effect.Index < 0 ||
            effect.ItemHash is null || effect.EffectHash is null || effect.ItemHash.Length != 64 || effect.EffectHash.Length != 64 ||
            !effect.ItemHash.All(Uri.IsHexDigit) || !effect.EffectHash.All(Uri.IsHexDigit) || !float.IsFinite(effect.Magnitude) ||
            !double.IsFinite(effect.Elapsed) || !double.IsFinite(effect.Duration) || effect.Elapsed < 0 || effect.Elapsed >= effect.Duration))
            throw new InvalidDataException("Saved ingestible timers are invalid.");
    }

    private void ValidateEffect(FalloutIngestibleEffect effect) =>
        FalloutIngestibleApplications.Validate(effect, value => pools is not null && value is >= 5 and <= 11);

    private float Condition(FalloutCondition condition) => condition.Function switch
    {
        586 when condition.Argument1 == 0 && condition.Argument2 == 0 => hardcore() ? 1 : 0,
        449 when condition.Argument2 == 0 => hasPerk(condition.FormArgument1) ? 1 : 0,
        _ => throw new NotSupportedException($"Ingestible condition {condition.Function} has no owner.")
    };

    private GameplayVitals Apply(GameplayVitals state, FalloutIngestibleEffect effect, float amount)
    {
        if (!float.IsFinite(amount)) throw new InvalidDataException("Ingestible effect increment is invalid.");
        if (effect.ActorValue == 54)
        {
            var radiation = state.RadiationRads - amount;
            if (!float.IsFinite(radiation)) throw new InvalidDataException("Ingestible radiation overflowed.");
            return state with { RadiationRads = Math.Max(0, radiation) };
        }
        var health = Math.Clamp(state.ExactHitPoints + amount, 0, state.MaximumHitPoints);
        var displayed = (int)MathF.Ceiling(health);
        state = state with { HitPoints = displayed, HitPointFraction = displayed - health };
        if (effect.Archetype != 34) return state;
        var limbs = new Dictionary<byte, float>(state.LimbDamage ?? new Dictionary<byte, float>());
        foreach (var part in bodyParts.Parts.Where(part => part.ActorValue is >= 25 and <= 30 && part.HealthPercent > 0))
        {
            var capacity = state.MaximumHitPoints * part.HealthPercent / 100;
            var damage = Math.Clamp(limbs.GetValueOrDefault(part.Type), 0, capacity);
            limbs[part.Type] = Math.Clamp(damage - capacity * amount / 100, 0, capacity);
        }
        return state with { LimbDamage = limbs };
    }
}
