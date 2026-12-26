using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The small screen beside the mouse that tells what a button is for, once the mouse has rested on it.</summary>
internal sealed partial class TacticsHint : Control
{
    // As the style file of the interface has it.
    private const double RestsFor = .4;
    private const int Edge = 3, Widest = 320;
    private static readonly Color Glass = new(0, 0, 0, .55f), Rim = new(.24f, .97f, 0, .6f);

    private readonly TacticsType _type;
    private IReadOnlyList<IReadOnlyList<TacticsRun>> _rows = [];
    private Control? _over;
    private double _rested;

    internal TacticsHint(TacticsArt art)
    {
        _type = art.Type(TacticsFace.Monitor);
        (MouseFilter, Visible) = (MouseFilterEnum.Ignore, false);
    }

    /// <param name="over">What the mouse is on, if it is on a part of the interface.</param>
    /// <param name="mouse">Where it is, in the dots of the interface.</param>
    internal void Advance(Control? over, Vector2 mouse, Vector2 room, double delta)
    {
        _rested = over == _over ? _rested + delta : 0;
        _over = over;
        var help = over is ITacticsExplained { Help.Length: > 0 } explained && _rested >= RestsFor ? explained.Help : "";
        Visible = help.Length > 0;
        if (!Visible) return;
        _rows = TacticsWriting.Lay(help, _type.Font, Widest);
        var wide = TacticsWriting.WidthOf(_rows, _type.Font);
        _rows = TacticsWriting.Lay(help, _type.Font, wide, centred: true);
        Size = new(wide + 2 * Edge, _rows.Count * TacticsScroll.RowTall + Edge + 1);
        Position = (mouse - new Vector2(0, Size.Y)).Clamp(Vector2.Zero, room - Size).Floor();
        QueueRedraw();
    }

    public override void _Draw()
    {
        DrawRect(new(Vector2.Zero, Size), Glass);
        DrawRect(new(new(.5f, .5f), Size - Vector2.One), Rim, filled: false, width: 1);
        for (var row = 0; row < _rows.Count; row++) _type.Write(this, new(Edge, Edge - 1 + row * TacticsScroll.RowTall), _rows[row], TacticsInks.Screen);
    }
}
