using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutIdleCollection(FalloutFormKey Form, byte IdleFlags, float IdleTimer, IReadOnlyList<FalloutFormKey> Idles)
{
    internal bool RunInSequence => (IdleFlags & 1) != 0;
    internal bool DoOnce => (IdleFlags & 4) != 0;
    internal static FalloutIdleCollection ReadSource(FalloutPluginRecord record)
    {
        if (record.Signature == "IDLM") return Read(record);
        if (record.Signature != "PACK") throw new InvalidDataException("Idle collection source is neither PACK nor IDLM.");
        // Package and marker declarations have different required fields and
        // count extents. Preserve each format's existing decoder.
        var package = FalloutScriptPackage.Read(record);
        return new(package.Form, package.IdleFlags, package.IdleTimer, package.Idles);
    }

    internal static FalloutIdleCollection Read(FalloutPluginRecord record)
    {
        if (record.Signature != "IDLM") throw new InvalidDataException("Patrol idle source is not IDLM.");
        var rows = record.ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Field(string name, int size)
        {
            var found = rows.Where(row => row.Signature == name).ToArray();
            return found.Length == 1 && found[0].Data.Length == size ? found[0].Data : throw new InvalidDataException($"IDLM has invalid {name}.");
        }
        // A marker without a list has nothing to play; some are written with no idle fields at all.
        if (!rows.Any(row => row.Signature is "IDLC" or "IDLA")) return new(record.FormKey, 0, 0, []);
        var flags = rows.Any(row => row.Signature == "IDLF") ? Field("IDLF", 1).Span[0] : (byte)0;
        var count = Field("IDLC", rows.Any(row => row.Signature == "IDLC" && row.Data.Length == 4) ? 4 : 1).Span[0];
        var timer = rows.Any(row => row.Signature == "IDLT") ? BinaryPrimitives.ReadSingleLittleEndian(Field("IDLT", 4).Span) : 0;
        if ((flags & ~5) != 0)
        {
            FalloutPackageParts.Report(record.FormKey, $"idle marker flags 0x{flags & ~5:x2}");
            flags &= 5;
        }
        if (!float.IsFinite(timer) || timer < 0) throw new InvalidDataException("Idle marker timer is invalid.");
        var list = count == 0 && !rows.Any(row => row.Signature == "IDLA") ? ReadOnlyMemory<byte>.Empty : Field("IDLA", count * 4);
        return new(record.FormKey, flags, timer, Enumerable.Range(0, count).Select(index =>
            record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(list.Span[(index * 4)..]))).ToArray());
    }
}
