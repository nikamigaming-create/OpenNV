using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent.Models;

namespace OpenNV.SharedContent.Creatures;

/// <summary>Bodies of animals, machines and unlike people, and the original's records of all who live.</summary>
internal sealed class CreaturesModule : IContentModule
{
    private const string Models = "models", Catalog = "catalog", Critters = "critters";
    private const string Folder = "creatures";

    public string Name => "creatures";

    public int Version => 1;

    public IReadOnlyList<string> Parts(ExportJob job) => [Models, Catalog, Critters];

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        foreach (var name in parts)
        {
            var part = job.Begin(this, name);
            var (document, origin) = name switch
            {
                Models => ((object)DescribeModels(job, part), SharedOrigin.Authored),
                Catalog => (new CreatureCatalogWriter(job, part).Write(), SharedOrigin.Local),
                Critters => (new CritterWriter(job, part).Write(), SharedOrigin.Local),
                _ => throw new ArgumentException($"The module has no part {name}."),
            };
            part.Document(name, document, origin);
            part.Finish();
        }
    }

    private static CreatureModels DescribeModels(ExportJob job, SharedPart part)
    {
        var bodies = ClassicCreatureRecipe.Read(part.ReadRepository(job.Repository, "runtime/" + ClassicCreatureRecipe.Path)).Bindings
            .Where(binding => binding.IsOwn).Select(binding => (Name: binding.OwnName, User: SharedIdentity.Creature(job.Game, binding.ArtBase)));
        part.ReadRepository(job.Repository, "runtime/" + ClassicPeople.CastPath);
        var people = ClassicPeople.Known.Select(person => (Name: person.Sculpted ?? OwnName(person.Body?.Model), User: person.Identity))
            .Where(person => person.Name is not null).Select(person => (Name: person.Name!, person.User));
        return new([.. bodies.Concat(people).DistinctBy(body => body.Name).OrderBy(body => body.Name, StringComparer.Ordinal)
            .Select(body => Describe(body.Name, body.User, job, part))]);
    }

    private static string? OwnName(string? model) => model is not null && OurModels.IsOurs(model) ? OurModels.Name(model) : null;

    private static CreatureModel Describe(string name, string user, ExportJob job, SharedPart part)
    {
        var model = AuthoredModel.Read($"{Folder}/{name}.glb", user, job, part);
        return new(part.Model($"{Folder}/{name}"), model.Nodes, model.Clips, model.FaceShapes.Length > 0 ? model.FaceShapes : null);
    }
}
