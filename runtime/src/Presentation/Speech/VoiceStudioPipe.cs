using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Threading.Channels;

namespace OpenNV.Runtime.Presentation.Speech;

/// <summary>One optional local renderer per play session. All game records stay in C#.
/// Only resolved lines and a cast index go over stdin. No game data can select code, paths or models.</summary>
internal sealed class VoiceStudioPipe : IDisposable
{
    internal sealed record Profile(string Studio, string Cast, string? Renderer = null);
    internal sealed class Line(long id)
    {
        internal readonly long Id = id;
        internal readonly Channel<byte[]> Packets = Channel.CreateBounded<byte[]>(new BoundedChannelOptions(64)
        { SingleReader = true, SingleWriter = true });
        internal readonly CancellationTokenSource Cancelled = new();
        internal string? Failure;
        internal void Fail(string reason)
        {
            Failure = reason;
            Packets.Writer.TryComplete();
            Cancelled.Cancel();
        }
    }

    private readonly Process _process;
    private readonly Channel<string> _outgoing = Channel.CreateBounded<string>(32);
    private readonly ConcurrentDictionary<long, Line> _active = [];
    private readonly CancellationTokenSource _lifetime = new();
    private long _last;
    private bool _disposed;
    private string? _failure;
    private volatile bool _ready;
    internal bool Ready => _ready && Failure is null;
    internal string? Failure => Volatile.Read(ref _failure);
    internal int Pending => _active.Count;

    internal VoiceStudioPipe(Profile profile)
    {
        if (!Path.IsPathFullyQualified(profile.Studio) || !Path.IsPathFullyQualified(profile.Cast))
            throw new InvalidDataException("Local studio and cast paths must be absolute.");
        var python = Path.Combine(profile.Studio, "python", "Scripts", "python.exe");
        if (!File.Exists(python) || !File.Exists(Path.Combine(profile.Studio, "Vox", "verified.json")) ||
            !File.Exists(Path.Combine(profile.Cast, "cast.json")))
            throw new FileNotFoundException("Local speech profile is incomplete.");
        // Synthesis is an optional local studio service, never a game format
        // or a packaged build dependency. Launch only the reviewed worker
        // bytes, independent of saves, mods, record strings or asset paths.
        var renderer = profile.Renderer ?? Path.GetFullPath(Path.Combine(profile.Cast,
            "..", "..", "local", "OpenNV-workshop", "tools", "OpenNV.VoiceStudio", "live.py"));
        if (!Path.IsPathFullyQualified(renderer) || !File.Exists(renderer))
            throw new FileNotFoundException("Install the local speech service with Set-OpenNVVoiceStudio.ps1.");
        var worker = File.ReadAllBytes(renderer);
        if (Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(worker)) !=
            "6D3F89F43AC03D3C740360CE6D2E188F574E93F4B8F9E5452B36B09F0718B4FB")
            throw new InvalidDataException("Local speech service does not match the reviewed renderer.");
        var start = new ProcessStartInfo(python)
        {
            WorkingDirectory = profile.Studio,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardInputEncoding = new UTF8Encoding(false),
            ArgumentList = { "-I", "-B", "-u", "-X", "utf8", "-c", Encoding.UTF8.GetString(worker), profile.Studio, profile.Cast },
        };
        _process = Process.Start(start) ?? throw new InvalidOperationException("Local studio process did not start.");
        _ = _process.StandardError.BaseStream.CopyToAsync(Stream.Null);
        _ = Receive(_lifetime.Token);
        _ = Transmit(_lifetime.Token);
    }

    internal Line Request(VoiceCasting cast, string text)
    {
        if (_disposed || _failure is not null) throw new InvalidOperationException(_failure ?? "Speech renderer closed.");
        if (_active.Count >= 8) throw new InvalidOperationException("All speech render slots are in use.");
        if (string.IsNullOrWhiteSpace(text) || text.Length > 16384) throw new InvalidDataException("Unplayable line length.");
        var line = new Line(++_last);
        _active[line.Id] = line;
        if (!_outgoing.Writer.TryWrite(JsonSerializer.Serialize(new { id = line.Id, voice = cast.Id, seed = cast.SeedFor(text), text })))
        {
            _active.TryRemove(line.Id, out _);
            throw new InvalidOperationException("Speech renderer queue full.");
        }
        if (_failure is { } reason && _active.TryRemove(line.Id, out _)) line.Fail(reason);
        return line;
    }

    internal void Cancel(Line line)
    {
        if (!_active.TryRemove(line.Id, out _)) return;
        line.Fail("cancelled");
        if (!_outgoing.Writer.TryWrite(JsonSerializer.Serialize(new { id = line.Id, cancel = true })))
            Stop("renderer-cancellation-lost");
    }

    private async Task Transmit(CancellationToken token)
    {
        try
        {
            var writer = _process.StandardInput;
            await foreach (var request in _outgoing.Reader.ReadAllAsync(token).ConfigureAwait(false))
            {
                await writer.WriteLineAsync(request.AsMemory(), token).ConfigureAwait(false);
                await writer.FlushAsync(token).ConfigureAwait(false);
            }
        }
        catch (Exception e) when (e is IOException or ObjectDisposedException or OperationCanceledException or InvalidOperationException)
        { Stop("renderer-stdin-closed"); }
    }

    private async Task Receive(CancellationToken token)
    {
        try
        {
            var source = _process.StandardOutput.BaseStream;
            var header = new byte[16];
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
            while (!token.IsCancellationRequested)
            {
                timeout.CancelAfter(_ready ? Timeout.InfiniteTimeSpan : TimeSpan.FromSeconds(90));
                await source.ReadExactlyAsync(header, timeout.Token).ConfigureAwait(false);
                var id = BinaryPrimitives.ReadInt64LittleEndian(header);
                var kind = BinaryPrimitives.ReadInt32LittleEndian(header.AsSpan(8));
                var size = BinaryPrimitives.ReadInt32LittleEndian(header.AsSpan(12));
                if (kind is < 0 or > 5 || size is < 0 or > 96000 || (size & 1) != 0 || (kind == 1) != (size > 0))
                    throw new InvalidDataException("Bad renderer packet.");
                if (!_ready)
                {
                    if (id != 0 || kind != 0)
                    {
                        Stop(kind switch { 4 => "gpu-busy", 5 => "incompatible-cast-or-model", _ => "renderer-startup-failed" });
                        return;
                    }
                    _ready = true;
                    continue;
                }
                if (id <= 0 || kind == 0) throw new InvalidDataException("Bad renderer sequence.");
                if (kind == 1)
                {
                    var data = new byte[size];
                    timeout.CancelAfter(TimeSpan.FromSeconds(24));
                    await source.ReadExactlyAsync(data, timeout.Token).ConfigureAwait(false);
                    timeout.CancelAfter(Timeout.Infinite);
                    if (_active.TryGetValue(id, out var line))
                    {
                        try { await line.Packets.Writer.WriteAsync(data, line.Cancelled.Token).ConfigureAwait(false); }
                        catch (Exception e) when (e is OperationCanceledException or ChannelClosedException) { }
                    }
                }
                else if (_active.TryRemove(id, out var finished))
                {
                    if (kind == 2) finished.Packets.Writer.TryComplete();
                    else finished.Fail(kind == 4 ? "renderer-busy" : "line-render-failed");
                }
            }
        }
        catch (OperationCanceledException) { Stop("renderer-timeout"); }
        catch (Exception e) when (e is IOException or InvalidDataException or InvalidOperationException)
        { Stop("renderer-disconnected"); }
    }

    private void Stop(string reason)
    {
        if (Interlocked.CompareExchange(ref _failure, reason, null) is not null) return;
        _outgoing.Writer.TryComplete();
        foreach (var (id, line) in _active)
            if (_active.TryRemove(id, out _)) line.Fail(reason);
        try
        {
            if (!_process.HasExited) _process.Kill(entireProcessTree: true);
        }
        catch (Exception e) when (e is InvalidOperationException or System.ComponentModel.Win32Exception) { }
        _lifetime.Cancel();
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        Stop("session-closed");
        _process.Dispose();
        _lifetime.Dispose();
    }
}
