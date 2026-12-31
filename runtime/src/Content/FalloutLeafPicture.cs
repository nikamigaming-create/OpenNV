using System.Buffers;
using System.Buffers.Binary;
using System.Numerics;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

/// <summary>
/// Pictures of leaves bring smaller versions of themselves along, for seeing them from afar. Those are not to be trusted: the dark of the gaps got
/// into their colour, hardly anything in them is quite solid, and some have only solid dots or none at all. Whatever cuts the gaps out then takes
/// the leaves along or draws whole cards. So the smaller versions are made here from the largest: of the same colour, and with as many dots of every
/// solidity.
/// </summary>
internal static class FalloutLeafPicture
{
    private const int Header = 128, SaysAt = 8, HeightAt = 12, WidthAt = 16, LargestAt = 20, VersionsAt = 28, KindAt = 84;
    private const int ColorBlock = 8, Block = 16;
    private const uint Dds = 0x20534444, Dxt1 = 0x31545844, Dxt3 = 0x33545844, Dxt5 = 0x35545844, SaysHowLarge = 0x80000;
    // Versions smaller than this have too few dots to show gaps. They say how much of the leaf there is.
    private const int LeastSide = 16;

    /// <summary>The picture with its smaller versions made anew, or the picture itself if it has no gaps.</summary>
    internal static byte[] Keep(byte[] dds)
    {
        if (dds.Length < Header || Number(dds, 0) != Dds || Number(dds, KindAt) is not (Dxt1 or Dxt3 or Dxt5)) return dds;
        int wide = (int)Number(dds, WidthAt), high = (int)Number(dds, HeightAt), versions = Math.Max(1, (int)Number(dds, VersionsAt));
        var kind = Number(dds, KindAt);
        var largest = Blocks(wide, high) * (kind == Dxt1 ? ColorBlock : Block);
        if (wide == 0 || high == 0 || dds.Length < Header + largest || kind == Dxt1 && !FalloutBc1Alpha.ContainsTransparency(dds.AsSpan(Header, largest), wide, high, 1)) return dds;
        // The kind without a solidity of its own can only say that a dot is there or not.
        var whole = kind == Dxt1 ? Widened(dds.AsSpan(Header, largest)) : dds[Header..(Header + largest)];
        var graded = kind != Dxt3;
        var gaps = Count(whole, graded);
        var all = whole.Length / Block * 16;
        if (gaps[0] == all || gaps[255] == all) return dds;

        var kept = new byte[Header + Enumerable.Range(0, versions).Sum(version => Blocks(Side(wide, version), Side(high, version)) * Block)];
        dds.AsSpan(0, Header).CopyTo(kept);
        BinaryPrimitives.WriteUInt32LittleEndian(kept.AsSpan(KindAt), graded ? Dxt5 : Dxt3);
        if ((Number(dds, SaysAt) & SaysHowLarge) != 0) BinaryPrimitives.WriteUInt32LittleEndian(kept.AsSpan(LargestAt), (uint)whole.Length);
        whole.CopyTo(kept, Header);
        var dots = ArrayPool<Vector4>.Shared.Rent(wide * high);
        Unpack(whole, graded, dots, wide, high);
        var color = Average(whole, graded).Color;
        var begins = Header + whole.Length;
        for (var version = 1; version < versions; version++)
        {
            Halve(dots, Side(wide, version - 1), Side(high, version - 1));
            int across = Side(wide, version), down = Side(high, version);
            var solidity = Math.Min(across, down) >= LeastSide ? Matching(Count(dots.AsSpan(0, across * down)), gaps) : step => step;
            var length = Blocks(across, down) * Block;
            Pack(dots, across, down, solidity, color, graded, kept.AsSpan(begins, length));
            begins += length;
        }
        ArrayPool<Vector4>.Shared.Return(dots);
        return kept;
    }

    private static int Side(int whole, int version) => Math.Max(1, whole >> version);
    private static int Blocks(int wide, int high) => (wide + 3) / 4 * ((high + 3) / 4);

    /// <summary>The colour of what is not a gap, and how much of the picture that is.</summary>
    internal static (Vector3 Color, float Solid) Average(ReadOnlySpan<byte> blocks, bool graded)
    {
        var sum = Vector4.Zero;
        Span<Vector4> dots = stackalloc Vector4[16];
        for (var at = 0; at < blocks.Length; at += Block)
        {
            Read(blocks.Slice(at, Block), graded, dots);
            foreach (var dot in dots) sum += dot;
        }
        return (sum.W > 0 ? sum.AsVector3() / sum.W : Vector3.Zero, sum.W / Math.Max(1, blocks.Length / Block * 16));
    }

    // Blocks with holes in them have three colours: both ends and their middle. The other kind of block knows no middle, only thirds.
    private static byte[] Widened(ReadOnlySpan<byte> plain)
    {
        var wide = new byte[plain.Length * 2];
        for (var from = 0; from < plain.Length; from += ColorBlock)
        {
            var block = plain.Slice(from, ColorBlock);
            var into = wide.AsSpan(from * 2, Block);
            block.CopyTo(into[8..]);
            ulong gaps = 0;
            if (BinaryPrimitives.ReadUInt16LittleEndian(block) <= BinaryPrimitives.ReadUInt16LittleEndian(block[2..]))
            {
                var dots = Number(block, 4);
                for (var dot = 0; dot < 16; dot++) if ((dots >> dot * 2 & 3) == 3)
                {
                    gaps |= 1ul << dot * 3;
                    dots &= ~(3u << dot * 2);
                }
                BinaryPrimitives.WriteUInt32LittleEndian(into[12..], dots);
            }
            BinaryPrimitives.WriteUInt64LittleEndian(into, gaps << 16 | 255);
        }
        return wide;
    }

    // Every dot's colour is weighed with how solid it is, so that a gap adds none of its own when dots are mixed.
    private static void Read(ReadOnlySpan<byte> block, bool graded, Span<Vector4> dots)
    {
        Span<float> alphas = stackalloc float[16];
        Alphas(block, graded, alphas);
        var (first, second) = (Color(block, 8), Color(block, 10));
        var chosen = Number(block, 12);
        ReadOnlySpan<Vector3> colors = [first, second, (first * 2 + second) / 3, (first + second * 2) / 3];
        for (var dot = 0; dot < 16; dot++) dots[dot] = new Vector4(colors[(int)(chosen >> dot * 2 & 3)], 1) * alphas[dot];
    }

    private static void Unpack(ReadOnlySpan<byte> blocks, bool graded, Span<Vector4> dots, int wide, int high)
    {
        Span<Vector4> read = stackalloc Vector4[16];
        var at = 0;
        for (var top = 0; top < high; top += 4)
            for (var left = 0; left < wide; left += 4, at += Block)
            {
                Read(blocks.Slice(at, Block), graded, read);
                for (var down = top; down < Math.Min(high, top + 4); down++) for (var across = left; across < Math.Min(wide, left + 4); across++)
                    dots[down * wide + across] = read[(down - top) * 4 + across - left];
            }
    }

    // In place: a dot is written only once all that lie before it have been read.
    private static void Halve(Span<Vector4> dots, int wide, int high)
    {
        int across = Math.Max(1, wide / 2), down = Math.Max(1, high / 2);
        for (var y = 0; y < down; y++)
        {
            var (upper, lower) = (y * 2 * wide, Math.Min(high - 1, y * 2 + 1) * wide);
            for (var x = 0; x < across; x++)
            {
                var (left, right) = (x * 2, Math.Min(wide - 1, x * 2 + 1));
                dots[y * across + x] = (dots[upper + left] + dots[upper + right] + dots[lower + left] + dots[lower + right]) / 4;
            }
        }
    }

    private static void Alphas(ReadOnlySpan<byte> block, bool graded, Span<float> alphas)
    {
        var dots = BinaryPrimitives.ReadUInt64LittleEndian(block);
        if (!graded)
        {
            for (var dot = 0; dot < 16; dot++) alphas[dot] = (dots >> dot * 4 & 15) / 15f;
            return;
        }
        float first = block[0] / 255f, second = block[1] / 255f;
        var steps = block[0] > block[1] ? 7 : 5;
        dots >>= 16;
        for (var dot = 0; dot < 16; dot++)
            alphas[dot] = (int)(dots >> dot * 3 & 7) switch
            {
                0 => first,
                1 => second,
                6 when steps == 5 => 0,
                7 when steps == 5 => 1,
                var step => (first * (steps + 1 - step) + second * (step - 1)) / steps
            };
    }

    /// <summary>How many dots there are of each solidity.</summary>
    private static int[] Count(ReadOnlySpan<byte> blocks, bool graded)
    {
        var dots = new int[256];
        Span<float> alphas = stackalloc float[16];
        for (var at = 0; at < blocks.Length; at += Block)
        {
            Alphas(blocks.Slice(at, 8), graded, alphas);
            foreach (var alpha in alphas) dots[Step(alpha)]++;
        }
        return dots;
    }

    private static int[] Count(ReadOnlySpan<Vector4> dots)
    {
        var counted = new int[256];
        foreach (var dot in dots) counted[Step(dot.W)]++;
        return counted;
    }

    private static int Step(float alpha) => (int)MathF.Round(alpha * 255);

    /// <summary>
    /// Gives the dots of one picture the solidities of another, the most solid ones first. Dots that are equally solid in the one and are not all to be
    /// so in the other are told apart by turns, evenly spread.
    /// </summary>
    private static Func<byte, byte> Matching(int[] from, int[] to)
    {
        const double goldenShare = .6180339887;
        const int ranks = 4096;
        var ranked = new byte[ranks];
        double all = to.Sum(), reached = to[0];
        var at = 0;
        for (var rank = 0; rank < ranks; rank++)
        {
            while (at < 255 && reached <= (rank + .5) / ranks * all) reached += to[++at];
            ranked[rank] = (byte)at;
        }
        var below = new int[256];
        for (var step = 1; step < 256; step++) below[step] = below[step - 1] + from[step - 1];
        var met = new int[256];
        var share = ranks / (double)from.Sum();
        return step => ranked[Math.Min(ranks - 1, (int)((below[step] + met[step]++ * goldenShare % 1 * from[step]) * share))];
    }

    private static void Pack(ReadOnlySpan<Vector4> dots, int wide, int high, Func<byte, byte> solidity, Vector3 usual, bool graded, Span<byte> blocks)
    {
        Span<byte> solid = stackalloc byte[16];
        Span<Vector4> read = stackalloc Vector4[16];
        var at = 0;
        for (var top = 0; top < high; top += 4)
            for (var left = 0; left < wide; left += 4, at += Block)
            {
                for (var dot = 0; dot < 16; dot++)
                {
                    read[dot] = dots[Math.Min(high - 1, top + dot / 4) * wide + Math.Min(wide - 1, left + dot % 4)];
                    solid[dot] = solidity((byte)Step(read[dot].W));
                }
                BinaryPrimitives.WriteUInt64LittleEndian(blocks[at..], PackedAlphas(solid, graded));
                PackColors(read, usual, blocks.Slice(at + 8, ColorBlock));
            }
    }

    private static ulong PackedAlphas(ReadOnlySpan<byte> solid, bool graded)
    {
        ulong dots = 0;
        if (!graded)
        {
            for (var dot = 0; dot < 16; dot++) dots |= (ulong)MathF.Round(solid[dot] / 17f) << dot * 4;
            return dots;
        }
        byte least = 255, most = 0;
        foreach (var one in solid) (least, most) = (Math.Min(least, one), Math.Max(most, one));
        // Seven even steps from the most solid dot to the least; the block names the two ends first and what lies between them after.
        for (var dot = 0; dot < 16 && most > least; dot++)
        {
            var step = (int)MathF.Round((most - solid[dot]) * 7f / (most - least));
            dots |= (ulong)(step == 0 ? 0 : step == 7 ? 1 : step + 1) << dot * 3;
        }
        return dots << 16 | (ulong)least << 8 | most;
    }

    // Three even steps between the two colours that lie furthest apart along the way the colours of the block spread.
    private static void PackColors(ReadOnlySpan<Vector4> dots, Vector3 usual, Span<byte> block)
    {
        var sum = Vector4.Zero;
        foreach (var dot in dots) sum += dot;
        var middle = sum.W > 0 ? sum.AsVector3() / sum.W : usual;
        Span<Vector3> colors = stackalloc Vector3[16];
        var along = Vector3.One;
        for (var dot = 0; dot < 16; dot++) colors[dot] = dots[dot].W > 0 ? dots[dot].AsVector3() / dots[dot].W - middle : Vector3.Zero;
        for (var round = 0; round < 3; round++)
        {
            var spread = Vector3.Zero;
            foreach (var color in colors) spread += color * Vector3.Dot(color, along);
            if (spread.LengthSquared() < 1e-12f) break;
            along = Vector3.Normalize(spread);
        }
        along = Vector3.Normalize(along);
        float least = 0, most = 0;
        foreach (var color in colors)
        {
            var far = Vector3.Dot(color, along);
            (least, most) = (Math.Min(least, far), Math.Max(most, far));
        }
        BinaryPrimitives.WriteUInt16LittleEndian(block, Packed(middle + along * most));
        BinaryPrimitives.WriteUInt16LittleEndian(block[2..], Packed(middle + along * least));
        uint chosen = 0;
        for (var dot = 0; dot < 16 && most > least; dot++)
        {
            var step = (int)MathF.Round((most - Vector3.Dot(colors[dot], along)) * 3 / (most - least));
            chosen |= (step == 0 ? 0u : step == 3 ? 1u : (uint)step + 1) << dot * 2;
        }
        BinaryPrimitives.WriteUInt32LittleEndian(block[4..], chosen);
    }

    private static ushort Packed(Vector3 color)
    {
        color = Vector3.Clamp(color, Vector3.Zero, Vector3.One);
        return (ushort)((int)MathF.Round(color.X * 31) << 11 | (int)MathF.Round(color.Y * 63) << 5 | (int)MathF.Round(color.Z * 31));
    }

    private static Vector3 Color(ReadOnlySpan<byte> blocks, int at)
    {
        var packed = BinaryPrimitives.ReadUInt16LittleEndian(blocks[at..]);
        return new((packed >> 11) / 31f, (packed >> 5 & 63) / 63f, (packed & 31) / 31f);
    }

    private static uint Number(ReadOnlySpan<byte> bytes, int at) => BinaryPrimitives.ReadUInt32LittleEndian(bytes[at..]);
}
