using System.Collections.ObjectModel;
using System.Diagnostics;
using System.Security.Cryptography;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutPluginSource(
    string Name,
    string AbsolutePath,
    long? RegisteredBytes = null,
    long? RegisteredMtimeUnixMilliseconds = null,
    string? RegisteredSha256 = null)
{
    // In-process source ownership is not persisted with file provenance.
    internal RuntimeLiveContentSource? OwnedSource { get; init; }
}

internal sealed class FalloutFormKeyComparer : IEqualityComparer<FalloutFormKey>
{
    internal static FalloutFormKeyComparer Instance { get; } = new();

    public bool Equals(FalloutFormKey left, FalloutFormKey right) =>
        left.ObjectId == right.ObjectId &&
        left.OwnerPlugin.Equals(right.OwnerPlugin, StringComparison.OrdinalIgnoreCase);

    public int GetHashCode(FalloutFormKey value) =>
        HashCode.Combine(StringComparer.OrdinalIgnoreCase.GetHashCode(value.OwnerPlugin), value.ObjectId);
}

internal readonly record struct FalloutPluginStackLoadMetrics(
    TimeSpan PluginHeaderScan,
    TimeSpan WinnerConstruction);

internal sealed class FalloutPluginContext
{
    private string? _sha256;

    internal FalloutPluginContext(
        FalloutPlugin plugin,
        int loadOrderIndex,
        long bytes,
        long mtimeUnixMilliseconds,
        string? registeredSha256)
    {
        Plugin = plugin;
        LoadOrderIndex = loadOrderIndex;
        Bytes = bytes;
        MtimeUnixMilliseconds = mtimeUnixMilliseconds;
        _sha256 = registeredSha256?.ToLowerInvariant();
    }

    internal FalloutPlugin Plugin { get; }
    internal int LoadOrderIndex { get; }
    internal long Bytes { get; }
    internal long MtimeUnixMilliseconds { get; }

    // Deliberately lazy: launcher manifests already bind and validate byte/mtime
    // provenance, so normal startup does not rehash every large plugin.
    internal string Sha256 => _sha256 ??= HashFile(Plugin.Path);

    private static string HashFile(string path)
    {
        using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
        return Convert.ToHexString(SHA256.HashData(stream)).ToLowerInvariant();
    }
}

// Implementations contain immutable winning declarations, never gameplay clocks
// or native presentation resources. The reader need not depend on those owners.
internal interface IFalloutSourceIndex { }

internal sealed partial class FalloutPluginStack : IDisposable
{
    private const int MaximumPluginCount = 256;
    private const int Sha256HexCharacterCount = SHA256.HashSizeInBytes * 2;

    private readonly ReadOnlyCollection<FalloutPluginContext> _plugins;
    private readonly IReadOnlyDictionary<FalloutFormKey, FalloutPluginRecord> _winners;
    private readonly IReadOnlyDictionary<string, int> _loadOrderIndices;
    private readonly IReadOnlyDictionary<string, IReadOnlyList<FalloutFormKey>> _winnerKeysBySignature;
    private readonly object _signatureIndexLock = new();
    private readonly Dictionary<string, IReadOnlyList<FalloutPluginRecord>> _effectiveBySignature =
        new(StringComparer.Ordinal);
    private readonly Dictionary<string, IReadOnlyList<FalloutPluginRecord>> _registrationBySignature =
        new(StringComparer.Ordinal);
    private readonly int _effectiveRecordCount;
    private readonly object _sourceIndexGate = new();
    private readonly Dictionary<(Type Kind, FalloutFormKey? Scope), IFalloutSourceIndex> _sourceIndexes = [];
    private long? _embeddedQuestScripts;
    private FalloutSoundVoices? _soundVoices;
    internal FalloutSoundVoices SoundVoices => _soundVoices ??= new(this);
    internal FalloutSoundPaths SoundPaths { get; }
    private readonly object _cellIndexLock = new();
    private readonly Dictionary<string, Dictionary<FalloutFormKey, IReadOnlyList<FalloutPluginRecord>>>
        _cellChildrenBySignatureAndCell = new(StringComparer.Ordinal);

    private FalloutPluginStack(
        IReadOnlyList<FalloutPluginContext> plugins,
        IDictionary<FalloutFormKey, FalloutPluginRecord> winners,
        IDictionary<string, int> loadOrderIndices,
        RuntimeLiveContentSource? ownedSource, FalloutInstallationSettings? installationSettings)
    {
        _plugins = new ReadOnlyCollection<FalloutPluginContext>(plugins.ToArray());
        OwnedSource = ownedSource;
        _winners = new ReadOnlyDictionary<FalloutFormKey, FalloutPluginRecord>(
            new Dictionary<FalloutFormKey, FalloutPluginRecord>(winners, FalloutFormKeyComparer.Instance));
        _loadOrderIndices = new ReadOnlyDictionary<string, int>(
            new Dictionary<string, int>(loadOrderIndices, StringComparer.OrdinalIgnoreCase));
        _winnerKeysBySignature = new ReadOnlyDictionary<string, IReadOnlyList<FalloutFormKey>>(
            _winners
                .Where(pair => !pair.Value.IsDeleted)
                .GroupBy(pair => pair.Value.Signature, StringComparer.Ordinal)
                .ToDictionary(
                    group => group.Key,
                    group => (IReadOnlyList<FalloutFormKey>)group.Select(pair => pair.Key).ToArray(),
                    StringComparer.Ordinal));
        _effectiveRecordCount = _winnerKeysBySignature.Values.Sum(keys => keys.Count);
        PerkParameters = new(this);
        QuestObjects = new(this);
        NumericSettings = new(this, ownedSource);
        Difficulty = new(this);
        _iniSettings = new(() => (installationSettings ?? (ownedSource is { } content
            ? FalloutInstallationSettings.Read(content)
            : throw new NotSupportedException("Numeric INI settings have no bound owned source."))).NumericIni);
        SoundPaths = new(this);
    }

    internal IReadOnlyList<FalloutPluginContext> Plugins => _plugins;
    internal RuntimeLiveContentSource? OwnedSource { get; }
    // TTW mounts both games' records, but its executable and base master
    // still select the New Vegas rules.
    internal bool IsStandaloneFallout3 => OwnedSource is { } source
        ? source.Game == RuntimeLiveContentSource.Fallout3Game
        : Plugins[0].Plugin.Name.Equals("Fallout3.esm", StringComparison.OrdinalIgnoreCase);
    internal bool IsPluginLoaded(string name) => _loadOrderIndices.ContainsKey(name);
    internal int WinnerRecordCount => _winners.Count;
    internal int EffectiveRecordCount => _effectiveRecordCount;
    internal FalloutPerkParameters PerkParameters { get; }
    internal FalloutQuestObjectFlags QuestObjects { get; }
    internal FalloutNumericGameSettings NumericSettings { get; }
    internal Gameplay.State.FalloutDifficulty Difficulty { get; }
    private readonly Lazy<FalloutNumericIniSettings> _iniSettings;
    internal FalloutNumericIniSettings IniSettings => _iniSettings.Value;

    internal static FalloutPluginStack Load(string dataRoot, IReadOnlyList<string> configuredNames)
    {
        var root = Path.GetFullPath(dataRoot);
        if (!Directory.Exists(root))
            throw new DirectoryNotFoundException($"Plugin Data root does not exist: {root}");
        var sources = configuredNames
            .Select(name => new FalloutPluginSource(name, FindExactlyOneCaseInsensitiveFile(root, name)))
            .ToArray();
        return Load(sources);
    }

    internal static FalloutPluginStack Load(IReadOnlyList<FalloutPluginSource> sources)
        => Load(sources, out _);

    internal static FalloutPluginStack Load(
        IReadOnlyList<FalloutPluginSource> sources,
        out FalloutPluginStackLoadMetrics metrics)
        => Load(sources, loadAllSignatureIndexesForAudit: false, out metrics);

    internal static FalloutPluginStack Load(
        IReadOnlyList<FalloutPluginSource> sources,
        bool loadAllSignatureIndexesForAudit,
        out FalloutPluginStackLoadMetrics metrics, FalloutInstallationSettings? installationSettings = null)
    {
        ArgumentNullException.ThrowIfNull(sources);
        return sources.Count != 0 && sources[0].OwnedSource is { } owner && installationSettings is null
            ? LoadOwnedSession(sources, owner, loadAllSignatureIndexesForAudit, out metrics)
            : LoadCore(sources, loadAllSignatureIndexesForAudit, out metrics, installationSettings);
    }

    private static FalloutPluginStack LoadCore(IReadOnlyList<FalloutPluginSource> sources,
        bool loadAllSignatureIndexesForAudit, out FalloutPluginStackLoadMetrics metrics,
        FalloutInstallationSettings? installationSettings = null)
    {
        ArgumentNullException.ThrowIfNull(sources);
        if (sources.Count == 0)
            throw new FalloutPluginFormatException("Plugin load order is empty.");
        if (sources.Count > MaximumPluginCount)
            throw new FalloutPluginFormatException("Plugin load order exceeds the 8-bit FormID namespace.");
        if (sources.Any(source => string.IsNullOrWhiteSpace(source.Name)) ||
            sources.Select(source => source.Name).Distinct(StringComparer.OrdinalIgnoreCase).Count() != sources.Count)
            throw new FalloutPluginFormatException("Plugin load order contains an invalid or duplicate name.");
        var ownedSource = sources[0].OwnedSource;
        if (ownedSource is not null && installationSettings is not null)
            throw new FalloutPluginFormatException("An owned source graph cannot replace its installation-settings owner.");
        if (sources.Any(source => !ReferenceEquals(source.OwnedSource, ownedSource)) ||
            ownedSource is not null && !sources.SequenceEqual(ownedSource.PluginSources))
            throw new FalloutPluginFormatException("Plugin sources differ from their complete owned source graph.");

        var canonicalByFold = sources.ToDictionary(source => source.Name, source => source.Name, StringComparer.OrdinalIgnoreCase);
        var orderedPluginNames = sources.Select(source => source.Name).ToArray();
        var uniquePaths = new HashSet<string>(PathComparer);
        foreach (var source in sources)
        {
            ValidatePluginName(source.Name);
            if (!Path.IsPathFullyQualified(source.AbsolutePath))
                throw new FalloutPluginFormatException(
                    $"Layered plugin path must be absolute: {source.AbsolutePath}");
            var path = Path.GetFullPath(source.AbsolutePath);
            if (!Path.GetFileName(path).Equals(source.Name, StringComparison.OrdinalIgnoreCase))
                throw new FalloutPluginFormatException(
                    $"Layered plugin name/path differ: {source.Name} != {path}");
            if (!uniquePaths.Add(path))
                throw new FalloutPluginFormatException($"Layered plugin path is duplicated: {path}");
            ValidateRegisteredProvenance(source, path);
        }
        var loaded = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var contexts = new List<FalloutPluginContext>(sources.Count);
        var winners = new Dictionary<FalloutFormKey, FalloutPluginRecord>(FalloutFormKeyComparer.Instance);
        var recordTypes = new Dictionary<FalloutFormKey, string>(FalloutFormKeyComparer.Instance);
        var loadOrderIndices = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var pluginHeaderScan = new Stopwatch();
        var winnerConstruction = new Stopwatch();
        var opened = new FalloutPlugin?[sources.Count];

        pluginHeaderScan.Start();
        try
        {
            Parallel.For(
                0,
                sources.Count,
                new ParallelOptions
                {
                    MaxDegreeOfParallelism = FalloutContentWorkers.Concurrency,
                },
                index => opened[index] = FalloutPlugin.Open(
                    Path.GetFullPath(sources[index].AbsolutePath),
                    sources[index].Name));
        }
        catch
        {
            foreach (var plugin in opened)
                plugin?.Dispose();
            throw;
        }
        finally
        {
            pluginHeaderScan.Stop();
        }

        try
        {
            for (var loadIndex = 0; loadIndex < sources.Count; loadIndex++)
            {
                var source = sources[loadIndex];
                var configuredName = source.Name;
                var path = Path.GetFullPath(source.AbsolutePath);
                var plugin = opened[loadIndex] ?? throw new InvalidOperationException(
                    $"Plugin did not finish opening: {configuredName}");
                opened[loadIndex] = null;
                var info = new FileInfo(path);
                contexts.Add(new FalloutPluginContext(
                    plugin,
                    loadIndex,
                    info.Length,
                    new DateTimeOffset(info.LastWriteTimeUtc).ToUnixTimeMilliseconds(),
                    source.RegisteredSha256));
                var canonicalMasters = new List<string>(plugin.Masters.Count);
                foreach (var declaredMaster in plugin.Masters)
                {
                    if (!canonicalByFold.TryGetValue(declaredMaster, out var canonicalMaster))
                        throw new FalloutPluginFormatException(
                            $"{configuredName} requires master outside the configured stack: {declaredMaster}");
                    if (!loaded.Contains(canonicalMaster))
                        throw new FalloutPluginFormatException(
                            $"{configuredName} master must occur earlier in load order: {canonicalMaster}");
                    canonicalMasters.Add(canonicalMaster);
                }
                plugin.SetLoadOrderContext(canonicalMasters, loadIndex, orderedPluginNames);

                loadOrderIndices.Add(configuredName, loadIndex);
                loaded.Add(configuredName);
                winnerConstruction.Start();
                foreach (var record in plugin.Records)
                {
                    if (record.Signature == "TES4")
                        continue;
                    if (record.RawFormId == 0)
                        throw new FalloutPluginFormatException(
                            $"{configuredName} {record.Signature} has a zero FormID at 0x{record.HeaderOffset:x}.");
                    FalloutFormKey key;
                    try
                    {
                        key = record.FormKey;
                    }
                    catch (FalloutPluginFormatException error)
                    {
                        throw new FalloutPluginFormatException(
                            $"{configuredName} {record.Signature} {record.RawFormId:x8} at " +
                            $"0x{record.HeaderOffset:x} has invalid FormID namespace: {error.Message}",
                            error);
                    }
                    if (recordTypes.TryGetValue(key, out var earlierType) && earlierType != record.Signature)
                        throw new FalloutPluginFormatException(
                            $"Form {key} changes record type from {earlierType} to {record.Signature} " +
                            $"in {configuredName}.");
                    recordTypes[key] = record.Signature;
                    winners[key] = record;
                }
                winnerConstruction.Stop();
            }
            winnerConstruction.Start();
            var stack = new FalloutPluginStack(contexts, winners, loadOrderIndices, ownedSource, installationSettings);
            if (loadAllSignatureIndexesForAudit)
                stack.LoadAllSignatureIndexes();
            winnerConstruction.Stop();
            metrics = new FalloutPluginStackLoadMetrics(
                pluginHeaderScan.Elapsed,
                winnerConstruction.Elapsed);
            return stack;
        }
        catch
        {
            foreach (var context in contexts)
                context.Plugin.Dispose();
            foreach (var plugin in opened)
                plugin?.Dispose();
            throw;
        }
    }

    internal bool TryGetWinner(FalloutFormKey key, out FalloutPluginRecord record) =>
        IsPlaced(key) ? TryPlaced(key, out record) : _winners.TryGetValue(key, out record!);

    internal IReadOnlyList<FalloutPluginRecord> EffectiveRecords(string signature)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(signature);
        lock (_signatureIndexLock)
        {
            if (_effectiveBySignature.TryGetValue(signature, out var existing))
                return existing;
            var records = _winnerKeysBySignature.TryGetValue(signature, out var keys)
                ? keys.OrderBy(RuntimeFormId).Select(key => _winners[key]).ToArray()
                : [];
            _effectiveBySignature.Add(signature, records);
            return records;
        }
    }

    internal IReadOnlyList<FalloutPluginRecord> EffectiveRecordsInRegistrationOrder(string signature)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(signature);
        lock (_signatureIndexLock)
        {
            if (_registrationBySignature.TryGetValue(signature, out var existing)) return existing;
            var seen = new HashSet<FalloutFormKey>(FalloutFormKeyComparer.Instance);
            var records = new List<FalloutPluginRecord>();
            foreach (var plugin in _plugins)
                foreach (var record in plugin.Plugin.Records)
                    if (record.Signature == signature && seen.Add(record.FormKey) && TryGetEffective(record.FormKey, out var winner))
                        records.Add(winner);
            return _registrationBySignature[signature] = records.ToArray();
        }
    }

    private void LoadAllSignatureIndexes()
    {
        lock (_signatureIndexLock)
        {
            foreach (var pair in _winnerKeysBySignature)
                _effectiveBySignature.Add(
                    pair.Key,
                    pair.Value.OrderBy(RuntimeFormId).Select(key => _winners[key]).ToArray());
        }
    }

    internal IReadOnlyList<FalloutPluginRecord> EffectiveCellChildren(
        FalloutFormKey cell,
        IReadOnlySet<string> signatures)
    {
        var result = new List<FalloutPluginRecord>();
        foreach (var signature in signatures)
        {
            result.AddRange(CellChildrenForSignatureAndCell(signature, cell));
        }
        result.Sort((left, right) => RuntimeFormId(left.FormKey).CompareTo(RuntimeFormId(right.FormKey)));
        return result;
    }

    private IReadOnlyList<FalloutPluginRecord> CellChildrenForSignatureAndCell(
        string signature,
        FalloutFormKey cell)
    {
        lock (_cellIndexLock)
        {
            if (!_cellChildrenBySignatureAndCell.TryGetValue(signature, out var byCell))
            {
                // Build this source index once. Scanning all placed records for
                // every first cell visit makes a world sweep O(cells * records).
                var groups = new Dictionary<FalloutFormKey, List<FalloutPluginRecord>>(FalloutFormKeyComparer.Instance);
                if (_winnerKeysBySignature.TryGetValue(signature, out var keys))
                {
                    foreach (var key in keys)
                    {
                        var record = _winners[key];
                        if (FalloutCellSceneReader.ParentCell(record) is not { } parent) continue;
                        if (!groups.TryGetValue(parent, out var children)) groups.Add(parent, children = []);
                        children.Add(record);
                    }
                }
                byCell = groups.ToDictionary(pair => pair.Key,
                    pair => (IReadOnlyList<FalloutPluginRecord>)pair.Value.OrderBy(record => RuntimeFormId(record.FormKey)).ToArray(),
                    FalloutFormKeyComparer.Instance);
                _cellChildrenBySignatureAndCell.Add(signature, byCell);
            }
            return byCell.GetValueOrDefault(cell) ?? [];
        }
    }

    internal IReadOnlyList<FalloutPluginRecord> EffectiveRecords() =>
        _winners
            .Where(pair => !pair.Value.IsDeleted)
            .OrderBy(pair => RuntimeFormId(pair.Key))
            .Select(pair => pair.Value)
            .ToArray();

    internal long CountEmbeddedQuestScripts(CancellationToken cancellation = default)
    {
        // This source-only scalar is shared by independently owned menu and
        // restored script clocks. Reuse never outlives the original files.
        long? Known()
        {
            lock (_sourceIndexGate)
            {
                ValidateIndexSources(cancellation);
                return _sharedSource?.EmbeddedQuestScripts ?? _embeddedQuestScripts;
            }
        }
        if (Known() is { } cached) return cached;
        // Nobody else who wants an index waits while the records are looked through.
        lock (_embeddedQuestScriptTurn)
        {
            if (Known() is { } made) return made;
            var count = EffectiveRecords().Across(record => record.Signature == "SCPT" || !record.MayHold("SCHR") ? 0L :
                record.ReadSubrecords().LongCount(field => field.Signature == "SCHR" && IsQuestScriptHeader(field.Data.Span)), cancellation).Sum();
            cancellation.ThrowIfCancellationRequested();
            lock (_sourceIndexGate)
            {
                ValidateIndexSources(cancellation);
                if (_sharedSource is { } backing) backing.EmbeddedQuestScripts = count;
                else _embeddedQuestScripts = count;
            }
            return count;
        }
    }
    private readonly object _embeddedQuestScriptTurn = new();

    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<object, System.Collections.Concurrent.ConcurrentDictionary<(Type, FalloutFormKey?), object>> IndexTurns = [];

    internal T ReadSourceIndex<T>(Func<FalloutPluginStack, CancellationToken, T> prepare,
        CancellationToken cancellation = default, FalloutFormKey? scope = null) where T : class, IFalloutSourceIndex
    {
        var key = (typeof(T), scope);
        object turn;
        lock (_sourceIndexGate)
        {
            ValidateIndexSources(cancellation);
            if (_sourceIndexes.TryGetValue(key, out var cached)) return (T)cached;
            turn = IndexTurns.GetOrCreateValue(_sourceIndexes).GetOrAdd(key, _ => new());
        }
        // One thread makes an index, the others wait for that one alone: reading a large one never holds up the rest.
        lock (turn)
        {
            lock (_sourceIndexGate) if (_sourceIndexes.TryGetValue(key, out var cached)) return (T)cached;
            var complete = prepare(this, cancellation) ?? throw new InvalidDataException("Source index preparation returned no declarations.");
            cancellation.ThrowIfCancellationRequested();
            lock (_sourceIndexGate)
            {
                ValidateIndexSources(cancellation);
                _sourceIndexes.TryAdd(key, complete);
            }
            return complete;
        }
    }

    internal bool TryReadSourceIndex<T>(out T? index, CancellationToken cancellation = default,
        FalloutFormKey? scope = null) where T : class, IFalloutSourceIndex
    {
        lock (_sourceIndexGate)
        {
            ValidateIndexSources(cancellation);
            if (_sourceIndexes.TryGetValue((typeof(T), scope), out var cached))
            {
                index = (T)cached;
                return true;
            }
            index = null;
            return false;
        }
    }

    private void ValidateIndexSources(CancellationToken cancellation)
    {
        cancellation.ThrowIfCancellationRequested();
        foreach (var context in _plugins) context.Plugin.ValidateReadSource();
    }

    internal static bool IsQuestScriptHeader(ReadOnlySpan<byte> header)
    {
        if (header.Length != 20) throw new NotSupportedException("Script SCHR layout is unbound.");
        return header[16] != 0;
    }

    internal bool TryGetEffective(FalloutFormKey key, out FalloutPluginRecord record)
    {
        if (IsPlaced(key)) return TryPlaced(key, out record);
        if (_winners.TryGetValue(key, out record!) && !record.IsDeleted)
        {
            record = AsChanged(key, record);
            return true;
        }
        record = null!;
        return false;
    }

    internal FalloutPluginRecord GetEffective(FalloutFormKey key)
    {
        if (IsPlaced(key) && TryPlaced(key, out var placed)) return placed;
        if (!_winners.TryGetValue(key, out var winner))
            throw new KeyNotFoundException($"No record exists for {key}.");
        if (winner.IsDeleted)
            throw new KeyNotFoundException($"The winning record for {key} is deleted by {winner.Plugin.Name}.");
        return AsChanged(key, winner);
    }

    internal uint RuntimeFormId(FalloutFormKey key)
    {
        if (string.IsNullOrWhiteSpace(key.OwnerPlugin) || key.ObjectId > FalloutFormKey.ObjectIdMask)
            throw new FalloutPluginFormatException($"Invalid FormKey object ID: {key}");
        if (IsPlaced(key)) return 0xff000000 | key.ObjectId;
        if (!_loadOrderIndices.TryGetValue(key.OwnerPlugin, out var index))
            throw new KeyNotFoundException($"FormKey owner is outside the loaded stack: {key.OwnerPlugin}");
        return ((uint)index << FalloutFormKey.ObjectIdBits) | key.ObjectId;
    }

    internal FalloutFormKey RuntimeFormKey(uint runtimeFormId)
    {
        var loadOrderIndex = runtimeFormId >> FalloutFormKey.ObjectIdBits;
        var objectId = runtimeFormId & FalloutFormKey.ObjectIdMask;
        if (HasPlaced(runtimeFormId)) return new(PlacedOwner, objectId);
        if (loadOrderIndex >= _plugins.Count)
            throw new KeyNotFoundException(
                $"Runtime FormID {runtimeFormId:x8} uses inactive load-order index {loadOrderIndex}.");
        return new FalloutFormKey(_plugins[(int)loadOrderIndex].Plugin.Name, objectId);
    }

    public void Dispose()
    {
        try { _soundVoices?.Retire(); }
        finally
        {
            // The owned source, rather than a campaign/session wrapper, retires
            // shared immutable readers/indexes. Mutable sound/settings owners
            // remain local to this wrapper and are never handed to a new game.
            if (_sharedSource is null)
            {
                lock (_sourceIndexGate)
                {
                    _embeddedQuestScripts = null;
                    _sourceIndexes.Clear();
                    foreach (var context in _plugins) context.Plugin.Dispose();
                }
            }
        }
    }

    private static string FindExactlyOneCaseInsensitiveFile(string root, string expectedName)
    {
        ValidatePluginName(expectedName);
        var matches = Directory.EnumerateFiles(root, "*", SearchOption.TopDirectoryOnly)
            .Where(path => Path.GetFileName(path).Equals(expectedName, StringComparison.OrdinalIgnoreCase))
            .Take(2)
            .ToArray();
        if (matches.Length != 1)
            throw new FileNotFoundException(
                $"Expected exactly one {expectedName} in {root}; found {matches.Length}.");
        return matches[0];
    }

    private static void ValidatePluginName(string name)
    {
        if (name != Path.GetFileName(name) ||
            !(name.EndsWith(".esm", StringComparison.OrdinalIgnoreCase) ||
              name.EndsWith(".esp", StringComparison.OrdinalIgnoreCase)))
            throw new FalloutPluginFormatException($"Plugin entry is not an ESM/ESP file name: {name}");
    }

    private static void ValidateRegisteredProvenance(FalloutPluginSource source, string path)
    {
        var info = new FileInfo(path);
        if (!info.Exists)
            throw new FileNotFoundException("Layered plugin is missing.", path);
        var mtime = new DateTimeOffset(info.LastWriteTimeUtc).ToUnixTimeMilliseconds();
        if (source.RegisteredBytes is <= 0 || source.RegisteredMtimeUnixMilliseconds is < 0)
            throw new FalloutPluginFormatException($"Layered plugin provenance is invalid: {source.Name}");
        if (source.RegisteredBytes.HasValue && source.RegisteredBytes.Value != info.Length ||
            source.RegisteredMtimeUnixMilliseconds.HasValue &&
            source.RegisteredMtimeUnixMilliseconds.Value != mtime)
            throw new FalloutPluginFormatException(
                $"Layered plugin changed after registration: {path}");
        if (source.RegisteredSha256 is not null &&
            (source.RegisteredSha256.Length != Sha256HexCharacterCount ||
             !source.RegisteredSha256.All(Uri.IsHexDigit)))
            throw new FalloutPluginFormatException(
                $"Layered plugin registered SHA-256 is invalid: {source.Name}");
    }

    private static StringComparer PathComparer => OperatingSystem.IsWindows()
        ? StringComparer.OrdinalIgnoreCase
        : StringComparer.Ordinal;

}

internal static class FalloutPluginRecordsAcross
{
    /// <summary>Reads one thing out of each of many records, over all processors, and gives the answers in the records' own order. What a
    /// record is wrong about is thrown as it would be if they were read one after another.</summary>
    internal static T[] Across<T>(this IReadOnlyList<FalloutPluginRecord> records, Func<FalloutPluginRecord, T> read, CancellationToken cancellation = default)
    {
        var found = new T[records.Count];
        // A handful is read quicker than the others could be set to work.
        if (records.Count < 256)
        {
            for (var index = 0; index < found.Length; index++)
            {
                cancellation.ThrowIfCancellationRequested();
                found[index] = read(records[index]);
            }
            return found;
        }
        try
        {
            Parallel.ForEach(System.Collections.Concurrent.Partitioner.Create(0, Math.Max(1, records.Count)), new ParallelOptions { CancellationToken = cancellation },
                range =>
                {
                    for (var index = range.Item1; index < Math.Min(range.Item2, records.Count); index++)
                    {
                        cancellation.ThrowIfCancellationRequested();
                        found[index] = read(records[index]);
                    }
                });
        }
        catch (AggregateException many) { System.Runtime.ExceptionServices.ExceptionDispatchInfo.Throw(many.Flatten().InnerExceptions[0]); }
        return found;
    }
}
