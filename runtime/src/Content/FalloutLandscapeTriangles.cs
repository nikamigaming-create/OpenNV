namespace OpenNV.Runtime.Content;

/// <summary>
/// How a square of land points is cut into triangles. The diagonal alternates from one little square to the next, as the game's own height
/// queries have it. Keeping every other point keeps the diagonals as well, so a coarser cut lies along the edges of the finer one.
/// </summary>
internal static class FalloutLandscapeTriangles
{
    /// <param name="spans">How many little squares lie along one side.</param>
    /// <returns>Two triangles for each little square, row by row, over points that are counted row by row too.</returns>
    internal static int[] Of(int spans)
    {
        var corners = new int[spans * spans * 6];
        var next = 0;
        for (var y = 0; y < spans; y++)
            for (var x = 0; x < spans; x++)
            {
                var low = y * (spans + 1) + x;
                var (east, north, high) = (low + 1, low + spans + 1, low + spans + 2);
                ReadOnlySpan<int> pair = ((x + y) & 1) == 0 ? [low, north, high, low, high, east] : [low, north, east, east, north, high];
                pair.CopyTo(corners.AsSpan(next));
                next += pair.Length;
            }
        return corners;
    }
}
