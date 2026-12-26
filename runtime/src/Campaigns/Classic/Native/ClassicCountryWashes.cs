namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Lets rain fall evenly on the land and follows it down to the sea or over the edge. Where the water of enough land comes together
/// it has cut a wash, the wider the more land lies above it.
/// </summary>
internal static class ClassicCountryWashes
{
    // So many cells have to drain into one before a wash begins there.
    private const float Beginning = 600;
    // Half the width of a wash where it begins, what it gains each time the land above it doubles, and how far its damp reaches, all in cells.
    private const float Narrowest = .5f, Widening = .45f, Damp = 5;

    /// <summary>How near each cell is to a wash: one in the middle of its bed, a half at the edge of the bed, nought where its damp ends.</summary>
    internal static float[] Of(float[] heights, bool[] water, int width, int height)
    {
        var land = ClassicCountryRain.Fall(heights, water, width, height).Land;
        var washes = new float[heights.Length];
        for (var cell = 0; cell < land.Length; cell++)
        {
            if (land[cell] < Beginning || water[cell]) continue;
            // It begins as damp ground and is a bed only once more water has joined.
            var doubled = MathF.Log2(land[cell] / Beginning);
            Cut(washes, width, height, cell % width, cell / width, Narrowest + Widening * doubled, Math.Min(1, .35f + doubled * .22f));
        }
        return washes;
    }

    private static void Cut(float[] washes, int width, int height, int x, int y, float half, float strength)
    {
        var reach = half * Damp;
        var whole = (int)reach;
        for (var down = Math.Max(0, y - whole); down <= Math.Min(height - 1, y + whole); down++)
            for (var across = Math.Max(0, x - whole); across <= Math.Min(width - 1, x + whole); across++)
            {
                var far = MathF.Sqrt((across - x) * (across - x) + (down - y) * (down - y));
                var near = far < half ? 1 - far / half * .5f : .5f * (1 - (far - half) / (reach - half));
                var cell = down * width + across;
                washes[cell] = Math.Max(washes[cell], near * strength);
            }
    }
}
