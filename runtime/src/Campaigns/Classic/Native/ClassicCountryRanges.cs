using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The mountains, valleys and plains of a stretch of land that reaches far beyond the map. The ground rises, here fast and there hardly at all,
/// while rain carries it off, until both keep each other in balance. What stands then has crests, passes and valleys that all lead down to the sea.
/// </summary>
internal sealed class ClassicCountryRanges
{
    // Cells of the map between two of its own, and how many ages the land rises: most of them where they cost least.
    private const int Step = 8, FirstAges = 45, SecondAges = 10;
    private readonly int _from, _width, _height;
    private readonly float[] _heights;

    /// <param name="outskirts">How far the land goes on beyond the map, in cells of the map.</param>
    /// <param name="rise">By how many metres the ground rises in an age at a spot of the map or beyond it.</param>
    /// <param name="sea">Whether a spot lies under the sea.</param>
    internal ClassicCountryRanges(int width, int height, int outskirts, Func<float, float, float> rise, Func<float, float, bool> sea)
    {
        _from = -outskirts - Step * 2;
        var rough = Grid(Step * 2, (_, _) => ClassicCountryMap.Sea);
        Evolve(rough, rise, sea, FirstAges);
        var fine = Grid(Step, (x, y) => Smooth(rough.Heights, rough.Width, rough.Height, (x - _from) / (Step * 2), (y - _from) / (Step * 2)));
        Evolve(fine, rise, sea, SecondAges);
        (_heights, _width, _height) = (fine.Heights, fine.Width, fine.Height);

        Layer Grid(int step, Func<float, float, float> start) => Layer.Of(_from, _from, (width - 2 * _from) / step + 1, (height - 2 * _from) / step + 1, step, start);
    }

    /// <summary>The height of the land at a spot of the map or beyond it. No valley runs straight: all of them wind a little.</summary>
    internal float At(float x, float y)
    {
        float east = (ClassicCountryMap.Fractal(x * .021f, y * .021f, 3, 301) - .5f) * 46, south = (ClassicCountryMap.Fractal(x * .021f, y * .021f, 3, 401) - .5f) * 46;
        return Smooth(_heights, _width, _height, (x + east - _from) / Step, (y + south - _from) / Step);
    }

    /// <summary>The same land once more for the map alone, with its smaller valleys. At the edge of the map it is as high as it is without them.</summary>
    internal float[] Closer(int width, int height, Func<float, float, float> rise, Func<float, float, bool> sea)
    {
        const int half = 2;
        var near = Layer.Of(0, 0, width / half + 2, height / half + 2, half, At);
        Evolve(near, rise, sea, 2);
        var whole = new float[width * height];
        Parallel.For(0, height, y =>
        {
            for (var x = 0; x < width; x++)
            {
                var inside = Math.Min(Math.Min(x, width - 1 - x), Math.Min(y, height - 1 - y));
                whole[y * width + x] = Mathf.Lerp(At(x, y), Smooth(near.Heights, near.Width, near.Height, x / (float)half, y / (float)half), Mathf.SmoothStep(0, 40, inside));
            }
        });
        return whole;
    }

    /// <summary>Heights at every so many cells of the map, from a first corner on.</summary>
    private sealed record Layer(int Left, int Top, int Width, int Height, int Step, float[] Heights)
    {
        internal static Layer Of(int left, int top, int width, int height, int step, Func<float, float, float> at)
        {
            var heights = new float[width * height];
            Parallel.For(0, height, y =>
            {
                for (var x = 0; x < width; x++) heights[y * width + x] = at(left + x * step, top + y * step);
            });
            return new(left, top, width, height, step, heights);
        }
    }

    private static void Evolve(Layer land, Func<float, float, float> rise, Func<float, float, bool> sea, int ages)
    {
        var rises = new float[land.Heights.Length];
        var water = new bool[rises.Length];
        Parallel.For(0, land.Height, y =>
        {
            for (var x = 0; x < land.Width; x++)
            {
                float east = land.Left + x * land.Step, south = land.Top + y * land.Step;
                var cell = y * land.Width + x;
                (rises[cell], water[cell]) = (rise(east, south), sea(east, south));
                if (water[cell]) land.Heights[cell] = ClassicCountryMap.Sea;
            }
        });
        for (var age = 0; age < ages; age++) ClassicCountryRain.Fall(land.Heights, water, land.Width, land.Height).Wear(land.Heights, rises, land.Width, land.Step * ClassicCountryMap.Metres);
    }

    // Between the points the ground bends without a crease. (Cubic B-spline)
    private static float Smooth(float[] heights, int width, int height, float x, float y)
    {
        int column = Mathf.FloorToInt(x), row = Mathf.FloorToInt(y);
        Span<float> across = stackalloc float[4], down = stackalloc float[4];
        Shares(x - column, across);
        Shares(y - row, down);
        float sum = 0;
        for (var v = 0; v < 4; v++)
        {
            var line = Math.Clamp(row + v - 1, 0, height - 1) * width;
            for (var u = 0; u < 4; u++) sum += heights[line + Math.Clamp(column + u - 1, 0, width - 1)] * across[u] * down[v];
        }
        return sum;

        static void Shares(float t, Span<float> shares)
        {
            var rest = 1 - t;
            shares[0] = rest * rest * rest / 6;
            shares[1] = (3 * t * t * t - 6 * t * t + 4) / 6;
            shares[3] = t * t * t / 6;
            shares[2] = 1 - shares[0] - shares[1] - shares[3];
        }
    }
}
