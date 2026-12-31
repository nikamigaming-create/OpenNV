using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Titles below each other on a screen, one of which can be clicked on.</summary>
internal sealed partial class TacticsTopics : Control
{
    private const int RowTall = 16;

    private readonly TacticsType _type;
    private readonly IReadOnlyList<string> _titles;
    private readonly Action<int> _chosen;
    private int _over = -1;

    internal TacticsTopics(TacticsPieces pieces, Rect2 field, IReadOnlyList<string> titles, Action<int> chosen)
    {
        (_type, _titles) = (pieces.Art.Type(TacticsFace.Monitor), titles);
        (Position, Size, ClipContents) = (field.Position, field.Size, true);
        _chosen = number =>
        {
            pieces.Clicks.Click("Text");
            chosen(number);
        };
        MouseExited += () => Mark(-1);
    }

    private int RowAt(Vector2 at) => (int)(at.Y / RowTall) is var row && row < _titles.Count ? row : -1;

    private void Mark(int row)
    {
        if (_over == row) return;
        _over = row;
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is InputEventMouseMotion motion) Mark(RowAt(motion.Position));
        if (happening is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click || RowAt(click.Position) is not (>= 0 and var row)) return;
        AcceptEvent();
        _chosen(row);
    }

    public override void _Draw()
    {
        for (var row = 0; row < _titles.Count; row++) _type.Write(this, new(0, row * RowTall), _titles[row], row == _over ? TacticsInks.Warning : TacticsInks.Screen);
    }
}
