using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>Writes what belongs to the game as a whole and to no single mission.</summary>
internal sealed class GameWriter(TacticsContent content, SharedPart part)
{
    private const string Whole = TacticsSource.Game;

    internal EntityCatalog Entities()
    {
        var things = new ThingWriter(content, part, mission: null);
        var files = content.Install.Files(".ent").Concat(content.Install.Files(".chr"));
        return new([.. files.Select(file => Entity(things, file))]);
    }

    private EntityFile Entity(ThingWriter things, string file)
    {
        var id = ThingWriter.NameEntity(file);
        var entity = TacticsEntity.ReadFile(content.Install.Read(file), file);
        var alone = new TacticsEntityReader(new Dictionary<int, TacticsEntity>());
        var unknown = new TacticsUnknowns();
        var written = new EntityFile(id, file);
        if (entity.Kind == "Actor")
        {
            var actor = TacticsActor.Read(entity, alone);
            unknown.Add(actor);
            written = written with { Person = things.Person(actor), Description = Describe(actor.Placed) };
        }
        else if (entity.Kind == "Controller")
        {
            var orders = TacticsOrders.Read(entity);
            unknown.Add(entity.Kind, orders.Placed.NotUnderstood);
            written = written with { Orders = things.Orders(orders) };
        }
        else if (TacticsItem.Kinds.Contains(entity.Kind))
        {
            var item = TacticsItem.Read(entity, alone);
            unknown.Add(item);
            written = written with { Item = things.Item(item), Description = Describe(item.Placed) };
        }
        else
        {
            var fixture = TacticsFixture.Read(entity, alone);
            unknown.Add(fixture);
            written = written with { Fixture = things.Fixture(fixture), Description = Describe(fixture.Placed) };
        }
        unknown.Add("", alone.NotUnderstood);
        foreach (var (what, times) in unknown.Counts) part.Unsupported(id, $"Not understood: {what}, {times} times.");
        return written;
    }

    private string? Describe(TacticsPlaced placed) => placed.Name is { } name ? content.Texts.NameOf(name)?.Description : null;

    internal GameRules Rules()
    {
        var (tables, texts) = (content.Tables, content.Texts);
        part.Unsupported(Whole, "What a running game packs away for itself in people, their minds, their orders and vehicles. It is not read.");
        part.Unsupported(Whole, "What the kinds and numbers of marks on the small map mean, which colour of a mission's light is the shadow, and the two lists of numbers that tie tiles together, which are not in the export.");
        part.Unsupported(Whole, "What only the program knows: prices in action points, the reputation for each rank and the usual values of whatever its files leave out.");
        return new([.. tables.Races], tables.Stats, tables.HitPlaces, [.. tables.Punches], [.. tables.Kicks], [.. texts.Skills], [.. texts.Perks], [.. texts.Traits], [.. texts.Ranks],
            tables.Demeanours, [.. tables.Natures], [.. tables.Reactions]);
    }

    internal GameTexts Texts()
    {
        foreach (var (name, file) in content.Texts.Files.Where(file => file.Value.NotUnderstood.Count > 0))
            part.Unsupported(Whole, $"{file.NotUnderstood.Count} pieces of {name}.txt that belong to no key.");
        part.Unsupported(Whole, "The pages without keys: credits, the list of keys on the keyboard, and what the game says of perks and other things beside their pictures.");
        return new([.. content.Texts.Files.OrderBy(file => file.Key, StringComparer.Ordinal).Select(file => new TextFile(file.Key, file.Value.Keys.ToDictionary(key => key, key => file.Value.All(key).ToArray())))]);
    }

    internal CampaignDocument Campaign()
    {
        var (campaign, file) = (content.Campaign, content.Campaign.File);
        part.Unsupported(Whole, "The picture of the world map in the campaign's file, and the grey one behind it, whose shades are not understood.");
        part.Unsupported(Whole, $"The last {file.Tail.Length} bytes of the campaign's file are not understood.");
        return new(MissionId(file.First), Dots(file.Start.View), Dots(file.Start.Squad), Squares(file), [.. campaign.Nodes.Select(Node)], [.. campaign.Specials.Select(Node)], [.. file.Landscapes.Select(MissionId)],
            [.. file.Forces.Select(Force)], [.. file.Characters.Select(Named)], [.. file.Supplies.Select(supply => new CampaignSupply(supply.Tag, Named(supply.Entity), supply.Count))],
            [.. file.Offers.Select(offer => new CampaignOffer(offer.Tag, Named(offer.Entity), offer.Operation))], campaign.Stages);
    }

    private CampaignSquares Squares(TacticsCampaign file)
    {
        using var lists = part.Arrays("campaign", SharedOrigin.Local);
        return new(file.Columns, file.Rows, file.SquareSide, lists.Add<int>([.. file.Squares.SelectMany(square => square.Forces)]), lists.Add<int>([.. file.Squares.SelectMany(square => square.Specials)]),
            lists.Add<int>([.. file.Squares.SelectMany(square => square.Landscapes)]));
    }

    private CampaignNode Node(TacticsNode node)
    {
        foreach (var what in node.NotUnderstood) part.Unsupported(MissionId(node.File), $"Not understood on the world map: {what}.");
        return new(MissionId(node.File), node.Radius, node.IsBunker, node.StaysOnMap, node.Name, node.Place is { } place ? Dots(place) : null, node.State);
    }

    private CampaignForce Force(TacticsForce force) =>
        new(force.Name, force.Feeling, force.Least, force.Most, force.Enabled, force.Stage, [.. force.Members.Select(member => new ForceMember(Named(member.Entity), member.Level, member.Chance))]);

    /// <summary>The campaign names a few files that the game was sold without.</summary>
    private EntityName Named(string file)
    {
        var id = ThingWriter.EntityId(content, file);
        if (id is null) part.Unsupported(Whole, $"The campaign names {file}, which the game does not have.");
        return new(file, id);
    }

    internal GameSounds Sounds()
    {
        part.Unsupported(Whole, "Which of the voices for steps, wounds and deaths a person has is not understood.");
        return new(content.Sounds.Effects, [.. content.Sounds.Ambience], [.. content.Sounds.Music]);
    }

    internal GameFilms Films()
    {
        var missions = content.Install.Files(".mis").Select(content.Mission).ToArray();
        return new([.. content.Campaign.Films(content.Install, missions).Select(film => new GameFilm(SharedIdentity.Film(Whole, SharedIdentity.MapName(film.File)), film.File, [.. film.Shown], film.Title))]);
    }

    private static string MissionId(string file) => SharedIdentity.Mission(Whole, file);

    private static float[] Dots(TacticsPlaceOnMap place) => [place.X, place.Y];
}
