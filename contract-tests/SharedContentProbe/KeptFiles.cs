using OpenNV.SharedContent;

namespace OpenNV.SharedContentProbe;

/// <summary>What lies in shared/ has to be what the exporter would write today.</summary>
internal static class KeptFiles
{
    internal static readonly string Shared = Path.Combine(OurRepository.Root, "shared");
    internal static readonly string Fixture = Path.Combine(Shared, "fixtures", OpenNV.SharedContent.Fixture.Game);

    internal static void Check(Scratch scratch)
    {
        Expect.None(SchemaFiles.Drift(Path.Combine(Shared, "schemas")), "Run the command schemas");
        var today = scratch.Folder();
        OpenNV.SharedContent.Fixture.Write(OurRepository.Root, today);
        var sample = ExportManifest.Read(Path.Combine(today, OpenNV.SharedContent.Fixture.Game));
        var users = sample.Modules.Where(module => module.Parts.Any(part => part.Models.Contains("creatures/gizmo.glb")));
        Expect.That(users.Select(module => module.Name).Order().SequenceEqual(["creatures", "people"])
            && sample.Models.Count(file => file.Path == "models/creatures/gizmo.glb") == 1,
            "The same sculpt used by two modules should be written only once.");
        foreach (var game in OpenNV.SharedContent.Fixture.Games)
        {
            var kept = Path.Combine(Shared, "fixtures", game);
            Expect.None(new ExportCheck(kept, Shared).Run(forPackage: true), $"The fixture of {game}");
            Expect.None(Differences(kept, Path.Combine(today, game)), "Run the command fixture");
        }
        NoticesChangedSchemas(scratch);
    }

    private static void NoticesChangedSchemas(Scratch scratch)
    {
        var schemas = scratch.CopyOf(Path.Combine(Shared, "schemas"));
        File.Delete(Path.Combine(schemas, "export.v1.json"));
        File.AppendAllText(Path.Combine(schemas, "people.moves.v1.json"), " ");
        File.WriteAllText(Path.Combine(schemas, "people.shoes.v1.json"), "{}");
        Expect.That(SchemaFiles.Drift(schemas).Count() == 3, "A changed, a missing and a needless schema were not all noticed.");
    }

    private static IEnumerable<string> Differences(string kept, string today)
    {
        var (before, now) = (ExportFolder.Files(kept).ToHashSet(), ExportFolder.Files(today).ToHashSet());
        return before.Except(now).Select(file => $"{file} is no longer written.")
            .Concat(now.Except(before).Select(file => $"{file} is new."))
            .Concat(now.Intersect(before).Where(file => !File.ReadAllBytes(Path.Combine(kept, file)).AsSpan().SequenceEqual(File.ReadAllBytes(Path.Combine(today, file))))
                .Select(file => $"{file} has changed."));
    }
}
