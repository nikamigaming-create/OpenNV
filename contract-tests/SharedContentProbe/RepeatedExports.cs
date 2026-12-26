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

        public string Name => "talk";

        public int Version { get; set; } = 1;

        public IReadOnlyList<string> Parts(ExportJob job) => Names;

        public void Write(ExportJob job, IReadOnlyList<string> parts)
        {
            foreach (var name in parts)
            {
                var part = job.Begin(this, name);
                var said = System.Text.Encoding.UTF8.GetString(part.ReadRepository(job.Repository, name));
                part.Document(name, new UnsupportedList([new(name, said)]), SharedOrigin.Authored);
                part.Finish();
                Made.Add(name);
            }
        }
    }
}
