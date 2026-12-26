using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

/// <summary>Consumes ordered KF events without owning the actor's animation clock.</summary>
internal sealed partial class NativeOwnedAnimationSoundPlayer : Node3D
{
    private readonly FalloutPluginStack _records;
    private readonly RuntimeLiveContentSource _content;
    private readonly Node3D _actor;
    private readonly float _unitsToMetres;
    private readonly FalloutSoundRandomState _random;
    private readonly FalloutAnimationSoundEvents? _events;
    private readonly Dictionary<string, (FalloutSoundRecord Source, IReadOnlyList<string> Variants, long Revision)> _descriptors = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, AudioStream> _streams = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<Node, FalloutAnimationSoundSelection> _spatial = [];
    private long _eventCount;
    private readonly SortedSet<string> _unbound = new(StringComparer.Ordinal);
    private bool _lostCaptureAtRetirement;
    private bool _retired;
    private readonly ulong _nativeOwner;
    private readonly bool _referenceLoopOwner;
    internal IReadOnlyList<Node> ActiveNativeVoices => _voices.Keys.ToArray();
    private FalloutAnimationSoundCaptureDiagnostic? _retiredCaptureDiagnostic;
    internal FalloutAnimationSoundCaptureDiagnostic CaptureDiagnostic => _retiredCaptureDiagnostic ?? ReadCaptureDiagnostic(_retired);

    private FalloutAnimationSoundCaptureDiagnostic ReadCaptureDiagnostic(bool retired) => new(CanCaptureSilent, retired,
        _lostCaptureAtRetirement, _spatial.Count, _voices.Count, _eventCount, Array.AsReadOnly(_unbound.ToArray()));
    private bool HasUnreceiptedFault => _events is null ? _unbound.Count != 0 :
        !_events.CanCapture || _unbound.Any(lane => !_events!.OwnsLane(lane));
    internal bool CanCaptureSilent => !_lostCaptureAtRetirement && !SourcePosePending && _pcmRestoreFailure is null &&
        _voices.Values.All(voice => voice.Pcm is not null && voice.Completed is null) && !HasUnreceiptedFault;
    internal bool CanRetireTransientEffect => _spatial.Count == 0 && _voices.Count == 0 && CanCaptureSilent;
    internal IReadOnlyCollection<string> Unbound => _unbound;
    internal IEnumerable<FalloutSoundRecord> Sources => _descriptors.Values.Select(entry => entry.Source);
    internal static Action<object>? SoundObserver { get; set; }
    internal object? LastEvent { get; private set; }
    internal object State => new
    {
        eventCount = _eventCount,
        ownerRetired = _retired,
        sourcePosePending = SourcePosePending,
        queuedSourceKeys = _pendingSourceSounds.Count,
        pcmRestoreError = _pcmRestoreFailure?.Message,
        activeSpatial = _spatial.Count,
        activeVoices = _voices.Count,
        unbound = _unbound.ToArray(),
        last = LastEvent,
        sourceEvents = _events?.RecentDiagnosticEvents,
        sourceEventsTotalCount = _events?.EventCount ?? 0,
        sourceEventsTruncated = (_events?.EventCount ?? 0) > FalloutAnimationSoundEvents.DiagnosticEventLimit,
        sourceEventsScope = "recent-diagnostic-tail;authoritative-save-history-unchanged",
        pcmContinuations = _voices.Where(pair => pair.Value.Pcm is not null).Select(pair => new
        {
            generation = pair.Value.Generation,
            nativeVoice = GodotObject.IsInstanceValid(pair.Key) ? (ulong?)pair.Key.GetInstanceId() : null,
            emitter = GodotObject.IsInstanceValid(pair.Value.Emitter) && pair.Value.Emitter.IsInsideTree()
                ? pair.Value.Emitter.GetPath().ToString() : null,
            continuation = ObservePcmVoice(pair.Key, pair.Value),
        }).ToArray(),
        finiteLifetime = _voices.Values.Where(voice => voice.Attachment is not null).Select(voice => new
        {
            generation = voice.Generation,
            nativeEmitter = voice.Attachment!.EmitterNativeOwner,
            emitter = voice.Attachment.EmitterPath,
            followsEmitter = voice.Attachment.FollowEmitter,
            retired = voice.Attachment.EmitterRetired,
            lastRealPosition = new[] { voice.Attachment.LastRealPosition.X, voice.Attachment.LastRealPosition.Y, voice.Attachment.LastRealPosition.Z }
        }).ToArray()
    };

    internal NativeOwnedAnimationSoundPlayer(FalloutPluginStack records, RuntimeLiveContentSource content,
        Node3D actor, float unitsToMetres, FalloutSoundRandomState random, FalloutAnimationSoundEvents? events = null, FalloutFormKey? creatureSoundSource = null, bool referenceLoopOwner = false,
        Func<string?, NativeOwnedSoundSourceScene>? sourceScenes = null, bool sourcePoseBoundary = false)
    {
        if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0) throw new ArgumentOutOfRangeException(nameof(unitsToMetres));
        _records = records;
        _content = content;
        _actor = actor;
        _unitsToMetres = unitsToMetres;
        _random = random;
        _events = events;
        _creatureSoundSource = creatureSoundSource;
        if (sourcePoseBoundary && sourceScenes is null)
            throw new ArgumentException("Deferred source sound requires its actual source-scene owner.", nameof(sourceScenes));
        _sourceScenes = sourceScenes;
        _sourcePoseBoundary = sourcePoseBoundary;
        _referenceLoopOwner = referenceLoopOwner;
        _nativeOwner = actor.GetInstanceId();
        if (_events is not null)
        {
            _events.ValidateMedia(content);
            _unbound.UnionWith(_events.OwnedLanes);
        }
        Name = "OwnedAnimationSounds";
    }

    internal string Dispatch(string textKey) => DispatchSourceText(textKey);

    internal string DispatchSound(FalloutFormKey form, Node3D? emitter = null, Action? completed = null) =>
        DispatchSourceSound(form, emitter, completed);

    internal void PrepareSound(FalloutFormKey form)
    {
        // No variant selection, event generation, RNG advance or playback.
        foreach (var path in Descriptor(form.ToString(), form).Variants) _ = PrepareStream(path);
    }

    private (FalloutSoundRecord Source, IReadOnlyList<string> Variants, long Revision) Descriptor(string editorId, FalloutFormKey? form)
    {
        if (!_descriptors.TryGetValue(editorId, out var entry) || entry.Revision != _records.SoundPaths.Revision(entry.Source.FormKey))
        {
            var key = form ?? FalloutSoundRecordReader.Find(_records, editorId).FormKey;
            var path = _records.SoundPaths.Read(key);
            var source = FalloutSoundRecordReader.Read(_records, key);
            entry = (source, FalloutAnimationSound.Variants(source, source.HasExactFile ? [] : _content.ResourcePathsUnder(source.LogicalPath)), path.Revision);
            _descriptors[editorId] = entry;
        }
        return entry;
    }

    private AudioStream PrepareStream(string path)
    {
        if (!_streams.TryGetValue(path, out var stream))
        {
            stream = NativeOwnedMediaLoader.LoadAudio(path);
            if (stream is AudioStreamWav wav) wav.LoopMode = AudioStreamWav.LoopModeEnum.Disabled;
            _streams.Add(path, stream);
        }
        return stream;
    }

    private string Dispatch(string textKey, Node3D emitter, bool ownsLoopStop, FalloutFormKey? form = null, Action? completed = null, bool followEmitter = true)
    {
        LastEvent = null;
        long? generation = null;
        try
        {
            var editorId = form?.ToString() ?? FalloutAnimationSound.EditorId(textKey);
            if (editorId is null) return "unbound-runtime-event";
            var entry = Descriptor(editorId, form);
            var stereoOutput = AudioServer.GetSpeakerMode() == AudioServer.SpeakerMode.ModeStereo;
            var selected = FalloutAnimationSound.WithTextKeyContext(
                FalloutAnimationSound.Select(entry.Source, entry.Variants, _random, ownsLoopStop, stereoOutput, supportsRadiusLoop: true), textKey);
            generation = _events?.Begin(_records, selected, textKey, stereoOutput, entry.Variants);
            foreach (var lane in selected.Unbound) _unbound.Add(selected.Source.FormKey + ":" + lane);
            var disposition = selected.Play ? selected.Unbound.Count == 0 ? "source-sound-playing" : "source-sound-dry-playing-partial" : "source-sound-chance-skipped";
            AudioStream? stream = null;
            NativeOwnedPcmStream? pcm = null;
            if (selected.Play)
            {
                stream = PrepareStream(selected.Path!);
                if (generation is { } mediaGeneration)
                    _events!.BindMedia(mediaGeneration, stream!.GetMeta("opennv_owned_media_sha256").AsString());
                var loop = FalloutSoundLoop.Read(selected.Source);
                if (loop.Mode != FalloutSoundLoopMode.None)
                {
                    pcm = new(stream, loop);
                    stream = pcm.Stream;
                }
                var voice = CreateOutput(stream, selected);
                TrackVoice(voice, emitter, loop, selected.Source.FormKey, completed, generation, followEmitter, pcm);
                if (!selected.Source.IsTwoDimensional) ApplyListener(voice, selected);
                PlayVoice(voice);
            }
            LastEvent = new
            {
                ordinal = ++_eventCount,
                textKey,
                disposition,
                selected,
                outputSpeakerMode = AudioServer.GetSpeakerMode().ToString(),
                asset = stream?.GetMeta("opennv_owned_media_source").AsString(),
                sha256 = stream?.GetMeta("opennv_owned_media_sha256").AsString(),
                randomOwner = "authoritative-source-owner-stream-retail-sequence-unmatched"
            };
            ObserveEvent();
            if (!selected.Play) completed?.Invoke();
            return disposition;
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
        {
            _events?.Fail(generation, error.Message, textKey);
            _unbound.Add(textKey + ":" + error.Message);
            LastEvent = new { ordinal = ++_eventCount, textKey, disposition = "unbound-source-sound", error = error.Message };
            ObserveEvent();
            return "unbound-source-sound";
        }
    }

    internal string Dispatch(FalloutNifTextKeyEvent key) => DispatchSourceText(key.Text);

    private string DispatchSegments(string text)
    {
        var dispositions = new List<string>();
        foreach (var declaration in FalloutNifTextKeyDeclarations.Read(text))
        {
            if (declaration.DispatchOrdinal is null) continue;
            var structural = declaration.Kind == FalloutNifTextKeyDeclarationKind.SequenceBoundary;
            dispositions.Add(structural ? "source-sequence-boundary" : DispatchNifEvent(declaration));
        }
        return string.Join(';', dispositions);
    }

    private void ObserveEvent() => SoundObserver?.Invoke(new
    {
        owner = _actor.GetMeta("opennv_reference_form_key", "unbound").AsString(),
        observation = LastEvent
    });

    public override void _Process(double delta)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.AnimationAudio);
        foreach (var (voice, selected) in _spatial)
        {
            var state = _voices[voice];
            if (state.Attachment is not null) continue;
            PublishMappedVoicePosition(voice, state);
            ApplyListener(voice, selected);
        }
    }

    private void ApplyListener(Node voice, FalloutAnimationSoundSelection selected)
    {
        var viewport = voice.GetViewport();
        var listener = (Node3D?)viewport.GetAudioListener3D() ?? viewport.GetCamera3D();
        // A radius sound retains its stereo image. Only its gain follows the
        // actual emitter and the world listener, including a moving source scene.
        var position = voice is AudioStreamPlayer3D positioned ? positioned.GlobalPosition :
            !IsInstanceValid(_voices[voice].Emitter) ? _voices[voice].Attachment?.LastRealPosition ?? listener?.GlobalPosition ?? default :
            _voices[voice].SourceScene?.Position(_voices[voice].Emitter) ?? _voices[voice].Emitter.GlobalPosition;
        // A sound that outlasts its place stays where that was.
        if (listener is not null && _actor is NativeOwnedPlacedSound placed && IsInstanceValid(placed) && placed.IsInsideTree())
        {
            position = placed.EmitterPosition(listener.GlobalPosition);
            if (voice is AudioStreamPlayer3D emitter && !emitter.GlobalPosition.IsEqualApprox(position))
                emitter.GlobalPosition = position;
        }
        var gain = listener is null ? float.NegativeInfinity : selected.GainDb +
            selected.Source.AttenuationDbAtDistanceGameUnits(position.DistanceTo(listener.GlobalPosition) / _unitsToMetres);
        if (voice is AudioStreamPlayer3D spatial) spatial.VolumeDb = gain;
        else ((AudioStreamPlayer)voice).VolumeDb = gain;
    }

    private Node CreateOutput(AudioStream stream, FalloutAnimationSoundSelection selected)
    {
        var source = selected.Source;
        Node voice = source.IsTwoDimensional || source.HasStereoRadius
            ? new AudioStreamPlayer { Stream = stream, PitchScale = selected.PitchScale, VolumeDb = selected.GainDb }
            : new AudioStreamPlayer3D
            {
                Stream = stream,
                PitchScale = selected.PitchScale,
                AttenuationModel = AudioStreamPlayer3D.AttenuationModelEnum.Disabled,
                MaxDistance = source.MaximumDistanceGameUnits * _unitsToMetres,
                AreaMask = 0
            };
        if (!source.IsTwoDimensional) _spatial.Add(voice, selected);
        if (source.HasStereoRadius) voice.SetMeta("opennv_sound_stereo_radius", true);
        return voice;
    }
}
