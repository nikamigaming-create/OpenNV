using System.Security.Cryptography;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>The player's New Vegas data, as parts of the export speak of it. A file that several parts were made from is read once.</summary>
internal sealed class StageFiles(string folder, ClassicOwnedWorldAssets assets)
{
    private readonly string _folder = folder.Replace('\\', '/').TrimEnd('/') + "/";
    private readonly Dictionary<string, SharedInput> _known = [];

    /// <summary>The path that the game itself knows a file by, or nothing where the file is not from there. An archive's file is given as "archive::path".</summary>
    internal string? Inside(string source)
    {
        source = source.Replace('\\', '/');
        if (!source.StartsWith(_folder, StringComparison.OrdinalIgnoreCase)) return null;
        var archived = source.IndexOf("::", StringComparison.Ordinal);
        return (archived < 0 ? source[_folder.Length..] : source[(archived + 2)..]).ToLowerInvariant();
    }

    internal void Note(SharedPart part, string path)
    {
        if (!_known.TryGetValue(path, out var input))
            _known[path] = input = new(SharedStore.Stage, path, Convert.ToHexStringLower(SHA256.HashData(assets.Read(path))));
        part.MadeFrom(input);
    }
}
