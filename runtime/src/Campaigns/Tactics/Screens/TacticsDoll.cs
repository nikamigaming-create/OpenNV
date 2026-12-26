using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Somebody as the game painted them, small and on a green screen.</summary>
internal sealed partial class TacticsDoll : TextureRect
{
    private readonly TacticsArt _art;
    private readonly Vector2 _ground;
    private string _sprite = "";

    /// <param name="ground">Where they stand.</param>
    internal TacticsDoll(TacticsArt art, Vector2 ground)
    {
        (_art, _ground, MouseFilter) = (art, ground, MouseFilterEnum.Ignore);
    }

    /// <summary>These pictures are large files, so it is seen a moment later.</summary>
    internal async void Show(string sprite)
    {
        if (_sprite == sprite) return;
        (_sprite, Texture) = (sprite, null);
        using var image = await Task.Run(() => _art.UnpackFigure(sprite));
        if (image is null || !IsInstanceValid(this) || _sprite != sprite) return;
        Texture = NativeHold.Keep(ImageTexture.CreateFromImage(image));
        Size = Texture.GetSize();
        Position = (_ground + new Vector2(-Size.X / 2, -Size.Y)).Floor();
        Material = TacticsPortrait.Glow(Size.Y);
    }
}
