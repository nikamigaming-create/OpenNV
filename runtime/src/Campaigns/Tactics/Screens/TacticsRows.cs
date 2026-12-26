using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Something the game explains: the file of its texts and the key that its name, its description and its drawing have in common.</summary>
internal sealed record TacticsTopic(string File, string Key);

/// <summary>One row of a list.</summary>
/// <param name="Topic">What it is about. Null for a heading.</param>
/// <param name="IsSpecial">Whether it is written in another colour than the others.</param>
internal sealed record TacticsRow(TacticsTopic? Topic, string Word, string Value = "", bool IsSpecial = false);

/// <summary>Words below each other on a screen, with a number beside each, that can be clicked on.</summary>
internal sealed partial class TacticsRows : Control
{
    private readonly TacticsType _type;
    private readonly TacticsArrows _arrows;
    private readonly int _rowTall, _valueAt;
    private readonly Action<TacticsTopic> _picked;
    private IReadOnlyList<TacticsRow> _rows = [];

    /// <param name="valueAt">How far from the words the numbers begin.</param>
    internal TacticsRows(TacticsPieces pieces, Rect2 field, int rowTall, int valueAt, Action<TacticsTopic> picked)
    {
        (_type, _rowTall, _valueAt) = (pieces.Art.Type(TacticsFace.Monitor), rowTall, valueAt);
        (Position, Size) = (field.Position, field.Size);
        AddChild(_arrows = new(pieces, field.Size.X - TacticsArrows.One.X, field.Size.Y, 1, QueueRedraw));
        _picked = topic =>
        {
            pieces.Clicks.Click("Text");
            picked(topic);
        };
    }

    private int Seen => (int)Size.Y / _rowTall;

    internal void Show(IReadOnlyList<TacticsRow> rows)
    {
        _rows = rows;
        _arrows.Fit(rows.Count, Seen);
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (_arrows.Turn(happening)) AcceptEvent();
        else if (happening is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click && _rows.ElementAtOrDefault(_arrows.First + (int)click.Position.Y / _rowTall)?.Topic is { } topic) _picked(topic);
    }

    public override void _Draw()
    {
        var top = 0;
        foreach (var row in _rows.Skip(_arrows.First).Take(Seen))
        {
            var ink = row.IsSpecial ? TacticsInks.Plate : TacticsInks.Screen;
            _type.Write(this, new(0, top), row.Word, ink);
            _type.Write(this, new(_valueAt, top), row.Value, ink);
            top += _rowTall;
        }
    }
}
