using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Diagnostics;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Shows a tool beside the game what the quest player is about, several times a second: OPENNV_PLAY_FEED names the shared page. The tool can
/// also tell it to give up the deed in hand, or have the game say a line of script, which is then named in the log as a word from outside.
/// </summary>
public sealed partial class FlightAudit
{
    private LiveStatePage? _feed, _word;
    private long _heard;
    private double _sinceFeed;
    private bool _skip;
    private ulong _deedSince;
    private readonly Queue<string> _deeds = new();
    private string _questInHand = "";
    private uint _questForm;

    /// <summary>Prints a deed of the quest player and keeps the last few for the page.</summary>
    private void Report(string line)
    {
        GD.Print($"{line} @{Time.GetTicksMsec() / 1000}s/{Now / 1000}s");
        _deeds.Enqueue(line.Replace("OPENNV_QUEST_", "", StringComparison.Ordinal));
        while (_deeds.Count > 6) _deeds.Dequeue();
        _deedSince = Time.GetTicksMsec();
    }

    private bool Skipped()
    {
        if (!_skip) return false;
        _skip = false;
        Report("OPENNV_QUEST_SKIPPED by a word from outside");
        return true;
    }

    public override void _Process(double delta)
    {
        Pass(delta);
        if (_questForm == 0 || (_sinceFeed += delta) < .25) return;
        _sinceFeed = 0;
        if (_feed is null)
        {
            if (OS.GetEnvironment("OPENNV_PLAY_FEED") is not { Length: > 0 } name)
            {
                _sinceFeed = double.NegativeInfinity;
                return;
            }
            _feed = new(name);
            _word = new(name + ".word");
            _heard = _word.Read()?.Number ?? 0;
        }
        if (_word!.Read() is { } word && word.Number != _heard)
        {
            _heard = word.Number;
            if (word.Text == "skip") _skip = true;
            else if (word.Text.StartsWith("say ", StringComparison.Ordinal)) Report($"OPENNV_QUEST_WORD {word.Text}: {_game.PlaySay(_game.PlayKey(0x14), word.Text[4..])}");
        }
        string page;
        try { page = Page(); }
        catch (Exception error) when (error is InvalidOperationException or KeyNotFoundException or InvalidDataException or NotSupportedException)
        {
            page = "state\tnot readable: " + error.Message;
        }
        _feed.Write(page);
    }

    private string Page()
    {
        var talk = _game.PlayTalk?.Stands;
        var rows = new List<string>
        {
            $"quest\t{_questInHand} {Standing(_questForm)}",
            $"left\t{(_until > Now ? (_until - Now) / 1000 : 0)} s",
            $"deed\t{(Time.GetTicksMsec() - _deedSince) / 1000} s ago",
            $"player\t{_game.PlayWhere}{(_game.PlayModal ? " in a menu" : "")}{(_game.Travelling ? " travelling" : "")}{(_game.FlightReady ? "" : " not free")}",
            $"hand\t{(_game.FlightReady ? $"{_game.PlayRounds.Loaded}+{_game.PlayRounds.Reserve} {_game.HandState}" : "")}",
            $"speed\t{Engine.GetFramesPerSecond().ToString("f0", CultureInfo.InvariantCulture)} frames a second, {OS.GetStaticMemoryUsage() >> 20} MB, frame {Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000:f0} ms, physics {Performance.GetMonitor(Performance.Monitor.TimePhysicsProcess) * 1000:f0} ms, {Performance.GetMonitor(Performance.Monitor.Physics3DActiveObjects):f0} bodies in {Performance.GetMonitor(Performance.Monitor.Physics3DIslandCount):f0} islands, {Performance.GetMonitor(Performance.Monitor.ObjectNodeCount):f0} nodes",
        };
        if (_game.LiveHarness?.WalkingNow is { Length: > 0 } doing) rows.Add("legs\t" + doing);
        if (_company is { } company) rows.Add($"beside\t{company} {_game.PlayAbout(company)}");
        if (talk is { Phase: not "closed" } now) rows.Add($"talk\t{now.Phase} line={now.Line} choices={string.Join(" / ", now.Choices.Select(choice => choice.Text))} {now.Error}");
        if (_game.PlayFault is { } fault) rows.Add("fault\t" + fault);
        rows.AddRange(_deeds.Select(deed => "did\t" + deed));
        return string.Join('\n', rows);
    }
}
