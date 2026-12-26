using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Talk;

/// <summary>What belongs to the whole campaign: what it remembers, its quests, and the country between the towns.</summary>
internal sealed class CampaignWriter(ExportJob job, SharedPart part)
{
    private readonly ClassicMapCatalog _catalog = job.OpenGame(part);

    internal CampaignState State()
    {
        part.Unsupported($"{job.Game}/endings", "Which closing pictures are shown for which globals still stands in the game's code only.");
        part.Unsupported($"{job.Game}/reputation", "OpenNV keeps karma and standing as globals, but has no titles or towns' opinions made of them.");
        var globals = ClassicCampaignInitialization.Declared(_catalog.Read("data/vault13.gam", out _), "GAME_GLOBAL_VARS");
        return new([.. globals.Select((variable, number) => new NumberedVariable(number, variable.Start, variable.Name))], [.. _catalog.Maps.Select(StateOf)]);
    }

    private MapVariables StateOf(string path)
    {
        var names = NamesOf(path);
        var starts = ClassicCampaignInitialization.MapVariables(_catalog.Read(path, out _));
        return new(SharedIdentity.Map(job.Game, path), [.. starts.OrderBy(row => row.Key).Select(row => new NumberedVariable(row.Key, row.Value, names.ElementAtOrDefault(row.Key)))]);
    }

    private string[] NamesOf(string path)
    {
        try
        {
            return [.. ClassicCampaignInitialization.Declared(_catalog.Read(Path.ChangeExtension(path, ".gam"), out _), "MAP_GLOBAL_VARS").Select(variable => variable.Name)];
        }
        catch (FileNotFoundException)
        {
            return [];
        }
        // The numbers still stand in the map itself.
        catch (InvalidDataException error)
        {
            part.Unsupported($"{SharedIdentity.Map(job.Game, path)}/names", error.Message);
            return [];
        }
    }

    internal QuestBook Quests() => new([.. ClassicJournal.Read(_catalog).Select(quest => new Quest(quest.Name, quest.Variable, quest.Shown, quest.Done, quest.Area))]);

    internal TravelBook Travel()
    {
        var land = _catalog.Overland;
        var squares = (from row in Enumerable.Range(0, land.Rows) from column in Enumerable.Range(0, land.Columns) select SquareAt(land, column, row)).ToArray();
        return new(ClassicOverland.Square, land.Columns, land.Rows,
            [.. squares.DistinctBy(square => square.Ground).Select(square => new GroundKind(square.Ground,
                land.Cost(square.Column * ClassicOverland.Square, square.Row * ClassicOverland.Square), MapsOf(land.Maps(square.Ground))))],
            squares,
            [.. _catalog.Destinations.GroupBy(stop => stop.AreaId).Select(Describe)],
            [.. land.Tables.Select(row => new MeetingTable(row.Key, MapsOf(row.Value.Maps), [.. row.Value.Events.Select(Describe)]))],
            [.. land.Parties.Select(row => Describe(row.Key, row.Value))],
            job.Game == "fallout-1" ? [.. ClassicOverland.Rare.Select(rare => new RareMeeting(SharedIdentity.Map(job.Game, rare.Map), rare.Share))] : []);
    }

    private static CountrySquare SquareAt(ClassicOverland land, int column, int row)
    {
        int x = column * ClassicOverland.Square, y = row * ClassicOverland.Square;
        return new(column, row, land.Ground(x, y), land.Chances(x, y), land.Zone(x, y), land.Difficulty(x, y));
    }

    private string[] MapsOf(IEnumerable<string> paths) => [.. paths.Select(path => SharedIdentity.Map(job.Game, path))];

    private Town Describe(IGrouping<int, ClassicTravelStop> town)
    {
        var first = town.First();
        return new(town.Key, first.Area, first.Known, [.. town.Select(Describe)], first.X, first.Y);
    }

    private TownWay Describe(ClassicTravelStop way) => new(way.Name, SharedIdentity.Map(job.Game, way.MapPath), way.Open,
        Given(way.Elevation), Given(way.Tile), Given(way.Rotation), way.KnownBy > 0 ? way.KnownBy : null, way.OpenBy > 0 ? way.OpenBy : null);

    // The tables write -1 where there is nothing to say.
    private static int? Given(int value) => value < 0 ? null : value;

    private Meeting Describe(ClassicRoadEvent met) => new(met.Key, met.Chance, [.. met.Groups.Select(group => new MeetingGroup(group.Party, group.Least, group.Most))],
        Describe(met.Conditions), Given(met.Uses), met.Map is { Length: > 0 } map ? SharedIdentity.Map(job.Game, map) : null, met.FightsAfter, _catalog.Said("worldmap", met.Message));

    private MeetingParty Describe(string name, ClassicRoadParty party) => new(name, party.Formation, party.Spacing, [.. party.Members.Where(IsRecorded).Select(Describe)], party.Distance, party.Team);

    // The table names kinds of critters that were never made.
    private bool IsRecorded(ClassicRoadMember member)
    {
        var kinds = Fallout1NativeLists.Read(_catalog.Read("proto/critters/critters.lst", out _)).Count;
        if ((member.Pid & 0xffffff) <= kinds) return true;
        part.Unsupported(SharedIdentity.Critter(job.Game, member.Pid), "A party on the road names it, but there is no such critter.");
        return false;
    }

    private PartyMember Describe(ClassicRoadMember member) => new(SharedIdentity.Critter(job.Game, member.Pid), member.Dead,
        [.. member.Items.Select(item => new CarriedThing(SharedIdentity.Item(job.Game, item.Pid), item.Least, item.Most, item.Worn))],
        Describe(member.Conditions), member.Ratio, member.Distance,
        member.Script > 0 ? SharedIdentity.Talk(job.Game, Path.GetFileNameWithoutExtension(_catalog.ScriptPath(member.Script - 1))) : null);

    private static MeetingCondition[] Describe(ClassicRoadCondition[] conditions) =>
        [.. conditions.Select(condition => new MeetingCondition(condition.Fact, condition.Argument, condition.Comparison, condition.Value))];
}
