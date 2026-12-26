using System.Security.Cryptography;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Missions;

namespace OpenNV.SharedContent;

/// <summary>Tells whether the things a part was made from are still the same. Each of them is read once in a run.</summary>
internal sealed class InputHashes(ExportJob job)
{
    private readonly Dictionary<(SharedStore Store, string Path), string?> _known = [];

    internal bool AreUnchanged(IEnumerable<SharedInput> inputs) => inputs.All(input => Of(input.Store, input.Path) == input.Sha256);

    /// <summary>Null where there is no such file.</summary>
    internal string? Of(SharedStore store, string path)
    {
        if (_known.TryGetValue((store, path), out var known)) return known;
        return _known[(store, path)] = store switch
        {
            SharedStore.Game => HashOfGameFile(path),
            SharedStore.Installation => HashOfFile(Path.Combine(job.Request.Install, path)),
            SharedStore.Stage => HashOfStageFile(path),
            SharedStore.Repository => HashOfFile(Path.Combine(job.Repository, path)),
            SharedStore.Overlay => job.Request.LocalFaces is { } faces ? HashOfFile(faces) : null,
            _ => throw new InvalidDataException($"Nothing is kept in {store}."),
        };
    }

    private string? HashOfGameFile(string path)
    {
        if (job.Game == TacticsSource.Game) return job.Tactics.HashOf(path);
        try { return Convert.ToHexStringLower(SHA256.HashData(job.Owned.Read(path, out _))); }
        catch (FileNotFoundException) { return null; }
    }

    // Whole plugins are large and lie beside the archives, so they are not read through the cache.
    private string? HashOfStageFile(string path) => HashOfFile(Path.Combine(job.Request.Stage, path))
        ?? (job.Stage.TryRead(path, null, out var bytes, out _) ? Convert.ToHexStringLower(SHA256.HashData(bytes)) : null);

    private static string? HashOfFile(string path)
    {
        if (!File.Exists(path)) return null;
        using var stream = File.OpenRead(path);
        return Convert.ToHexStringLower(SHA256.HashData(stream));
    }
}
