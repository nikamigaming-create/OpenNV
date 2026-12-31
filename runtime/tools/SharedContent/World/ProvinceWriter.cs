using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;
using Vector2 = System.Numerics.Vector2;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Writes down how the whole campaign is laid out, whether a place is built yet or not.</summary>
internal sealed class ProvinceWriter(string game, TacticsContent content, TacticsRoads roads)
{
    private const string Titles = "locale/game/generic_mission.txt";
    private readonly TacticsTexts _titles = TacticsTexts.Read(content.Install.Read(Titles), Titles);

    internal WorldProvince Write()
    {
        var land = roads.Country;
        return new(land.Width / TacticsProvince.Scale, land.Depth / TacticsProvince.Scale, TacticsProvince.Scale,
            (ClassicCountryTerrain.East * TacticsProvince.Scale).Row(), (ClassicCountryTerrain.South * TacticsProvince.Scale).Row(),
            [.. land.Places.Select(Place)],
            [.. roads.Links.Select(link => new WorldRoute(Mission(land.Places[link.A]), Mission(land.Places[link.B]), Way(link.Course)))],
            [.. roads.WaysOut.Select(way => new WorldLeaving(way.Name, Mission(land.Places[way.From]), Way(way.Course)))],
            [.. TacticsStretch.Built.Select(Piece)]);
    }

    private string Mission(TacticsDistrict place) => SharedIdentity.Mission(game, place.Node.File);

    private WorldPlace Place(TacticsDistrict place)
    {
        var origin = place.World(default);
        var gates = place.Doors.Select((door, number) => new WorldGate(Cell(door), Row(TacticsProvince.ToScene(place.Outward(number))), !place.IsBeneath && place.Survey.Ways[number].Paved));
        return new(Mission(place), Cell(place.Centre), place.Level, Row(place.Half), [origin.X, origin.Y, origin.Z], place.IsBeneath, [.. gates],
            place.Node.Name is { } name ? _titles[name] : null);
    }

    private WorldPiece Piece(TacticsStretch stretch)
    {
        var corner = TacticsCountryside.CornerOf(roads.Country, stretch);
        string[] Missions(Func<string, bool> isPart) => [.. roads.Country.Places.Where(place => isPart(place.Node.File)).Select(Mission)];
        return new($"{WorldParts.Module}/{CountryParts.LandOf(stretch)}.json", [corner.X, corner.Y], TacticsCountryside.Side, TacticsCountryside.Side, Missions(stretch.HasTown), Missions(stretch.HasDoor));
    }

    private static float[][] Way(Vector2[] course) => [.. course.Select(Cell)];

    private static float[] Cell(Vector2 metres) => Row(metres / TacticsProvince.Scale);

    private static float[] Row(Vector2 pair) => [pair.X, pair.Y];
}
