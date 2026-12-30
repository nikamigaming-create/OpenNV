using System.Buffers.Binary;
using OpenNV.Runtime.Formats.Gamebryo;

internal static class DdsMipContracts
{
    internal static void Run()
    {
        var surface = new Fallout4TextureLayout(8, 4, 71, 4, false,
            [new(128, 16, 16, 0, 0), new(256, 17, 24, 1, 3, true)]);
        if (surface.Validate(273) != 40 || surface.FullCount != 4)
            throw new InvalidOperationException("BA2 did not retain all blocks down to 1x1.");
        Reject(() => surface.Validate(272));
        Reject(() => (surface with { Cube = true }).Validate(273));
        Reject(() => (surface with { Levels = 5 }).Validate(273));
        Reject(() => (surface with { Chunks = [surface.Chunks[1]] }).Validate(273));
        Reject(() => (surface with { Chunks = [surface.Chunks[0], surface.Chunks[0]] }).Validate(273));
        Reject(() => (surface with { Chunks = [new(128, 40, 39, 0, 3)] }).Validate(273));
        if (new Fallout4TextureLayout(4, 4, 87, 1, true, [new(128, 384, 384, 0, 0)]).Validate(512) != 384)
            throw new InvalidOperationException("Wrong byte count for six BA2 cube faces.");
        foreach (var (fourCc, blockBytes) in new[] { ("DXT1", 8), ("DXT3", 16), ("DXT5", 16) })
        {
            var bytes = new byte[128 + 5 * blockBytes];
            "DDS "u8.CopyTo(bytes);
            void UInt(int offset, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(offset), value);
            UInt(4, 124);
            UInt(8, 0xa1007);
            UInt(12, 8);
            UInt(16, 8);
            UInt(28, 2);
            UInt(76, 32);
            UInt(80, 4);
            System.Text.Encoding.ASCII.GetBytes(fourCc).CopyTo(bytes, 84);
            var before = bytes.ToArray();
            var chain = FalloutDdsMipChain.ReadPartial(bytes) ?? throw new InvalidOperationException("Partial DDS was rejected.");
            if (!chain.Levels.SequenceEqual([new(8, 8, 128, 4 * blockBytes), new(4, 4, 128 + 4 * blockBytes, blockBytes)]) ||
                !bytes.SequenceEqual(before)) throw new InvalidOperationException("DDS mip extents or original bytes changed.");
            Reject(() => FalloutDdsMipChain.ReadPartial(bytes[..^1]));
            Reject(() => FalloutDdsMipChain.ReadPartial([.. bytes, 0]));
            UInt(20, (8 + 3) * 4);
            var decoder = FalloutDdsMipChain.ForImageDecoder(bytes);
            if (BinaryPrimitives.ReadUInt32LittleEndian(decoder.AsSpan(20)) != 4 * blockBytes ||
                BinaryPrimitives.ReadUInt32LittleEndian(bytes.AsSpan(20)) != 44 ||
                !decoder.AsSpan(24).SequenceEqual(bytes.AsSpan(24)) || !decoder.AsSpan(0, 20).SequenceEqual(bytes.AsSpan(0, 20)))
                throw new InvalidOperationException("BC header correction changed the source or an unrelated byte.");
            Reject(() => FalloutDdsMipChain.ForImageDecoder(bytes[..^1]));
            Reject(() => FalloutDdsMipChain.ForImageDecoder([.. bytes, 0]));
            UInt(112, 0x200);
            if (!ReferenceEquals(FalloutDdsMipChain.ForImageDecoder(bytes), bytes))
                throw new InvalidOperationException("An unverified cube map was repaired as a 2D image.");
            Reject(() => FalloutDdsMipChain.ReadPartial(bytes));
            UInt(112, 0);
            UInt(8, 0x1007);
            Reject(() => FalloutDdsMipChain.ReadPartial(bytes));
            UInt(8, 0xa1007);
            UInt(28, 1);
            var level = bytes[..(128 + 4 * blockBytes)];
            if (BinaryPrimitives.ReadUInt32LittleEndian(FalloutDdsMipChain.ForImageDecoder(level).AsSpan(20)) != 4 * blockBytes)
                throw new InvalidOperationException("BC single level pitch was not corrected.");
            if (FalloutDdsMipChain.ReadPartial(bytes) is not null) throw new InvalidOperationException("A single DDS level was classified as a partial pyramid.");
        }
        Console.WriteLine("OPENNV_DDS_PARTIAL_MIP_CONTRACT_PASS formats=BC1,BC2,BC3 extents=authored malformed=refused input=unchanged");
    }

    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidOperationException("Malformed partial DDS was accepted.");
    }
}
