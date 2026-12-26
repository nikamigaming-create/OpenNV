using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Writing that may be longer than its field, with an arrow above and one below the bar beside it.</summary>
internal sealed partial class TacticsScroll : Control
{
    internal const int RowTall = 11;
    private const int RowsEachTurn = 3;
    private static readonly Vector2 Arrow = new(11, 9);

    private readonly TacticsType _type;
    private readonly TacticsButton _up, _down;
    private readonly float _wide;
    private IReadOnlyList<IReadOnlyList<TacticsRun>> _rows = [];
    private float _first;

    /// <param name="field">Where the words stand. The arrows are to the right of it.</param>
    internal TacticsScroll(TacticsPieces pieces, Rect2 field)
    {
        _type = pieces.Art.Type(TacticsFace.Monitor);
        _wide = field.Size.X;
        (Position, Size, ClipContents) = (field.Position, field.Size + new Vector2(Arrow.X + 2, 0), true);
        _up = pieces.Button("scrollu", _wide + 1, 0, "Arrow", () => Turn(-RowsEachTurn));
        _down = pieces.Button("scrolld", _wide + 1, field.Size.Y - Arrow.Y, "Arrow", () => Turn(RowsEachTurn));
        AddChild(_up);
        AddChild(_down);
        Write("");
    }

    private float Last => Math.Max(_rows.Count - Size.Y / RowTall, 0);

    /// <param name="atEnd">Whether the newest words, which stand last, are shown.</param>
    internal void Write(string text, bool atEnd = false)
    {
        _rows = TacticsWriting.Lay(text, _type.Font, (int)_wide);
        _first = atEnd ? Last : 0;
        (_up.Visible, _down.Visible) = (Last > 0, Last > 0);
        QueueRedraw();
    }

    private void Turn(int rows)
    {
        _first = Math.Clamp(_first + rows, 0, Last);
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        var rows = happening switch
        {
            InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp } => -RowsEachTurn,
            InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelDown } => RowsEachTurn,
            _ => 0,
        };
        if (rows == 0) return;
        Turn(rows);
        AcceptEvent();
    }

    public override void _Draw()
    {
        var from = (int)_first;
        for (var number = from; number < _rows.Count && (number - _first) * RowTall < Size.Y; number++)
            _type.Write(this, new(0, Mathf.Round((number - _first) * RowTall)), _rows[number], TacticsInks.Screen);
        if (Last > 0) DrawBar();
    }

    private void DrawBar()
    {
        const float Wide = 5;
        var track = new Rect2(_wide + 1 + (Arrow.X - Wide) / 2, Arrow.Y + 1, Wide, Size.Y - 2 * (Arrow.Y + 1));
        var share = Size.Y / RowTall / _rows.Count;
        var thumb = new Rect2(track.Position + new Vector2(0, track.Size.Y * _first / _rows.Count), new(Wide, track.Size.Y * share));
        DrawRect(track, TacticsInks.Screen.Darkened(.6f), filled: false);
        DrawRect(thumb, TacticsInks.Screen.Darkened(.3f));
    }
}
