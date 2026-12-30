using System.Buffers.Binary;

namespace OpenNV.Runtime.Formats.Gamebryo;

// One level-four object block covers at most four by four exterior cells.
// Segment slots run south to north before advancing east. A zero-length
// slot is significant, and empty trailing slots may be omitted entirely.
internal readonly record struct FalloutDistantCell(int X, int Y, int Start, int Length);

internal static class FalloutDistantCells
{
    internal static FalloutDistantCell[] Read(ReadOnlySpan<byte> source, int stream, int triangles)
    {
        if (triangles <= 0 || triangles > int.MaxValue / 3 || source.Length < 8)
            throw new InvalidDataException("Invalid object block extent.");
        var header = BinaryPrimitives.ReadUInt32LittleEndian(source);
        var count = BinaryPrimitives.ReadUInt32LittleEndian(source[4..]);
        if (count is 0 or > 16) throw new InvalidDataException("Object block cell count.");
        switch (stream)
        {
            case 100 when header == 0 && source.Length == 8 + count * 9:
                source = source[8..];
                break;
            // Both the per-triangle and double-count headers occur on disk.
            // Neither determines the extent of an index range.
            case 130 when (header == triangles || header == triangles * 2) &&
                source.Length == 12 + count * 16 && BinaryPrimitives.ReadUInt32LittleEndian(source[8..]) == count:
                source = source[12..];
                break;
            default:
                throw new InvalidDataException($"Unsupported object block segments for stream {stream}.");
        }

        var segments = new FalloutNifGeometrySegment[count];
        for (var i = 0; i < count; ++i)
        {
            if (stream == 100)
            {
                segments[i] = new(source[0], BinaryPrimitives.ReadUInt32LittleEndian(source[1..]),
                    BinaryPrimitives.ReadUInt32LittleEndian(source[5..]));
                source = source[9..];
                continue;
            }
            if (BinaryPrimitives.ReadUInt32LittleEndian(source[8..]) != uint.MaxValue ||
                BinaryPrimitives.ReadUInt32LittleEndian(source[12..]) != 0)
                throw new InvalidDataException("Unsupported nested object segments.");
            segments[i] = new(0, BinaryPrimitives.ReadUInt32LittleEndian(source),
                BinaryPrimitives.ReadUInt32LittleEndian(source[4..]));
            source = source[16..];
        }
        return Validate(segments, triangles);
    }

    internal static FalloutDistantCell[] Validate(IReadOnlyList<FalloutNifGeometrySegment> segments, int triangles)
    {
        if (segments.Count is 0 or > 16 || triangles <= 0 || triangles > int.MaxValue / 3)
            throw new InvalidDataException("Invalid segmented object geometry.");
        var result = new List<FalloutDistantCell>(segments.Count);
        var start = 0;
        for (var i = 0; i < segments.Count; i++)
        {
            var segment = segments[i];
            if (segment.Flags != 0) throw new InvalidDataException("Unsupported segment flags.");
            if (segment.Triangles == 0) continue;
            if (segment.FirstIndex != start || segment.Triangles > triangles - start / 3)
                throw new InvalidDataException("Overlapping, missing or out-of-bounds object indices.");
            var length = checked((int)segment.Triangles * 3);
            result.Add(new(i / 4, i % 4, start, length));
            start += length;
        }
        if (start != triangles * 3) throw new InvalidDataException("Unassigned object indices.");
        return result.ToArray();
    }
}
