using System.Buffers.Binary;
using System.Numerics;
using OpenNV.Runtime.Content;

/// <summary>A leaf keeps its colour and its gaps however small its picture gets.</summary>
internal static class LeafPictureContracts
{
    private const int Header = 128, Block = 16;
    private const ulong HalfSolid = 0x0000_ffff_ffff_0000;

    internal static void Verify()
    {
        // Half of each block is leaf and half is gap. The smaller version was darkened by the gap; the smallest has nothing left in it.
        var picture = Picture([(20, 40, 10), (20, 40, 10), (20, 40, 10), (20, 40, 10), (12, 24, 6), (0, 0, 0)], versions: 3);
        var kept = FalloutLeafPicture.Keep(picture);
        Check(!ReferenceEquals(kept, picture) && Near(Average(kept, 4, 1), Average(picture, 0, 4)) && Near(Average(kept, 5, 1), Average(picture, 0, 4)), "A darkened version did not get its colour back.");
        Check(kept.AsSpan(0, Header + 4 * Block).SequenceEqual(picture.AsSpan(0, Header + 4 * Block)), "The largest version has been changed.");
        var walls = Picture([(20, 40, 10), (20, 40, 10), (20, 40, 10), (20, 40, 10), (12, 24, 6), (20, 40, 10)], versions: 3, solid: true);
        Check(ReferenceEquals(FalloutLeafPicture.Keep(walls), walls), "A picture without gaps was changed.");
        KeepsItsGaps();
        KeepsItsHoles();
        Console.WriteLine("PASS leaf-picture-contract");
    }

    // A quarter of the largest version is leaf. In the next one nothing is quite solid any more, only a quarter of it is a little more so.
    private static void KeepsItsGaps()
    {
        const int whole = 64, half = 16;
        var picture = new byte[Header + (whole + half) * Block];
        "DDS "u8.CopyTo(picture);
        "DXT5"u8.CopyTo(picture.AsSpan(84));
        foreach (var (at, value) in new[] { (12, 32u), (16, 32u), (28, 2u) }) BinaryPrimitives.WriteUInt32LittleEndian(picture.AsSpan(at), value);
        for (var block = 0; block < whole + half; block++)
        {
            var (leaf, gap) = block < whole ? ((byte)255, (byte)0) : ((byte)90, (byte)50);
            BinaryPrimitives.WriteUInt64LittleEndian(picture.AsSpan(Header + block * Block), 0x2492_4924_9000UL << 16 | (ulong)gap << 8 | leaf);
        }
        var kept = FalloutLeafPicture.Keep(picture);
        float Solid(byte[] of, int first, int count) => FalloutLeafPicture.Average(of.AsSpan(Header + first * Block, count * Block), graded: true).Solid;
        Check(Math.Abs(Solid(kept, whole, half) - Solid(picture, 0, whole)) < .01f, "A smaller version has more or fewer gaps than the largest.");
        Check(kept[Header + whole * Block] == 255 && kept[Header + whole * Block + 1] == 0, "The gaps of a smaller version are not clear.");
    }

    // The kind of picture that only knows holes. Its shipped smaller versions are as good as empty.
    private static void KeepsItsHoles()
    {
        const int whole = 64, smaller = 16 + 4 + 1 + 1 + 1, plain = 8;
        var picture = new byte[Header + (whole + smaller) * plain];
        "DDS "u8.CopyTo(picture);
        "DXT1"u8.CopyTo(picture.AsSpan(84));
        foreach (var (at, value) in new[] { (12, 32u), (16, 32u), (28, 6u) }) BinaryPrimitives.WriteUInt32LittleEndian(picture.AsSpan(at), value);
        for (var block = 0; block < whole + smaller; block++)
        {
            var into = picture.AsSpan(Header + block * plain);
            BinaryPrimitives.WriteUInt16LittleEndian(into, 20 << 11 | 40 << 5 | 10);
            BinaryPrimitives.WriteUInt16LittleEndian(into[2..], 20 << 11 | 40 << 5 | 10);
            BinaryPrimitives.WriteUInt32LittleEndian(into[4..], block < whole && block % 4 == 0 ? 0 : uint.MaxValue);
        }
        var kept = FalloutLeafPicture.Keep(picture);
        var first = 0;
        foreach (var blocks in new[] { whole, 16, 4, 1, 1, 1 })
        {
            var (color, solid) = FalloutLeafPicture.Average(kept.AsSpan(Header + first * Block, blocks * Block), graded: true);
            first += blocks;
            Check(Math.Abs(solid - .25f) < .01f && Near(color, new(20 / 31f, 40 / 63f, 10 / 31f)), $"A version of {blocks} blocks is {solid} solid.");
        }
    }

    private static byte[] Picture((int R, int G, int B)[] blocks, uint versions, bool solid = false)
    {
        var dds = new byte[Header + blocks.Length * Block];
        "DDS "u8.CopyTo(dds);
        "DXT3"u8.CopyTo(dds.AsSpan(84));
        foreach (var (at, value) in new[] { (12, 8u), (16, 8u), (28, versions) }) BinaryPrimitives.WriteUInt32LittleEndian(dds.AsSpan(at), value);
        for (var index = 0; index < blocks.Length; index++)
        {
            var block = dds.AsSpan(Header + index * Block, Block);
            var (r, g, b) = blocks[index];
            var color = (ushort)(r << 11 | g << 5 | b);
            BinaryPrimitives.WriteUInt64LittleEndian(block, solid ? ulong.MaxValue : HalfSolid);
            BinaryPrimitives.WriteUInt16LittleEndian(block[8..], color);
            BinaryPrimitives.WriteUInt16LittleEndian(block[10..], color);
        }
        return dds;
    }

    private static Vector3 Average(byte[] dds, int first, int count) => FalloutLeafPicture.Average(dds.AsSpan(Header + first * Block, count * Block), graded: false).Color;
    private static bool Near(Vector3 one, Vector3 other) => Vector3.Abs(one - other) is var off && Math.Max(off.X, Math.Max(off.Y, off.Z)) < .03f;
    private static void Check(bool holds, string message)
    {
        if (!holds) throw new InvalidOperationException(message);
    }
}
