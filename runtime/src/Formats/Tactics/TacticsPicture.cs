namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A picture of the game with its own colours, four bytes of red, green, blue and cover for each dot.</summary>
internal sealed record TacticsPicture(int Width, int Height, byte[] Rgba)
{
    private const int LongestSide = 8192;
    // The lowest two bits say what a run of dots is made of, the others how long it is.
    private const int Clear = 0, Coloured = 1, ThinlyColoured = 2, Shaded = 3;

    internal static TacticsPicture Read(TacticsReader reader, bool shadows = true)
    {
        var (version, width, height) = ReadSize(reader);
        if (reader.Byte() != 1) throw reader.Wrong("the picture has no colours of its own");
        var colours = reader.Take(reader.Count(4) * 4);
        var shade = version == 4 ? reader.Byte() : (byte)0;
        return new(width, height, Unpack(reader, reader.Take(reader.Count(1)), colours, shadows ? shade : null, width * height));
    }

    /// <summary>Goes past a picture with its own colours without unpacking it.</summary>
    internal static void Skip(TacticsReader reader)
    {
        var (version, _, _) = ReadSize(reader);
        if (reader.Byte() != 1) throw reader.Wrong("the picture has no colours of its own");
        reader.Take(reader.Count(4) * 4);
        if (version == 4) reader.Byte();
        reader.Take(reader.Count(1));
    }

    /// <summary>
    /// One layer of a sprite, whose colours stand elsewhere. Its dots of the shade are the shadow painted on the ground,
    /// and they stay clear: a thing in a solid world throws its own.
    /// </summary>
    internal static TacticsPicture ReadLayer(TacticsReader reader, ReadOnlySpan<byte> colours)
    {
        var (_, width, height) = ReadSize(reader);
        if (reader.Byte() != 0) throw reader.Wrong("the layer has colours of its own");
        return new(width, height, Unpack(reader, reader.Take(reader.Count(1)), colours, null, width * height));
    }

    private static (int Version, int Width, int Height) ReadSize(TacticsReader reader)
    {
        var version = reader.Part("<zar>");
        if (version is not (3 or 4)) throw reader.Wrong($"pictures of version {version} are unknown");
        var (width, height) = (reader.Int(), reader.Int());
        if (width is < 0 or > LongestSide || height is < 0 or > LongestSide) throw reader.Wrong("the picture has no sensible size");
        return (version, width, height);
    }

    private static byte[] Unpack(TacticsReader reader, ReadOnlySpan<byte> packed, ReadOnlySpan<byte> colours, byte? shade, int dots)
    {
        var rgba = new byte[dots * 4];
        var (at, dot) = (0, 0);
        while (at < packed.Length)
        {
            var (kind, run) = (packed[at] & 3, packed[at] >> 2);
            at++;
            var bytesEach = kind switch { Clear => 0, ThinlyColoured => 2, _ => 1 };
            if (dot + run > dots || at + run * bytesEach > packed.Length) throw reader.Wrong("a run of dots is too long");
            for (var end = dot + run; dot < end; dot++, at += bytesEach)
            {
                if (kind == Clear || kind == Shaded && shade is null) continue;
                var (colour, cover) = kind switch
                {
                    Coloured => (packed[at], byte.MaxValue),
                    ThinlyColoured => (packed[at], packed[at + 1]),
                    _ => (shade!.Value, packed[at]),
                };
                if (colour * 4 >= colours.Length) throw reader.Wrong("a dot has an unknown colour");
                // Blue comes first in the file.
                (rgba[dot * 4], rgba[dot * 4 + 1], rgba[dot * 4 + 2]) = (colours[colour * 4 + 2], colours[colour * 4 + 1], colours[colour * 4]);
                rgba[dot * 4 + 3] = cover;
            }
        }
        return dot == dots ? rgba : throw reader.Wrong("the picture is not filled");
    }
}
