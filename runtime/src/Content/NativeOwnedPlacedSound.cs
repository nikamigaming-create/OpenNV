using Godot;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

// A real source REFR/SOUN emitter: no model or editor-marker geometry is needed.
internal sealed partial class NativeOwnedPlacedSound : Node3D, IGamebryoReferenceEnableLifecycle
{
    private readonly FalloutReferenceWorld _world;
    private readonly FalloutFormKey _reference;
    private readonly FalloutSoundRecord _source;
    private readonly FalloutAnimationSoundEvents _events;
    private readonly NativeOwnedAnimationSoundPlayer _sounds;
    private readonly Action<string> _failure;
    private readonly FalloutReferencePrimitive? _volume;
    private readonly float _unitsToMetres;
    /// <summary>The hour by the world's clock, for sounds that keep hours.</summary>
    internal Func<float>? Hour { get; init; }
    private bool _started;
    private bool _sourceRetired;
    private string? _retirementError;
    private long? _generation;
    private string? _error;
    internal NativeOwnedAnimationSoundPlayer PlaybackOwner => _sounds;
    internal object State => new
    {
        reference = _reference.ToString(),
        sound = _source.FormKey.ToString(),
        sourceLoop = _source.IsLooping,
        volume = _volume,
        started = _started,
        generation = _generation,
        error = _error,
        retirementError = _retirementError
    };

    internal NativeOwnedPlacedSound(FalloutPluginStack records, RuntimeLiveContentSource content,
        FalloutReferenceWorld world, FalloutPlacedReference reference, float unitsToMetres, Action<string> failure)
    {
        _world = world; _reference = reference.FormKey; _failure = failure;
        if (records.GetEffective(reference.Base).Signature != "SOUN")
            throw new InvalidDataException("Placed sound has no actual SOUN base.");
        _volume = FalloutReferencePrimitive.ReadSound(records.GetEffective(reference.FormKey));
        _unitsToMetres = unitsToMetres;
        _source = FalloutSoundRecordReader.Read(records, reference.Base);
        var state = world.Get(_reference); _events = state.AnimationSoundEvents;
        Name = $"Reference_{_reference}";
        SetMeta("opennv_reference_form_key", _reference.ToString());
        SetMeta("opennv_source_form", reference.Base.ToString());
        _sounds = new(records, content, this, unitsToMetres, state.SoundRandom, _events, referenceLoopOwner: true)
        { Name = "OwnedPlacedSounds" };
        AddChild(_sounds);
    }

    internal Vector3 EmitterPosition(Vector3 listener)
    {
        if (_volume is null) return GlobalPosition;
        var local = ToLocal(listener) / _unitsToMetres;
        var nearest = _volume.ClosestSoundPoint(local.X, -local.Z, local.Y);
        return ToGlobal(new Vector3(nearest.X, nearest.Z, -nearest.Y) * _unitsToMetres);
    }

    public override void _Ready()
    {
        // Only this parent Ready boundary may add restored voice siblings.
        _sounds.RestoreReferencePcm();
    }

    public override void _Process(double delta)
    {
        if (_sourceRetired || _error is not null) return;
        try
        {
            _sounds.RequirePcmRestored();
            var eligible = _world.IsEnabled(_reference) && !_world.Get(_reference).Destroyed &&
                (_source.StartTime == _source.StopTime || Hour is null || FalloutAcousticSpace.AtThisHour(_source, Hour()));
            if (!eligible) { StopSource(); return; }
            if (_started && _generation is { } generation)
            {
                var previous = _events.RequireEvent(generation);
                if (previous.End is FalloutAnimationSoundEnd.Faulted or FalloutAnimationSoundEnd.Cancelled)
                    throw new InvalidDataException("Placed SOUN retained a failed voice continuation: " + previous.Error);
                if (previous.End == FalloutAnimationSoundEnd.SourceUnloaded)
                {
                    // A staged replacement may have joined an old still-live
                    // owner. Its committed source unload begins a new epoch.
                    _started = false; _generation = null;
                }
            }
            if (_source.RandomChancePercent != 0) { AdvanceChance(delta); return; }
            if (_started) return;
            // Cold PCM voices restore in the shared child owner. A source loop
            // must join that actual generation, not dispatch a second startup.
            var active = _events.ActiveEvents.ToArray();
            if (active.Length != 0)
            {
                if (active.Length != 1 || active[0].Sound != _source.FormKey ||
                    active[0].TextKey != "SOUN:" + _source.FormKey || !_events.HasLivePlayback(active[0].Generation))
                    throw new InvalidDataException("Placed SOUN has an ambiguous or unavailable retained source voice.");
                _generation = active[0].Generation;
            }
            else if (_source.IsLooping)
            {
                // Native ordinary reference startup only creates a voice for
                // Loop; a finite SOUN declaration is not an ambient scheduler.
                // Some placed loops reference a file absent from the winning
                // installation. Report it before consuming a variant draw or
                // creating a generation that can never have a playback cursor.
                if (_source.HasExactFile)
                {
                    try { _sounds.PrepareSound(_source.FormKey); }
                    catch (FileNotFoundException missing)
                    {
                        _error = missing.Message;
                        _failure($"Placed SOUN {_source.FormKey} unavailable: {_error}");
                        return;
                    }
                }
                if (_sounds.DispatchSound(_source.FormKey, this) == "unbound-source-sound")
                    throw new NotSupportedException($"Placed SOUN {_source.FormKey} failed: {string.Join(" | ", _sounds.Unbound)}");
                _generation = _events.Events.Last().Generation;
            }
            _started = true;
        }
        catch (Exception error)
        {
            _error = error.Message; _events.Fail(null, error.Message, "placed-SOUN:" + _source.FormKey);
            _failure(error.Message);
        }
    }

    // A sound with a chance is heard now and then: once every second in which it is silent, the chance decides whether it plays.
    private const double ChanceInterval = 1;
    private double _chanceClock;
    private void AdvanceChance(double delta)
    {
        if (_events.ActiveEvents.Any()) { _chanceClock = 0; return; }
        _chanceClock += delta;
        if (_chanceClock < ChanceInterval) return;
        _chanceClock = 0;
        if (_world.Get(_reference).SoundRandom.NextBounded(100) >= _source.RandomChancePercent) return;
        if (_sounds.DispatchSound(_source.FormKey, this) == "unbound-source-sound")
            throw new NotSupportedException($"Placed SOUN {_source.FormKey} failed: {string.Join(" | ", _sounds.Unbound)}");
    }

    public void BeforeReferenceDisabled()
    {
        // Presentation staging/culling does not change gameplay authority.
        if (!_world.IsEnabled(_reference) || _world.Get(_reference).Destroyed) StopSource();
    }
    private void StopSource()
    {
        _sounds.StopEmitterLoops(this); _started = false; _generation = null;
    }
    internal void RetireSourceBindings()
    {
        if (_sourceRetired)
        {
            if (_retirementError is not null) throw new InvalidOperationException(_retirementError);
            return;
        }
        _sourceRetired = true;
        // The caller owns actual source unload/replacement, before any native
        // descendant exits. Raw unexpected tree loss must still cancel.
        try { NativeOwnedAnimationSoundPlayer.UnloadSourceLoops(this); }
        catch (Exception error)
        {
            _retirementError = error.Message;
            _events.Fail(null, error.Message, "placed-SOUN-retirement:" + _source.FormKey);
            throw;
        }
    }

    internal static void RetireSubtree(Node root)
    {
        Exception? failure = null;
        foreach (var sound in OpenNV.Runtime.SceneGraph.NodeTraversal.SelfAndDescendants<NativeOwnedPlacedSound>(root))
        {
            try { sound.RetireSourceBindings(); }
            catch (Exception error) { failure ??= error; }
        }
        if (failure is not null) throw new InvalidOperationException("Placed SOUN retirement lost a source continuation.", failure);
    }
}
