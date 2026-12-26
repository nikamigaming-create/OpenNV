using System.Buffers.Binary;
using Godot;

namespace OpenNV.Runtime.Presentation.Speech;

/// <summary>Spatial output tied to a live speaker. No quest or dialogue state is advanced here.</summary>
internal sealed partial class SpatialSpeech : AudioStreamPlayer3D
{
    private const int Rate = 48000;
    private readonly Queue<byte[]> _buffer = [];
    private Func<Vector3?> _anchor = null!;
    private VoiceStudioPipe? _pipe;
    private VoiceStudioPipe.Line? _line;
    private AudioStreamGeneratorPlayback? _playback;
    private AudioStream? _owned;
    private int _queued, _capacity, _initialSkips;
    private double _waiting;
    private bool _started;
    private ulong? _firstPacket;
    private bool _slowSource;
    private SpeechEnvelope? _envelope;
    internal Action<SpeechShape>? Articulate { get; set; }
    internal int ArticulatedFrames { get; private set; }

    internal void BindFace(Action<SpeechShape> articulate, byte[]? mono = null)
    {
        if (RateHz <= 0) return;
        Articulate = articulate;
        _envelope = new(RateHz);
        if (mono is not null) _envelope.Append(mono);
    }

    private Action<double?>? _follow;
    /// <summary>Tells somebody at every frame how far the sound is, and once nothing when it is over. For a mouth whose movements are known.</summary>
    internal void Follow(Action<double?> follow) => _follow = follow;

    internal bool Started => _started;
    internal bool Ended { get; private set; }
    internal string? Failure { get; private set; }
    internal int SamplesFed { get; private set; }
    internal int Underruns { get; private set; }
    internal int RateHz { get; private set; }
    internal float Seconds => !Ended && _started ? GetPlaybackPosition() : 0;
    internal event Action? Completed;

    private static SpatialSpeech Create(Node parent, Func<Vector3?> anchor, float decibels)
    {
        var position = anchor() ?? throw new InvalidOperationException("Speech lacks a live actor position.");
        var source = new SpatialSpeech
        {
            Name = "ActorSpeech",
            _anchor = anchor,
            TopLevel = true,
            VolumeDb = decibels,
            MaxDb = 0,
            UnitSize = 3,
            AttenuationModel = AttenuationModelEnum.InverseDistance,
            AttenuationFilterDb = -4,
            PanningStrength = .85f,
        };
        if (parent.GetTree().Paused) source.ProcessMode = ProcessModeEnum.Always;
        parent.AddChild(source);
        source.GlobalPosition = position;
        return source;
    }

    internal static SpatialSpeech Recorded(Node parent, AudioStream stream, Func<Vector3?> anchor,
        float decibels = 0, bool ownsStream = false)
    {
        var source = Create(parent, anchor, decibels);
        if (ownsStream) source._owned = stream;
        source.Stream = stream;
        source.RateHz = stream is AudioStreamWav pcm ? pcm.MixRate : 0;
        source.Finished += source.Finish;
        source.Play();
        source._started = true;
        return source;
    }

    internal static SpatialSpeech Synthesize(Node parent, VoiceCasting voice, string text, Func<Vector3?> anchor,
        float decibels, VoiceStudioPipe pipe)
    {
        var line = pipe.Request(voice, text);
        try
        {
            var source = Create(parent, anchor, decibels);
            source.PitchScale = voice.Pitch;
            source._pipe = pipe;
            source._line = line;
            source.RateHz = Rate;
            GD.Print($"OPENNV_SPEECH_SYNTHETIC voice={voice.Id} speakerSeed={voice.Seed} characters={text.Length} pitch={voice.Pitch:F3} sourceAudio=false");
            return source;
        }
        catch
        {
            pipe.Cancel(line);
            throw;
        }
    }

    public override void _Process(double delta)
    {
        if (Ended) return;
        if (_anchor() is not { } point)
        {
            Abort("speaker-unloaded");
            return;
        }
        GlobalPosition = point;
        if (_started && _envelope is not null)
        {
            var shape = _envelope.At(Seconds);
            if (shape.Open > .02f) ArticulatedFrames++;
            Articulate?.Invoke(shape);
        }
        if (_started) _follow?.Invoke(Seconds);
        if (_line is not { } line) return;
        if (line.Failure is { } error)
        {
            Abort(error);
            return;
        }
        var input = line.Packets.Reader;
        while (_queued < Rate * (_slowSource && !_started ? 30 : 2) && input.TryRead(out var chunk))
        {
            _firstPacket ??= Time.GetTicksUsec();
            _envelope?.Append(chunk);
            _buffer.Enqueue(chunk);
            _queued += chunk.Length / 2;
            _waiting = 0;
        }
        var complete = input.Completion.IsCompleted;
        if (!complete && (!_started || _queued < Rate / 2) && _pipe!.Ready && (_waiting += delta) > 25)
        {
            Abort("renderer-packet-timeout");
            return;
        }
        if (!_started)
        {
            if (!complete)
            {
                if (_queued < Rate * 1.12) return;
                if (_firstPacket is { } tick && Time.GetTicksUsec() - tick > 800000.0 * _queued / Rate)
                    _slowSource = true;
                if (_slowSource && _queued < 30 * Rate) return;
            }
            if (_queued == 0)
            {
                Abort("empty-render");
                return;
            }
            _owned = new AudioStreamGenerator
            {
                MixRateMode = AudioStreamGenerator.AudioStreamGeneratorMixRate.Custom,
                MixRate = Rate,
                BufferLength = 1.6f,
            };
            Stream = _owned;
            Play();
            _started = true;
        }
        if (_playback is null)
        {
            if (!HasStreamPlayback()) return;
            _playback = GetStreamPlayback() as AudioStreamGeneratorPlayback;
            if (_playback is null)
            {
                Abort("missing-audio-mixer");
                return;
            }
            _capacity = _playback.GetFramesAvailable();
            // A spatial player can be waiting for the audio server to bind
            // its stream before the first sample is ready to submit.
            _initialSkips = _playback.GetSkips();
        }
        while (_buffer.TryPeek(out var bytes) && _playback.CanPushBuffer(bytes.Length / 2))
        {
            var stereo = new Vector2[bytes.Length / 2];
            for (var i = 0; i < stereo.Length; i++)
            {
                var sample = BinaryPrimitives.ReadInt16LittleEndian(bytes.AsSpan(i * 2)) / 32768f;
                stereo[i] = new(sample, sample);
            }
            if (!_playback.PushBuffer(stereo))
            {
                Abort("audio-buffer-rejected");
                return;
            }
            _buffer.Dequeue();
            _queued -= stereo.Length;
            SamplesFed += stereo.Length;
        }
        if (!complete || _queued > 0) Underruns = _playback.GetSkips() - _initialSkips;
        if (complete && _queued == 0 && _playback.GetFramesAvailable() >= _capacity) Finish();
    }

    private void Abort(string reason)
    {
        Failure = reason;
        GD.PushWarning($"OPENNV_SPEECH_INTERRUPTED reason={reason} frames={SamplesFed}");
        Finish();
    }

    private void Finish()
    {
        if (Ended) return;
        var handler = Completed;
        Cancel();
        handler?.Invoke();
    }

    internal void Cancel()
    {
        if (Ended) return;
        Retire();
        QueueFree();
    }

    private void Retire()
    {
        if (Ended) return;
        Ended = true;
        Completed = null;
        Articulate?.Invoke(default);
        Articulate = null;
        _follow?.Invoke(null);
        _follow = null;
        _envelope = null;
        if (_line is not null)
        {
            _pipe!.Cancel(_line);
            GD.Print($"OPENNV_SPEECH_RELEASE frames={SamplesFed} animated={ArticulatedFrames} pendingSkips={_initialSkips} skips={Underruns} failure={Failure ?? "none"}");
        }
        Stop();
        Stream = null;
        _playback?.Dispose();
        _owned?.Dispose();
        _buffer.Clear();
        _line = null;
        _pipe = null;
        _anchor = null!;
    }

    public override void _ExitTree() => Retire();
}
