using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>One line of writing that can change.</summary>
internal sealed partial class TacticsLine : Control, ITacticsExplained
{
    private readonly TacticsType _type;
    private readonly HorizontalAlignment _side;
    private string _text = "";
    private Color _ink;

    public string Help { get; init; } = "";

    internal string Text
    {
        get => _text;
        set
        {
            if (_text == value) return;
            _text = value;
            QueueRedraw();
        }
    }

    internal Color Ink
    {
        set
        {
            if (_ink == value) return;
            _ink = value;
            QueueRedraw();
        }
    }

    internal TacticsLine(TacticsType type, Rect2 field, Color ink, HorizontalAlignment side = HorizontalAlignment.Left)
    {
        (_type, _ink, _side) = (type, ink, side);
        (Position, Size, MouseFilter) = (field.Position, field.Size, MouseFilterEnum.Ignore);
    }

    public override void _Draw()
    {
        var spare = Size.X - _type.Font.WidthOf(_text);
        var left = _side switch { HorizontalAlignment.Center => Mathf.Floor(spare / 2), HorizontalAlignment.Right => spare, _ => 0 };
        _type.Write(this, new(left, 0), _text, _ink);
    }
}
