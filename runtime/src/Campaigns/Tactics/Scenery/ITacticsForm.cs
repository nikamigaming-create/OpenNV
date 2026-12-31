using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>What fills the box of a tile in a way of its own, and is made anew wherever that tile stands.</summary>
internal interface ITacticsForm
{
    /// <param name="stuff">The number of what it is made of.</param>
    void Build(TacticsFabric fabric, TacticsPlacement placed, TacticsSheetPlace picture, int stuff);
}

/// <summary>Finds out how something lies in its box, which nothing but its picture tells.</summary>
internal static class TacticsGuess
{
    /// <summary>How much of a picture and of a guess is covered by both.</summary>
    /// <param name="covers">Whether the guess covers a dot of the picture.</param>
    internal static float Likeness(TacticsTile tile, Func<Vector2, bool> covers)
    {
        var (both, either) = (0, 0);
        for (var row = 0; row < tile.Picture.Height; row++)
            for (var column = 0; column < tile.Picture.Width; column++)
            {
                var isPainted = tile.Picture.Rgba[(row * tile.Picture.Width + column) * 4 + 3] >= 128;
                var isCovered = covers(new(column + .5f, row + .5f));
                if (isPainted && isCovered) both++;
                if (isPainted || isCovered) either++;
            }
        return both / (float)Math.Max(either, 1);
    }

    /// <summary>Where on its picture a place in the box of a tile was painted.</summary>
    internal static Vector2 Dot(TacticsTile tile, Vector3 place)
    {
        var (right, down) = TacticsCamera.Dot(place.X, place.Y, place.Z);
        return new(tile.Shape.Left + right, tile.Shape.Top + down);
    }
}
