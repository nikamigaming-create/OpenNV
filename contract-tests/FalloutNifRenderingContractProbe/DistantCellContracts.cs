using OpenNV.Runtime.Formats.Gamebryo;

internal static class DistantCellContracts
{
    internal static void Run()
    {
        static byte[] Packed(int stream, uint header)
        {
            using var data = new MemoryStream();
            using var writer = new BinaryWriter(data);
            writer.Write(header);
            writer.Write(6);
            if (stream == 130) writer.Write(6);
            for (var slot = 0; slot < 6; ++slot)
            {
                if (stream == 100) writer.Write((byte)0);
                writer.Write(slot == 5 ? 6 : 0);
                writer.Write(slot == 5 ? 1 : slot == 0 ? 2 : 0);
                if (stream == 130)
                {
                    writer.Write(uint.MaxValue);
                    writer.Write(0);
                }
            }
            return data.ToArray();
        }

        static void Reject(Action action)
        {
            try { action(); }
            catch (InvalidDataException) { return; }
            throw new InvalidOperationException("Malformed object segment table was admitted.");
        }

        FalloutDistantCell[] expected = [new(0, 0, 0, 6), new(1, 1, 6, 3)];
        foreach (var (stream, count) in new[] { (100, 0u), (130, 6u), (130, 3u) })
        {
            var bytes = Packed(stream, count);
            if (!FalloutDistantCells.Read(bytes, stream, 3).SequenceEqual(expected))
                throw new InvalidDataException("An empty segment shifted the following cells.");
            Reject(() => FalloutDistantCells.Read(bytes.AsSpan(1), stream, 3));
            Reject(() => FalloutDistantCells.Read(bytes, stream, 1));
            bytes[stream == 100 ? 8 : 20] = 1;
            Reject(() => FalloutDistantCells.Read(bytes, stream, 3));
        }
        Reject(() => FalloutDistantCells.Validate([new(0, 0, 2), new(0, 3, 2)], 4));
        Reject(() => FalloutDistantCells.Validate([new(0, 0, 2), new(0, 9, 1)], 4));
        Reject(() => FalloutDistantCells.Validate([new(0, 0, uint.MaxValue)], 1));
        Reject(() => FalloutDistantCells.Validate([new(0, 0, 1)], 2));
        if (FalloutDistantCells.Validate([new(0, 0, 1), new(0, 3, 1)], 2)[1] != new FalloutDistantCell(0, 1, 3, 3))
            throw new InvalidDataException("Legacy cell order changed.");
        Console.WriteLine("OPENNV_DISTANT_OBJECT_SEGMENTS_PASS emptySlots=true ordered=true disjoint=true fullCoverage=true");
    }
}
