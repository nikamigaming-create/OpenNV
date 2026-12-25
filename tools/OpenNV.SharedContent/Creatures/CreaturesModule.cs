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
            .Where(binding => binding.IsOwn).Select(binding => binding.OwnName);
        part.ReadRepository(job.Repository, "runtime/" + ClassicPeople.CastPath);
        var people = ClassicPeople.Known.Select(person => person.Sculpted ?? OwnName(person.Body?.Model)).OfType<string>();
        return new([.. bodies.Concat(people).Distinct().Order(StringComparer.Ordinal).Select(name => Describe(name, job, part))]);
    }

    private static string? OwnName(string? model) => model is not null && OurModels.IsOurs(model) ? OurModels.Name(model) : null;

    private static CreatureModel Describe(string name, ExportJob job, SharedPart part)
    {
        var model = AuthoredModel.Read(part.ReadRepository(job.Repository, SharedModels.InRepository($"{Folder}/{name}.glb")));
        return new(part.Model($"{Folder}/{name}"), model.Nodes, model.Clips, model.FaceShapes.Length > 0 ? model.FaceShapes : null);
    }
}
