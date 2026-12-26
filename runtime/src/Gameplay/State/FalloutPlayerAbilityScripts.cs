using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutPlayerAbilityScriptState(FalloutFormKey Spell, int EffectOrdinal,
    FalloutFormKey Effect, FalloutFormKey Script, string SpellWinner, string SpellSha256,
    string EffectWinner, string EffectSha256, string ScriptWinner, string ScriptSha256,
    long Generation, bool Active, bool Started, string? Error, IReadOnlyList<FalloutScriptEffectLocalCell> Locals, double Elapsed = 0);
internal sealed record FalloutPlayerAbilityScriptsSnapshot(string Schema, uint Reference,
    FalloutFormKey Player, string PlayerWinner, string PlayerSha256, long LastGeneration,
    IReadOnlyList<FalloutPlayerAbilityScriptState> Effects);

// The scripts of effects that are always there: a start when the effect comes, something all the while, and an end when it goes.
internal sealed class FalloutPlayerAbilityScripts : IFalloutAbilityScriptLifetime
{
    internal const string Schema = "opennv-player-ability-scripts/v1";
    private sealed class Entry(FalloutAbilityScript definition, FalloutPlayerAbilityScriptState state,
        FalloutPluginRecord script, FalloutScriptEffectLocals locals, IReadOnlyDictionary<string, FalloutGameModeProgram> blocks)
    {
        internal FalloutAbilityScript Definition { get; } = definition;
        internal FalloutPlayerAbilityScriptState State { get; set; } = state;
        internal FalloutPluginRecord Script { get; } = script;
        internal FalloutScriptEffectLocals Locals { get; } = locals;
        internal IReadOnlyDictionary<string, FalloutGameModeProgram> Blocks { get; } = blocks;
    }
    private readonly FalloutPluginStack _records;
    private readonly Func<IReadOnlyList<FalloutFormKey>> _selection;
    private readonly Func<FalloutCondition, float> _condition;
    private readonly FalloutAbilityModifiers _declarations;
    private readonly FalloutPlayerActorValueSource _player;
    private readonly Dictionary<(FalloutFormKey Spell, int Ordinal), Entry> _entries = [];
    private Action<FalloutFormKey, FalloutPluginRecord, FalloutGameModeProgram, FalloutScriptEffectLocals>? _execute;
    private IReadOnlyList<FalloutFormKey> _synchronizingSelection = [];
    private bool _synchronizing;
    private long _generation;

    internal FalloutPlayerAbilityScripts(FalloutPluginStack records, Func<IReadOnlyList<FalloutFormKey>> selection,
        Func<FalloutCondition, float> condition, FalloutPlayerAbilityScriptsSnapshot? restore = null,
        FalloutPlayerAbilitySaveAdmission? originalAdmission = null)
    {
        _records = records;
        _selection = selection;
        _condition = condition;
        _declarations = new(records);
        _player = FalloutPlayerActorValueSource.Read(records);
        if (restore is null) return;
        Validate(restore);
        if (restore.Player != _player.Player || restore.PlayerWinner != _player.PlayerWinner || restore.PlayerSha256 != _player.PlayerSha256)
            throw new InvalidDataException("Saved active effects differ from the winning engine-player source.");
        if (originalAdmission?.PermitsInitialEffects(restore) != true)
        {
            var savedKeys = restore.Effects.Select(effect => (effect.Spell, effect.EffectOrdinal)).ToHashSet();
            if (_selection().Distinct().SelectMany(form => _declarations.Scripts(form))
                .Any(effect => !savedKeys.Contains((effect.Spell, effect.EffectOrdinal))))
                throw new InvalidDataException("Current player ability state is missing a selected scripted-effect instance.");
        }
        _generation = restore.LastGeneration;
        foreach (var saved in restore.Effects)
        {
            var definition = _declarations.Scripts(saved.Spell).SingleOrDefault(effect => effect.EffectOrdinal == saved.EffectOrdinal) ??
                throw new InvalidDataException("Saved active effect has no source effect ordinal.");
            var entry = Build(definition, saved.Generation, saved);
            if (!_entries.TryAdd((saved.Spell, saved.EffectOrdinal), entry))
                throw new InvalidDataException("Saved active effects duplicate an instance identity.");
        }
    }

    internal void BindExecutor(Action<FalloutFormKey, FalloutPluginRecord, FalloutGameModeProgram, FalloutScriptEffectLocals> execute)
    {
        ArgumentNullException.ThrowIfNull(execute);
        if (_execute is not null) throw new InvalidOperationException("Player active-effect executor is already bound.");
        _execute = execute;
    }

    public void Synchronize()
    {
        var selection = _selection().Distinct().ToArray();
        if (_synchronizing)
        {
            if (!selection.SequenceEqual(_synchronizingSelection))
                throw new NotSupportedException("Active-effect source selection changed during its script invocation.");
            return;
        }
        var execute = _execute ?? throw new NotSupportedException("Player active effects have no genuine script executor.");
        // Every value that is read comes by here, and most people have no effect with a script to it.
        if (_entries.Count == 0 && Array.TrueForAll(selection, form => _declarations.Scripts(form).Count == 0)) return;
        _synchronizing = true;
        _synchronizingSelection = selection;
        try
        {
            var candidates = selection.SelectMany(form => _declarations.Scripts(form)).ToArray();
            // Resolve every winning definition before publishing any new effect.
            foreach (var definition in candidates)
                if (!_entries.ContainsKey((definition.Spell, definition.EffectOrdinal)))
                {
                    var generation = checked(_generation + 1);
                    var entry = Build(definition, generation, null);
                    _entries.Add((definition.Spell, definition.EffectOrdinal), entry);
                    _generation = generation;
                }
            var active = candidates.Where(effect => FalloutCondition.AllPass(effect.Conditions, _condition, evaluateRunOn: true))
                .Select(effect => (effect.Spell, effect.EffectOrdinal)).ToHashSet();
            foreach (var entry in _entries.Values)
                if (entry.State.Active && !active.Contains((entry.State.Spell, entry.State.EffectOrdinal)))
                {
                    entry.State = entry.State with { Active = false };
                    if (entry.State.Started) Run(entry, "ScriptEffectFinish");
                }
            foreach (var definition in candidates)
            {
                var key = (definition.Spell, definition.EffectOrdinal);
                if (!active.Contains(key)) continue;
                var entry = _entries[key];
                if (entry.State.Error is { } retained) throw new NotSupportedException(retained);
                if (!entry.State.Active && entry.State.Started)
                {
                    var generation = checked(_generation + 1);
                    entry = Build(definition, generation, null);
                    _entries[key] = entry;
                    _generation = generation;
                }
                entry.State = entry.State with { Active = true };
                if (entry.State.Started) continue;
                try
                {
                    if (entry.Blocks.TryGetValue("ScriptEffectStart", out var start))
                        execute(_records.RuntimeFormKey(FalloutPlayerActorValues.PlayerReference), entry.Script, start, entry.Locals);
                    entry.State = entry.State with { Started = true, Locals = entry.Locals.Capture() };
                }
                catch (Exception error)
                {
                    entry.State = entry.State with
                    {
                        Error = $"Active effect {definition.Spell}/{definition.EffectOrdinal} Start failed: {error.Message}",
                        Locals = entry.Locals.Capture()
                    };
                    throw;
                }
            }
        }
        finally
        {
            _synchronizingSelection = [];
            _synchronizing = false;
        }
    }

    /// <summary>Lets the scripts of effects that are there do what they do all the while.</summary>
    internal void Advance(double seconds)
    {
        if (seconds <= 0 || _synchronizing) return;
        foreach (var entry in _entries.Values.Where(entry => entry.State is { Active: true, Started: true, Error: null } && entry.Blocks.ContainsKey("ScriptEffectUpdate")).ToArray())
        {
            entry.Locals.Elapsed = entry.State.Elapsed + seconds;
            entry.State = entry.State with { Elapsed = entry.Locals.Elapsed };
            Run(entry, "ScriptEffectUpdate");
        }
    }

    private void Run(Entry entry, string block)
    {
        if (entry.Blocks.TryGetValue(block, out var program))
            _execute!(_records.RuntimeFormKey(FalloutPlayerActorValues.PlayerReference), entry.Script, program, entry.Locals);
    }

    public void RequireStarted(FalloutFormKey spell, IReadOnlyList<FalloutAbilityScript> scripts)
    {
        Synchronize();
        if (!_selection().Contains(spell)) throw new InvalidDataException("Ability query does not belong to the live constant-effect selection.");
        foreach (var definition in scripts)
        {
            if (!_entries.TryGetValue((spell, definition.EffectOrdinal), out var entry) || entry.Definition != definition &&
                (entry.Definition.Effect != definition.Effect || entry.Definition.Script != definition.Script))
                throw new InvalidDataException("Ability query differs from its owned effect/script identity.");
            if (entry.State.Error is { } retained) throw new NotSupportedException(retained);
            if (!_synchronizing && entry.State.Active && !entry.State.Started)
                throw new NotSupportedException("Ability query reached an incomplete ScriptEffectStart.");
        }
    }

    private Entry Build(FalloutAbilityScript definition, long generation, FalloutPlayerAbilityScriptState? saved)
    {
        var spell = _records.GetEffective(definition.Spell);
        var effect = _records.GetEffective(definition.Effect);
        var script = _records.GetEffective(definition.Script);
        if (spell.Signature != "SPEL")
            throw new NotSupportedException("Scripted constant enchantments require their equipped-item instance lifecycle.");
        if (effect.Signature != "MGEF" || script.Signature != "SCPT")
            throw new InvalidDataException("Active-effect source links are not MGEF/SCPT.");
        var fields = script.ReadSubrecords().ToArray();
        var headers = fields.Where(field => field.Signature == "SCHR").ToArray();
        var compiled = fields.Where(field => field.Signature == "SCDA").ToArray();
        var sources = fields.Where(field => field.Signature == "SCTX").ToArray();
        if (headers.Length != 1 || headers[0].Data.Length != 20 || compiled.Length != 1 ||
            FalloutScriptHeader.Read(headers[0].Data.Span).CompiledBytes != compiled[0].Data.Length || sources.Length != 1)
            throw new NotSupportedException("Active-effect execution requires complete compiled identity and the shipped source-program owner.");
        var blocks = FalloutDeliveredEffects.ReadBlocks(script);
        var state = new FalloutPlayerAbilityScriptState(definition.Spell, definition.EffectOrdinal, definition.Effect, definition.Script,
            spell.Plugin.Name, Hash(spell), effect.Plugin.Name, Hash(effect), script.Plugin.Name, Hash(script),
            generation, false, false, null, []);
        var savedSource = saved is null ? null : saved with { Active = false, Started = false, Error = null, Locals = state.Locals, Elapsed = 0 };
        if (savedSource is not null && savedSource != state)
            throw new InvalidDataException("Saved active-effect sources/order differ from winning owned bytes.");
        var locals = new FalloutScriptEffectLocals(script, saved?.Locals);
        return new(definition, saved ?? state, script, locals, blocks);
    }

    internal FalloutPlayerAbilityScriptsSnapshot Capture()
    {
        if (_synchronizing) throw new NotSupportedException("Saving an active-effect invocation requires its continuation owner.");
        return new(Schema, FalloutPlayerActorValues.PlayerReference, _player.Player, _player.PlayerWinner, _player.PlayerSha256,
            _generation, _entries.Values.OrderBy(entry => entry.State.Generation)
                .Select(entry => entry.State with { Locals = entry.Locals.Capture() }).ToArray());
    }
    internal static void Validate(FalloutPlayerAbilityScriptsSnapshot state)
    {
        ArgumentNullException.ThrowIfNull(state);
        if (state.Schema != Schema || state.Reference != FalloutPlayerActorValues.PlayerReference || state.Player.ObjectId == 0 ||
            string.IsNullOrWhiteSpace(state.PlayerWinner) || !ValidHash(state.PlayerSha256) || state.LastGeneration < 0 || state.Effects is null ||
            state.Effects.Any(effect => effect is null || effect.Spell.ObjectId == 0 || effect.Effect.ObjectId == 0 || effect.Script.ObjectId == 0 ||
                effect.EffectOrdinal < 0 || effect.Generation <= 0 || effect.Generation > state.LastGeneration ||
                string.IsNullOrWhiteSpace(effect.SpellWinner) || string.IsNullOrWhiteSpace(effect.EffectWinner) || string.IsNullOrWhiteSpace(effect.ScriptWinner) ||
                !ValidHash(effect.SpellSha256) || !ValidHash(effect.EffectSha256) || !ValidHash(effect.ScriptSha256) || effect.Locals is null ||
                effect.Error is { Length: 0 } || effect.Started && effect.Error is not null ||
                effect.Active && !effect.Started && effect.Error is null ||
                effect.Locals.Where((cell, index) => cell is null || cell.Index == 0 || cell.Ordinal != index).Any()) ||
            state.Effects.Select(effect => (effect.Spell, effect.EffectOrdinal)).Distinct().Count() != state.Effects.Count ||
            state.Effects.Select(effect => effect.Generation).Distinct().Count() != state.Effects.Count)
            throw new InvalidDataException("Saved player active-effect identity/lifecycle is invalid.");
    }
    private static string Hash(FalloutPluginRecord source) => source.ReadDataHash().ToLowerInvariant();
    private static bool ValidHash(string value) => value is { Length: 64 } && value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');
}
