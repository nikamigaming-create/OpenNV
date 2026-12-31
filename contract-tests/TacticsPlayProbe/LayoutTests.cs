using System.Numerics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>
/// How the places of the campaign lie in the land: every one once and in its true place, none in another, and every road from door to door.
/// Without the game this is looked at on level land; with it, on the land the game's own map gives.
/// </summary>
internal static class LayoutTests
{
    private const int Missions = 20, Bunkers = 5;
    // Springfield, which not everybody gets to see, and the end of the campaign inside Vault 0.
    private const int Others = 2;
    // The five that lie beneath the land: three bunkers without a sky, Vault 0 and what is inside it.
    private const int Beneath = 5;
    private const int Columns = 65, Rows = 34, SquareSide = 75;

    private static readonly (string Name, string From, Vector2 Way)[] Out =
        [("West", "mission09", new(-1, 1)), ("East", "mission09", new(1, 0)), ("Northeast", "mission01", new(1, 0)), ("Mountains", "mission22", new(-1, 0))];

    internal static void Run()
    {
        Require(TacticsSurvey.Places.Count == Missions + Bunkers + Others, "the survey does not have every place of the campaign");
        Require(TacticsSurvey.Places.Count(place => place.IsBeneath) == Beneath, "the wrong places lie beneath the land");
        var land = Level(TacticsSurvey.Places);
        Check(new(land), TacticsSurvey.Places.Select(place => place.Mission));

        // St. Louis once more, a little beside itself.
        var twin = TacticsSurvey.Of("mission09");
        twin = twin with { Place = new(twin.Place.X + 40, twin.Place.Y) };
        try { Level([.. TacticsSurvey.Places, twin]); }
        catch (InvalidDataException) { return; }
        throw new InvalidDataException("Two places may lie in each other.");
    }

    /// <summary>Whatever land the places lie in, this holds.</summary>
    internal static void Check(TacticsRoads roads, IEnumerable<string> missions)
    {
        var land = roads.Country;
        var names = missions.Select(Path.GetFileNameWithoutExtension).Order().ToArray();
        Require(land.Places.Select(place => place.Survey.Mission).Order().SequenceEqual(names) && names.Distinct().Count() == names.Length, "not every place is there once");
        var nearest = float.PositiveInfinity;
        foreach (var place in land.Places)
        {
            Require(TacticsProvince.Locate(place.Centre) == place.Survey.Place, $"{place.Survey.Mission} is not where the game's map has it");
            foreach (var other in land.Places.Where(other => other != place))
            {
                var gap = Vector2.Abs(TacticsProvince.ToScene(place.Centre - other.Centre)) - place.Yard - other.Yard;
                nearest = Math.Min(nearest, Math.Max(gap.X, gap.Y));
            }
            foreach (var door in place.Doors)
                Require(place.IsBeneath ? door == place.Centre : MathF.Abs(place.Distance(door)) < .1f, $"a door of {place.Survey.Mission} is not at its edge");
        }
        Require(nearest > 0, "two places lie in each other");

        foreach (var road in roads.Links)
        {
            Require(IsDoor(land.Places[road.A], road.Course[0]) && IsDoor(land.Places[road.B], road.Course[^1]), "a road does not reach its place");
            Require(IsPassable(land, road.Course), "a road goes through a place, through water or over a cliff");
        }
        foreach (var place in Enumerable.Range(0, land.Places.Length))
            Require(roads.Links.Any(road => road.A == place || road.B == place), $"no road goes to {land.Places[place].Survey.Mission}");

        Require(roads.WaysOut.Select(way => (way.Name, land.Places[way.From].Survey.Mission)).SequenceEqual(Out.Select(way => (way.Name, way.From))), "the roads to the other lands are missing");
        foreach (var way in roads.WaysOut)
        {
            var (from, end) = (land.Places[way.From], way.Course[^1]);
            Require(IsPassable(land, way.Course), $"the road out to the {way.Name} cannot be walked");
            Require(end.X <= 0 || end.Y <= 0 || end.X >= land.Width || end.Y >= land.Depth, $"the road out to the {way.Name} ends in the land");
            Require(IsDoor(from, way.Course[0]) || roads.Links.Any(road => (road.A == way.From || road.B == way.From) && road.Course.Contains(way.Course[0])), $"the road out to the {way.Name} begins nowhere");
            Require(Vector2.Dot(end - from.Centre, Out.Single(known => known.Name == way.Name).Way) > 0, $"the road out to the {way.Name} goes the wrong way");
        }
        Console.WriteLine($"OPENNV_TACTICS_LAYOUT places={land.Places.Length} beneath={land.Places.Count(place => place.IsBeneath)} nearest={nearest:f0}m roads={roads.Links.Length} out={string.Join(' ', roads.WaysOut.Select(way => $"{way.Name}@{End(way)}"))}");
        static string End(TacticsWayOut way) => $"{TacticsProvince.Locate(way.Course[^1]).X:f0},{TacticsProvince.Locate(way.Course[^1]).Y:f0}";
    }

    private static bool IsDoor(TacticsDistrict place, Vector2 point) => place.Doors.Any(door => Vector2.Distance(door, point) < .01f);

    private static bool IsPassable(TacticsProvince land, Vector2[] course) => course.Zip(course.Skip(1)).All(step => land.IsPassable(step.First, step.Second));

    /// <summary>The campaign's places in a land as large as the game's, without water or mountains.</summary>
    private static TacticsProvince Level(IReadOnlyList<TacticsPlaceSurvey> places)
    {
        const int Side = 16;
        var dry = new TacticsCampaignMask(Side, Side, new byte[Side * Side], [255, 255, 255, 0]);
        var squares = Enumerable.Repeat(new TacticsSquare([], [], [1], 0), Columns * Rows).ToArray();
        return new(dry, Columns, Rows, SquareSide, squares, [new(.1f, 0, .5f, .2f)],
            [.. places.Select(place => TacticsDistrict.Of(new(place.Mission, place.Mission + ".mis", place.Place, 2, null, false, false, []), place, Vector3.Zero))]);
    }

    private static void Require(bool holds, string why)
    {
        if (!holds) throw new InvalidDataException($"The layout of the Tactics land is wrong: {why}.");
    }
}
