using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

// Scan the content source used by play. Different installations commonly
// contain different NIFs with the same path AND the same BSA file name.
internal static class SelectedMeshContracts
{
    private static readonly HashSet<string> Kinds = new(StringComparer.OrdinalIgnoreCase)
    {
        ".nif", ".btr", ".bto", ".spt", ".kf", ".egm", ".tri", ".egt",
    };

    internal static void Run(string installation, string campaign, string plugins, string archiveIni, string[] layers)
    {
        var active = File.ReadLines(plugins).Select(line => line.Trim())
            .Where(line => line.Length > 0 && !line.StartsWith('#')).ToArray();
        using var source = RuntimeLiveContentSource.Open(installation, campaign, layers, active, archiveIni,
            includeImplicitPlugins: false);
        source.ArchiveWarmup.GetAwaiter().GetResult();
        var roots = source.LooseFiles.Roots;
        int LayerOf(string file)
        {
            for (var i = roots.Count - 1; i >= 0; --i)
                if (file.StartsWith(roots[i] + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                    return i;
            throw new InvalidDataException("Resolved model outside the configured layers.");
        }
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            plugins = source.PluginSources.Select(p => p.Name),
            archiveOrder = source.ArchivePaths.Select(p => (object)new { layer = LayerOf(p), name = Path.GetFileName(p) }),
            layers = roots.Select(Path.GetFileName),
        }));

        var files = source.ResourcePathsUnder("meshes").Concat(source.ResourcePathsUnder("trees"))
            .Where(n => Kinds.Contains(Path.GetExtension(n)))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .Select(name =>
            {
                if (!source.TryResolve(name, null, out var winner)) throw new FileNotFoundException(name);
                var (file, offset, _, _) = source.ResourceExtent(winner);
                return (name, winner, layer: LayerOf(file), archive: winner.Contains("::", StringComparison.Ordinal)
                    ? Path.GetFileName(file) : "loose", offset);
            })
            .OrderBy(r => r.layer).ThenBy(r => r.archive, StringComparer.OrdinalIgnoreCase).ThenBy(r => r.offset).ToArray();
        var resolved = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
        int missing = 0, failures = 0, meshes = 0;
        foreach (var (name, winner, layer, archive, _) in files)
        {
            var absent = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int textureSlots = 0;
            string? issue = null;
            try
            {
                if (Path.GetExtension(name).ToLowerInvariant() is ".nif" or ".btr" or ".bto")
                {
                    ++meshes;
                    if (!source.TryRead(name, null, out var data, out var read) || winner != read)
                        throw new InvalidDataException("Winner changed between model lookup and read.");
                    var nif = FalloutNifFile.Read(data);
                    foreach (var block in nif.Blocks)
                    {
                        if (block.TypeName != "BSShaderTextureSet") continue;
                        var set = (FalloutNifShaderTextureSet)nif.ReadObject(block.Index);
                        foreach (var path in set.Textures)
                        {
                            if (string.IsNullOrWhiteSpace(path)) continue;
                            ++textureSlots;
                            var key = FalloutNifSurfaceInputs.TexturePath(path);
                            if (!resolved.TryGetValue(key, out var found))
                                resolved.Add(key, found = source.TryResolve(key, null, out _));
                            if (!found) absent.Add(key);
                        }
                    }
                    if (absent.Count != 0) ++missing;
                }
            }
            catch (Exception e) when (e is not OutOfMemoryException)
            {
                ++failures;
                issue = e.Message;
            }
            Console.WriteLine(JsonSerializer.Serialize(new { name, layer, origin = archive, textureSlots, absent, issue }));
        }
        Console.WriteLine(JsonSerializer.Serialize(new { files = files.Length, meshes, missing, failures,
            texturePaths = resolved.Count, unresolved = resolved.Count(p => !p.Value) }));
        if (files.Length == 0 || meshes == 0 || failures != 0 || missing != 0) Environment.ExitCode = 1;
    }
}
