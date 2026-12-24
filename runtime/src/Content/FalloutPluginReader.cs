using System.Buffers;
using System.Buffers.Binary;
using System.Collections.ObjectModel;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace OpenNV.Runtime.Content;

internal sealed class FalloutPluginFormatException : IOException
{
    internal FalloutPluginFormatException(string message)
        : base(message)
    {
    }

    internal FalloutPluginFormatException(string message, Exception innerException)
        : base(message, innerException)
    {
    }
}

internal readonly record struct FalloutFormKey(string OwnerPlugin, uint ObjectId)
{
    internal const int ObjectIdBits = 24;
    internal const uint ObjectIdMask = (1u << ObjectIdBits) - 1u;

    public override string ToString() => $"{OwnerPlugin}:{ObjectId:x6}";
}

internal readonly record struct FalloutPluginGroup(byte[] Label, int Type)
{
    internal uint LabelAsUInt32 => BinaryPrimitives.ReadUInt32LittleEndian(Label);
}

internal readonly record struct FalloutPluginSubrecord(string Signature, ReadOnlyMemory<byte> Data);

internal sealed class FalloutPluginRecord
{
    internal const uint CompressedFlag = 0x0004_0000;
    internal const uint DeletedFlag = 0x0000_0020;
    private const int ZlibHeaderBytes = 2;
    private const int ZlibTrailerBytes = 4;
    private const int MinimumDeflateBlockBytes = 2;
    private const int MinimumZlibPayloadBytes = ZlibHeaderBytes + MinimumDeflateBlockBytes + ZlibTrailerBytes;
    private const int BitsPerByte = 8;
    private const int DeflateCompressionMethod = 8;
    private const int ZlibHeaderCheckDivisor = 31;
    private const int ZlibCompressionMethodMask = 0x0f;
    private const int ZlibCompressionInfoShift = 4;
    private const int MaximumDeflateWindowInfo = 7;
    private const int ZlibPresetDictionaryFlag = 0x20;
    private const int InflateCopyBufferBytes = 64 * 1024;

    private readonly FalloutPlugin _plugin;
    private readonly long _dataOffset;
    private readonly int _storedSize;

    internal FalloutPluginRecord(
        FalloutPlugin plugin,
        string signature,
        uint rawFormId,
        uint flags,
        ushort formVersion,
        long headerOffset,
        long dataOffset,
        int storedSize,
        IReadOnlyList<FalloutPluginGroup> groups)
    {
        _plugin = plugin;
        Signature = signature;
        RawFormId = rawFormId;
        Flags = flags;
        FormVersion = formVersion;
        HeaderOffset = headerOffset;
        _dataOffset = dataOffset;
        _storedSize = storedSize;
        Groups = groups;
    }

    internal FalloutPlugin Plugin => _plugin;
    internal string Signature { get; }
    internal uint RawFormId { get; }
    internal FalloutFormKey FormKey => _plugin.AdjustFormId(RawFormId);
    internal uint Flags { get; }
    internal ushort FormVersion { get; }
    internal bool IsCompressed => (Flags & CompressedFlag) != 0;
    internal bool IsDeleted => (Flags & DeletedFlag) != 0;
    internal long HeaderOffset { get; }
    internal IReadOnlyList<FalloutPluginGroup> Groups { get; }
    internal static Action<FalloutPluginRecord, ReadOnlyMemory<byte>>? ReadObserver { get; set; }
    /// <summary>The fields of a record that no file holds.</summary>
    internal byte[]? Made { get; init; }
    internal long DataOffset => _dataOffset;
    internal int StoredSize => _storedSize;
    internal byte[] ReadDataForObservation() => ReadDataCore();

    internal byte[] ReadData()
    {
        var data = ReadDataCore();
        ReadObserver?.Invoke(this, data);
        return data;
    }

    internal string ReadDataHash() => _plugin.ReadRecordDataHash(this);

    private byte[] ReadDataCore()
        => _plugin.ReadRecordData(this);

    internal byte[] ReadUncachedData()
    {
        if (Made is { } made) return made;
        var stored = _plugin.ReadAt(_dataOffset, _storedSize, $"{Signature} record data");
        if (!IsCompressed)
            return stored;
        if (stored.Length < sizeof(uint))
            throw Error("compressed record has no uncompressed-size prefix");

        var expectedSize = BinaryPrimitives.ReadUInt32LittleEndian(stored);
        if (expectedSize > int.MaxValue)
            throw Error($"declares unsupported uncompressed size {expectedSize}");
        var payload = stored.AsMemory(sizeof(uint));
        // An empty output is valid only with an actual framed DEFLATE stream.
        // ZLibStream can return empty for an absent/truncated input without an
        // exception, so admit the envelope before asking it to inflate.
        if (!HasSupportedZlibHeader(payload.Span))
            throw Error("has invalid zlib data: missing or unsupported compressed envelope");
        try
        {
            _ = FalloutDeflateExtent.ValidateZlibFrame(payload.Span, expectedSize);
        }
        catch (InvalidDataException extentError)
        {
            throw new FalloutPluginFormatException(
                $"{_plugin.Name} {Signature} {RawFormId:x8} has invalid DEFLATE extent at 0x{HeaderOffset:x}",
                extentError);
        }
        try
        {
            return Inflate(payload, expectedSize, zlibFramed: true);
        }
        catch (FalloutPluginFormatException)
        {
            throw;
        }
        catch (InvalidDataException)
        {
            try
            {
                return Inflate(payload[ZlibHeaderBytes..^ZlibTrailerBytes], expectedSize, zlibFramed: false);
            }
            catch (InvalidDataException deflateError)
            {
                throw new FalloutPluginFormatException(
                    $"{_plugin.Name} {Signature} {RawFormId:x8} has invalid deflate data at 0x{HeaderOffset:x}",
                    deflateError);
            }
        }
    }

    private byte[] Inflate(ReadOnlyMemory<byte> payload, uint expectedSize, bool zlibFramed)
    {
        using var input = new CompleteCompressedInput(payload.ToArray());
        using Stream inflater = zlibFramed
            ? new ZLibStream(input, CompressionMode.Decompress, leaveOpen: true)
            : new DeflateStream(input, CompressionMode.Decompress, leaveOpen: true);
        using var output = new MemoryStream((int)expectedSize);
        var copyBuffer = ArrayPool<byte>.Shared.Rent(InflateCopyBufferBytes);
        try
        {
            int count;
            while ((count = inflater.Read(copyBuffer.AsSpan())) > 0)
            {
                if (output.Length + count > expectedSize)
                    throw Error($"uncompressed size exceeds its declaration {expectedSize}");
                output.Write(copyBuffer.AsSpan(0, count));
            }
        }
        finally
        {
            ArrayPool<byte>.Shared.Return(copyBuffer);
        }
        if (input.Position != input.Length)
            throw Error("compressed payload contains trailing data");
        var result = output.ToArray();
        if (result.Length != expectedSize)
            throw Error($"uncompressed size mismatch: expected {expectedSize}, found {result.Length}");
        return result;
    }

    // The framework inflater also returns empty at input EOF before a final
    // DEFLATE block. A complete inflater stops requesting bytes itself; an
    // unfinished one must retain that refusal instead of manufacturing success.
    private sealed class CompleteCompressedInput(byte[] payload) : MemoryStream(payload, writable: false)
    {
        public override int Read(byte[] buffer, int offset, int count)
        {
            if (count > 0)
                RequireRemainingInput();
            return base.Read(buffer, offset, count);
        }

        public override int Read(Span<byte> buffer)
        {
            if (!buffer.IsEmpty)
                RequireRemainingInput();
            return base.Read(buffer);
        }

        public override int ReadByte()
        {
            RequireRemainingInput();
            return base.ReadByte();
        }

        private void RequireRemainingInput()
        {
            if (Position >= Length)
                throw new InvalidDataException("Compressed input ended before the inflater completed its final block.");
        }
    }

    private static bool HasSupportedZlibHeader(ReadOnlySpan<byte> payload)
    {
        if (payload.Length < MinimumZlibPayloadBytes)
            return false;
        var compressionMethod = payload[0] & ZlibCompressionMethodMask;
        var compressionInfo = payload[0] >> ZlibCompressionInfoShift;
        var headerCheck = (payload[0] << BitsPerByte) | payload[1];
        var presetDictionary = (payload[1] & ZlibPresetDictionaryFlag) != 0;
        return compressionMethod == DeflateCompressionMethod &&
            compressionInfo <= MaximumDeflateWindowInfo &&
            headerCheck % ZlibHeaderCheckDivisor == 0 &&
            !presetDictionary;
    }

    /// <summary>
    /// The first field of that name, or null. For looking through very many records for the few that matter: it looks straight into the file,
    /// keeps nothing and waits for nobody. What is packed is unpacked for it, and what is wrong in a record is told as by a full read.
    /// </summary>
    internal byte[]? Find(string signature) => Seek(signature, out var found) ? found :
        ReadSubrecords().Where(field => field.Signature == signature).Select(field => field.Data.ToArray()).FirstOrDefault();

    /// <summary>False when a look into the file shows that there is no field of that name; whoever reads the record in full anyway need not be told twice.</summary>
    internal bool MayHold(string signature) => !Seek(signature, out var found) || found is not null;

    private bool Seek(string signature, out byte[]? found)
    {
        found = null; if (ReadObserver is not null || Made is not null) return false;
        if (!IsCompressed) return _plugin.Look(_dataOffset, _storedSize, signature, out found);
        foreach (var field in ParseSubrecords(ReadUncachedData())) if (field.Signature == signature) { found = field.Data.ToArray(); break; }
        return true;
    }

    internal IEnumerable<FalloutPluginSubrecord> ReadSubrecords()
    {
        if (_plugin.KeptFields(this) is { } kept) return kept;
        return ReadObserver is null ? KeepSubrecords() : ParseSubrecords(ReadData());
    }

    private IEnumerable<FalloutPluginSubrecord> KeepSubrecords()
    {
        var fields = new List<FalloutPluginSubrecord>();
        foreach (var field in ParseSubrecords(_plugin.ReadShared(this))) { fields.Add(field); yield return field; }
        _plugin.KeepFields(this, [.. fields]);
    }

    private IEnumerable<FalloutPluginSubrecord> ParseSubrecords(byte[] data)
    {
        var offset = 0;
        uint? extendedSize = null;
        while (offset < data.Length)
        {
            if (data.Length - offset < FalloutPlugin.SubrecordHeaderSize)
                throw Error($"truncated subrecord header at payload offset 0x{offset:x}");
            var signature = FalloutPlugin.DecodeSubrecordSignature(
                data.AsSpan(offset, FalloutPlugin.SignatureSize),
                Signature,
                HeaderOffset + FalloutPlugin.RecordHeaderSize + offset);
            var declaredSize = BinaryPrimitives.ReadUInt16LittleEndian(
                data.AsSpan(offset + FalloutPlugin.SignatureSize, sizeof(ushort)));
            offset += FalloutPlugin.SubrecordHeaderSize;

            if (signature == FalloutPlugin.ExtendedSizeSignature)
            {
                if (declaredSize != sizeof(uint) || extendedSize.HasValue || data.Length - offset < sizeof(uint))
                    throw Error($"invalid XXXX marker at payload offset 0x{offset - FalloutPlugin.SubrecordHeaderSize:x}");
                extendedSize = BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(offset, sizeof(uint)));
                offset += sizeof(uint);
                continue;
            }

            var size = extendedSize ?? declaredSize;
            extendedSize = null;
            if (size > int.MaxValue || size > data.Length - offset)
                throw Error($"subrecord {signature} exceeds its record at payload offset 0x{offset:x}");
            yield return new FalloutPluginSubrecord(signature, data.AsMemory(offset, (int)size));
            offset += (int)size;
        }

        if (extendedSize.HasValue)
            throw Error("has a dangling XXXX marker");
    }

    private FalloutPluginFormatException Error(string detail) =>
        new($"{_plugin.Name} {Signature} {RawFormId:x8} {detail} (record 0x{HeaderOffset:x})");
}

internal sealed class FalloutPlugin : IDisposable
{
    private const int Windows1252CodePage = 1252;
    internal const int RecordHeaderSize = 24;
    internal const int SignatureSize = 4;
    internal const int SubrecordHeaderSize = 6;
    internal const string ExtendedSizeSignature = "XXXX";

    private const string GroupSignature = "GRUP";
    private const string HeaderSignature = "TES4";
    private const string MasterSignature = "MAST";
    private const int RecordSizeOffset = 4;
    private const int RecordFlagsOffset = 8;
    private const int RecordFormIdOffset = 12;
    private const int GroupLabelOffset = 8;
    private const int GroupTypeOffset = 12;
    private const int WeatherImageSpaceSamples = 6;
    private const int ImageSpaceModifierChannels = 21;
    private const int ImageSpaceModifierAddOffset = 0x40;
    private const int MaximumGroupDepth = 64;

    private readonly long _length;
    private readonly SafeFileHandle? _handle;
    internal const int RecordCacheBudgetBytes = 64 * 1024 * 1024;
    internal const int RecordCacheCapacity = 32768;
    private readonly object _recordDataGate = new();
    private readonly Dictionary<FalloutPluginRecord, LinkedListNode<(FalloutPluginRecord Record, byte[] Data)>> _recordData = [];
    private readonly Dictionary<FalloutPluginRecord, Lazy<byte[]>> _recordReads = [];
    private readonly Dictionary<FalloutPluginRecord, FalloutPluginSubrecord[]> _recordFields = [];
    private readonly LinkedList<(FalloutPluginRecord Record, byte[] Data)> _recordDataLru = [];
    private readonly Dictionary<FalloutPluginRecord, string> _recordDataHashes = [];
    private long _recordDataBytes, _recordDataDecodes;
    private ReadOnlyCollection<string> _masters;
    private ReadOnlyCollection<string> _namespaces;
    private ReadOnlyCollection<FalloutPluginRecord> _records;
    private IReadOnlyDictionary<uint, string> _injectedNamespaces =
        new ReadOnlyDictionary<uint, string>(new Dictionary<uint, string>());
    private bool _usesFallout3EsmSelfNamespaces;

    private FalloutPlugin(
        string path,
        string name,
        long length,
        IReadOnlyList<string> masters,
        IReadOnlyList<string> namespaces,
        IReadOnlyList<FalloutPluginRecord> records)
    {
        Path = path;
        Name = name;
        _length = length;
        _handle = File.OpenHandle(path, FileMode.Open, FileAccess.Read, FileShare.Read);
        _masters = new ReadOnlyCollection<string>(masters.ToArray());
        _namespaces = new ReadOnlyCollection<string>(namespaces.ToArray());
        _records = new ReadOnlyCollection<FalloutPluginRecord>(records.ToArray());
    }

    // A plugin that exists in memory alone. Its numbers are those of the whole load order, and FF is its own.
    private FalloutPlugin(string name, IReadOnlyList<string> loaded)
    {
        Path = ""; Name = name; _masters = new ReadOnlyCollection<string>(loaded.ToArray()); _namespaces = _masters; _records = new ReadOnlyCollection<FalloutPluginRecord>([]);
        _injectedNamespaces = new ReadOnlyDictionary<uint, string>(new Dictionary<uint, string> { [0xff] = name });
    }
    internal static FalloutPlugin InMemory(string name, IReadOnlyList<string> loaded) => new(name, loaded);

    internal string Path { get; }
    internal string Name { get; }
    internal IReadOnlyList<string> Masters => _masters;
    internal IReadOnlyList<string> Namespaces => _namespaces;
    internal IReadOnlyList<FalloutPluginRecord> Records => _records;

    /// <summary>The version that a file's header states for the program it was made with.</summary>
    internal static float ReadVersion(string path)
    {
        using var stream = File.OpenRead(path); Span<byte> start = stackalloc byte[RecordHeaderSize + 10]; stream.ReadExactly(start);
        return start[..SignatureSize].SequenceEqual("TES4"u8) && start[RecordHeaderSize..][..SignatureSize].SequenceEqual("HEDR"u8)
            ? BinaryPrimitives.ReadSingleLittleEndian(start[(RecordHeaderSize + 6)..]) : throw new FalloutPluginFormatException($"Plugin header states no version: {path}");
    }

    internal static bool ReadMasterFlag(string path)
    {
        using var stream = File.OpenRead(path);
        Span<byte> header = stackalloc byte[RecordHeaderSize];
        stream.ReadExactly(header);
        if (!header[..SignatureSize].SequenceEqual("TES4"u8))
            throw new FalloutPluginFormatException($"Plugin must begin with TES4: {path}");
        return (BinaryPrimitives.ReadUInt32LittleEndian(header[RecordFlagsOffset..]) & 1) != 0;
    }

    internal static IReadOnlyList<string> ReadMasterNames(string path)
    {
        var fullPath = System.IO.Path.GetFullPath(path);
        using var stream = File.OpenRead(fullPath);
        Span<byte> bytes = stackalloc byte[RecordHeaderSize];
        stream.ReadExactly(bytes);
        if (!bytes[..SignatureSize].SequenceEqual("TES4"u8))
            throw new FalloutPluginFormatException($"Plugin must begin with TES4: {fullPath}");
        var size = BinaryPrimitives.ReadUInt32LittleEndian(bytes[RecordSizeOffset..]);
        var flags = BinaryPrimitives.ReadUInt32LittleEndian(bytes[RecordFlagsOffset..]);
        if (size > int.MaxValue || size > stream.Length - RecordHeaderSize ||
            (flags & FalloutPluginRecord.CompressedFlag) != 0)
            throw new FalloutPluginFormatException($"Plugin TES4 header extent or compression is invalid: {fullPath}");
        using var plugin = new FalloutPlugin(fullPath, System.IO.Path.GetFileName(fullPath), stream.Length, [], [], []);
        var header = new FalloutPluginRecord(plugin, "TES4", 0, flags, 0, 0, RecordHeaderSize, (int)size, []);
        var names = header.ReadSubrecords().Where(field => field.Signature == MasterSignature)
            .Select(field => DecodeZeroTerminated(field.Data.Span, "plugin master")).ToArray();
        if (names.Distinct(StringComparer.OrdinalIgnoreCase).Count() != names.Length ||
            names.Any(name => string.IsNullOrWhiteSpace(name) || name.Contains('/') || name.Contains('\\') ||
                name.Contains(':') || name is "." or ".." || name.Equals(plugin.Name, StringComparison.OrdinalIgnoreCase)))
            throw new FalloutPluginFormatException($"Plugin master names are invalid or duplicated: {fullPath}");
        return names;
    }

    internal static FalloutPlugin Open(string path, string? canonicalName = null)
    {
        var fullPath = System.IO.Path.GetFullPath(path);
        var info = new FileInfo(fullPath);
        if (!info.Exists)
            throw new FileNotFoundException("Fallout plugin does not exist.", fullPath);
        if (info.Length < RecordHeaderSize)
            throw new FalloutPluginFormatException($"Plugin is too small to contain a record: {fullPath}");
        var name = canonicalName ?? info.Name;
        if (string.IsNullOrWhiteSpace(name) || name.IndexOfAny(System.IO.Path.GetInvalidFileNameChars()) >= 0)
            throw new FalloutPluginFormatException($"Invalid canonical plugin name: {name}");

        var records = new List<FalloutPluginRecord>();
        var provisional = new FalloutPlugin(
            fullPath,
            name,
            info.Length,
            Array.Empty<string>(),
            new[] { name },
            records);
        try
        {
            using var stream = new FileStream(fullPath, FileMode.Open, FileAccess.Read, FileShare.Read);
            ScanRegion(provisional, stream, info.Length, Array.Empty<FalloutPluginGroup>(), records, 0);
        }
        catch
        {
            provisional.Dispose();
            throw;
        }

        try
        {
            var headers = records.Where(record => record.Signature == HeaderSignature).ToArray();
            if (headers.Length != 1 || records.Count == 0 || !ReferenceEquals(records[0], headers[0]))
                throw new FalloutPluginFormatException(
                    $"Plugin must begin with exactly one TES4 record: {fullPath}");
            var masters = headers[0].ReadSubrecords()
                .Where(subrecord => subrecord.Signature == MasterSignature)
                .Select(subrecord => DecodeZeroTerminated(subrecord.Data.Span, $"master name in {name}"))
                .ToArray();
            if (masters.Any(string.IsNullOrWhiteSpace) ||
                masters.Distinct(StringComparer.OrdinalIgnoreCase).Count() != masters.Length ||
                masters.Any(master => master.Equals(name, StringComparison.OrdinalIgnoreCase)))
                throw new FalloutPluginFormatException($"{name} declares invalid or duplicate masters.");

            provisional._masters = new ReadOnlyCollection<string>(masters);
            provisional._namespaces = new ReadOnlyCollection<string>(masters.Append(name).ToArray());
            provisional._records = new ReadOnlyCollection<FalloutPluginRecord>(records.ToArray());
            return provisional;
        }
        catch
        {
            provisional.Dispose();
            throw;
        }
    }

    internal void SetLoadOrderContext(
        IReadOnlyList<string> masters,
        int loadOrderIndex,
        IReadOnlyList<string> orderedPluginNames)
    {
        if (masters.Count != _masters.Count)
            throw new FalloutPluginFormatException($"Canonical master count differs for {Name}.");
        if (loadOrderIndex < 0 || loadOrderIndex >= orderedPluginNames.Count ||
            !orderedPluginNames[loadOrderIndex].Equals(Name, StringComparison.OrdinalIgnoreCase))
            throw new FalloutPluginFormatException($"Load-order context differs for {Name}.");
        _masters = new ReadOnlyCollection<string>(masters.ToArray());
        _namespaces = new ReadOnlyCollection<string>(masters.Append(Name).ToArray());
        var injected = new Dictionary<uint, string>();
        for (var index = _namespaces.Count; index < loadOrderIndex; index++)
            injected.Add((uint)index, orderedPluginNames[index]);
        _usesFallout3EsmSelfNamespaces =
            System.IO.Path.GetExtension(Path).Equals(".esm", StringComparison.OrdinalIgnoreCase) &&
            (Name.Equals("Fallout3.esm", StringComparison.OrdinalIgnoreCase) ||
             masters.Count == 1 && masters[0].Equals("Fallout3.esm", StringComparison.OrdinalIgnoreCase));
        _injectedNamespaces = new ReadOnlyDictionary<uint, string>(injected);
    }

    internal FalloutFormKey AdjustFormId(uint rawFormId)
    {
        var localIndex = rawFormId >> FalloutFormKey.ObjectIdBits;
        var objectId = rawFormId & FalloutFormKey.ObjectIdMask;
        if (localIndex < _namespaces.Count)
            return new FalloutFormKey(_namespaces[(int)localIndex], objectId);
        // The standalone Fallout 3 GOTY ESM corpus has six sparse records whose
        // stored namespace exceeds MAST+self. Treating those indices as later
        // plugins produces record-type collisions; retail treats them as records
        // of the current Fallout 3 ESM. Keep this gate exact to Fallout3.esm and
        // its one-master official ESMs, and retain the reserved-object rejection.
        if (objectId >= 0x800 && _usesFallout3EsmSelfNamespaces)
            return new FalloutFormKey(Name, objectId);
        if (objectId >= 0x800 && _injectedNamespaces.TryGetValue(localIndex, out var injectedOwner))
            return new FalloutFormKey(injectedOwner, objectId);
        throw new FalloutPluginFormatException(
            $"{Name} form {rawFormId:x8} uses undeclared local namespace {localIndex}; " +
            $"declared namespace count is {_namespaces.Count}, and no safe configured injection target exists.");
    }

    internal FalloutFormKey? AdjustOptionalFormId(uint rawFormId) =>
        rawFormId == 0 ? null : AdjustFormId(rawFormId);

    internal byte[] ReadAt(long offset, int size, string description)
    {
        EnsureUnchanged();
        if (offset < 0 || size < 0 || offset > _length - size)
            throw new FalloutPluginFormatException($"{Name} {description} lies outside the plugin.");
        var result = new byte[size];
        var read = 0;
        while (read < result.Length)
        {
            var count = RandomAccess.Read(_handle ?? throw new InvalidOperationException($"{Name} has no file."), result.AsSpan(read), offset + read);
            if (count == 0)
                throw new FalloutPluginFormatException($"Truncated {description} in {Name}.");
            read += count;
        }
        return result;
    }

    private System.IO.MemoryMappedFiles.MemoryMappedFile? _map; private System.IO.MemoryMappedFiles.MemoryMappedViewAccessor? _view;

    /// <summary>Whether the fields that lie there could be read through; if so, a copy of the first one of that name, or null.</summary>
    internal bool Look(long at, int size, string signature, out byte[]? found)
    {
        found = null; if (_handle is null || at < 0 || size < 0 || at > _length - size || signature.Length != SignatureSize) return false;
        if (Volatile.Read(ref _view) is not { } view)
            lock (_recordDataGate)
            {
                ObjectDisposedException.ThrowIf(_handle.IsClosed, this); EnsureUnchanged();
                if (_view is null)
                {
                    _map = System.IO.MemoryMappedFiles.MemoryMappedFile.CreateFromFile(_handle, null, 0, System.IO.MemoryMappedFiles.MemoryMappedFileAccess.Read, HandleInheritability.None, true);
                    Volatile.Write(ref _view, _map.CreateViewAccessor(0, 0, System.IO.MemoryMappedFiles.MemoryMappedFileAccess.Read));
                }
                view = _view!;
            }
        var lent = System.Buffers.ArrayPool<byte>.Shared.Rent(Math.Max(1, size));
        try
        {
            view.SafeMemoryMappedViewHandle.ReadSpan((ulong)(view.PointerOffset + at), lent.AsSpan(0, size));
            ReadOnlySpan<byte> data = lent.AsSpan(0, size); var offset = 0; uint? extended = null;
            Span<byte> name = stackalloc byte[SignatureSize]; for (var index = 0; index < SignatureSize; index++) name[index] = (byte)signature[index];
            while (offset < size)
            {
                if (size - offset < SubrecordHeaderSize) return false;
                var here = data.Slice(offset, SignatureSize); var declared = BinaryPrimitives.ReadUInt16LittleEndian(data[(offset + SignatureSize)..]); offset += SubrecordHeaderSize;
                if (here.SequenceEqual("XXXX"u8))
                {
                    if (declared != sizeof(uint) || extended.HasValue || size - offset < sizeof(uint)) return false;
                    extended = BinaryPrimitives.ReadUInt32LittleEndian(data[offset..]); offset += sizeof(uint); continue;
                }
                var length = extended ?? declared; extended = null; if (length > size - offset) return false;
                if (here.SequenceEqual(name)) { found = data.Slice(offset, (int)length).ToArray(); return true; }
                offset += (int)length;
            }
            return !extended.HasValue;
        }
        finally { System.Buffers.ArrayPool<byte>.Shared.Return(lent); }
    }

    internal (int Entries, long Bytes, long Decodes) RecordCacheState
    {
        get { lock (_recordDataGate) return (_recordData.Count, _recordDataBytes, _recordDataDecodes); }
    }

    internal byte[] ReadRecordData(FalloutPluginRecord record)
    {
        // Returned payloads and observer inputs remain independently mutable.
        return ReadShared(record).ToArray();
    }

    internal string ReadRecordDataHash(FalloutPluginRecord record)
    {
        byte[] observed;
        Action<FalloutPluginRecord, ReadOnlyMemory<byte>>? observer;
        var data = ReadShared(record);
        observer = FalloutPluginRecord.ReadObserver;
        if (observer is null)
        {
            lock (_recordDataGate) if (_recordDataHashes.TryGetValue(record, out var known)) return known;
            var hash = Convert.ToHexString(SHA256.HashData(data));
            lock (_recordDataGate)
            {
                if (_recordDataHashes.TryGetValue(record, out var known)) return known;
                if (_recordData.ContainsKey(record)) _recordDataHashes.Add(record, hash);
            }
            return hash;
        }
        // Observers can intentionally mutate their private input or throw.
        // Preserve both effects without contaminating the canonical digest.
        observed = data.ToArray();
        observer(record, observed);
        return Convert.ToHexString(SHA256.HashData(observed));
    }

    /// <summary>
    /// The fields of a record, read apart once for as long as the record is kept. Null when it has to be read apart in the open: it is
    /// watched, or something in it is wrong.
    /// </summary>
    internal FalloutPluginSubrecord[]? KeptFields(FalloutPluginRecord record)
    {
        if (FalloutPluginRecord.ReadObserver is not null) return null;
        lock (_recordDataGate)
            if (_recordFields.TryGetValue(record, out var known) && _recordData.TryGetValue(record, out var kept)) { Touch(kept); return known; }
        return null;
    }

    internal void KeepFields(FalloutPluginRecord record, FalloutPluginSubrecord[] fields)
    {
        lock (_recordDataGate) if (_recordData.ContainsKey(record)) _recordFields[record] = fields;
    }

    private void Touch(LinkedListNode<(FalloutPluginRecord Record, byte[] Data)> kept)
    {
        if (kept.Next is null) return;
        _recordDataLru.Remove(kept); _recordDataLru.AddLast(kept);
    }

    /// <summary>
    /// What a record holds, shared by everyone who reads it: never change it. The file is read and unpacked outside the lock, so that one
    /// thread reading through a whole world never makes the others wait; two who want the same record share one read.
    /// </summary>
    internal byte[] ReadShared(FalloutPluginRecord record)
    {
        Lazy<byte[]> read;
        lock (_recordDataGate)
        {
            if (_recordData.TryGetValue(record, out var cached)) { Touch(cached); return cached.Value.Data; }
            if (!_recordReads.TryGetValue(record, out read!)) _recordReads.Add(record, read = new(record.ReadUncachedData));
        }
        byte[] data;
        try { data = read.Value; }
        catch
        {
            lock (_recordDataGate) if (_recordReads.GetValueOrDefault(record) == read) { _recordReads.Remove(record); _recordDataDecodes++; }
            throw;
        }
        lock (_recordDataGate)
        {
            if (_recordReads.GetValueOrDefault(record) != read) return data;
            _recordReads.Remove(record); _recordDataDecodes++;
            if (data.Length > RecordCacheBudgetBytes || _handle?.IsClosed == true) return data;
            while ((_recordDataBytes + data.Length > RecordCacheBudgetBytes || _recordData.Count >= RecordCacheCapacity) && _recordDataLru.First is { } oldest)
            {
                _recordData.Remove(oldest.Value.Record); _recordDataHashes.Remove(oldest.Value.Record); _recordFields.Remove(oldest.Value.Record);
                _recordDataBytes -= oldest.Value.Data.Length;
                _recordDataLru.RemoveFirst();
            }
            _recordData.Add(record, _recordDataLru.AddLast((record, data)));
            _recordDataBytes += data.Length;
        }
        return data;
    }

    public void Dispose()
    {
        lock (_recordDataGate)
        {
            _recordData.Clear();
            _recordDataHashes.Clear(); _recordFields.Clear(); _recordReads.Clear();
            _recordDataLru.Clear();
            _recordDataBytes = 0;
            _view?.Dispose(); _map?.Dispose(); _handle?.Dispose();
        }
    }

    internal void ValidateReadSource()
    {
        EnsureUnchanged();
    }

    private void EnsureUnchanged()
    {
        if (_handle is not null && RandomAccess.GetLength(_handle) != _length)
            throw new FalloutPluginFormatException($"Plugin changed after indexing: {Path}");
    }

    private static void ScanRegion(
        FalloutPlugin plugin,
        FileStream stream,
        long end,
        IReadOnlyList<FalloutPluginGroup> groups,
        List<FalloutPluginRecord> records,
        int depth)
    {
        var headerBuffer = new byte[RecordHeaderSize];
        // The records of a group lie in the same groups: they share one list of them.
        var within = new ReadOnlyCollection<FalloutPluginGroup>([.. groups]);
        while (stream.Position < end)
        {
            var offset = stream.Position;
            if (end - offset < RecordHeaderSize)
                throw new FalloutPluginFormatException($"Trailing bytes in {plugin.Name} at 0x{offset:x}.");
            var header = headerBuffer.AsSpan();
            ReadExactly(stream, header, "record header");
            var signature = DecodeSignature(header[..SignatureSize], offset);
            var size = BinaryPrimitives.ReadUInt32LittleEndian(header[RecordSizeOffset..]);

            if (signature == GroupSignature)
            {
                if (size < RecordHeaderSize)
                    throw new FalloutPluginFormatException($"Invalid GRUP size {size} in {plugin.Name} at 0x{offset:x}.");
                if (depth >= MaximumGroupDepth)
                    throw new FalloutPluginFormatException(
                        $"GRUP nesting exceeds {MaximumGroupDepth} in {plugin.Name} at 0x{offset:x}.");
                var groupEnd = checked(offset + size);
                if (groupEnd > end)
                    throw new FalloutPluginFormatException($"GRUP exceeds its parent in {plugin.Name} at 0x{offset:x}.");
                var label = header.Slice(GroupLabelOffset, sizeof(uint)).ToArray();
                var type = BinaryPrimitives.ReadInt32LittleEndian(header[GroupTypeOffset..]);
                var childGroups = new FalloutPluginGroup[groups.Count + 1];
                for (var index = 0; index < groups.Count; index++)
                    childGroups[index] = groups[index];
                childGroups[^1] = new FalloutPluginGroup(label, type);
                ScanRegion(plugin, stream, groupEnd, childGroups, records, depth + 1);
                if (stream.Position != groupEnd)
                    throw new FalloutPluginFormatException($"GRUP ended at the wrong offset in {plugin.Name}: 0x{offset:x}.");
                continue;
            }

            if (size > int.MaxValue)
                throw new FalloutPluginFormatException($"{signature} is too large in {plugin.Name} at 0x{offset:x}.");
            var dataOffset = stream.Position;
            var dataEnd = checked(dataOffset + size);
            if (dataEnd > end)
                throw new FalloutPluginFormatException($"{signature} exceeds its parent in {plugin.Name} at 0x{offset:x}.");
            records.Add(new FalloutPluginRecord(
                plugin,
                signature,
                BinaryPrimitives.ReadUInt32LittleEndian(header[RecordFormIdOffset..]),
                BinaryPrimitives.ReadUInt32LittleEndian(header[RecordFlagsOffset..]),
                BinaryPrimitives.ReadUInt16LittleEndian(header[20..]),
                offset,
                dataOffset,
                (int)size,
                within));
            stream.Position = dataEnd;
        }
        if (stream.Position != end)
            throw new FalloutPluginFormatException(
                $"Container overrun in {plugin.Name}: expected 0x{end:x}, found 0x{stream.Position:x}.");
    }

    internal static string DecodeSubrecordSignature(ReadOnlySpan<byte> bytes, string recordSignature, long offset)
    {
        if (bytes.Length == SignatureSize && bytes[1] == (byte)'I' && bytes[2] == (byte)'A' && bytes[3] == (byte)'D')
        {
            var channel = bytes[0];
            var valid = recordSignature == "WTHR" && channel < WeatherImageSpaceSamples ||
                recordSignature == "IMAD" &&
                (channel < ImageSpaceModifierChannels ||
                 channel >= ImageSpaceModifierAddOffset &&
                 channel < ImageSpaceModifierAddOffset + ImageSpaceModifierChannels);
            if (valid)
                return $"{channel}IAD";
            if (recordSignature is "WTHR" or "IMAD")
                throw new FalloutPluginFormatException(
                    $"Invalid binary IAD channel {channel} in {recordSignature} at 0x{offset:x}.");
        }
        return DecodeSignature(bytes, offset);
    }

    // A game holds millions of fields and a few hundred kinds of them: each name is kept once.
    private static readonly System.Collections.Concurrent.ConcurrentDictionary<uint, string> KnownSignatures = new();

    private static string DecodeSignature(ReadOnlySpan<byte> bytes, long offset)
    {
        if (bytes.Length == SignatureSize && KnownSignatures.TryGetValue(BinaryPrimitives.ReadUInt32LittleEndian(bytes), out var known)) return known;
        if (bytes.Length != SignatureSize || !HasValidSignatureCharacters(bytes))
            throw new FalloutPluginFormatException($"Invalid record signature at 0x{offset:x}.");
        return KnownSignatures.GetOrAdd(BinaryPrimitives.ReadUInt32LittleEndian(bytes), Encoding.ASCII.GetString(bytes));
    }

    private static bool HasValidSignatureCharacters(ReadOnlySpan<byte> bytes)
    {
        foreach (var value in bytes)
        {
            if (!((value >= (byte)'A' && value <= (byte)'Z') ||
                  (value >= (byte)'0' && value <= (byte)'9') || value == (byte)'_'))
                return false;
        }
        return true;
    }

    internal static string DecodeZeroTerminated(ReadOnlySpan<byte> bytes, string description)
    {
        var terminator = bytes.IndexOf((byte)0);
        var value = terminator >= 0 ? bytes[..terminator] : bytes;
        try
        {
            Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
            return Encoding.GetEncoding(Windows1252CodePage, EncoderFallback.ExceptionFallback, DecoderFallback.ExceptionFallback) // AllowSystemFallback: strict decoding API names.
                .GetString(value);
        }
        catch (DecoderFallbackException error) // AllowSystemFallback: strict decoding exception API name.
        {
            throw new FalloutPluginFormatException($"Invalid Windows-1252 {description}.", error);
        }
    }

    private static void ReadExactly(Stream stream, Span<byte> destination, string description)
    {
        try
        {
            stream.ReadExactly(destination);
        }
        catch (EndOfStreamException error)
        {
            throw new FalloutPluginFormatException($"Truncated {description}.", error);
        }
    }
}
