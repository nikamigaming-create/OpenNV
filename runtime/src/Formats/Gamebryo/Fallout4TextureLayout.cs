using System.Numerics;

namespace OpenNV.Runtime.Formats.Gamebryo;

// BA2/DX10 stores level intervals inclusive of both ends. The array order is
// independent of disk offsets. Cubemap chunks interleave six equally sized faces.
internal readonly record struct Fallout4TextureChunk(long Offset, int Stored, int Expanded, int First, int Last, bool Compressed = false);

internal sealed record Fallout4TextureLayout(int Width, int Height, int Format, int Levels, bool Cube,
    IReadOnlyList<Fallout4TextureChunk> Chunks)
{
    internal int FullCount => BitOperations.Log2((uint)Math.Max(Width, Height)) + 1;

    private int LevelSize(int level)
    {
        int w = Math.Max(1, Width >> level), h = Math.Max(1, Height >> level);
        int blocks = checked(((w + 3) / 4) * ((h + 3) / 4));
        return Format switch
        {
            61 => checked(w * h),
            28 or 29 or 87 or 91 => checked(w * h * 4),
            71 or 72 or 80 => checked(blocks * 8),
            74 or 75 or 77 or 78 or 83 or 98 or 99 => checked(blocks * 16),
            _ => throw new NotSupportedException($"Unbound DXGI format {Format}")
        };
    }

    internal int Validate(long archiveLength)
    {
        if (Width <= 0 || Height <= 0 || Levels < 1 || Levels > FullCount)
            throw new InvalidDataException("Invalid BA2 texture dimensions or mip count.");
        int next = 0, total = 0;
        foreach (var block in Chunks)
        {
            if (block.First != next || block.Last < next || block.Last >= Levels ||
                block.Offset < 0 || block.Stored <= 0 || block.Offset > archiveLength - block.Stored)
                throw new InvalidDataException("BA2 mip ranges overlap, omit a level or exceed the archive.");
            int expected = 0;
            for (; next <= block.Last; next++)
                expected = checked(expected + LevelSize(next) * (Cube ? 6 : 1));
            if (block.Expanded != expected || (!block.Compressed && block.Stored != expected))
                throw new InvalidDataException("BA2 mip byte count differs from the declared format and size.");
            total = checked(total + expected);
        }
        if (next != Levels) throw new InvalidDataException("Incomplete BA2 texture.");
        return total;
    }
}
