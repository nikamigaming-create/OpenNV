using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Writing that may be longer than its field, with an arrow above and one below the bar beside it.</summary>
internal sealed partial class TacticsScroll : Control
{
    internal const int RowTall = 11;
    private const int RowsEachTurn = 3;

    private readonly TacticsType _type;
    private readonly TacticsArrows _arrows;
    private readonly float _wide;
    private readonly int _seen;
    private IReadOnlyList<IReadOnlyList<TacticsRun>> _rows = [];

    /// <param name="field">Where the words stand. The arrows are to the right of it.</param>
    internal TacticsScroll(TacticsPieces pieces, Rect2 field)
    {
        _type = pieces.Art.Type(TacticsFace.Monitor);
        (_wide, _seen) = (field.Size.X, (int)field.Size.Y / RowTall);
        (Position, Size, ClipContents) = (field.Position, field.Size + new Vector2(TacticsArrows.One.X + 2, 0), true);
        AddChild(_arrows = new(pieces, _wide + 1, field.Size.Y, RowsEachTurn, QueueRedraw));
    }

    /// <param name="atEnd">Whether the newest words, which stand last, are shown.</param>
    internal void Write(string text, bool atEnd = false)
    {
        _rows = TacticsWriting.Lay(text, _type.Font, (int)_wide);
        _arrows.Fit(_rows.Count, _seen);
        _arrows.GoTo(atEnd ? _arrows.Last : 0);
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (_arrows.Turn(happening)) AcceptEvent();
    }

    public override void _Draw()
    {
        // The upper half of one row more shows, as in the game, that the words go on.
        var number = 0;
        foreach (var row in _rows.Skip(_arrows.First).Take(_seen + 1)) _type.Write(this, new(0, number++ * RowTall), row, TacticsInks.Screen);
        if (_arrows.Last > 0) DrawBar();
    }

    private void DrawBar()
    {
        const float Wide = 5;
        var arrow = TacticsArrows.One;
        var track = new Rect2(_wide + 1 + (arrow.X - Wide) / 2, arrow.Y + 1, Wide, Size.Y - 2 * (arrow.Y + 1));
        var thumb = new Rect2(track.Position + new Vector2(0, track.Size.Y * _arrows.First / _rows.Count), new(Wide, track.Size.Y * _seen / _rows.Count));
        DrawRect(track, TacticsInks.Screen.Darkened(.6f), filled: false);
        DrawRect(thumb, TacticsInks.Screen.Darkened(.3f));
    }
}
