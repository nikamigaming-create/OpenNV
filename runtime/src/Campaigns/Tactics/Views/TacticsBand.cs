using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Screens;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>The thin frame the player draws round those they want to choose.</summary>
internal sealed partial class TacticsBand : Control
{
    internal TacticsBand() => (Visible, MouseFilter) = (false, MouseFilterEnum.Ignore);

    internal void Show(Rect2 box)
    {
        (Position, Size, Visible) = (box.Position, box.Size, true);
        QueueRedraw();
    }

    public override void _Draw() => DrawRect(new(Vector2.Zero, Size), TacticsInks.Screen, filled: false, width: 1);
}
