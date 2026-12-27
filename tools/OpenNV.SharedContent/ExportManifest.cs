using System.Security.Cryptography;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent;

/// <summary>A file of the export as it lies there.</summary>
internal sealed record ExportedFile(string Path, long Bytes, string Sha256, SharedOrigin Origin, string? Schema = null)
{
    internal static ExportedFile Describe(string onDisk, string path, SharedOrigin origin, string? schema = null)
    {
        using var stream = File.OpenRead(onDisk);
        return new(path, stream.Length, Convert.ToHexStringLower(SHA256.HashData(stream)), origin, schema);
    }

    /// <summary>Whether the file still lies in the export the way it was written.</summary>
    internal bool IsIntact(string folder)
    {
        var place = System.IO.Path.Combine(folder, Path);
        return File.Exists(place) && Describe(place, Path, Origin, Schema) == this;
    }
}

/// <summary>One part: its files, the models it names, everything it was made from, and how much it could not say.</summary>
internal sealed record ExportedPart(string Name, ExportedFile[] Files, string[] Models, SharedInput[] MadeFrom, int Unsupported,
    int? ModuleVersion = null);

/// <summary>One module. Missing names the parts the game has that this export does not hold.</summary>
internal sealed record ExportedModule(string Name, int Version, ExportedPart[] Parts, string[] Missing);

/// <summary>What an export of one game holds. Readers pin this file by its hash, so it says nothing that changes without the content.</summary>
[SharedDocument("export")]
internal sealed record ExportManifest(string Game, int Exporter, string SourceRevision, ExportedModule[] Modules, ExportedFile[] Models)
{
    internal const string FileName = "export.json";

    internal IEnumerable<ExportedFile> Files => Modules.SelectMany(module => module.Parts).SelectMany(part => part.Files).Concat(Models);

    internal ExportedModule? Module(string name) => Modules.FirstOrDefault(module => module.Name == name);

    internal static ExportManifest Read(string folder) => SharedDocument.Read<ExportManifest>(File.ReadAllBytes(System.IO.Path.Combine(folder, FileName)));

    internal static ExportManifest? ReadIfPresent(string folder) => File.Exists(System.IO.Path.Combine(folder, FileName)) ? Read(folder) : null;

    internal void Write(string folder) => File.WriteAllBytes(System.IO.Path.Combine(folder, FileName), SharedDocument.Write(this));
}

/// <summary>What a part could not say, one row for each thing.</summary>
[SharedDocument("unsupported")]
internal sealed record UnsupportedList(SharedUnsupported[] Unsupported);
