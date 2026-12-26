using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A window of the game: its picture, what lies on it, and what happens when the player is done with it.</summary>
internal partial class TacticsPane : TextureRect
{
    protected TacticsPieces Pieces { get; }

    /// <summary>What the button that ends it does. The keys for that do the same.</summary>
    internal Action Done { get; }

    internal TacticsPane(TacticsPieces pieces, string picture, float left, float top, Action done)
    {
        (Pieces, Done) = (pieces, done);
        Texture = pieces.Art.Picture(picture);
        (Position, Size, MouseFilter) = (new(left, top), Texture.GetSize(), MouseFilterEnum.Stop);
    }

    protected T Put<T>(T part) where T : Node
    {
        AddChild(part);
        return part;
    }
}
