using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent;

namespace OpenNV.SharedContentProbe;

/// <summary>A second export makes only what has changed, and one that fails changes nothing.</summary>
internal static class RepeatedExports
{
    internal static void Check(Scratch scratch)
    {
        var (repository, to) = (scratch.Folder(), scratch.Folder());
        var rooms = new Rooms();
        void Expects(string why, params string[] made)
        {
            rooms.Made.Clear();
            Run(rooms, repository, to);
            Expect.That(rooms.Made.SequenceEqual(made), $"{why}: made {string.Join(", ", rooms.Made)}.");
        }

        File.WriteAllText(Path.Combine(repository, "hall"), "wide");
        File.WriteAllText(Path.Combine(repository, "cellar"), "dark");
        Expects("The first export makes everything", "hall", "cellar");
        Expects("Nothing has changed");

        File.WriteAllText(Path.Combine(repository, "cellar"), "bright");
        Expects("One input has changed", "cellar");

        var hall = Path.Combine(to, "fallout-1", "talk", "hall.json");
        File.AppendAllText(hall, " ");
        Expects("One file of the export was changed by hand", "hall");

        rooms.Version++;
        Expects("The module writes otherwise", "hall", "cellar");

        FailureLeavesTheOlderExport(rooms, repository, to);
        MissingModelNamesItsUser(rooms, repository, to);

        rooms.Names = ["cellar"];
        Expects("A part is gone");
        Expect.That(!File.Exists(hall), "The file of a part that is gone was left behind.");
    }

    private static void FailureLeavesTheOlderExport(Rooms rooms, string repository, string to)
    {
        var folder = Path.Combine(to, "fallout-1");
        var before = ExportFolder.Files(folder).ToDictionary(file => file, file => File.ReadAllText(Path.Combine(folder, file)));
        File.WriteAllText(Path.Combine(repository, "hall"), "narrow");
        File.Move(Path.Combine(repository, "cellar"), Path.Combine(repository, "away"));
        try
        {
            Run(rooms, repository, to);
            throw new InvalidDataException("An export without its input went through.");
        }
        catch (FileNotFoundException)
        {
            Expect.That(before.All(file => File.ReadAllText(Path.Combine(folder, file.Key)) == file.Value), "A failed export changed the older one.");
        }
        File.WriteAllText(Path.Combine(repository, "hall"), "wide");
        File.Move(Path.Combine(repository, "away"), Path.Combine(repository, "cellar"));
    }

    // The part that needs the model is up to date, so that nothing but its older document can say who that is.
    private static void MissingModelNamesItsUser(Rooms rooms, string repository, string to)
    {
        var model = Path.Combine(repository, SharedModels.InRepository("props/lamp.glb"));
        Directory.CreateDirectory(Path.GetDirectoryName(model)!);
        File.WriteAllText(model, "a lamp");
        rooms.Lamp = "hall";
        rooms.Version++;
        Run(rooms, repository, to);

        File.Delete(model);
        File.WriteAllText(Path.Combine(repository, "cellar"), "darker");
        try
        {
            Run(rooms, repository, to);
            throw new InvalidDataException("An export without its model went through.");
        }
        catch (FileNotFoundException error)
        {
            Expect.That(error.Message.StartsWith("fallout-1/talk/hall needs", StringComparison.Ordinal), $"Nobody learns who needs the model: {error.Message}");
        }
        rooms.Lamp = null;
        rooms.Version++;
        Run(rooms, repository, to);
    }

    private static void Run(IContentModule module, string repository, string to)
    {
        using var job = new ExportJob(new("fallout-1", Install: "", Stage: "", to), repository);
        new Exporter(job, [module]).Run([new ExportChoice(module.Name)], "a try");
    }

    /// <summary>A module with one part for each room, made from one file.</summary>
    private sealed class Rooms : IContentModule
    {
        internal List<string> Made { get; } = [];

        internal string[] Names { get; set; } = ["hall", "cellar"];

        /// <summary>The room that is lit by a model.</summary>
        internal string? Lamp { get; set; }

        public string Name => "talk";

        public int Version { get; set; } = 1;

        public IReadOnlyList<string> Parts(ExportJob job) => Names;

        public void Write(ExportJob job, IReadOnlyList<string> parts)
        {
            foreach (var name in parts)
            {
                var part = job.Begin(this, name);
                var said = System.Text.Encoding.UTF8.GetString(part.ReadRepository(job.Repository, name));
                part.Document(name, new LitRoom($"fallout-1/talk/{name}", said, name == Lamp ? part.Model("props/lamp") : null), SharedOrigin.Authored);
                part.Finish();
                Made.Add(name);
            }
        }
    }
}

[SharedDocument("talk.room")]
internal sealed record LitRoom(string Id, string Light, string? Lamp);
