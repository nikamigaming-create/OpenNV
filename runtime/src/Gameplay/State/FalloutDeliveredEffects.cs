using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutDeliveredEffectState(long Generation, FalloutFormKey Target, FalloutFormKey Caster,
    FalloutFormKey Source, string SourceHash, int Ordinal, FalloutFormKey Effect, string EffectHash,
    FalloutFormKey Script, string ScriptHash, double Duration, double Elapsed, IReadOnlyList<FalloutScriptEffectLocalCell> Locals);

internal sealed record FalloutDeliveredEffectsSnapshot(long LastGeneration, IReadOnlyList<FalloutDeliveredEffectState> Active);

/// <summary>
/// The effects that are scripts, on anybody, however they came by them: something taken, a spell, a sting, a hit. A script has a start, something
/// it does all the while, and an end. The campaign owns the time that has gone by, whether or not the one it happens to is anywhere near. A saved
/// effect has had its start and has not had its end.
/// </summary>
internal sealed class FalloutDeliveredEffects
{
    private sealed record Definition(FalloutPluginRecord Script, string ScriptHash, FalloutGameModeProgram? Start, FalloutGameModeProgram? Update, FalloutGameModeProgram? Finish);

    private sealed class Activation(FalloutDeliveredEffectState state, Definition definition, FalloutScriptEffectLocals locals)
    {
        internal FalloutDeliveredEffectState State { get; set; } = state;
        internal Definition Definition { get; } = definition;
        internal FalloutScriptEffectLocals Locals { get; } = locals;
    }

    private readonly FalloutPluginStack _records;
    private readonly Action<FalloutFormKey, FalloutPluginRecord, FalloutGameModeProgram, FalloutScriptEffectLocals> _execute;
    private readonly Dictionary<FalloutFormKey, Definition> _scripts = [];
    private readonly Dictionary<FalloutFormKey, FalloutIngestible> _sources = [];
    private readonly List<Activation> _active = [];
    private long _generation;

    /// <summary>Whether somebody is still there for an effect to work on. Whoever is gone for good takes theirs along.</summary>
    internal Func<FalloutFormKey, bool>? Exists { get; set; }
    /// <summary>Told when a script of an effect cannot be carried out; that effect ends and the others go on. Without it the fault is thrown.</summary>
    internal Action<FalloutDeliveredEffectState, Exception>? Failed { get; set; }

    internal FalloutDeliveredEffects(FalloutPluginStack records,
        Action<FalloutFormKey, FalloutPluginRecord, FalloutGameModeProgram, FalloutScriptEffectLocals> execute,
        FalloutDeliveredEffectsSnapshot? restore)
    {
        _records = records;
        _execute = execute;
        if (restore is null) return;
        Validate(restore);
        _generation = restore.LastGeneration;
        foreach (var saved in restore.Active)
        {
            var effect = Source(saved.Source).Effects.SingleOrDefault(effect => effect.Index == saved.Ordinal) ??
                throw new InvalidDataException("Saved delivered effect ordinal is absent from its source.");
            var activation = Build(saved.Target, saved.Caster, Source(saved.Source), effect);
            var expected = activation.State with { Duration = saved.Duration == Lasting ? Lasting : activation.State.Duration, Generation = saved.Generation, Elapsed = saved.Elapsed, Locals = saved.Locals };
            if (saved != expected) throw new InvalidDataException("Saved delivered effect differs from its winning source.");
            _active.Add(new(saved, activation.Definition, new(activation.Definition.Script, saved.Locals)));
        }
    }

    /// <summary>Readies the scripts of what somebody receives. Everything that can be refused is refused here, before anything is used up.</summary>
    internal Action Prepare(FalloutFormKey target, FalloutFormKey caster, FalloutIngestible source, IReadOnlyList<FalloutIngestibleEffect>? chosen = null)
    {
        var winner = Source(source.Form);
        if (source.Hash != winner.Hash) throw new InvalidDataException("Delivered effect differs from the winning source.");
        var effects = (chosen ?? source.Effects).OrderBy(effect => effect.Index).Select(effect =>
            winner.Effects.SingleOrDefault(actual => actual.Index == effect.Index && actual.Form == effect.Form && actual.Hash == effect.Hash) ??
                throw new InvalidDataException("Delivered effect differs from the winning source.")).ToArray();
        if (effects.Length == 0) throw new InvalidDataException("Delivered script selection is empty.");
        var ready = effects.Select(effect => Build(target, caster, winner, effect)).ToArray();
        var used = false;
        return () =>
        {
            if (used) throw new InvalidOperationException("Prepared delivered effect is already consumed.");
            used = true;
            foreach (var next in ready)
            {
                // The same effect on the same one again starts over; the first has its end.
                foreach (var old in _active.Where(active => active.State.Target == target && active.State.Effect == next.State.Effect).ToArray()) End(old);
                next.State = next.State with { Generation = checked(++_generation) };
                if (next.State.Duration > 0) _active.Add(next);
                if (Run(next, next.Definition.Start) && next.State.Duration == 0 && Run(next, next.Definition.Update)) Run(next, next.Definition.Finish);
            }
        };
    }

    private const double Lasting = 1e12;

    /// <summary>Starts what an ability does to whoever has it, for good. One that is already at work goes on as it is.</summary>
    internal void Keep(FalloutFormKey target, FalloutFormKey ability)
    {
        var source = Source(ability);
        foreach (var effect in source.Effects.Where(effect => effect.Archetype == 1 && effect.Script is not null))
        {
            if (_active.Any(active => active.State.Target == target && active.State.Effect == effect.Form)) continue;
            var next = Build(target, target, source, effect);
            next.State = next.State with { Generation = checked(++_generation), Duration = Lasting };
            _active.Add(next);
            Run(next, next.Definition.Start);
        }
    }

    internal bool Holds(FalloutFormKey target, FalloutFormKey form, bool effect) =>
        _active.Any(active => active.State.Target == target && (effect ? active.State.Effect : active.State.Source) == form);

    /// <summary>Ends what something is still doing to somebody, with the last words its script has, or everything when nothing is named.</summary>
    internal void Dispel(FalloutFormKey target, FalloutFormKey? source)
    {
        foreach (var active in _active.Where(active => active.State.Target == target && (source is null || active.State.Source == source)).ToArray()) End(active);
    }

    internal void Advance(double seconds)
    {
        if (!double.IsFinite(seconds) || seconds < 0) throw new ArgumentOutOfRangeException(nameof(seconds));
        if (seconds == 0 || _active.Count == 0) return;
        _active.RemoveAll(active => Exists?.Invoke(active.State.Target) == false);
        // Ends come in the order in which the effects run out.
        var expired = _active.Where(active => active.State.Elapsed + seconds >= active.State.Duration)
            .OrderBy(active => active.State.Duration - active.State.Elapsed).ThenBy(active => active.State.Generation).ToArray();
        foreach (var active in _active.ToArray())
        {
            if (!_active.Contains(active)) continue; // Another one's script ended this.
            active.Locals.Elapsed = Math.Min(active.State.Duration, active.State.Elapsed + seconds);
            if (!expired.Contains(active)) active.State = active.State with { Elapsed = active.Locals.Elapsed };
            Run(active, active.Definition.Update);
        }
        foreach (var active in expired) if (_active.Contains(active)) End(active);
    }

    private void End(Activation active)
    {
        if (_active.Remove(active)) Run(active, active.Definition.Finish);
    }

    private bool Run(Activation active, FalloutGameModeProgram? program)
    {
        if (program is null) return true;
        try
        {
            _execute(active.State.Target, active.Definition.Script, program, active.Locals);
            return true;
        }
        catch (Exception error) when (Failed is not null)
        {
            _active.Remove(active);
            Failed(active.State, error);
            return false;
        }
        catch
        {
            _active.Remove(active);
            throw;
        }
    }

    internal FalloutDeliveredEffectsSnapshot? Capture() => _generation == 0 ? null : new(_generation,
        _active.Select(effect => effect.State with { Locals = effect.Locals.Capture() }).ToArray());

    internal static void Validate(FalloutDeliveredEffectsSnapshot snapshot)
    {
        if (snapshot.LastGeneration < 1 || snapshot.Active is null || snapshot.Active.Any(effect => effect is null ||
            effect.Generation < 1 || effect.Generation > snapshot.LastGeneration || effect.Ordinal < 0 ||
            effect.Target.ObjectId == 0 || effect.Caster.ObjectId == 0 || effect.Source.ObjectId == 0 ||
            effect.Effect.ObjectId == 0 || effect.Script.ObjectId == 0 || !ValidHash(effect.SourceHash) ||
            !ValidHash(effect.EffectHash) || !ValidHash(effect.ScriptHash) || effect.Locals is null ||
            !double.IsFinite(effect.Duration) || effect.Duration <= 0 || !double.IsFinite(effect.Elapsed) ||
            effect.Elapsed < 0 || effect.Elapsed >= effect.Duration) ||
            !snapshot.Active.Select(effect => effect.Generation).SequenceEqual(snapshot.Active.Select(effect => effect.Generation).Distinct().Order()) ||
            snapshot.Active.Select(effect => (effect.Target, effect.Effect)).Distinct().Count() != snapshot.Active.Count)
            throw new InvalidDataException("Saved delivered effects have invalid lifecycle or identity.");
    }

    private Activation Build(FalloutFormKey target, FalloutFormKey caster, FalloutIngestible source, FalloutIngestibleEffect effect)
    {
        if (_records.RuntimeFormId(target) != 0x14 && _records.TryGetEffective(target, out var placed) && placed.Signature is not ("ACHR" or "ACRE"))
            throw new InvalidDataException("Delivered effect target is not a placed actor.");
        if (effect.Archetype != 1 || effect.Script is not { } script) throw new InvalidDataException($"Delivered effect {effect.Form} is not a script.");
        var definition = Script(script);
        return new(new(0, target, caster, source.Form, source.Hash, effect.Index, effect.Form, effect.Hash,
            script, definition.ScriptHash, effect.EffectiveDuration, 0, []), definition, new(definition.Script));
    }

    private FalloutIngestible Source(FalloutFormKey source)
    {
        if (!_sources.TryGetValue(source, out var definition)) _sources.Add(source, definition = FalloutIngestible.ReadAny(_records, source));
        return definition;
    }

    private Definition Script(FalloutFormKey script)
    {
        if (_scripts.TryGetValue(script, out var known)) return known;
        var record = _records.GetEffective(script);
        if (record.Signature != "SCPT") throw new InvalidDataException("Delivered effect script is not SCPT.");
        var blocks = ReadBlocks(record);
        var definition = new Definition(record, record.ReadDataHash(),
            blocks.GetValueOrDefault("ScriptEffectStart"), blocks.GetValueOrDefault("ScriptEffectUpdate"), blocks.GetValueOrDefault("ScriptEffectFinish"));
        _scripts.Add(script, definition);
        return definition;
    }

    /// <summary>What the script of an effect does at its start, all the while and at its end. Other blocks of it never run on an effect.</summary>
    internal static IReadOnlyDictionary<string, FalloutGameModeProgram> ReadBlocks(FalloutPluginRecord record)
    {
        var source = record.ReadSubrecords().Single(field => field.Signature == "SCTX").Data;
        var blocks = new Dictionary<string, FalloutGameModeProgram>(StringComparer.OrdinalIgnoreCase);
        foreach (var block in FalloutGameModeProgram.ReadEvents(FalloutDialogueTopic.ScriptText(source.Span)))
            if (block.Event.ToLowerInvariant() is "scripteffectstart" or "scripteffectupdate" or "scripteffectfinish" && !blocks.TryAdd(block.Event, block.Program))
                throw new NotSupportedException($"Effect script {record.FormKey} says twice what it does at {block.Event}.");
        return blocks;
    }

    private static bool ValidHash(string value) => value is { Length: 64 } && value.All(Uri.IsHexDigit);
}
