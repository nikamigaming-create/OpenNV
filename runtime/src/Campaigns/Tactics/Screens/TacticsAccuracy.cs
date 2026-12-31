using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The four coloured fields on which the player says how likely a hit has to be before somebody on watch shoots.</summary>
internal sealed partial class TacticsAccuracy : TextureRect
{
    // From above to below, as the manual gives them.
    private static readonly int[] Chances = [95, 66, 33, 1];
    private const float FirstTop = 10, Step = 14, Wide = 32, FieldLeft = 6;

    private readonly TacticsType _type;
    private readonly Action<int> _chosen;

    internal TacticsAccuracy(TacticsPieces pieces, Action<int> chosen)
    {
        (_type, _chosen) = (pieces.Art.Type(TacticsFace.Monitor), chosen);
        Texture = pieces.Art.Picture("back/accuracy");
        MouseFilter = MouseFilterEnum.Stop;
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click) return;
        var field = Mathf.FloorToInt((click.Position.Y - FirstTop) / Step);
        if (field < 0 || field >= Chances.Length) return;
        _chosen(Chances[field]);
        Visible = false;
        AcceptEvent();
    }

    public override void _Draw()
    {
        for (var field = 0; field < Chances.Length; field++)
        {
            var words = $"{Chances[field]}%";
            _type.Write(this, new(FieldLeft + Mathf.Floor((Wide - _type.Font.WidthOf(words)) / 2), FirstTop + 2 + field * Step), words, Colors.White);
        }
    }
}
