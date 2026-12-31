namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Motion in the original dialogue aperture. Positions in pixels, clockwise rotation in degrees.</summary>
internal readonly record struct ClassicPortraitFlow(float X, float Y, float Roll, float Approach, float Error, int Samples)
{
    internal static readonly ClassicPortraitFlow Still = new(0, 0, 0, 0, 0, 0);
}

/// <summary>
/// Estimate the rigid component of a performance from foreground luminance. Coarse levels find large
/// displacements. A robust loss discounts blinking, speech and uncovered edges. The two solves share
/// the source images, but the upper face and the upper body have independent pivots and motion.
/// </summary>
internal sealed class ClassicPortraitPlate
{
    internal const int Width = 388, Height = 200;
    internal const int Brow = 61, Collar = 143;
    private const int Levels = 3;
    private readonly float[][] _image = new float[Levels][];

    internal ClassicPortraitPlate(ReadOnlySpan<byte> indices, int width, int height, int x, int y, ReadOnlySpan<byte> palette)
    {
        if (width <= 0 || height <= 0 || (long)width * height != indices.Length || palette.Length < 768)
            throw new InvalidDataException("Invalid dialogue frame or palette.");
        Span<float> levels = stackalloc float[256];
        levels[0] = 0;
        for (var i = 1; i < 256; i++)
            levels[i] = 1 + Math.Min(255, palette[i * 3] * 1.196f + palette[i * 3 + 1] * 2.348f + palette[i * 3 + 2] * .456f);
        var p = _image[0] = new float[Width * Height];
        for (var v = Math.Max(0, y); v < Math.Min(Height, y + height); v++)
            for (var u = Math.Max(0, x); u < Math.Min(Width, x + width); u++)
                p[v * Width + u] = levels[indices[(v - y) * width + u - x]];
        for (var k = 1; k < Levels; k++)
        {
            var w = Width >> k;
            var h = Height >> k;
            var small = _image[k] = new float[w * h];
            for (var j = 0; j < h; j++)
                for (var i = 0; i < w; i++)
                {
                    var a = j * 4 * w + i * 2;
                    small[j * w + i] = (p[a] + p[a + 1] + p[a + w * 2] + p[a + w * 2 + 1]) * .25f;
                }
            p = small;
        }
    }

    // Similarity is measured at the centre of each region. Approach gives the change in apparent
    // size caused by coming closer. It must never become a scale or a morph of the worn equipment.
    internal ClassicPortraitFlow Follow(ClassicPortraitPlate next, bool shoulders = false)
    {
        if (ReferenceEquals(this, next)) return ClassicPortraitFlow.Still;
        var pivot = shoulders ? Collar : Brow;
        const float radius = 50;
        float x = 0, y = 0, turn = 0, grow = 0, error = 0;
        var count = 0;
        Span<double> matrix = stackalloc double[20];
        Span<double> slope = stackalloc double[5];
        for (var k = Levels - 1; k >= 0; --k)
        {
            var w = Width >> k;
            var h = Height >> k;
            var step = 1 << k;
            var still = _image[k];
            var live = next._image[k];
            for (var iteration = 0; iteration < 9; iteration++)
            {
                count = 0;
                matrix.Clear();
                error = 0;
                var limit = 13 + k * 6 + (iteration < 2 ? 14 : 0);
                var spacing = k == 0 ? 2 : 1;
                for (var j = (shoulders ? 86 : 6) / step; j < (shoulders ? 193 : 116) / step; j += spacing)
                {
                    var dy = ((j + .5f) * step - pivot) / radius;
                    for (var i = (shoulders ? 21 : 143) / step; i < (shoulders ? 367 : 245) / step; i += spacing)
                    {
                        var dx = ((i + .5f) * step - Width * .5f) / radius;
                        if (shoulders ? Math.Abs(dx) < 1.18f && j * step < 164 : dx * dx + dy * dy * .74f > 1.02f) continue;
                        var a = j * w + i;
                        if (still[a] <= 0) continue;
                        var u = i + (x + grow * dx - turn * dy) / step;
                        var v = j + (y + grow * dy + turn * dx) / step;
                        if (u < 1 || v < 1 || u >= w - 2 || v >= h - 2) continue;
                        var b = (int)v * w + (int)u;
                        var fu = u - (int)u;
                        var fv = v - (int)v;
                        var level = Read(live, b, w, fu, fv);
                        if (level <= 0) continue;
                        var ex = (still[a + 1] - still[a - 1] + Read(live, b + 1, w, fu, fv) - Read(live, b - 1, w, fu, fv)) * .25f;
                        var ey = (still[a + w] - still[a - w] + Read(live, b + w, w, fu, fv) - Read(live, b - w, w, fu, fv)) * .25f;
                        if (ex * ex + ey * ey < 3) continue;
                        var difference = still[a] - level;
                        var weight = 1 / (1 + difference * difference / (limit * limit));
                        slope[0] = ex;
                        slope[1] = ey;
                        slope[2] = ey * dx - ex * dy;
                        slope[3] = ex * dx + ey * dy;
                        slope[4] = difference * step;
                        for (var row = 0; row < 4; row++)
                            for (var col = 0; col < 5; col++)
                                matrix[row * 5 + col] += slope[row] * slope[col] * weight;
                        error += Math.Abs(difference);
                        count++;
                    }
                }
                if (count < 18) break;
                error /= count;
                // Keep aperture-only strokes from dictating a rotation.
                for (var i = 0; i < 4; i++) matrix[i * 6] += 1 + count * .12;
                Solve(matrix);
                x += (float)matrix[4];
                y += (float)matrix[9];
                turn += (float)matrix[14];
                grow += (float)matrix[19];
                if (Math.Abs(matrix[4]) + Math.Abs(matrix[9]) + Math.Abs(matrix[14]) + Math.Abs(matrix[19]) < .016) break;
            }
        }
        if (count < 18) return ClassicPortraitFlow.Still;
        return new(x, y, MathF.Atan2(turn, radius + grow) * (180 / MathF.PI),
            MathF.Sqrt((radius + grow) * (radius + grow) + turn * turn) / radius - 1, error, count);
    }

    private static float Read(float[] image, int a, int w, float u, float v) =>
        (image[a] * (1 - u) + image[a + 1] * u) * (1 - v) + (image[a + w] * (1 - u) + image[a + w + 1] * u) * v;

    // The damped normal matrix is positive definite.
    private static void Solve(Span<double> matrix)
    {
        for (var i = 0; i < 4; i++)
        {
            var pivot = matrix[i * 6];
            for (var j = i; j < 5; j++) matrix[i * 5 + j] /= pivot;
            for (var k = 0; k < 4; k++)
            {
                if (i == k) continue;
                var a = matrix[k * 5 + i];
                for (var j = i; j < 5; j++) matrix[k * 5 + j] -= a * matrix[i * 5 + j];
            }
        }
    }
}
