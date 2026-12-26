using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>Fallout Tactics: its missions, everybody and everything in them, its rules and its campaign.</summary>
internal sealed class MissionsModule : IContentModule
{
    internal const string Steps = "steps";
    private const string Entities = "entities", Rules = "rules", Texts = "texts", Campaign = "campaign", Sounds = "sounds", Films = "films";

    public string Name => "missions";

    public int Version => 1;

    /// <summary>Every mission is a part of its own, called like its file.</summary>
    public IReadOnlyList<string> Parts(ExportJob job) => [Steps, Entities, Rules, Texts, Campaign, Sounds, Films, .. MissionFiles(job).Keys];

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        foreach (var name in parts)
        {
            var part = job.Begin(this, name);
            // What we say about the steps is ours and is made without the game.
            if (name == Steps) part.Document(name, StepWriter.ReadBook(job, part), SharedOrigin.Authored);
            else WriteOwned(job, part, name);
            part.Finish();
        }
    }

    private static void WriteOwned(ExportJob job, SharedPart part, string name)
    {
        var writer = new GameWriter(job.Tactics.OpenFor(part), part);
        object document = name switch
        {
            Entities => writer.Entities(),
            Rules => writer.Rules(),
            Texts => writer.Texts(),
            Campaign => writer.Campaign(),
            Sounds => writer.Sounds(),
            Films => writer.Films(),
            _ => new MissionWriter(job.Tactics.Content, part, MissionFiles(job)[name]).Write(name),
        };
        part.Document(name, document, SharedOrigin.Local);
    }

    /// <summary>The files of all missions by the last part of their identity.</summary>
    private static SortedDictionary<string, string> MissionFiles(ExportJob job)
    {
        var files = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var file in job.Tactics.Content.Install.Files(".mis")) files.Add(SharedIdentity.Mission(job.Game, file).Split('/')[^1], file);
        return files;
    }
}
