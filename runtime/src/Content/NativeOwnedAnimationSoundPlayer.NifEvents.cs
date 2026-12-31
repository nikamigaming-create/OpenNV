using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

internal sealed partial class NativeOwnedAnimationSoundPlayer : IGamebryoReferenceEnableLifecycle
{
    private sealed record Voice(Node3D Emitter, bool FollowEmitter, FalloutSoundLoop Loop, AudioStream? OwnedStream, Action? Completed, long? Generation)
    {
        internal Action? SourceEmitterExiting { get; set; }
        internal NativeOwnedSoundSourceScene? SourceScene { get; init; }
        internal NativeOwnedPcmStream? Pcm { get; init; }
        internal bool Releasing { get; set; }
        internal bool PlayerCamera { get; set; }
        internal IDisposable? Registration { get; set; }
        internal NativeOwnedFiniteSoundHost.Attachment? Attachment { get; set; }
        internal FalloutFiniteSoundCompletionWait? CompletionWait { get; set; }
        internal NativeOwnedFiniteSoundSaveDrain? SaveDrain { get; set; }
    }
    private readonly Dictionary<Node, Voice> _voices = [];
    private readonly Dictionary<string, Node3D> _emitters = new(StringComparer.Ordinal);

    internal bool CanRetireEmitter(Node3D emitter) => !_lostCaptureAtRetirement && !HasUnreceiptedFault &&
        !HasPendingEmitterSounds(emitter) && !HasEmitterVoices(emitter);

    internal bool HasEmitterVoices(Node3D emitter) => _voices.Values.Any(voice => voice.Emitter == emitter ||
        GodotObject.IsInstanceValid(voice.Emitter) && emitter.IsAncestorOf(voice.Emitter));

    private string DispatchNifEvent(FalloutNifTextKeyDeclaration declaration)
    {
        var text = declaration.Text;
        try
        {
            if (declaration.Kind == FalloutNifTextKeyDeclarationKind.Sound)
            {
                var editorId = declaration.EditorId!;
                var source = FalloutSoundRecordReader.Read(_records, FalloutSoundRecordReader.Find(_records, editorId).FormKey);
                var selected = ResolveEmitter(declaration.Emitter!, source.IsLooping);
                return Dispatch(FalloutNifTextKeyDeclarations.SoundPrefix + editorId, selected.Emitter, ownsLoopStop: true, followEmitter: selected.FollowEmitter);
            }
            if (declaration.Kind == FalloutNifTextKeyDeclarationKind.StopSounds)
            {
                var emitter = ResolveEmitter(declaration.Emitter!).Emitter;
                var count = StopVoices(emitter);
                LastEvent = new { ordinal = ++_eventCount, textKey = text, disposition = "source-stop-sounds", voices = count };
                ObserveEvent();
                return "source-stop-sounds";
            }
            if (_creatureSoundSource is not null && text.StartsWith("Enum:", StringComparison.OrdinalIgnoreCase) &&
                FalloutCreatureAnimationSounds.TryType(text, out var creatureType))
                return DispatchCreatureEnum(text, creatureType);
            return "unbound-runtime-event";
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
        {
            _events?.Fail(null, error.Message, text);
            _unbound.Add(text + ":" + error.Message);
            LastEvent = new { ordinal = ++_eventCount, textKey = text, disposition = "unbound-source-sound", error = error.Message };
            ObserveEvent();
            return "unbound-source-sound";
        }
    }

    internal (Node3D Emitter, bool FollowEmitter) ResolveEmitter(string name, bool sourceLoop = false)
    {
        var scene = CurrentSourceScene();
        var selected = RuntimeNativeNifSoundEmitters.Resolve(scene.Root, name, sourceLoop, SceneEmitterCache(scene));
        if (_sourceScenes is not null) _emitterScenes[selected.Emitter] = scene;
        return selected;
    }

    private void TrackVoice(Node voice, Node3D emitter, FalloutSoundLoop loop, FalloutFormKey sound, Action? completed, long? generation, bool followEmitter,
        NativeOwnedPcmStream? pcm = null)
    {
        var stream = voice is AudioStreamPlayer3D spatial ? spatial.Stream : ((AudioStreamPlayer)voice).Stream;
        var sourceScene = _emitterScenes.GetValueOrDefault(emitter);
        sourceScene?.RequireEmitter(emitter);
        var state = new Voice(emitter, followEmitter, loop, loop.Mode == FalloutSoundLoopMode.None ? null : stream, completed, generation)
        { Pcm = pcm, SourceScene = sourceScene, PlayerCamera = _cameraKey };
        var entry = generation is { } boundGeneration ? _events!.RequireEvent(boundGeneration) : null;
        var retain = loop.Mode == FalloutSoundLoopMode.None && entry is { End: FalloutAnimationSoundEnd.Active, Played: true } &&
            stream is not null && double.IsFinite(stream.GetLength()) && stream.GetLength() > 0 &&
            stream.GetMeta("opennv_owned_media_sha256", "").AsString().Equals(entry.MediaSha256, StringComparison.OrdinalIgnoreCase);
        try
        {
            if (!followEmitter && !retain)
                throw new NotSupportedException("Positional-only source sound lacks its retained finite source generation.");
            if (retain)
                state.Attachment = NativeOwnedFiniteSoundHost.Attach(_records, _events!, generation!.Value, voice, emitter, loop,
                    () =>
                    {
                        StopVoice(voice);
                        FinishVoice(voice, FalloutAnimationSoundEnd.Cancelled);
                    },
                    () =>
                    {
                        if (voice is AudioStreamPlayer3D spatialVoice) ApplyListener(spatialVoice, _spatial[spatialVoice]);
                    }, followEmitter, sourceScene);
            else if (voice is AudioStreamPlayer3D && sourceScene is not null)
            {
                AddChild(voice);
                PublishMappedVoicePosition(voice, state);
            }
            else if (voice is AudioStreamPlayer3D) emitter.AddChild(voice);
            else if (_referenceLoopOwner) _actor.AddChild(voice);
            else AddChild(voice);
            if (pcm is not null) voice.AddChild(new NativeOwnedPcmVoicePause(voice, pcm));
        }
        catch
        {
            _spatial.Remove(voice);
            voice.Free();
            throw;
        }
        var reference = _spatial.ContainsKey(voice) && followEmitter ? NativeOwnedSoundVoice.Identity(_records, emitter) : null;
        state.Registration = _records.SoundVoices.Register(sound, reference, "source-animation-or-response",
            () => GodotObject.IsInstanceValid(voice) && (voice is AudioStreamPlayer3D positioned ? positioned.Playing : ((AudioStreamPlayer)voice).Playing),
            () =>
            {
                StopVoice(voice);
                FinishVoice(voice, FalloutAnimationSoundEnd.SourceStopped);
            },
            () =>
            {
                StopVoice(voice);
                FinishVoice(voice, FalloutAnimationSoundEnd.Cancelled);
            },
            _events?.Identity, () => ReadFiniteVoice(voice, state), () => state.CompletionWait?.State,
            () => PrepareFiniteSaveDrain(voice, state),
            pcm is null ? null : () => ObservePcmVoice(voice, state).Ready);
        _voices.Add(voice, state);
        if (sourceScene is not null && _spatial.ContainsKey(voice) && state.Attachment is null)
        {
            // Moving the native voice into the correct audio viewport must not
            // silently extend an attached loop beyond its actual source node.
            state.SourceEmitterExiting = () =>
            {
                if (!_voices.ContainsKey(voice)) return;
                StopVoice(voice);
                FinishVoice(voice, FalloutAnimationSoundEnd.Cancelled);
            };
            emitter.TreeExiting += state.SourceEmitterExiting;
        }
        // Unexpected retirement of the actual audio node remains cancellation.
        // Retiring only its finite source attachment does not emit this signal.
        voice.TreeExiting += () =>
        {
            if (_voices.TryGetValue(voice, out var active))
            {
                _lostCaptureAtRetirement = true;
                if (active.Generation is { } id) _events!.Cancel(id, "Emitter retired before source completion.");
                _retiredCaptureDiagnostic ??= ReadCaptureDiagnostic(true);
            }
            ForgetVoice(voice);
            DisposeRetiredStreams();
        };
        voice.SetMeta("opennv_sound_emitter", emitter.GetPath().ToString());
        voice.SetMeta("opennv_sound_loop_mode", loop.Mode.ToString());
    }

    internal int StopEmitterLoops(Node3D emitter) => StopVoices(emitter, loopsOnly: true);
    internal int StopEmitterSounds(Node3D emitter) => StopVoices(emitter);

    private int StopVoices(Node3D emitter, bool loopsOnly = false)
    {
        var stopped = 0;
        foreach (var (node, voice) in _voices.ToArray())
        {
            if (!voice.FollowEmitter || voice.Emitter != emitter || voice.Releasing) continue;
            if (loopsOnly && voice.Loop.Mode == FalloutSoundLoopMode.None) continue;
            stopped++;
            if (voice.Loop.Mode is FalloutSoundLoopMode.EnvelopeFast or FalloutSoundLoopMode.EnvelopeSlow)
            {
                voice.Pcm!.ReleaseEnvelope();
                voice.Releasing = true;
                node.SetMeta("opennv_sound_envelope_releasing", true);
            }
            else
            {
                StopVoice(node);
                FinishVoice(node, FalloutAnimationSoundEnd.SourceStopped);
            }
        }
        return stopped;
    }

    private static void StopVoice(Node node)
    {
        if (node is AudioStreamPlayer3D spatial) spatial.Stop();
        else ((AudioStreamPlayer)node).Stop();
    }

    internal static void UnloadSourceLoops(Node root)
    {
        foreach (var owner in OpenNV.Runtime.SceneGraph.NodeTraversal.SelfAndDescendants<NativeOwnedAnimationSoundPlayer>(root))
            owner.RetireAttachedLoops();
    }

    internal void UnloadSourceLoops() => RetireAttachedLoops();

    void IGamebryoReferenceEnableLifecycle.BeforeReferenceDisabled()
    {
        if (_voices.Count == 0 || _events?.SourceEmitterDisabled != true) return;
        RetireAttachedLoops();
    }

    private void RetireAttachedLoops(bool cameraOnly = false)
    {
        // Disabling the source removes the emitter just as a cell unload
        // does. Never send a Finished callback or disturb a retained one-shot.
        foreach (var (node, voice) in _voices.ToArray())
        {
            if (voice.Loop.Mode == FalloutSoundLoopMode.None || cameraOnly && !voice.PlayerCamera) continue;
            StopVoice(node);
            FinishVoice(node, FalloutAnimationSoundEnd.SourceUnloaded);
        }
    }

    private void FinishVoice(Node node, FalloutAnimationSoundEnd end = FalloutAnimationSoundEnd.NativeFinished)
    {
        if (!_voices.TryGetValue(node, out var voice)) return;
        var completed = end is FalloutAnimationSoundEnd.NativeFinished or FalloutAnimationSoundEnd.SourceStopped;
        var settled = completed || end == FalloutAnimationSoundEnd.SourceUnloaded;
        if (settled && voice.Pcm is { } pcm)
        {
            try { pcm.RequireHealthy(); }
            catch (InvalidDataException error)
            {
                var textKey = voice.Generation is { } failedGeneration
                    ? _events!.RequireEvent(failedGeneration).TextKey : "native-pcm-mixer";
                _events?.Fail(voice.Generation, error.Message, textKey);
                _unbound.Add(textKey + ":" + error.Message);
                LastEvent = new { ordinal = ++_eventCount, textKey, disposition = "unbound-source-sound", error = error.Message };
                ForgetVoice(node);
                node.QueueFree();
                DisposeRetiredStreams();
                ObserveEvent();
                return;
            }
        }
        if (voice.Generation is { } generation)
        {
            if (end == FalloutAnimationSoundEnd.NativeFinished) voice.SaveDrain?.NativeFinished();
            if (settled) _events!.Complete(generation, end);
            else
            {
                _lostCaptureAtRetirement = true;
                _events!.Cancel(generation, "Native sound graph or voice retired before source completion.");
            }
        }
        var completion = completed ? voice.Completed : null;
        ForgetVoice(node);
        node.QueueFree();
        DisposeRetiredStreams();
        completion?.Invoke();
    }

    private void ForgetVoice(Node node)
    {
        _spatial.Remove(node);
        if (!_voices.Remove(node, out var voice)) return;
        if (voice.SourceEmitterExiting is { } sourceExit && GodotObject.IsInstanceValid(voice.Emitter))
            voice.Emitter.TreeExiting -= sourceExit;
        voice.Registration?.Dispose();
        voice.Attachment?.Dispose();
        if (voice.OwnedStream is { } stream)
        {
            if (node is AudioStreamPlayer3D spatial) spatial.Stream = null;
            else ((AudioStreamPlayer)node).Stream = null;
            stream.Dispose();
        }
    }

    private void DisposeRetiredStreams()
    {
        if (!_retired || _voices.Count != 0) return;
        _emitters.Clear();
        foreach (var stream in _streams.Values) stream.Dispose();
        _streams.Clear();
    }

    public override void _ExitTree() => RetirePlayback();

    internal void RetirePlayback()
    {
        if (_retired) return;
        _retired = true;
        // Only a proven finite, already-playing source generation has an
        // independent native node. Loops and other retirements still refuse.
        foreach (var (node, voice) in _voices.ToArray())
        {
            if (voice.Attachment?.Alive == true) continue;
            StopVoice(node);
            FinishVoice(node, FalloutAnimationSoundEnd.Cancelled);
        }
        if (_lostCaptureAtRetirement) _retiredCaptureDiagnostic ??= ReadCaptureDiagnostic(true);
        DisposeRetiredStreams();
    }
}
