using OpenNV.SharedContent;

namespace OpenNV.SharedContentProbe;

/// <summary>
/// What lies in shared/ has to be what the exporter would write today. Models are not kept there: they come with
/// the release that art/models.json names, and export.json holds their hashes.
/// </summary>
internal static class KeptFiles
{
    internal static readonly string Shared = Path.Combine(OurRepository.Root, "shared");
    internal static readonly string Fixture = Path.Combine(Shared, "fixtures", OpenNV.SharedContent.Fixture.Game);

    /// <summary>Checks the kept files and returns the same fixture with its models, for the checks that follow.</summary>
    internal static string Check(Scratch scratch)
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
            var whole = Path.Combine(today, game);
            Expect.None(Differences(Path.Combine(Shared, "fixtures", game), whole), "Run the command fixture");
            Expect.None(new ExportCheck(whole, Shared).Run(forPackage: true), $"The fixture of {game}");
        }
        NoticesChangedSchemas(scratch);
        return Path.Combine(today, OpenNV.SharedContent.Fixture.Game);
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
        static HashSet<string> WithoutModels(string folder) =>
            [.. ExportFolder.Files(folder).Where(file => !file.StartsWith("models/", StringComparison.Ordinal))];
        var (before, now) = (WithoutModels(kept), WithoutModels(today));
        return before.Except(now).Select(file => $"{file} is no longer written.")
            .Concat(now.Except(before).Select(file => $"{file} is new."))
            .Concat(now.Intersect(before).Where(file => !File.ReadAllBytes(Path.Combine(kept, file)).AsSpan().SequenceEqual(File.ReadAllBytes(Path.Combine(today, file))))
                .Select(file => $"{file} has changed."));
    }
}
