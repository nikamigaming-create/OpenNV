using System.Security.Cryptography;
using System.Text.Json;

namespace OpenNV.Runtime.SharedContent;

/// <summary>
/// One part of a module while it is being made. Everything goes into a folder that belongs to this part alone. The hand-over
/// written at the end says what the files are, what they were made from and what could not be said.
/// </summary>
internal sealed class SharedPart
{
    internal const string HandoverName = "handover.json";

    private readonly string _module;
    private readonly string _folder;
    private readonly SortedDictionary<string, SharedFile> _files = new(StringComparer.Ordinal);
    private readonly SortedSet<string> _models = new(StringComparer.Ordinal);
    private readonly SortedDictionary<(SharedStore Store, string Path), SharedInput> _madeFrom = [];
    private readonly List<SharedUnsupported> _unsupported = [];

    internal SharedPart(string module, string folder)
    {
        _module = module;
        _folder = folder;
        if (Directory.Exists(folder)) Directory.Delete(folder, recursive: true);
        Directory.CreateDirectory(folder);
    }

    /// <summary>Writes a document. The name is relative to the module and has no ending. Returns the path in the export.</summary>
    internal string Document(string name, object document, SharedOrigin origin)
    {
        var path = Register($"{name}.json", origin, SharedDocument.Kind(document.GetType()).Schema);
        System.IO.File.WriteAllBytes(OnDisk(path), SharedDocument.Write(document));
        return path;
    }

    /// <summary>Opens a file for lists of numbers. The name is relative to the module and has no ending.</summary>
    internal SharedArrays Arrays(string name, SharedOrigin origin)
    {
        var path = Register($"{name}.bin", origin, schema: null);
        return new(path, System.IO.File.Create(OnDisk(path)));
    }

    /// <summary>Writes a file as it is. The name is relative to the module and has its ending. Returns the path in the export.</summary>
    internal string File(string name, byte[] bytes, SharedOrigin origin)
    {
        var path = Register(name, origin, schema: null);
        System.IO.File.WriteAllBytes(OnDisk(path), bytes);
        return path;
    }

    /// <summary>Names a model of ours, by its path below runtime/assets/classic without an ending. Each is copied once, whoever asks for it.</summary>
    internal string Model(string name)
    {
        _models.Add(name);
        return SharedModels.InExport(name);
    }

    /// <summary>Notes something this part was made from. What was looked for in vain is noted too, because its arrival would change the part.</summary>
    internal void MadeFrom(SharedStore store, string path, ReadOnlySpan<byte> bytes) => Note(store, path, Convert.ToHexStringLower(SHA256.HashData(bytes)));

    internal void MadeFrom(SharedInput input) => Note(input.Store, input.Path, input.Sha256);

    internal void LookedInVain(SharedStore store, string path) => Note(store, path, sha256: null);

    /// <summary>Reads a file of ours, by its path from the root of the repository, and notes it.</summary>
    internal byte[] ReadRepository(string root, string path)
    {
        var bytes = System.IO.File.ReadAllBytes(Path.Combine(root, path));
        MadeFrom(SharedStore.Repository, path, bytes);
        return bytes;
    }

    /// <summary>Says that something is missing or incomplete, and why. Nothing may be left out without this.</summary>
    internal void Unsupported(string subject, string reason) => _unsupported.Add(new(subject, reason));

    /// <summary>Hands the part over. Without this a part does not count.</summary>
    internal void Finish() => System.IO.File.WriteAllBytes(Path.Combine(_folder, HandoverName),
        JsonSerializer.SerializeToUtf8Bytes(new SharedHandover([.. _files.Values], [.. _models], [.. _madeFrom.Values], [.. _unsupported]), SharedDocument.Spelling));

    private void Note(SharedStore store, string path, string? sha256) => _madeFrom[(store, path)] = new(store, path, sha256);

    private string Register(string name, SharedOrigin origin, string? schema)
    {
        var path = $"{_module}/{name}";
        if (!_files.TryAdd(path, new(path, origin, schema))) throw new InvalidOperationException($"{path} is written twice.");
        return path;
    }

    private string OnDisk(string path)
    {
        var place = Path.Combine(_folder, path);
        Directory.CreateDirectory(Path.GetDirectoryName(place)!);
        return place;
    }
}

/// <summary>Our own models: where the repository keeps them and what the export calls them.</summary>
internal static class SharedModels
{
    internal static string InExport(string name) => $"models/{name}.glb";

    internal static string InRepository(string name) => $"runtime/assets/classic/{name}.glb";
}
