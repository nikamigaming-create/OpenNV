namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Where the rain that falls on a stretch of land runs, cell by cell.</summary>
/// <param name="Order">Every cell, each after the one its water runs to.</param>
/// <param name="Into">The cell the water of each runs to, or less than nought where it leaves the land.</param>
/// <param name="Land">How many cells drain through each, itself among them.</param>
internal sealed record ClassicCountryRain(int[] Order, int[] Into, float[] Land)
{
    internal static ClassicCountryRain Fall(float[] heights, bool[] water, int width, int height)
    {
        var (order, into) = Downhill(heights, water, width, height);
        var land = new float[heights.Length]; Array.Fill(land, 1);
        for (var at = order.Length - 1; at >= 0; at--)
            if (into[order[at]] is >= 0 and var next) land[next] += land[order[at]];
        return new(order, into, land);
    }

    /// <summary>
    /// Wears the land down for one age: water cuts the deeper the more of it runs and the steeper it falls, so valleys branch upward and leave
    /// ridges between them. (The stream power law, solved upstream from the outlets as in Braun and Willett, "FastScape", 2013)
    /// </summary>
    /// <param name="soft">How easily each cell is cut.</param>
    internal void Wear(float[] heights, float[] soft, int width)
    {
        foreach (var cell in Order)
        {
            var next = Into[cell]; if (next < 0 || heights[cell] <= heights[next]) continue;
            var straight = cell / width == next / width || cell % width == next % width;
            var cut = soft[cell] * MathF.Sqrt(Land[cell]) / (straight ? 1 : MathF.Sqrt(2));
            heights[cell] = (heights[cell] + cut * heights[next]) / (1 + cut);
        }
    }

    // Floods the land from its outlets upward, always over the lowest shore. So every cell is reached from the one its water runs to, over the
    // brim of a hollow if need be. (Barnes, Lehman and Mulla, "Priority-Flood", 2014)
    private static (int[] Order, int[] Into) Downhill(float[] heights, bool[] water, int width, int height)
    {
        var order = new int[heights.Length]; var into = new int[heights.Length]; var reached = new bool[heights.Length]; var count = 0;
        var shore = new PriorityQueue<int, float>();
        for (var cell = 0; cell < heights.Length; cell++)
        {
            var (x, y) = (cell % width, cell / width);
            if (!water[cell] && x != 0 && y != 0 && x != width - 1 && y != height - 1) continue;
            (into[cell], reached[cell]) = (-1, true); shore.Enqueue(cell, heights[cell]);
        }
        while (shore.TryDequeue(out var cell, out var brim))
        {
            order[count++] = cell; var (x, y) = (cell % width, cell / width);
            for (var down = Math.Max(0, y - 1); down <= Math.Min(height - 1, y + 1); down++)
                for (var across = Math.Max(0, x - 1); across <= Math.Min(width - 1, x + 1); across++)
                {
                    var above = down * width + across; if (reached[above]) continue;
                    (into[above], reached[above]) = (cell, true); shore.Enqueue(above, Math.Max(brim, heights[above]));
                }
        }
        return (order, into);
    }
}
