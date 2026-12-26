using System.ComponentModel;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>From the numbers of the originals to metres, in words and as numbers to test a reader with.</summary>
[SharedDocument("world.grid")]
internal sealed record WorldGrid(
    [property: Description("Tiles are hexagons, a metre from side to side. column = tile % Width, row = tile / Width.")] int Width, int Height,
    string TileToMetres, string SquareToMetres, string Turn, WorldGridRow[] Tiles, WorldGridRow[] Squares, WorldGridWay[] Ways)
{
    // The corners, both halves of the odd and even columns, and places in the middle.
    private static readonly int[] TestTiles = [0, 1, 2, 199, 200, 201, 399, 19900, 20100, 20101, 25678, 39800, 39801, 39999];
    private static readonly int[] TestSquares = [0, 1, 99, 100, 5050, 9900, 9999];

    internal static WorldGrid Make() => new(ClassicHexGrid.Width, ClassicHexGrid.Count / ClassicHexGrid.Width,
        "x = -column * sqrt(3) / 2, y = 0, z = row - (column % 2) / 2",
        "Floors and roofs are squares, 100 in a row. Tile 2 * (square % 100) + 400 * (square / 100) lies in its square; Squares gives the middles.",
        "A thing with the rotation r is turned by -r * pi / 3 about the Y axis. Ways gives the tile that somebody on tile 20100 who looks that way has before them.",
        [.. TestTiles.Select(tile => new WorldGridRow(tile, Fo1HexMath.Center(tile).Row()))],
        [.. TestSquares.Select(square => new WorldGridRow(square, Fo1HexMath.FloorPatchCenter(square).Row()))],
        [.. Enumerable.Range(0, 6).Select(rotation => new WorldGridWay(rotation, ClassicHexGrid.Neighbor(20100, rotation)))]);
}

internal sealed record WorldGridRow(int Number, float[] At);

internal sealed record WorldGridWay(int Rotation, int Tile);
