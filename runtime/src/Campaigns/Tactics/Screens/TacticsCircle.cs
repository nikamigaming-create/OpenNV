using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A circle on the map of the Pip-Boy. The chosen one is white, and shows its number if it is a goal.</summary>
internal sealed partial class TacticsCircle : BaseButton
{
    private static readonly string[] Sizes = ["small", "medium", "large"];

    private readonly TacticsPieces _pieces;
    private readonly TacticsMark _mark;

    internal TacticsCircle(TacticsPieces pieces, TacticsMark mark, ButtonGroup others, Action chosen)
    {
        (_pieces, _mark, ToggleMode, ButtonGroup, FocusMode) = (pieces, mark, true, others, FocusModeEnum.None);
        Size = Picture("").GetSize();
        Position = new Vector2(mark.X, mark.Y) - Size / 2;
        Pressed += () =>
        {
            pieces.Clicks.Click("InGameMap");
            chosen();
        };
        Toggled += _ => QueueRedraw();
    }

    private Texture2D Picture(string ending) => _pieces.Art.Picture($"misc/pmap/{Sizes[_mark.Size]}{ending}");

    public override void _Draw()
    {
        var ink = _mark.Kind switch { TacticsMarkKind.Goal => TacticsInks.Goal, TacticsMarkKind.Start => TacticsInks.Start, _ => TacticsInks.Mark };
        DrawTexture(Picture(ButtonPressed ? "S" : ""), Vector2.Zero, ButtonPressed ? Colors.White : ink);
        if (ButtonPressed && _mark.Kind == TacticsMarkKind.Goal) new TacticsLabel(_pieces.Art.Type(TacticsFace.Monitor), _mark.Number.ToString(), Size / 2 - new Vector2(-1, 5), Colors.White, Centred: true).Draw(this);
    }
}
