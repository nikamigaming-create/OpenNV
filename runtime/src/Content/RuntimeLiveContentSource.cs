using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutInstallationSetting(string Section, string Key, string Value);

/// <summary>
/// Reads the selected installation directly. It never writes or restores a
/// derived retail-content inventory.
/// </summary>
internal sealed partial class RuntimeLiveContentSource : IDisposable
{
    internal const string FalloutNewVegasGame = "fallout-new-vegas";
    internal const string Fallout3Game = "fallout-3";

    private readonly IReadOnlyList<string> _archivePaths;
    private readonly FalloutContentLayers _layers;
    private readonly ConcurrentDictionary<string, Lazy<FalloutBsaArchive>> _openArchives =
        new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, string> _archiveResources =
        new(StringComparer.OrdinalIgnoreCase);
    private readonly SourcePayloadCache _payloads = new((Environment.GetEnvironmentVariable("OPENNV_BLIND") == "1" ? 64L : 512L) * 1024 * 1024); // a check that plays without a screen keeps little
    private readonly object _retirementGate = new();
    private readonly List<Action> _retirement = [];
    private bool _retired;
    private readonly string _reuseSettingsIdentity;
    private readonly ConcurrentDictionary<string, string> _archiveWinners =
        new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, LoosePayload> _loosePayloads =
        new(StringComparer.OrdinalIgnoreCase);
    private RuntimeLiveContentSource(
        string contentRoot,
        IReadOnlyList<FalloutPluginSource> pluginSources,
        IReadOnlyList<string> archivePaths,
        string game,
        string campaign,
        string stackId,
        string edition,
        string engineBuild,
        string contentVersion,
        FalloutContentLayers layers, IReadOnlyList<FalloutInstallationSetting>? settings)
    {
        ContentRoot = contentRoot;
        _layers = layers;
        _reuseSettingsIdentity = ReuseSettingsIdentity(contentRoot, game);
        Settings = settings?.ToArray() ?? [];
        PluginSources = Array.AsReadOnly(pluginSources.Select(source => source with { OwnedSource = this }).ToArray());
        _archivePaths = archivePaths;
        Game = game;
        Campaign = campaign;
        StackId = stackId;
        Edition = edition;
        EngineBuild = engineBuild;
        ContentVersion = contentVersion;
        SaveCompatibilityId = $"{edition}:{stackId}";
        SupportedCampaigns = [campaign];
        RequiredSemanticExtensions = [];
        CleanRoomSemanticCapabilities = [];
        ArchiveWarmup = Task.Run(() =>
        {
            Parallel.ForEach(
                _archivePaths,
                new ParallelOptions
                {
                    MaxDegreeOfParallelism = FalloutContentWorkers.Concurrency,
                },
                path => _ = GetArchive(path));
            foreach (var archivePath in _archivePaths)
            {
                foreach (var logicalPath in GetArchive(archivePath).MemberPaths)
                    _archiveWinners[logicalPath] = archivePath;
            }
        });
    }

    internal static RuntimeLiveContentSource? Current { get; private set; }
    internal IReadOnlyList<FalloutPluginSource> PluginSources { get; }
    internal string Game { get; }
    internal string StackId { get; }
    internal string SaveCompatibilityId { get; }
    internal string Edition { get; }
    internal string EngineBuild { get; }
    internal string ContentVersion { get; }
    internal IReadOnlyList<string> SupportedCampaigns { get; }
    internal IReadOnlyList<string> RequiredSemanticExtensions { get; }
    internal IReadOnlyList<string> CleanRoomSemanticCapabilities { get; }
    internal string Campaign { get; }
    internal string ContentRoot { get; }
    internal string FalloutExecutablePath => Path.Combine(Path.GetDirectoryName(ContentRoot)!, Game switch
    {
        FalloutNewVegasGame => "FalloutNV.exe",
        Fallout3Game => "Fallout3.exe",
        _ => throw new NotSupportedException("Owned executable declarations require a Fallout 3/New Vegas source."),
    });
    internal IReadOnlyList<string> ContentRoots => _layers.Roots;
    internal FalloutContentLayers LooseFiles => _layers;
    internal IReadOnlyList<FalloutInstallationSetting> Settings { get; }
    internal string? LocalIniDirectory { get; private init; }
    internal Task ArchiveWarmup { get; }
    internal IReadOnlyList<string> ArchivePaths => _archivePaths;
    // Opt-in diagnostics. Ordinary reads do not hash, copy or journal payloads.
    internal Action<string, string, ReadOnlyMemory<byte>>? ResourceReadObserver { get; set; }

    internal object CacheState => _payloads.State;

    // Explicit trace requests can reread an evicted original resource. Keeping
    // the identity index preserves the evidence lane without retaining every
    // decompressed asset for the lifetime of a campaign.
    internal IEnumerable<(string Identity, ReadOnlyMemory<byte> Bytes)> CachedResources()
    {
        foreach (var (identity, logical) in _archiveResources)
        {
            var file = identity[..identity.IndexOf("::", StringComparison.Ordinal)];
            yield return (identity, _payloads.GetOrAddWithEncoding(identity, _ =>
            {
                var read = GetArchive(file).ReadWithEncoding(logical);
                return new(read.Data, read.Encoding);
            }).Data);
        }
        foreach (var (file, saved) in _loosePayloads)
        {
            var current = new FileInfo(file);
            if (current.Length != saved.Bytes || current.LastWriteTimeUtc.Ticks != saved.MtimeTicks)
                throw new InvalidDataException($"Loaded owned resource changed before its diagnostic read: {file}");
            yield return (file, _payloads.GetOrAdd(saved.CacheKey, _ => File.ReadAllBytes(file)));
        }
    }

    internal (string File, long Offset, int StoredBytes, bool Compressed) ResourceExtent(string identity)
    {
        var split = identity.IndexOf("::", StringComparison.Ordinal);
        if (split < 0) return (identity, 0, checked((int)new FileInfo(identity).Length), false);
        var file = identity[..split];
        var extent = GetArchive(file).StoredExtent(identity[(split + 2)..]);
        return (file, extent.Offset, extent.Bytes, extent.Compressed);
    }
    internal static void Configure(string selectedRoot, string expectedCampaign,
        IReadOnlyList<string>? additionalContentRoots = null, IReadOnlyList<string>? activePlugins = null,
        IReadOnlyList<FalloutInstallationSetting>? settings = null, bool includeImplicitPlugins = true)
    {
        var previous = Current;
        var selected = OpenCore(selectedRoot, expectedCampaign, additionalContentRoots, activePlugins, null, settings,
            includeImplicitPlugins, previous?.LocalIniDirectory is null ? previous : null);
        Publish(selected);
    }

    private static void Publish(RuntimeLiveContentSource selected)
    {
        var previous = Current;
        if (!ReferenceEquals(previous, selected))
        {
            try { previous?.Dispose(); }
            catch
            {
                selected.Dispose();
                throw;
            }
        }
        Current = selected;
    }

    // Donor libraries have their own lifetime. Opening another owned game must
    // not dispose the active campaign or change its texture resolution.
    internal static RuntimeLiveContentSource Open(string selectedRoot, string expectedCampaign,
        IReadOnlyList<string>? additionalContentRoots = null, IReadOnlyList<string>? activePlugins = null,
        string? archiveIniPath = null, IReadOnlyList<FalloutInstallationSetting>? settings = null,
        bool includeImplicitPlugins = true, string? localIniDirectory = null)
        => OpenCore(selectedRoot, expectedCampaign, additionalContentRoots, activePlugins, archiveIniPath, settings,
            includeImplicitPlugins, null, localIniDirectory);

    private static RuntimeLiveContentSource OpenCore(string selectedRoot, string expectedCampaign,
        IReadOnlyList<string>? additionalContentRoots, IReadOnlyList<string>? activePlugins,
        string? archiveIniPath, IReadOnlyList<FalloutInstallationSetting>? settings, bool includeImplicitPlugins,
        RuntimeLiveContentSource? reusable, string? localIniDirectory = null)
    {
        var installation = NativeGameInstallation.Detect(selectedRoot);
        if (installation.Game is not (NativeGame.FalloutNewVegas or NativeGame.Fallout3))
            throw new InvalidDataException(
                "The direct ESM/BSA runtime accepts Fallout: New Vegas or Fallout 3 installations.");

        var campaign = installation.Game == NativeGame.Fallout3
            ? Fallout3Game
            : FalloutNewVegasGame;
        if (!string.Equals(campaign, expectedCampaign, StringComparison.Ordinal))
            throw new InvalidDataException(
                $"Selected installation is {campaign}, not requested campaign {expectedCampaign}.");

        var layers = new FalloutContentLayers(new[] { installation.ContentRoot }.Concat((additionalContentRoots ?? [])
            .Where(path => !Path.TrimEndingDirectorySeparator(Path.GetFullPath(path)).Equals(
                Path.TrimEndingDirectorySeparator(installation.ContentRoot), OperatingSystem.IsWindows()
                    ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal))));
        var pluginFiles = activePlugins is null
            ? ResolvePluginOrder(layers, installation.Game)
            : ResolveSelectedPluginOrder(layers, installation.Game, activePlugins, includeImplicitPlugins);
        var plugins = pluginFiles.Select(path =>
        {
            var info = new FileInfo(path);
            return new FalloutPluginSource(
                info.Name,
                info.FullName,
                info.Length,
                new DateTimeOffset(info.LastWriteTimeUtc).ToUnixTimeMilliseconds());
        }).ToArray();
        if (plugins.Length == 0)
            throw new InvalidDataException("The selected Data folder contains no live ESM/ESP files.");

        var archives = ResolveArchiveOrder(
            layers,
            plugins,
            installation.Game, archiveIniPath);
        if (archives.Count == 0)
            throw new InvalidDataException("The selected Data folder contains no live BSA files.");

        var edition = campaign;
        var build = installation.Game == NativeGame.Fallout3 ? "1.7.0.4" : "1.4.0.525";
        var identity = ComputeLiveIdentity(plugins, archives, layers.Roots.Count > 1 ? layers.Roots : []);
        if (reusable is not null && reusable.CanReuse(installation.ContentRoot, campaign, identity, layers, plugins, archives, settings))
            return reusable;
        return new RuntimeLiveContentSource(
            installation.ContentRoot,
            plugins,
            archives,
            campaign,
            campaign,
            identity,
            edition,
            build,
            build,
            layers, settings)
        { LocalIniDirectory = localIniDirectory };
    }

    internal static void Clear()
    {
        Current?.Dispose();
        Current = null;
    }

    internal bool TryRead(string logicalPath, string? preferredArchive, out byte[] data, out string source)
        => TryRead(logicalPath, preferredArchive, out data, out source, out _);

    internal bool TryRead(string logicalPath, string? preferredArchive, out byte[] data, out string source,
        out FalloutBsaMemberEncoding? archiveEncoding)
    {
        archiveEncoding = null;
        if (TryResolveLoose(logicalPath, out var loosePath))
        {
            var info = new FileInfo(loosePath);
            var mtime = info.LastWriteTimeUtc.Ticks;
            var payload = _loosePayloads.AddOrUpdate(
                loosePath,
                _ => new LoosePayload(info.Length, mtime, $"{loosePath}|{info.Length}|{mtime}"),
                (_, existing) => existing.Bytes == info.Length && existing.MtimeTicks == mtime
                    ? existing
                    : new LoosePayload(info.Length, mtime, $"{loosePath}|{info.Length}|{mtime}"));
            data = _payloads.GetOrAdd(payload.CacheKey, _ => File.ReadAllBytes(loosePath));
            source = loosePath;
            ResourceReadObserver?.Invoke(logicalPath, source, data);
            return true;
        }
        var canonical = FalloutBsaArchive.CanonicalPath(logicalPath);
        if (TryGetIndexedArchive(canonical, preferredArchive, out var indexedArchive))
        {
            var archive = GetArchive(indexedArchive);
            source = $"{indexedArchive}::{canonical}";
            _archiveResources.TryAdd(source, canonical);
            var payload = _payloads.GetOrAddWithEncoding(source, _ =>
            {
                var read = archive.ReadWithEncoding(canonical);
                return new(read.Data, read.Encoding);
            });
            data = payload.Data;
            archiveEncoding = payload.ArchiveEncoding;
            ResourceReadObserver?.Invoke(logicalPath, source, data);
            return true;
        }
        data = [];
        source = string.Empty;
        return false;
    }

    internal bool TryResolve(string logicalPath, string? preferredArchive, out string source)
    {
        if (TryResolveLoose(logicalPath, out source))
            return true;
        var canonical = FalloutBsaArchive.CanonicalPath(logicalPath);
        if (TryGetIndexedArchive(canonical, preferredArchive, out var indexedArchive))
        {
            source = $"{indexedArchive}::{canonical}";
            return true;
        }
        source = string.Empty;
        return false;
    }

    private string[]? _archivedNames;

    internal IReadOnlyList<string> ResourcePathsUnder(string logicalDirectory)
    {
        var prefix = FalloutBsaArchive.CanonicalPath(logicalDirectory).TrimEnd('\\') + "\\";
        ArchiveWarmup.GetAwaiter().GetResult();
        // Everything is archived under its name in order, so what lies in one folder lies side by side.
        var sorted = _archivedNames ??= [.. _archiveWinners.Keys.Order(StringComparer.OrdinalIgnoreCase)];
        var from = Array.BinarySearch(sorted, prefix, StringComparer.OrdinalIgnoreCase);
        if (from < 0) from = ~from;
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        for (; from < sorted.Length && sorted[from].StartsWith(prefix, StringComparison.OrdinalIgnoreCase); from++) paths.Add(sorted[from]);
        paths.UnionWith(_layers.ResourcePathsUnder(logicalDirectory));
        return paths.Order(StringComparer.OrdinalIgnoreCase).ToArray();
    }

    private bool TryGetIndexedArchive(
        string canonical,
        string? preferredArchive,
        out string archivePath)
    {
        // A provenance hint must never bypass the winning resource in the active stack.
        ValidateArchiveHint(preferredArchive);
        if (ArchiveWarmup.IsCompletedSuccessfully)
        {
            // Successful warmup enumerated every selected archive. An absent
            // key is an authoritative archive miss; loose files were checked
            // separately immediately before this call. Do not re-scan every
            // archive for each missing source reference.
            if (_archiveWinners.TryGetValue(canonical, out archivePath!)) return true;
            archivePath = string.Empty;
            return false;
        }
        foreach (var candidate in _archivePaths.Reverse())
        {
            if (GetArchive(candidate).Contains(canonical))
            {
                archivePath = candidate;
                return true;
            }
        }
        archivePath = string.Empty;
        return false;
    }

    private bool TryResolveLoose(string logicalPath, out string path)
    {
        path = _layers.ResolveFile(logicalPath) ?? string.Empty;
        return path.Length != 0;
    }

    private void ValidateArchiveHint(string? preferredArchive)
    {
        if (!string.IsNullOrWhiteSpace(preferredArchive))
        {
            if (Path.GetFileName(preferredArchive) != preferredArchive)
                throw new InvalidDataException("A preferred BSA name must not contain a path.");
            var preferred = _archivePaths.Where(path => string.Equals(
                Path.GetFileName(path), preferredArchive, StringComparison.OrdinalIgnoreCase)).ToArray();
            if (preferred.Length != 1)
                throw new InvalidDataException($"The requested live BSA is missing or ambiguous: {preferredArchive}");
        }
    }

    private FalloutBsaArchive GetArchive(string path)
        => _openArchives.GetOrAdd(
            path,
            static candidate => new Lazy<FalloutBsaArchive>(
                () => new FalloutBsaArchive(candidate),
                LazyThreadSafetyMode.ExecutionAndPublication)).Value;

    public void Dispose()
    {
        // Warmup owns archive handles too; do not let it reopen them after disposal.
        try { ArchiveWarmup.GetAwaiter().GetResult(); }
        catch (Exception) { /* A failed warmup still has to release every opened archive. */ }
        Action[] retirement;
        lock (_retirementGate)
        {
            _retired = true;
            retirement = [.. _retirement];
            _retirement.Clear();
        }
        List<Exception> errors = [];
        foreach (var release in retirement)
            try { release(); }
            catch (Exception error) { errors.Add(error); }
        _payloads.Clear();
        foreach (var archive in _openArchives.Values)
            if (archive.IsValueCreated)
                try { archive.Value.Dispose(); }
                catch (Exception error) { errors.Add(error); }
        if (errors.Count != 0) throw new AggregateException("Owned source retirement failed.", errors);
    }

    // Dependents release retained references, never scene/GPU objects here:
    // preparation-only sources can also retire on a worker thread.
    internal void RegisterRetirement(Action release)
    {
        lock (_retirementGate)
        {
            ObjectDisposedException.ThrowIf(_retired, this);
            _retirement.Add(release);
        }
    }

    internal static IReadOnlyList<string> ResolvePluginOrder(string dataRoot, NativeGame game, string? activePluginsPath = null)
        => ResolvePluginOrder(new FalloutContentLayers([dataRoot]), game, activePluginsPath);

    internal static IReadOnlyList<string> ResolveSelectedPluginOrder(FalloutContentLayers layers, NativeGame game,
        IReadOnlyList<string> selectedPlugins, bool includeImplicitPlugins = true)
    {
        var available = layers.TopLevelFiles();
        var requested = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var name in selectedPlugins)
        {
            var canonical = FalloutBsaArchive.CanonicalPath(name);
            if (canonical.Contains('\\') || Path.GetExtension(canonical) is not (".esm" or ".esp"))
                throw new InvalidDataException($"Selected plugin must be an ESM/ESP filename: {name}");
            if (!requested.Add(name)) throw new InvalidDataException($"Selected plugin is repeated: {name}");
        }
        var result = new List<string>();
        var visited = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var visiting = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        void Visit(string name)
        {
            if (visited.Contains(name)) return;
            if (!visiting.Add(name)) throw new InvalidDataException($"Plugin masters contain a cycle through {name}.");
            if (!available.TryGetValue(name, out var path))
                throw new FileNotFoundException($"Selected plugin or transitive master is missing: {name}");
            foreach (var master in FalloutPlugin.ReadMasterNames(path)) Visit(master);
            visiting.Remove(name);
            visited.Add(name);
            result.Add(path);
        }
        Visit(game == NativeGame.Fallout3 ? "Fallout3.esm" : "FalloutNV.esm");
        if (includeImplicitPlugins && game == NativeGame.FalloutNewVegas)
        {
            var implicitPlugins = available.Keys.Where(name => Path.GetExtension(name).Equals(".nam", StringComparison.OrdinalIgnoreCase))
                .SelectMany(marker => new[] { Path.ChangeExtension(marker, ".esm"), Path.ChangeExtension(marker, ".esp") })
                .Where(name => available.ContainsKey(name) && !requested.Contains(name))
                .OrderBy(name => FalloutPlugin.ReadMasterFlag(available[name]) ? 0 : 1)
                .ThenBy(name => File.GetLastWriteTimeUtc(available[name]))
                .ThenByDescending(name => name, StringComparer.OrdinalIgnoreCase);
            foreach (var name in implicitPlugins) Visit(name);
        }
        // Preserve explicit priority within each engine partition; dependencies always precede consumers.
        foreach (var name in selectedPlugins.OrderBy(name => available.TryGetValue(name, out var path) &&
                     FalloutPlugin.ReadMasterFlag(path) ? 0 : 1)) Visit(name);
        return result;
    }

    private static IReadOnlyList<string> ResolvePluginOrder(FalloutContentLayers layers, NativeGame game, string? activePluginsPath = null)
    {
        var files = layers.TopLevelFiles().Values.ToArray();
        var available = files
            .Where(path => Path.GetExtension(path) is var extension &&
                (extension.Equals(".esm", StringComparison.OrdinalIgnoreCase) ||
                 extension.Equals(".esp", StringComparison.OrdinalIgnoreCase)))
            .ToDictionary(path => Path.GetFileName(path)!, Path.GetFullPath, StringComparer.OrdinalIgnoreCase);
        var master = game == NativeGame.Fallout3 ? "Fallout3.esm" : "FalloutNV.esm";
        if (!available.ContainsKey(master))
            throw new FileNotFoundException($"The selected installation has no {master}.");
        var selected = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { master };
        // FNV's NAM sidecars activate matching plugins even when plugins.txt
        // omits them. Installed masters without an activation source stay out.
        if (game == NativeGame.FalloutNewVegas)
            foreach (var marker in files.Where(path => Path.GetExtension(path).Equals(".nam", StringComparison.OrdinalIgnoreCase)))
                foreach (var extension in new[] { ".esm", ".esp" })
                {
                    var name = Path.ChangeExtension(Path.GetFileName(marker), extension);
                    if (available.ContainsKey(name)) selected.Add(name);
                }

        var profileName = game == NativeGame.Fallout3 ? "Fallout3" : "FalloutNV";
        var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        var pluginsPath = activePluginsPath ?? (string.IsNullOrWhiteSpace(local)
            ? string.Empty
            : Path.Combine(local, profileName, "plugins.txt"));
        if (activePluginsPath is not null && !File.Exists(pluginsPath))
            throw new FileNotFoundException("The selected active-plugin list is missing.", pluginsPath);
        if (File.Exists(pluginsPath))
        {
            var listed = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var bytes = File.ReadAllBytes(pluginsPath);
            if (bytes.Contains((byte)0)) throw new InvalidDataException("Active-plugin list contains an embedded terminator.");
            var text = bytes.AsSpan().StartsWith(new byte[] { 0xef, 0xbb, 0xbf })
                ? new UTF8Encoding(false, true).GetString(bytes.AsSpan(3))
                : FalloutPlugin.DecodeZeroTerminated(bytes, "active-plugin list");
            foreach (var raw in text.Split('\n'))
            {
                var name = raw.Trim();
                if (name.Length == 0 || name.StartsWith('#'))
                    continue;
                if (!listed.Add(name))
                    throw new InvalidDataException($"Active-plugin list repeats {name}.");
                if (!available.ContainsKey(name))
                    throw new FileNotFoundException($"Active plugin is absent from the selected Data folder: {name}");
                selected.Add(name);
            }
        }
        // FNV/FO3 plugins.txt selects activation; TES4 flags and file timestamps
        // determine load order. Equal timestamps use descending filename order.
        return selected.Select(name => available[name])
            .Select(path => new { Path = path, Master = FalloutPlugin.ReadMasterFlag(path), Time = File.GetLastWriteTimeUtc(path) })
            .OrderBy(plugin => Path.GetFileName(plugin.Path).Equals(master, StringComparison.OrdinalIgnoreCase) ? 0 : plugin.Master ? 1 : 2)
            .ThenBy(plugin => plugin.Time)
            .ThenByDescending(plugin => Path.GetFileName(plugin.Path), StringComparer.OrdinalIgnoreCase)
            .Select(plugin => plugin.Path).ToArray();
    }

    internal static IReadOnlyList<string> ResolveArchiveOrder(
        string dataRoot,
        IReadOnlyList<FalloutPluginSource> plugins,
        NativeGame game, string? archiveIniPath = null)
        => ResolveArchiveOrder(new FalloutContentLayers([dataRoot]), plugins, game, archiveIniPath);

    internal static IReadOnlyList<string> ResolveArchiveOrder(
        FalloutContentLayers layers,
        IReadOnlyList<FalloutPluginSource> plugins,
        NativeGame game, string? archiveIniPath = null)
    {
        var dataRoot = layers.Roots[0];
        var available = layers.TopLevelFiles().Values
            .Where(path => Path.GetExtension(path).Equals(".bsa", StringComparison.OrdinalIgnoreCase))
            .ToDictionary(path => Path.GetFileName(path)!, Path.GetFullPath, StringComparer.OrdinalIgnoreCase);
        var result = new List<string>();
        var profileName = game == NativeGame.Fallout3 ? "Fallout3" : "FalloutNV";
        var documents = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        var configuredIni = string.IsNullOrWhiteSpace(documents)
            ? string.Empty
            : Path.Combine(documents, "My Games", profileName, "Fallout.ini");
        var defaultIni = Path.Combine(
            Directory.GetParent(dataRoot)?.FullName ?? dataRoot,
            "Fallout_default.ini");
        var iniPath = archiveIniPath ?? (File.Exists(configuredIni) ? configuredIni : defaultIni);
        if (archiveIniPath is not null && !File.Exists(iniPath))
            throw new FileNotFoundException("The selected archive configuration is missing.", iniPath);
        if (File.Exists(iniPath))
        {
            var section = string.Empty;
            foreach (var raw in File.ReadLines(iniPath))
            {
                var line = raw.Trim();
                if (line.StartsWith('[') && line.EndsWith(']'))
                {
                    section = line[1..^1].Trim();
                    continue;
                }
                var split = line.IndexOf('=');
                if (!section.Equals("Archive", StringComparison.OrdinalIgnoreCase) || split <= 0 ||
                    !line[..split].Trim().StartsWith("sArchiveList", StringComparison.OrdinalIgnoreCase))
                    continue;
                foreach (var name in line[(split + 1)..].Split(',', StringSplitOptions.TrimEntries |
                             StringSplitOptions.RemoveEmptyEntries))
                {
                    if (result.Any(path => Path.GetFileName(path).Equals(name, StringComparison.OrdinalIgnoreCase))) continue;
                    if (!available.Remove(name, out var path))
                        throw new FileNotFoundException($"Configured archive is absent from the selected Data folder: {name}");
                    result.Add(path);
                }
            }
        }
        foreach (var plugin in plugins)
        {
            var stem = Path.GetFileNameWithoutExtension(plugin.Name);
            foreach (var name in available.Keys.Where(name =>
                         Path.GetFileNameWithoutExtension(name).Equals(stem, StringComparison.OrdinalIgnoreCase) ||
                         Path.GetFileNameWithoutExtension(name).StartsWith(
                             stem + " - ", StringComparison.OrdinalIgnoreCase) ||
                         Path.GetFileNameWithoutExtension(name).StartsWith(
                             stem + "-", StringComparison.OrdinalIgnoreCase))
                     .OrderBy(name => name, StringComparer.OrdinalIgnoreCase)
                     .ToArray())
            {
                result.Add(available[name]);
                available.Remove(name);
            }
        }
        if (game == NativeGame.FalloutNewVegas && available.Remove("Update.bsa", out var update))
            result.Add(update);
        return result;
    }

    private static string ComputeLiveIdentity(
        IReadOnlyList<FalloutPluginSource> plugins,
        IReadOnlyList<string> archives,
        IReadOnlyList<string> layers)
    {
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var layer in layers)
            hash.AppendData(Encoding.UTF8.GetBytes($"L\0{layer}\n"));
        foreach (var plugin in plugins)
            hash.AppendData(Encoding.UTF8.GetBytes(
                $"P\0{plugin.Name}\0{plugin.RegisteredBytes}\0{plugin.RegisteredMtimeUnixMilliseconds}\n"));
        foreach (var path in archives)
        {
            var info = new FileInfo(path);
            hash.AppendData(Encoding.UTF8.GetBytes(
                $"B\0{info.Name}\0{info.Length}\0{new DateTimeOffset(info.LastWriteTimeUtc).ToUnixTimeMilliseconds()}\n"));
        }
        return Convert.ToHexString(hash.GetHashAndReset()).ToLowerInvariant();
    }

    private readonly record struct LoosePayload(
        long Bytes,
        long MtimeTicks,
        string CacheKey);

    internal readonly record struct SourcePayload(byte[] Data, FalloutBsaMemberEncoding? ArchiveEncoding);

    internal sealed class SourcePayloadCache(long budgetBytes)
    {
        private readonly object _gate = new();
        private readonly Dictionary<string, LinkedListNode<(string Key, SourcePayload Payload)>> _entries = new(StringComparer.OrdinalIgnoreCase);
        private readonly LinkedList<(string Key, SourcePayload Payload)> _lru = [];
        private long _bytes, _hits, _misses;
        internal object State
        {
            get
            {
                lock (_gate) return new { bytes = _bytes, budgetBytes, entries = _entries.Count, hits = _hits, misses = _misses };
            }
        }
        internal long Bytes { get { lock (_gate) return _bytes; } }

        internal byte[] GetOrAdd(string key, Func<string, byte[]> read)
            => GetOrAddWithEncoding(key, value => new(read(value), null)).Data;

        internal SourcePayload GetOrAddWithEncoding(string key, Func<string, SourcePayload> read)
        {
            if (budgetBytes < 1) throw new ArgumentOutOfRangeException(nameof(budgetBytes));
            lock (_gate)
            {
                if (_entries.TryGetValue(key, out var hit))
                {
                    _lru.Remove(hit);
                    _lru.AddLast(hit);
                    ++_hits;
                    return hit.Value.Payload;
                }
                ++_misses;
            }
            var payload = read(key); // Independent source reads may run concurrently.
            lock (_gate)
            {
                if (_entries.TryGetValue(key, out var published)) return published.Value.Payload;
                if (payload.Data.LongLength > budgetBytes) return payload;
                while (_bytes + payload.Data.LongLength > budgetBytes && _lru.First is { } oldest)
                {
                    _entries.Remove(oldest.Value.Key);
                    _bytes -= oldest.Value.Payload.Data.LongLength;
                    _lru.RemoveFirst();
                }
                _entries.Add(key, _lru.AddLast((key, payload)));
                _bytes += payload.Data.LongLength;
                return payload;
            }
        }

        internal void Clear()
        {
            lock (_gate)
            {
                _entries.Clear();
                _lru.Clear();
                _bytes = 0;
            }
        }
    }

}
