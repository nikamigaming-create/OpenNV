namespace OpenNV.Runtime.Formats.Gamebryo;

internal static class FalloutPackedTriangles
{
    private sealed class VertexEquality : IEqualityComparer<ReadOnlyMemory<byte>>
    {
        public bool Equals(ReadOnlyMemory<byte> a, ReadOnlyMemory<byte> b) => a.Span.SequenceEqual(b.Span);

        public int GetHashCode(ReadOnlyMemory<byte> bytes)
        {
            var hash = new HashCode();
            hash.AddBytes(bytes.Span);
            return hash.ToHashCode();
        }
    }

    // Close geometry includes independent ranges. Opaque, identical triangles
    // of the same draw can share coverage only if ALL authored vertex channels
    // agree. A cyclic rotation preserves facing, a reversal does not.
    internal static int[] DistinctOpaque(ReadOnlyMemory<byte> vertices, int stride, int[] indices)
    {
        if (stride <= 0 || vertices.Length % stride != 0 || indices.Length % 3 != 0)
            throw new InvalidDataException("Inconsistent packed vertex or triangle extent.");
        var map = new Dictionary<ReadOnlyMemory<byte>, int>(new VertexEquality());
        var identity = new int[vertices.Length / stride];
        for (int i = 0; i < identity.Length; i++)
        {
            var row = vertices.Slice(i * stride, stride);
            if (!map.TryGetValue(row, out int id)) map.Add(row, id = i);
            identity[i] = id;
        }
        var triangles = new HashSet<(int, int, int)>();
        List<int>? output = null;
        int Index(int value) => (uint)value < identity.Length ? identity[value]
            : throw new InvalidDataException("Packed index is outside the surface.");
        for (int i = 0; i < indices.Length; i += 3)
        {
            int a = Index(indices[i]), b = Index(indices[i + 1]), c = Index(indices[i + 2]);
            var key = a <= b && a <= c ? (a, b, c) : b <= c ? (b, c, a) : (c, a, b);
            if (triangles.Add(key))
            {
                if (output == null) continue;
                output.Add(indices[i]);
                output.Add(indices[i + 1]);
                output.Add(indices[i + 2]);
            }
            else output ??= new List<int>(indices.AsSpan(0, i).ToArray());
        }
        return output?.ToArray() ?? indices;
    }
}
