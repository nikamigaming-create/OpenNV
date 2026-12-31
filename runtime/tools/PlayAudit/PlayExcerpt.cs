using System.Diagnostics;
using System.Runtime.InteropServices;
using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Only entered from an explicit local tools scene. The project's own
/// master bus supplies stereo and the shared sample clock. No hidden game
/// state, desktop windows or microphone enter the recording.
/// </summary>
internal sealed class PlayExcerpt : IDisposable
{
    private const int FramesPerSecond = 24;
    private readonly Viewport _view;
    private readonly Vector2I _size;
    private readonly FileStream _sound;
    private readonly Process _encoder;
    private readonly AudioEffectCapture _tap;
    private readonly int _index, _rate, _seconds;
    private readonly ulong _start;
    private int _written, _peakHold;
    private long _samples;
    private byte[]? _last;
    private Exception? _error;
    private bool _closed;
    internal double Seconds => _samples / (double)_rate;

    internal static PlayExcerpt? Begin(Node host)
    {
        var destination = OS.GetEnvironment("OPENNV_PLAY_EXCERPT");
        if (destination.Length == 0) return null;
        if (!Path.IsPathFullyQualified(destination) || !Directory.Exists(destination) ||
            Directory.EnumerateFileSystemEntries(destination).Any())
            throw new InvalidDataException("An excerpt needs a new empty local output directory.");
        if (DisplayServer.GetName() == "headless") throw new NotSupportedException("An excerpt needs a real viewport.");
        return new(host.GetViewport(), destination);
    }

    private PlayExcerpt(Viewport view, string folder)
    {
        _view = view;
        _size = (Vector2I)view.GetVisibleRect().Size;
        _rate = (int)AudioServer.GetMixRate();
        _seconds = int.TryParse(OS.GetEnvironment("OPENNV_PLAY_SECONDS"), out var limit) && limit is > 0 and <= 180
            ? limit : 90;
        if (_rate is < 8000 or > 96000 || _size.X is < 480 or > 1920 || _size.Y is < 240 or > 1080 ||
            _size.X % 2 != 0 || _size.Y % 2 != 0)
            throw new InvalidOperationException($"Invalid proof extent {_size} or mix rate {_rate}.");
        var start = new ProcessStartInfo("ffmpeg.exe")
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
        };
        foreach (var arg in new[] {
            "-hide_banner", "-loglevel", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgba",
            "-s", $"{_size.X}x{_size.Y}", "-r", $"{FramesPerSecond}", "-i", "pipe:0",
            "-an", "-c:v", "libx264", "-threads", "5", "-preset", "veryfast", "-crf", "16",
            "-maxrate", "20M", "-bufsize", "24M", "-pix_fmt", "yuv420p", Path.Combine(folder, "gameplay.mkv") })
            start.ArgumentList.Add(arg);
        _sound = new FileStream(Path.Combine(folder, $"game-{_rate}.f32"), FileMode.CreateNew, System.IO.FileAccess.Write);
        _tap = new AudioEffectCapture { BufferLength = 16 };
        _index = AudioServer.GetBusEffectCount(0);
        try { _encoder = Process.Start(start) ?? throw new InvalidOperationException("No local encoder."); }
        catch
        {
            _sound.Dispose();
            _tap.Dispose();
            throw;
        }
        AudioServer.AddBusEffect(0, _tap);
        _start = Time.GetTicksMsec();
        RenderingServer.FramePostDraw += Observe;
        GD.Print($"OPENNV_EXCERPT recording=true display={_size} hz={_rate} secondsLimit={_seconds} fps={FramesPerSecond}");
    }

    private void Observe()
    {
        if (_closed) return;
        try
        {
            if (Time.GetTicksMsec() - _start > (ulong)(_seconds + 4) * 1000 || _samples >= _rate * _seconds)
            {
                Close();
                return;
            }
            if (_tap.GetDiscardedFrames() != 0) throw new InvalidDataException("Game audio overran capture buffer.");
            int count = _tap.GetFramesAvailable();
            if (count > 0)
            {
                var pcm = _tap.GetBuffer(count);
                if (pcm.Length != count) throw new InvalidDataException("Short mixer read.");
                _sound.Write(MemoryMarshal.AsBytes(pcm.AsSpan()));
                _samples += pcm.Length;
            }
            int due = (int)(_samples * FramesPerSecond / _rate) + 1;
            if (_written >= due) return;
            if (_encoder.HasExited) throw new IOException("Encoder stopped before the end of the excerpt.");
            using var image = _view.GetTexture().GetImage();
            if (image.GetSize() != _size) throw new InvalidOperationException("Viewport changed size during the excerpt.");
            if (image.GetFormat() != Image.Format.Rgba8) image.Convert(Image.Format.Rgba8);
            var rgba = image.GetData();
            if (rgba.Length != _size.X * _size.Y * 4) throw new InvalidDataException("Unexpected viewport pixel payload.");
            _peakHold = Math.Max(_peakHold, due - _written - 1);
            var stream = _encoder.StandardInput.BaseStream;
            while (_written < due - 1)
            {
                stream.Write(_last ?? rgba);
                _written++;
            }
            stream.Write(rgba);
            _written++;
            _last = rgba;
        }
        catch (Exception e)
        {
            _error = e;
            GD.PushError("OPENNV_EXCERPT_FAIL " + e.Message);
            Close();
        }
    }

    private void Close()
    {
        if (_closed) return;
        _closed = true;
        RenderingServer.FramePostDraw -= Observe;
        _last = null;
        if (AudioServer.GetBusEffectCount(0) > _index && AudioServer.GetBusEffect(0, _index) == _tap)
            AudioServer.RemoveBusEffect(0, _index);
        _tap.Dispose();
        _sound.Dispose();
        try
        {
            _encoder.StandardInput.Close();
            if (!_encoder.WaitForExit(15000))
            {
                _encoder.Kill();
                _encoder.WaitForExit();
                throw new TimeoutException("Encoder did not finish.");
            }
            if (_encoder.ExitCode != 0 || _written == 0 || _samples == 0) throw new IOException("Incomplete excerpt.");
        }
        catch (Exception e) { _error ??= e; }
        finally { _encoder.Dispose(); }
        GD.Print($"OPENNV_EXCERPT recording=false frames={_written} samples={_samples} seconds={Seconds:F2} longestHold={_peakHold} ok={_error is null}");
    }

    public void Dispose()
    {
        Close();
        if (_error is not null) throw new InvalidDataException($"Failed to record gameplay. {_error.Message}", _error);
    }
}
