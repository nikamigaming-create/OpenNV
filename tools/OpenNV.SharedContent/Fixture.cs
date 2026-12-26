using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Creatures;
using OpenNV.SharedContent.Items;
using OpenNV.SharedContent.Missions;
using OpenNV.SharedContent.People;
using OpenNV.SharedContent.Samples;
using OpenNV.SharedContent.Talk;

namespace OpenNV.SharedContent;

/// <summary>
/// The small export in shared/fixtures. It holds a little of each authored part, a room and a
/// film that are only there to be read, needs no owned game, and is what readers
/// on both sides test themselves with.
/// </summary>
internal static class Fixture
{
    internal const string Game = "fallout-1";

    // Keep two record-built faces in the small example. Gizmo exercises the sculpt,
    // including sharing one file between the people and creature descriptions.
    private static readonly string[] People = ["ian", "gizmo", "katja"], Moves = ["fall_back", "dead_back"], Commands = ["equal", "less", "add", "global_var"], Steps = ["always", "sees", "said", "addObjective", "say", "wait"];

    /// <summary>The games that have a fixture.</summary>
    internal static readonly string[] Games = [Game, TacticsSource.Game];

    private static readonly IContentModule[] Modules =
    [
        new ExcerptModule(new PeopleModule(),
            Excerpt.Of<DescribedPeople>("described", all => new([.. People.Select(script => all.People.Single(person => person.Script == script))])),
            Excerpt.Of<PeopleMoves>("moves", all => new([.. all.Poses.Where(pose => Moves.Contains(pose.Name))], [.. all.Actions.Where(IsChosen)]))),
        new ExcerptModule(new ItemsModule(),
            Excerpt.Of<WeaponModels>("weapons", all => new([.. all.Weapons.Where(weapon => weapon.Model == "models/props/hunting_rifle.glb")]))),
        new ExcerptModule(new CreaturesModule(),
            Excerpt.Of<CreatureModels>("models", all => new([all.Models.Single(body => body.Model == "models/creatures/gizmo.glb")]))),
        new ExcerptModule(new TalkModule(),
            Excerpt.Of<CommandBook>("commands", all => new([.. all.Commands.Where(command => Commands.Contains(command.Name))], []))),
        new SampleWorld(),
        new SampleFilm(),
    ];

    private static readonly IContentModule[] TacticsModules =
    [
        new ExcerptModule(new MissionsModule(),
            Excerpt.Of<StepBook>("steps", all => new([.. all.Conditions.Where(IsChosen)], [.. all.Actions.Where(IsChosen)]))),
    ];

    private static bool IsChosen(StepWord step) => Steps.Contains(step.Name);

    private static bool IsChosen(BodyAction action) =>
        action.Becomes is null && action.Moments.All(moment => moment.Pose is null || Moves.Contains(moment.Pose));

    /// <summary>Writes the fixture anew into a folder that belongs to it.</summary>
    internal static void Write(string repository, string to)
    {
        Write(Game, Modules, repository, to);
        Write(TacticsSource.Game, TacticsModules, repository, to);
    }

    private static void Write(string game, IContentModule[] modules, string repository, string to)
    {
        using var job = new ExportJob(new(game, Install: "", Stage: "", to), repository);
        if (Directory.Exists(job.Folder)) Directory.Delete(job.Folder, recursive: true);
        new Exporter(job, modules).Run([.. modules.Select(module => new ExportChoice(module.Name))], "fixture");
    }
}

/// <summary>A few rows of one part of a module.</summary>
internal sealed record Excerpt(string Part, Func<byte[], object> Choose)
{
    internal static Excerpt Of<T>(string part, Func<T, T> choose) where T : notnull => new(part, written => choose(SharedDocument.Read<T>(written)));
}

/// <summary>A module that holds excerpts, as if there were no more.</summary>
internal sealed class ExcerptModule(IContentModule whole, params Excerpt[] excerpts) : IContentModule
{
    public string Name => whole.Name;

    public int Version => whole.Version;

    public IReadOnlyList<string> Parts(ExportJob job) => [.. excerpts.Select(excerpt => excerpt.Part)];

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        whole.Write(job, parts);
        foreach (var excerpt in excerpts.Where(excerpt => parts.Contains(excerpt.Part)))
        {
            var staging = job.StagingOf(this, excerpt.Part);
            var chosen = excerpt.Choose(File.ReadAllBytes(Path.Combine(staging, Name, $"{excerpt.Part}.json")));
            // Begun anew, the part knows nothing of the whole it was taken from.
            var part = job.Begin(this, excerpt.Part);
            var path = part.Document(excerpt.Part, chosen, SharedOrigin.Authored);
            foreach (var model in ModelsIn(SharedDocument.Parse(File.ReadAllBytes(Path.Combine(staging, path))))) part.Model(model);
            part.Finish();
        }
    }

    private static IEnumerable<string> ModelsIn(JsonNode? node) => node switch
    {
        JsonObject row => row.SelectMany(property => ModelsIn(property.Value)),
        JsonArray list => list.SelectMany(ModelsIn),
        JsonValue text when text.TryGetValue<string>(out var words) && words.StartsWith("models/", StringComparison.Ordinal) => [Path.ChangeExtension(words["models/".Length..], null)],
        _ => [],
    };
}
