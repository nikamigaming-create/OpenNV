using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Text;

namespace OpenNV.Runtime.Content;

// Some script commands change what a record of the game says: which effect a weapon carries, what a thing is called. The files are
// never touched. The changed record stands in for the one in the files until the program ends, and the scripts say it again next time.
internal sealed partial class FalloutPluginStack
{
    private readonly ConcurrentDictionary<FalloutFormKey, FalloutPluginRecord> _changed = [];
    /// <summary>Goes up with every change, for whoever keeps something that was read from a record.</summary>
    internal long ChangeRevision { get; private set; }

    private FalloutPluginRecord AsChanged(FalloutFormKey key, FalloutPluginRecord winner) => ChangeRevision == 0 ? winner : _changed.GetValueOrDefault(key, winner);

    /// <summary>Sets one field of a record, takes it away where there is no data, or puts it in where the record has none.</summary>
    internal void ChangeField(FalloutFormKey key, string signature, byte[]? data)
    {
        if (signature.Length != 4 || data is { Length: > ushort.MaxValue }) throw new InvalidDataException("A changed field has no valid name or length.");
        var record = GetEffective(key);
        if (IsPlaced(key)) throw new NotSupportedException("What was put into the world in play has no record to change.");
        using var made = new MemoryStream();
        var written = data is null;
        foreach (var field in record.ReadSubrecords())
        {
            if (field.Signature == signature)
            {
                if (!written) Write(signature, data);
                written = true;
                continue;
            }
            Write(field.Signature, field.Data.Span);
            // Behind the name, where every kind of record may have it.
            if (!written && field.Signature == "EDID" && !record.ReadSubrecords().Any(other => other.Signature == signature))
            {
                Write(signature, data);
                written = true;
            }
        }
        if (!written) Write(signature, data);
        var bytes = made.ToArray();
        _changed[key] = new(record.Plugin, record.Signature, record.RawFormId, record.Flags & ~FalloutPluginRecord.CompressedFlag, record.FormVersion, record.HeaderOffset,
            record.DataOffset, bytes.Length, record.Groups)
        { Made = bytes };
        ++ChangeRevision;

        void Write(string name, ReadOnlySpan<byte> value)
        {
            Span<byte> length = stackalloc byte[4];
            // A field too long for its own length has the length in a field before it.
            if (value.Length > ushort.MaxValue)
            {
                made.Write("XXXX\x04\0"u8);
                BinaryPrimitives.WriteInt32LittleEndian(length, value.Length);
                made.Write(length);
            }
            made.Write(Encoding.ASCII.GetBytes(name));
            BinaryPrimitives.WriteUInt16LittleEndian(length, value.Length > ushort.MaxValue ? (ushort)0 : (ushort)value.Length);
            made.Write(length[..2]);
            made.Write(value);
        }
    }

    /// <summary>The number by which a record's own file knows a form, where it knows it at all.</summary>
    internal uint OwnFormId(FalloutFormKey key, FalloutFormKey form)
    {
        var plugin = GetEffective(key).Plugin;
        for (var index = 0u; index < plugin.Namespaces.Count; index++)
            if (plugin.AdjustFormId(index << FalloutFormKey.ObjectIdBits | form.ObjectId) == form) return index << FalloutFormKey.ObjectIdBits | form.ObjectId;
        throw new NotSupportedException($"The file that {key} comes from does not know {form}.");
    }
}
