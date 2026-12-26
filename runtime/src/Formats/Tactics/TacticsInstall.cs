using System.IO.Compression;

namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>The files of an installed Fallout Tactics, which are only ever read. A file lying in the folder itself goes before a packed one.</summary>
internal sealed class TacticsInstall : IDisposable
{
    private readonly string _core;
    private readonly List<ZipArchive> _archives = [];
    private readonly Dictionary<string, ZipArchiveEntry> _packed = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, string> _loose = new(StringComparer.OrdinalIgnoreCase);

    internal TacticsInstall(string folder)
    {
        _core = Path.Combine(folder, "core");
        if (!Directory.Exists(_core)) throw new DirectoryNotFoundException("This folder has no Fallout Tactics in it.");
        foreach (var path in Directory.GetFiles(_core, "*.bos").Order(StringComparer.OrdinalIgnoreCase))
        {
            var archive = ZipFile.OpenRead(path);
            _archives.Add(archive);
            foreach (var entry in archive.Entries)
                if (entry.Name.Length > 0) _packed[Known(entry.FullName)] = entry;
        }
        foreach (var path in Directory.GetFiles(_core, "*", SearchOption.AllDirectories))
            if (!path.EndsWith(".bos", StringComparison.OrdinalIgnoreCase)) _loose[Known(Path.GetRelativePath(_core, path))] = path;
    }

    /// <summary>Hears of every file that is read, and without bytes of every one that is asked for in vain.</summary>
    internal Action<string, byte[]?>? Observer { get; set; }

    internal IEnumerable<string> Files(string ending) =>
        _packed.Keys.Union(_loose.Keys, StringComparer.OrdinalIgnoreCase).Where(name => name.EndsWith(ending, StringComparison.OrdinalIgnoreCase)).Order(StringComparer.OrdinalIgnoreCase);

    internal bool Has(string name)
    {
        if (_loose.ContainsKey(Known(name)) || _packed.ContainsKey(Known(name))) return true;
        Observer?.Invoke(name, null);
        return false;
    }

    /// <summary>Where a file lies that is not packed, for whoever has to open it themselves. Null when it is packed or absent.</summary>
    internal string? PathOf(string name) => _loose.GetValueOrDefault(Known(name));

    internal byte[] Read(string name)
    {
        var bytes = Find(name);
        Observer?.Invoke(name, bytes);
        return bytes;
    }

    /// <summary>Only the first bytes of a file, for those who need its beginning and not the many pictures after it.</summary>
    internal byte[] ReadBeginning(string name, int most)
    {
        if (_loose.TryGetValue(Known(name), out var path))
        {
            using var file = File.OpenRead(path);
            return Beginning(file, (int)Math.Min(most, file.Length));
        }
        if (!_packed.TryGetValue(Known(name), out var entry)) throw new FileNotFoundException($"Fallout Tactics has no {name}.");
        lock (entry.Archive)
        {
            using var stream = entry.Open();
            return Beginning(stream, (int)Math.Min(most, entry.Length));
        }
    }

    private static byte[] Beginning(Stream file, int count)
    {
        var bytes = new byte[count];
        file.ReadExactly(bytes);
        return bytes;
    }

    private byte[] Find(string name)
    {
        if (_loose.TryGetValue(Known(name), out var path)) return File.ReadAllBytes(path);
        if (!_packed.TryGetValue(Known(name), out var entry)) throw new FileNotFoundException($"Fallout Tactics has no {name}.");
        var bytes = new byte[entry.Length];
        // An archive has one place it reads at, so only one file comes out of it at a time.
        lock (entry.Archive)
        {
            using var stream = entry.Open();
            stream.ReadExactly(bytes);
        }
        return bytes;
    }

    public void Dispose() => _archives.ForEach(archive => archive.Dispose());

    private static string Known(string name) => name.Replace('\\', '/');
}
