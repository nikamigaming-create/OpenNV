using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Someone or something of a mission that has a solid body: either a person or a thing.</summary>
internal sealed record TacticsBody(TacticsEntity Entity, TacticsPerson? Person, TacticsThing? Thing)
{
    internal static List<TacticsBody> All(TacticsCast cast, TacticsMission mission, bool withPeople)
    {
        var people = withPeople ? cast.People.ToDictionary(person => person.Sprite, StringComparer.OrdinalIgnoreCase) : [];
        var things = cast.Things.ToDictionary(thing => thing.Sprite, StringComparer.OrdinalIgnoreCase);
        var bodies = new List<TacticsBody>();
        foreach (var entity in mission.Entities.Where(entity => entity.Kind == "Actor" && entity.Has("Sprite") && entity.Has("frame")))
        {
            var sprite = entity.Text("Sprite");
            var (person, thing) = (people.GetValueOrDefault(sprite), things.GetValueOrDefault(sprite));
            if (person is not null || thing is not null) bodies.Add(new(entity, person, thing));
        }
        return bodies;
    }
}
