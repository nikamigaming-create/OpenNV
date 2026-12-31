using System.Text.Json;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent;

/// <summary>
/// Makes the parts that are asked for and out of date, and collects them. Every part is first made in a folder of its own. Only
/// when all are complete do they take the place of the older ones, so that a run that fails leaves the export as it was.
/// </summary>
internal sealed class Exporter(ExportJob job, IReadOnlyList<IContentModule> modules, bool force = false)
{
    /// <summary>Raised when the exporter itself writes the same content differently.</summary>
    internal const int Version = 1;

    private readonly List<(string Made, string Place)> _finished = [];

    internal void Run(IReadOnlyList<ExportChoice> choices, string sourceRevision)
    {
        var older = ExportManifest.ReadIfPresent(job.Folder);
        Directory.CreateDirectory(job.Folder);
        var exported = modules.Select(module => Export(module, choices, older)).OfType<ExportedModule>().ToArray();
        // Parts that stay as they are were looked through when they were made, but their models may be gone since.
        foreach (var part in (older?.Modules ?? []).SelectMany(module => module.Parts).Intersect(exported.SelectMany(module => module.Parts)))
            MissingModels.Refuse(job.Repository, part.Models, job.Folder, part.Files.Where(file => file.Schema is not null).Select(file => file.Path));
        foreach (var (made, place) in _finished)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(place)!);
            Publish(made, place);
        }
        var models = CopyModels(exported);
        var manifest = new ExportManifest(job.Game, Version, sourceRevision, exported, models);
        manifest.Write(job.Folder);
        RemoveLeftovers(older, manifest);
    }

    // Windows denies replacement during even a short read of a mapped
    // buffer by a second tool. Keep the staged file and retry only transient
    // sharing/access errors. A persistent lock still fails the export.
    private static void Publish(string made, string place)
    {
        for (int attempt = 0; ; ++attempt)
        {
            try
            {
                File.Move(made, place, overwrite: true);
                return;
            }
            catch (Exception ex) when (OperatingSystem.IsWindows() && attempt < 8 &&
                (ex is IOException or UnauthorizedAccessException) && (ex.HResult & 0xffff) is 5 or 32 or 33 &&
                File.Exists(made) && File.Exists(place))
            {
                Thread.Sleep(Math.Min(1000, 50 << attempt));
            }
        }
    }

    /// <summary>The module after this run: chosen parts are made where they are out of date, the others stay as they are.</summary>
    private ExportedModule? Export(IContentModule module, IReadOnlyList<ExportChoice> choices, ExportManifest? older)
    {
        var before = older?.Module(module.Name);
        var chosen = choices.Where(choice => choice.Module == module.Name).ToArray();
        if (chosen.Length == 0) return before;

        var all = module.Parts(job);
        var unknown = chosen.Select(choice => choice.Part).OfType<string>().Except(all).ToArray();
        if (unknown.Length > 0) throw new ArgumentException($"{module.Name} has no part {string.Join(", ", unknown)}.");
        var wanted = chosen.Any(choice => choice.Part is null) ? all : [.. chosen.Select(choice => choice.Part!).Distinct()];

        // A partial export can leave older parts in place. Record their
        // actual version before the enclosing module advances.
        var kept = (before?.Parts ?? []).Where(part => all.Contains(part.Name))
            .Select(part => part.ModuleVersion is null && before?.Version != module.Version ? part with { ModuleVersion = before?.Version } : part)
            .ToDictionary(part => part.Name);
        var stale = wanted.Where(name => force || !IsCurrent(kept.GetValueOrDefault(name), before, module, older)).ToArray();
        if (stale.Length > 0) module.Write(job, stale);
        foreach (var name in stale) kept[name] = Collect(module, name);

        Console.WriteLine($"OPENNV_SHARED_EXPORT game={job.Game} module={module.Name} parts={all.Count} written={stale.Length} " +
            $"unchanged={wanted.Count - stale.Length} files={kept.Values.Sum(part => part.Files.Length)} unsupported={kept.Values.Sum(part => part.Unsupported)}");
        return new(module.Name, module.Version, [.. all.Where(kept.ContainsKey).Select(name => kept[name])], [.. all.Where(name => !kept.ContainsKey(name))]);
    }

    private bool IsCurrent(ExportedPart? part, ExportedModule? before, IContentModule module, ExportManifest? older) =>
        part is not null && older!.Exporter == Version && (part.ModuleVersion ?? before!.Version) == module.Version
        && job.Hashes.AreUnchanged(part.MadeFrom) && part.Files.All(file => file.IsIntact(job.Folder));

    /// <summary>Looks through a finished part and has its files wait until the others are finished too.</summary>
    private ExportedPart Collect(IContentModule module, string name)
    {
        var staging = job.StagingOf(module, name);
        var handover = JsonSerializer.Deserialize<SharedHandover>(File.ReadAllBytes(Path.Combine(staging, SharedPart.HandoverName)), SharedDocument.Spelling)!;
        MissingModels.Refuse(job.Repository, handover.Models, staging, handover.Files.Where(file => file.Schema is not null).Select(file => file.Path));
        var files = handover.Files.ToList();
        if (handover.Unsupported.Length > 0) files.Add(WriteUnsupported(module, name, staging, handover.Unsupported));
        _finished.AddRange(files.Select(file => (Path.Combine(staging, file.Path), Path.Combine(job.Folder, file.Path))));
        return new(name, [.. files.Select(file => ExportedFile.Describe(Path.Combine(staging, file.Path), file.Path, file.Origin, file.Schema))],
            handover.Models, handover.MadeFrom, handover.Unsupported.Length);
    }

    private static SharedFile WriteUnsupported(IContentModule module, string part, string staging, SharedUnsupported[] rows)
    {
        var path = $"{module.Name}/unsupported/{part}.json";
        var place = Path.Combine(staging, path);
        Directory.CreateDirectory(Path.GetDirectoryName(place)!);
        var document = new UnsupportedList(rows);
        File.WriteAllBytes(place, SharedDocument.Write(document));
        // The rows may name things of the owned game.
        return new(path, SharedOrigin.Local, SharedDocument.Kind(typeof(UnsupportedList)).Schema);
    }

    private ExportedFile[] CopyModels(ExportedModule[] exported)
    {
        var names = exported.SelectMany(module => module.Parts).SelectMany(part => part.Models).Distinct().Order(StringComparer.Ordinal);
        return [.. names.Select(CopyModel)];
    }

    private ExportedFile CopyModel(string name)
    {
        var path = SharedModels.InExport(name);
        var source = ExportedFile.Describe(Path.Combine(job.Repository, SharedModels.InRepository(name)), path, SharedOrigin.Authored);
        if (source.IsIntact(job.Folder)) return source;
        var place = Path.Combine(job.Folder, path);
        Directory.CreateDirectory(Path.GetDirectoryName(place)!);
        File.Copy(Path.Combine(job.Repository, SharedModels.InRepository(name)), place, overwrite: true);
        return source;
    }

    /// <summary>Takes away what the older export held and this one does not. Files the exporter did not write are never touched.</summary>
    private void RemoveLeftovers(ExportManifest? older, ExportManifest manifest)
    {
        var held = manifest.Files.Select(file => file.Path).ToHashSet(StringComparer.OrdinalIgnoreCase);
        foreach (var file in older?.Files.Where(file => !held.Contains(file.Path)) ?? [])
            File.Delete(Path.Combine(job.Folder, file.Path));
    }
}

/// <summary>What the command line picks: a whole module, or one part of it.</summary>
internal sealed record ExportChoice(string Module, string? Part = null)
{
    internal static ExportChoice Parse(string text)
    {
        var halves = text.Split('/', 2);
        return new(halves[0], halves.Length == 2 ? halves[1] : null);
    }
}

/// <summary>The files of an export as they lie on disk.</summary>
internal static class ExportFolder
{
    /// <summary>Every file by its path from the folder, without the parts that are still being made.</summary>
    internal static IEnumerable<string> Files(string folder) => Directory.EnumerateFiles(folder, "*", SearchOption.AllDirectories)
        .Select(file => Path.GetRelativePath(folder, file).Replace('\\', '/'))
        .Where(file => !file.StartsWith(".staging/", StringComparison.Ordinal));
}
