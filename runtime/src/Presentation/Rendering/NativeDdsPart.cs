using System.Buffers.Binary;
using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Takes a smaller version straight out of a shipped picture as it is, without unpacking and packing it again.</summary>
internal static class NativeDdsPart
{
    private const int Header = 128, HeightAt = 12, WidthAt = 16, VersionsAt = 28, KindAt = 84;
    private const int PlainBlock = 8, Block = 16;
    private const uint Dds = 0x20534444, Dxt1 = 0x31545844, Dxt5 = 0x35545844;
    // Every dot of such a block is solid.
    private static readonly byte[] Solid = [255, 255, 0, 0, 0, 0, 0, 0];

    /// <summary>The version that is so many dots wide, with all smaller ones; nothing when the picture has none that can be taken as it is.</summary>
    internal static Image? Take(ReadOnlySpan<byte> dds, int side)
    {
        if (dds.Length < Header || Number(dds, 0) != Dds) return null;
        var kind = Number(dds, KindAt);
        var wide = (int)Number(dds, WidthAt);
        if (kind is not (Dxt1 or Dxt5)) return null;
        if (wide != Number(dds, HeightAt) || wide < side || !System.Numerics.BitOperations.IsPow2(wide) ||
            Number(dds, VersionsAt) <= System.Numerics.BitOperations.Log2((uint)wide)) return null;
        var size = kind == Dxt1 ? PlainBlock : Block;
        var begins = Header;
        for (var larger = wide; larger > side; larger /= 2) begins += Blocks(larger) * size;
        var blocks = 0;
        for (var version = side; version > 0; version /= 2) blocks += Blocks(version);
        if (dds.Length < begins + blocks * size) return null;
        var part = dds.Slice(begins, blocks * size);
        return (kind == Dxt5 ? part.ToArray() : Widen(part)) is { } dots
            ? NativeHold.Keep(Image.CreateFromData(side, side, true, Image.Format.Dxt5, dots)) : null;
    }

    private static int Blocks(int side) => Math.Max(1, side / 4) * Math.Max(1, side / 4);

    private static uint Number(ReadOnlySpan<byte> dds, int at) => BinaryPrimitives.ReadUInt32LittleEndian(dds[at..]);

    // The two kinds hold colours alike, except that the plain one has blocks with only three colours and holes. Those mean something else in the other.
    private static byte[]? Widen(ReadOnlySpan<byte> plain)
    {
        var wide = new byte[plain.Length * 2];
        for (var from = 0; from < plain.Length; from += PlainBlock)
        {
            var block = plain.Slice(from, PlainBlock);
            if (ThreeColored(block)) return null;
            Solid.CopyTo(wide, from * 2);
            block.CopyTo(wide.AsSpan(from * 2 + PlainBlock));
        }
        return wide;
    }

    private static bool ThreeColored(ReadOnlySpan<byte> block)
    {
        var first = BinaryPrimitives.ReadUInt16LittleEndian(block);
        var second = BinaryPrimitives.ReadUInt16LittleEndian(block[2..]);
        if (first > second) return false;
        var dots = Number(block, 4);
        var upper = dots >> 1 & 0x55555555;
        var holes = upper & dots;
        return holes != 0 || upper != 0 && first != second;
    }
}
