namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Reconcile cut and fill after the site pads, washes and foundations have changed the road.
/// The same vertex heights drive presentation and movement. Only edges near a road participate.
/// </summary>
internal static class ClassicRoadProfile
{
    // The road value is distance in cells. Constrain both axes on its surface and
    // taper the limit into the natural terrain through the verges.
    private const float Surface = 2.1f, Verge = 5.5f;

    internal static void Grade(int width, float cell, float[] heights, float[] roads, bool[] fixedGround)
    {
        if (width <= 0 || !float.IsFinite(cell) || cell <= 0 || heights.Length % width != 0 ||
            roads.Length != heights.Length || fixedGround.Length != heights.Length)
            throw new ArgumentException("The road and terrain must have matching dimensions.");
        var edges = new List<(int A, int B, float Limit, float Share)>();
        for (var i = 0; i < heights.Length; i++)
        {
            if (roads[i] > Verge + 1) continue;
            if (i % width + 1 < width) Add(i, i + 1);
            if (i + width < heights.Length) Add(i, i + width);
        }
        // Projection onto the grade constraints. Sweep both ways so a transition
        // propagates uphill and downhill without favouring the map origin.
        for (var pass = 0; pass < 128; pass++)
        {
            float largest = 0;
            for (var i = 0; i < edges.Count; i++)
            {
                var (a, b, limit, share) = edges[(pass & 1) == 0 ? i : edges.Count - i - 1];
                var rise = heights[b] - heights[a];
                var excess = Math.Abs(rise) - limit;
                if (excess <= 0) continue;
                largest = Math.Max(largest, excess);
                var correction = MathF.CopySign(excess, rise);
                heights[a] += correction * share;
                heights[b] -= correction * (1 - share);
            }
            if (largest < .0005f) break;
        }

        void Add(int a, int b)
        {
            if (fixedGround[a] && fixedGround[b]) return;
            var distance = Math.Min(roads[a], roads[b]);
            if (distance > Verge) return;
            var off = Math.Clamp((distance - Surface) / (Verge - Surface), 0, 1);
            var limit = cell * (.27f + off * off * (3 - 2 * off) * 1.18f);
            // Keep both sides of paved streets level with their buildings. Away from
            // fixed points share cut and fill equally under the two vertices.
            edges.Add((a, b, limit, fixedGround[a] ? 0 : fixedGround[b] ? 1 : .5f));
        }
    }
}
