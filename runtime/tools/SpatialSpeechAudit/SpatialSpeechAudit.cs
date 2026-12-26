using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.Tools;

/// <summary>Runs against Godot's mixer. No audio, subtitles or source files are exported.</summary>
public sealed partial class SpatialSpeechAudit : Node
{
    private Vector3 _position = new(-2, 0, -2);
    private AudioEffectCapture _capture = null!;
    private float _peak;
    private double _left, _right;
    private int _mixed;

    public override async void _Ready()
    {
        var code = 1;
        var slot = AudioServer.GetBusEffectCount(0);
        try
        {
            var args = OS.GetCmdlineUserArgs();
            var started = Time.GetTicksMsec();
            AddChild(new Camera3D { Current = true });
            var studio = RuntimeVoiceStudio.Start(this);
            if (args.Contains("--studio") && studio is null) throw new InvalidOperationException("Studio is disabled.");
            _capture = new AudioEffectCapture { BufferLength = 1 };
            AudioServer.AddBusEffect(0, _capture);
            using var first = Fallout1OwnedContentSource.LoadInstall(args[0]);
            using var second = Fo2NativeOwnedSource.LoadInstall(args[1]);
            foreach (var source in new IFalloutClassicOwnedSource[] { first, second })
            {
                var library = new ClassicSpeechLibrary(source);
                var line = source.EffectiveLogicalPaths("sound/speech/", ".acm")
                    .Select(path => library.Decode(Path.GetFileNameWithoutExtension(path)))
                    .First(line => line.Pcm.Length / (2.0 * line.SampleRate) is > 2.2 and < 4.6);
                var stream = new AudioStreamWav
                {
                    Format = AudioStreamWav.FormatEnum.Format16Bits,
                    MixRate = line.SampleRate,
                    Data = line.Pcm
                };
                var output = SpatialSpeech.Recorded(this, stream, () => _position, ownsStream: true);
                await Listen(output, line.Pcm.Length / (line.SampleRate * 2d));
            }
            var voice = VoiceCasting.For("Synthetic-A", false);
            if (voice != VoiceCasting.For("synthetic-a", false) || voice == VoiceCasting.For("Synthetic-B", false) ||
                VoiceCasting.For("Synthetic-A", true).Id == voice.Id)
                throw new InvalidOperationException("Speaker casting is unstable.");
            if (studio is not null)
            {
                while (!studio.ReadyForLines && Time.GetTicksMsec() - started < 92000 && studio.Failure is null)
                {
                    await Tick();
                    _capture.ClearBuffer();
                }
                if (!studio.ReadyForLines) throw new InvalidOperationException("Renderer unavailable: " + studio.Failure);
                GD.Print($"OPENNV_VOICE_WARM milliseconds={Time.GetTicksMsec() - started}");
                var skip = studio.Speak(this, voice, "Wait a moment. Please check all the boxes before you leave the room.", () => _position)!;
                while (!skip.Ended && skip.SamplesFed == 0 && Time.GetTicksMsec() - started < 105000)
                {
                    await Tick();
                    _capture.ClearBuffer();
                }
                if (skip.Ended || skip.SamplesFed == 0) throw new InvalidOperationException("No stream to interrupt.");
                skip.Cancel();
                await Silence();
                var synth = studio.Speak(this, VoiceCasting.For("Synthetic-B", true),
                    "Excuse me. I thought I heard somebody walking down the hall.", () => _position)!;
                await Listen(synth, null);
                if (studio.Pending != 0) throw new InvalidDataException("Renderer is still busy.");
            }
            if (_capture.GetDiscardedFrames() != 0) throw new InvalidDataException("Mixer audit lost samples.");
            GD.Print($"OPENNV_SPATIAL_AUDIO passed=true recorded=2 synthetic={studio is not null} lostFrames={_capture.GetDiscardedFrames()}");
            code = 0;
        }
        catch (Exception e) { GD.PushError(e.ToString()); }
        finally
        {
            if (AudioServer.GetBusEffectCount(0) > slot) AudioServer.RemoveBusEffect(0, slot);
            _capture?.Dispose();
            GetTree().Quit(code);
        }
    }

    private async Task Listen(SpatialSpeech output, double? expected)
    {
        _capture.ClearBuffer();
        _left = _right = _peak = _mixed = 0;
        var start = Time.GetTicksMsec();
        ulong first = 0;
        double balance = 0;
        var moved = false;
        while (!output.Ended && Time.GetTicksMsec() - start < 25000)
        {
            await Tick();
            Measure();
            var time = Time.GetTicksMsec();
            if (first == 0 && _peak > .001f) first = time;
            if (first != 0 && time - first > 720 && !moved)
            {
                balance = _left - _right;
                _left = _right = 0;
                _position = new(2, 0, -2);
                moved = true;
            }
        }
        var elapsed = (Time.GetTicksMsec() - start) * .001;
        GD.Print($"OPENNV_MIXER expected={expected:F3} elapsed={elapsed:F3} onset={first - start}ms frames={_mixed} " +
            $"fed={output.SamplesFed} peak={_peak:F4} pan={balance:F3}/{_right - _left:F3} skips={output.Underruns}");
        if (output.Failure is not null || !output.Ended || _peak is < .005f or > 1 || _mixed < 1000 ||
            balance <= 0 || _right <= _left || expected is { } duration && Math.Abs(elapsed - duration) > .45 ||
            expected is null && (output.SamplesFed < 48000 || output.Underruns != 0))
            throw new InvalidDataException("Speech duration, movement, level or continuity is wrong.");
        _position = new(-2, 0, -2);
        await Silence();
    }

    private async Task Silence()
    {
        await ToSignal(GetTree().CreateTimer(.15), SceneTreeTimer.SignalName.Timeout);
        _capture.ClearBuffer();
        _peak = 0;
        await ToSignal(GetTree().CreateTimer(.11), SceneTreeTimer.SignalName.Timeout);
        Measure();
        if (_peak > .00001f) throw new InvalidOperationException("Speech continued after retirement.");
    }

    private void Measure()
    {
        var count = _capture.GetFramesAvailable();
        if (count <= 0) return;
        foreach (var sample in _capture.GetBuffer(count))
        {
            _mixed++;
            _peak = Math.Max(_peak, Math.Max(Math.Abs(sample.X), Math.Abs(sample.Y)));
            _left += sample.X * sample.X;
            _right += sample.Y * sample.Y;
        }
    }

    private async Task Tick() => await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
}
