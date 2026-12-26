using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.People;

/// <summary>
/// Who lives in a game. One part holds our descriptions, one our poses, one how the described look in the owned New Vegas, and each map has one
/// for everybody who stands on it.
/// </summary>
internal sealed class PeopleModule : IContentModule
{
    private const string Described = "described", Moves = "moves", Looks = "looks";

    public string Name => "people";

    public int Version => 2;

    public IReadOnlyList<string> Parts(ExportJob job) => [Described, Moves, Looks, .. new ClassicMapCatalog(job.Owned, job.Game).Maps.Select(SharedIdentity.MapName)];

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        foreach (var name in parts)
        {
            var part = job.Begin(this, name);
            part.ReadRepository(job.Repository, "runtime/" + ClassicPeople.CastPath);
            var (document, origin) = name switch
            {
                Described => ((object)Describe(job.Game, part), SharedOrigin.Authored),
                Moves => (new MovesWriter(job, part).Write(), SharedOrigin.Authored),
                Looks => (Look(job, part), SharedOrigin.Local),
                _ => (new PlacedPeopleWriter(job, part).Write($"maps/{name}.map"), SharedOrigin.Local),
            };
            part.Document(name is Described or Moves or Looks ? name : $"placed/{name}", document, origin);
            part.Finish();
        }
    }

    private static IEnumerable<ClassicPerson> Cast(string game) => ClassicPeople.Known.Where(person => person.Campaign == game);

    private static DescribedPeople Describe(string game, SharedPart part) => new([.. Cast(game).Select(person => new DescribedPerson(
        person.Identity, person.Script, person.Who, person.Female, person.Age, person.Height, person.Shoulders, person.Waist, person.Map,
        person.Years, person.Features, person.Wears, person.Glows,
        person.Paint is { } paint ? part.Picture($"people/{paint}") : null,
        person.Stance,
        person.Sculpted is { } sculpted ? part.Model($"creatures/{sculpted}") : null,
        person.Head is { } head ? part.Model($"heads/{head}") : null,
        person.Voice is { } voice ? new(voice.Like, voice.Depth, voice.Age, voice.Pace, voice.Accent, voice.Manner) : null))]);

    private static PeopleLooks Look(ExportJob job, SharedPart part)
    {
        var stage = new PeopleStage(job, part);
        return new([.. Cast(job.Game).Select(person => Look(person, stage, part))]);
    }

    private static PersonLook Look(ClassicPerson person, PeopleStage stage, SharedPart part)
    {
        var dressed = person.Face is null ? null : stage.Dressing.Portray(person);
        if (dressed is { Appearance.CanConstruct: false }) part.Unsupported(person.Identity, string.Join("; ", dressed.Appearance.Blockers));
        var voice = person.Voice is null ? null : ClassicVoices.For(person.Campaign, new(person.Key, 0, person.Female, ClassicKind.Man, person.Age == "old", person));
        return new(person.Identity,
            dressed is null ? null : stage.Writer.Human(dressed),
            person.Body is { } body ? stage.Writer.Creature(body) : null,
            voice is null ? null : new(voice.Id, voice.Pitch, voice.Seed));
    }
}
