using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One tileable field for mineral pits, fibres and atmospheric detail. Linear data, never a baked game texture.</summary>
internal static class ClassicSurfaceField
{
    private const int Size = 512;
    private static readonly Lazy<ImageTexture> Samples = new(Generate);
    internal static Texture2D Field => Samples.Value;

    private static ImageTexture Generate()
    {
        // Bake the octaves once. R is density, GB are its derivatives and
        // A is high-frequency grain. All four channels share filtering and LOD.
        var levels = new float[Size * Size];
        var grain = new float[levels.Length];
        var random = new Random(6159);
        for (int cells = 4; cells <= Size; cells *= 2)
        {
            int stride = Size / cells;
            var grid = new float[cells * cells];
            for (int j = 0; j < grid.Length; j++) grid[j] = random.NextSingle() - .5f;
            var weight = .713f * MathF.Pow(.63f, MathF.Log2(cells / 4f));
            static float Curve(float x) => x * x * (3 - 2 * x);
            for (int y = 0; y < Size; y++)
            {
                var top = y / stride * cells;
                var bottom = (top + cells) % grid.Length;
                var ty = Curve(y % stride / (float)stride);
                for (int x = 0; x < Size; x++)
                {
                    var left = x / stride;
                    var right = (left + 1) % cells;
                    var tx = Curve(x % stride / (float)stride);
                    var a = Mathf.Lerp(grid[top + left], grid[top + right], tx);
                    var b = Mathf.Lerp(grid[bottom + left], grid[bottom + right], tx);
                    var sample = Mathf.Lerp(a, b, ty);
                    levels[y * Size + x] += weight * sample;
                    if (stride <= 4) grain[y * Size + x] += sample * .48f;
                }
            }
        }
        var data = new byte[levels.Length * 4];
        float Get(int x, int y) => levels[(y & (Size - 1)) * Size + (x & (Size - 1))];
        static byte Encode(float value) => (byte)Math.Clamp(MathF.Round(127.5f + value * 255), 0, 255);
        for (int y = 0; y < Size; y++)
            for (int x = 0; x < Size; x++)
            {
                int i = y * Size + x;
                data[i * 4] = Encode(levels[i]);
                data[i * 4 + 1] = Encode((Get(x - 1, y) - Get(x + 1, y)) * 5.1f);
                data[i * 4 + 2] = Encode((Get(x, y - 1) - Get(x, y + 1)) * 5.1f);
                data[i * 4 + 3] = Encode(grain[i]);
            }
        using var image = Image.CreateFromData(Size, Size, false, Image.Format.Rgba8, data);
        if (image.GenerateMipmaps() != Error.Ok) throw new InvalidOperationException("Cannot filter surface field.");
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }
}
