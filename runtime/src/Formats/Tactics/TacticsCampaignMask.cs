using System.Buffers.Binary;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>The campaign's indexed ground picture. Its palette is unordered and the bitmap dimensions
/// need not equal the dimensions of the travel chart. Shades have no assumed gameplay meaning.</summary>
internal sealed record TacticsCampaignMask(int Width, int Height, byte[] Indices, byte[] Palette)
{
    internal static TacticsCampaignMask Read(TacticsReader reader)
    {
        const int Header = 54;
        var head = reader.Take(Header);
        if (!head.StartsWith("BM"u8) || Integer(head, 14) != 40 || Integer(head, 26) != (8 << 16 | 1) || Integer(head, 30) != 0)
            throw reader.Wrong("expected an uncompressed 8-bit ground bitmap");
        int width = Integer(head, 18), rows = Integer(head, 22), start = Integer(head, 10), count = Integer(head, 46);
        if (count == 0) count = 256;
        if (width <= 0 || rows is 0 or int.MinValue || count is < 1 or > 256 || start < Header + 4 * count)
            throw reader.Wrong("invalid campaign ground dimensions or palette");
        int height = Math.Abs(rows);
        long stride = ((long)width + 3) & ~3L;
        long bytes = stride * height;
        if (bytes + start > reader.Left + (long)Header || bytes + start != Integer(head, 2) ||
            (Integer(head, 34) != 0 && Integer(head, 34) != bytes))
            throw reader.Wrong("campaign ground rows do not fit their bitmap");
        var palette = reader.Take(start - Header);
        var pixels = reader.Take((int)bytes);
        var indices = new byte[checked(width * height)];
        for (int y = 0; y < height; y++)
        {
            int row = (rows < 0 ? y : height - 1 - y) * (int)stride;
            for (int x = 0; x < width; x++)
            {
                int index = pixels[row + x];
                if (index >= count) throw reader.Wrong("campaign ground palette index is out of range");
                indices[y * width + x] = (byte)index;
            }
        }
        return new(width, height, indices, palette[..(4 * count)].ToArray());
    }

    private static int Integer(ReadOnlySpan<byte> bytes, int offset) => BinaryPrimitives.ReadInt32LittleEndian(bytes[offset..]);

    /// <summary>Brightness of the palette entry in the source colour space. Not an elevation.</summary>
    internal float Grey(int pixel)
    {
        int i = 4 * Indices[pixel];
        return Palette[i] * .0722f + Palette[i + 1] * .7152f + Palette[i + 2] * .2126f;
    }

    /// <summary>Top left is (0,0) and bottom right is (1,1). Interpolate between sample centres.</summary>
    internal float At(float u, float v)
    {
        if (!float.IsFinite(u) || !float.IsFinite(v)) throw new ArgumentOutOfRangeException(nameof(u));
        var x = Math.Clamp(u * Width - .5f, 0, Width - 1);
        var y = Math.Clamp(v * Height - .5f, 0, Height - 1);
        int x0 = (int)x, y0 = (int)y, x1 = Math.Min(x0 + 1, Width - 1);
        int a = y0 * Width, b = Math.Min(y0 + 1, Height - 1) * Width;
        var north = float.Lerp(Grey(a + x0), Grey(a + x1), x - x0);
        var south = float.Lerp(Grey(b + x0), Grey(b + x1), x - x0);
        return float.Lerp(north, south, y - y0) / 255;
    }
}
