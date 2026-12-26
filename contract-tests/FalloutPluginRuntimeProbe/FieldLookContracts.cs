using System.Buffers.Binary;
using System.IO.Compression;
using System.Text;
using OpenNV.Runtime.Content;

/// <summary>The look for one field straight in the file says the same as a full read of the record: what is there, what is not, and what is wrong.</summary>
internal static class FieldLookContracts
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-field-look-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            var header = new byte[12];
            BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
            var large = new byte[70000];
            large[^1] = 7;
            byte[] Extended(byte[] payload) => [.. Field("XXXX", BitConverter.GetBytes(payload.Length)), .. Encoding.ASCII.GetBytes("BIGG"), 0, 0, .. payload];
            byte[][] records =
            [
                Record("TES4", 0, 0, Field("HEDR", header)),
                Record("MISC", 0x100, 0, Field("EDID", [65, 0]), Field("XMRK", []), Field("DATA", [1, 2]), Field("DATA", [3])),
                Record("MISC", 0x101, 0, Extended(large), Field("DATA", [9])),
                Record("MISC", 0x102, 0x40000, Packed([.. Field("EDID", [66, 0]), .. Field("DATA", [5, 6, 7])])),
                Record("MISC", 0x103, 0), Record("MISC", 0x104, 0, Field("EDID", [67, 0]), [68, 65, 84]),
                Record("MISC", 0x105, 0, Field("XXXX", BitConverter.GetBytes(5)))
            ];
            File.WriteAllBytes(Path.Combine(directory, "Look.esm"), [.. records.SelectMany(row => row)]);
            using var stack = FalloutPluginStack.Load(directory, ["Look.esm"]);
            var all = stack.EffectiveRecords("MISC");
            if (all.Count != 6) throw new InvalidDataException("The look lost a record.");
            foreach (var record in all) foreach (var name in new[] { "EDID", "XMRK", "DATA", "BIGG", "SCHR" })
                {
                    var (full, one) = (Said(() => record.ReadSubrecords().FirstOrDefault(field => field.Signature == name) is { Signature: not null } field ? field.Data.ToArray() : null), Said(() => record.Find(name)));
                    if (full != one) throw new InvalidDataException($"Looking for {name} in {record.FormKey} says {one}; a full read says {full}.");
                }
            if (all[0].Find("XMRK") is not { Length: 0 } || all[1].Find("BIGG") is not { Length: 70000 } big || big[^1] != 7 || all[2].Find("DATA") is not [5, 6, 7] || all[3].Find("DATA") is not null)
                throw new InvalidDataException("The look does not find what the record holds.");
            var ids = all.Across(record => record.FormKey.ObjectId);
            if (!ids.SequenceEqual(all.Select(record => record.FormKey.ObjectId))) throw new InvalidDataException("Reading over all processors changed the order.");
            try
            {
                all.Across(record => record.ReadSubrecords().Count());
                throw new InvalidOperationException("A broken record went unnoticed.");
            } catch (FalloutPluginFormatException) { }
            Console.WriteLine("OPENNV_FIELD_LOOK_CONTRACT_PASS asRead=true packed=true extended=true malformedTold=true order=true");
        }
        finally { Directory.Delete(directory, true); }
    }

    /// <summary>Every record of an owned game, for the fields the indexes ask for.</summary>
    internal static void Owned(string data)
    {
        using var stack = FalloutPluginStack.Load(data, [.. Directory.GetFiles(data, "*.esm").Select(file => Path.GetFileName(file)!).Where(name => name is "FalloutNV.esm" or "Fallout3.esm")]);
        var all = stack.EffectiveRecords();
        string[] names = ["SCHR", "XAPR", "XMRK", "NAME"];
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var looked = all.Across(record => string.Join('|', names.Select(name => Said(() => record.Find(name)))));
        var fast = clock.Elapsed;
        clock.Restart();
        var read = all.Across(record => Said(() =>
        {
            var fields = record.ReadSubrecords().ToArray();
            return Encoding.ASCII.GetBytes(string.Join('|', names.Select(name => fields.FirstOrDefault(field => field.Signature == name) is { Signature: not null } field ? Convert.ToHexString(field.Data.Span) : "nothing")));
        }));
        var differ = Enumerable.Range(0, all.Count).Where(index => Convert.ToHexString(Encoding.ASCII.GetBytes(looked[index])) != read[index]).ToArray();
        if (differ.Length > 0) throw new InvalidDataException($"{differ.Length} records say something else when looked at, first {all[differ[0]].FormKey}: {looked[differ[0]]}.");
        Console.WriteLine($"OPENNV_FIELD_LOOK_OWNED_PASS records={all.Count} look={fast.TotalSeconds:f1}s read={clock.Elapsed.TotalSeconds:f1}s");
    }

    private static string Said(Func<byte[]?> ask)
    {
        try { return ask() is { } found ? Convert.ToHexString(found) : "nothing"; } catch (FalloutPluginFormatException) { return "broken"; }
    }
    private static byte[] Packed(byte[] payload)
    {
        using var output = new MemoryStream();
        output.Write(BitConverter.GetBytes(payload.Length));
        using (var zlib = new ZLibStream(output, CompressionLevel.Optimal, true)) zlib.Write(payload);
        return output.ToArray();
    }
    private static byte[] Field(string signature, byte[] payload) => [.. Encoding.ASCII.GetBytes(signature), .. BitConverter.GetBytes(checked((ushort)payload.Length)), .. payload];
    private static byte[] Record(string signature, uint form, uint flags, params byte[][] fields)
    {
        byte[] payload = [.. fields.SelectMany(row => row)];
        var header = new byte[24];
        Encoding.ASCII.GetBytes(signature).CopyTo(header, 0);
        BinaryPrimitives.WriteInt32LittleEndian(header.AsSpan(4), payload.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(8), flags);
        BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(12), form);
        BinaryPrimitives.WriteUInt16LittleEndian(header.AsSpan(20), 15);
        return [.. header, .. payload];
    }
}
