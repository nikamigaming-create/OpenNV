using System.Numerics;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>
/// Broad relief of the travel country. The sharp outline of a lake in the campaign bitmap
/// is not a mountain ridge. Separate the land mass from the gradual change in shade inland.
/// Smoothing spans the whole field, never just one side of a square.
/// </summary>
internal sealed class TacticsHighlands
{
    private readonly int _width, _depth;
    private readonly Vector2[] _bed;

    internal TacticsHighlands(TacticsCampaignMask mask)
    {
        (_width, _depth) = (mask.Width, mask.Height);
        _bed = new Vector2[checked(_width * _depth)];
        var line = new Vector2[_bed.Length];
        for (int i = 0; i < _bed.Length; i++)
        {
            float grey = mask.Grey(i) / 255;
            float land = Smooth((grey - .24f) / .26f);
            float hills = Smooth((.93f - grey) / .384f);
            _bed[i] = new(land * hills, land);
        }
        // Smooth twice in each direction. Grade is in map space, independent of how
        // many triangles the renderer or the native terrain writer will request.
        for (int i = 0; i < 3; i++)
        {
            Blur(_bed, line, _width, _depth, 6);
            Blur(line, _bed, _depth, _width, 6);
        }
    }

    private static void Blur(Vector2[] input, Vector2[] output, int across, int down, int radius)
    {
        // Store transposed so the next sweep also reads consecutive samples.
        for (int y = 0; y < down; y++)
        {
            var sum = Vector2.Zero;
            int begin = y * across;
            for (int x = -radius; x <= radius; x++) sum += input[begin + Math.Clamp(x, 0, across - 1)];
            for (int x = 0; x < across; x++)
            {
                output[x * down + y] = Vector2.Clamp(sum / (radius * 2 + 1), Vector2.Zero, Vector2.One);
                sum += input[begin + Math.Min(across - 1, x + radius + 1)] - input[begin + Math.Max(0, x - radius)];
            }
        }
    }

    internal (float Level, float Ridge, float Interior) Sample(float u, float v)
    {
        float x = Math.Clamp(u * _width - .5f, 0, _width - 1);
        float y = Math.Clamp(v * _depth - .5f, 0, _depth - 1);
        int i = (int)x, j = (int)y, far = Math.Min(i + 1, _width - 1);
        int a = j * _width, b = Math.Min(j + 1, _depth - 1) * _width;
        var north = Vector2.Lerp(_bed[a + i], _bed[a + far], x - i);
        var south = Vector2.Lerp(_bed[b + i], _bed[b + far], x - i);
        var texel = Vector2.Lerp(north, south, y - j);
        var inland = Smooth((texel.Y - .53f) / .45f);
        return (float.Lerp(-16, 13, texel.Y), texel.X, inland);
    }

    private static float Smooth(float w)
    {
        var t = Math.Clamp(w, 0, 1);
        return t * t * (3 - 2 * t);
    }
}
