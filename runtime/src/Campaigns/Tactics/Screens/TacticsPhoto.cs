using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A face, to be clicked on. A white frame is around the one that is shown.</summary>
internal sealed partial class TacticsPhoto : BaseButton
{
    private static readonly Color Aside = new(.6f, .6f, .6f);

    private readonly TacticsPortrait _face;
    private bool _isShown;

    /// <param name="name">The key of their name.</param>
    internal TacticsPhoto(TacticsArt art, Vector2 at, string name)
    {
        (Position, Size, FocusMode) = (at, new(75, 100), FocusModeEnum.None);
        AddChild(_face = new(art, Vector2.Zero, Size) { ShowBehindParent = true });
        _face.Show(name);
    }

    internal void Mark(bool isShown)
    {
        _isShown = isShown;
        _face.Modulate = isShown ? Colors.White : Aside;
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (_isShown) DrawRect(new(Vector2.Zero, Size), Colors.White, filled: false);
    }
}
