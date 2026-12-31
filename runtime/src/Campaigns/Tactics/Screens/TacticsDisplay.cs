using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The display at the left of the bar. It shows the small map or what has happened lately.</summary>
internal sealed partial class TacticsDisplay : Control
{
    private const int LinesKept = 200;
    // The font has a round dot in the place of a sign that nobody writes.
    private const char Dot = '\u007f';

    private readonly TacticsMinimap _map;
    private readonly TacticsScroll _log;
    private readonly TacticsButton _mapKey, _logKey;
    private readonly List<string> _lines = [];

    internal TacticsMinimap Map => _map;

    internal TacticsDisplay(TacticsPieces pieces, TacticsChart chart)
    {
        MouseFilter = MouseFilterEnum.Ignore;
        _map = new(pieces, chart, new(122, 15, 214, 100));
        _log = new(pieces, new(122, 15, 201, 99));
        _mapKey = pieces.Switch("Map", 345, 49, "InGameMap", () => Show(map: true));
        _logKey = pieces.Switch("Text", 345, 79, "TextLog", () => Show(map: false));
        (_mapKey.Help, _logKey.Help) = (pieces.Help("mmmap"), pieces.Help("mmtext"));
        foreach (var part in new Control[] { _map, _log, _mapKey, _logKey }) AddChild(part);
        Show(map: true);
    }

    /// <summary>Changes from the one to the other.</summary>
    internal void Toggle() => Show(!_map.Visible);

    private void Show(bool map)
    {
        (_map.Visible, _log.Visible) = (map, !map);
        _mapKey.SetPressedNoSignal(map);
        _logKey.SetPressedNoSignal(!map);
        if (!map) WriteLog();
    }

    internal void Tell(string line)
    {
        _lines.Add(Dot + line);
        if (_lines.Count > LinesKept) _lines.RemoveAt(0);
        if (_log.Visible) WriteLog();
    }

    private void WriteLog() => _log.Write(string.Join('\n', _lines), atEnd: true);

    internal void Advance(TacticsPlay play, TacticsOutlook outlook)
    {
        if (_map.Visible) _map.Advance(play, outlook);
    }
}
