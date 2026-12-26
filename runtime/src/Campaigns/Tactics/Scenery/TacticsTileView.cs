using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Reads from the picture of a tile what the painter saw at a place of its box.</summary>
internal readonly struct TacticsTileView(TacticsTile tile)
{
    internal TacticsPoint Size => tile.Shape.Size;

    /// <summary>Whether anything is painted there. Places are counted in units from the corner nearest to the painter.</summary>
    internal bool IsPainted(float x, float y, float z)
    {
        var (right, down) = TacticsCamera.Dot(x, y, z);
        return IsPainted((int)MathF.Floor(tile.Shape.Left + right), (int)MathF.Floor(tile.Shape.Top + down));
    }

    /// <summary>The colour of a part of its top, as light. Null where nothing is painted.</summary>
    internal Vector3? Top(float fromX, float fromZ, float side)
    {
        const int Looks = 6;
        var (sum, seen) = (Vector3.Zero, 0);
        for (var along = 0; along < Looks; along++)
            for (var across = 0; across < Looks; across++)
            {
                var (x, z) = (fromX + (along + .5f) / Looks * side, fromZ + (across + .5f) / Looks * side);
                var (right, down) = TacticsCamera.Dot(x, Size.Y, z);
                var (column, row) = ((int)MathF.Floor(tile.Shape.Left + right), (int)MathF.Floor(tile.Shape.Top + down));
                if (!IsPainted(column, row)) continue;
                sum += Light(column, row);
                seen++;
            }
        return seen == 0 ? null : sum / seen;
    }

    private bool IsPainted(int column, int row) =>
        column >= 0 && row >= 0 && column < tile.Picture.Width && row < tile.Picture.Height && tile.Picture.Rgba[(row * tile.Picture.Width + column) * 4 + 3] >= 128;

    private Vector3 Light(int column, int row)
    {
        var dot = (row * tile.Picture.Width + column) * 4;
        var colour = Color.Color8(tile.Picture.Rgba[dot], tile.Picture.Rgba[dot + 1], tile.Picture.Rgba[dot + 2]).SrgbToLinear();
        return new(colour.R, colour.G, colour.B);
    }
}
