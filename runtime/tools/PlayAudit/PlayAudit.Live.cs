using Godot;

namespace OpenNV.Runtime.Tools;

public sealed partial class PlayAudit
{
    // Tool-only input journal for long routes. No console, state editing,
    // player relocation or alternate simulation. Reuse the viewport gestures.
    private string? _journal;
    private int _journalOffset;
    private ulong _nextRead;
    private bool _awaitingInput;

    private void BeginJournal()
    {
        if (OS.GetEnvironment("OPENNV_PLAY_FOLLOW") != "1") return;
        if (OS.GetEnvironment("OPENNV_PLAY_EXCERPT").Length != 0)
            throw new InvalidOperationException("Bound a recording to a fixed route before launch.");
        var args = OS.GetCmdlineUserArgs();
        int profile = Array.IndexOf(args, "--profile-root");
        if (profile < 0 || profile + 1 == args.Length || !Path.IsPathFullyQualified(args[profile + 1]))
            throw new InvalidOperationException("Use an isolated play-check profile for live input.");
        _journal = Path.Combine(args[profile + 1], "play-input.txt");
    }

    private void ReadJournal(ulong now, double elapsed)
    {
        if (_journal is null || now < _nextRead) return;
        _nextRead = now + 220;
        var info = new FileInfo(_journal);
        if (info.Exists && info.Length != _journalOffset)
        {
            if (info.Length > 65536 || info.Length < _journalOffset || info.LinkTarget is not null)
                throw new InvalidDataException("Play input expects a bounded append-only text file.");
            using var stream = new FileStream(_journal, FileMode.Open, System.IO.FileAccess.Read, FileShare.ReadWrite);
            stream.Position = _journalOffset;
            using var reader = new StreamReader(stream, System.Text.Encoding.ASCII, detectEncodingFromByteOrderMarks: false);
            string batch = reader.ReadToEnd();
            int newline = batch.LastIndexOf('\n');
            if (newline < 0) return;
            foreach (var line in batch[..newline].Split('\n', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
            {
                if (line == "stop")
                {
                    _route.Clear();
                    ReleaseHeld();
                    _limit = 0;
                    return;
                }
                if (line == "cancel")
                {
                    _route.Clear();
                    ReleaseHeld();
                    _routeAt = now;
                    continue;
                }
                EnqueueGestures(line);
            }
            _journalOffset += newline + 1;
            _awaitingInput = false;
        }
        if (_awaitingInput || _route.Count > 0 || now < _routeAt || _held is not null) return;
        _awaitingInput = true;
        GD.Print($"OPENNV_WALK_READY t={elapsed:F2} offset={_journalOffset} position={_player!.GlobalPosition} " +
            $"camera={GetViewport().GetCamera3D()?.Name} forward={-_player.Camera.GlobalBasis.Z} " +
            $"active={_player.HexViewActive} modal={_player.ModalInput} status={_player.HexBoard?.Status}");
    }
}
