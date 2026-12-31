using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Talk;

/// <summary>What the campaign and its maps remember in a save. What each bearer of a script remembers stands with the script.</summary>
[SharedDocument("talk.state")]
internal sealed record CampaignState(NumberedVariable[] Globals, MapVariables[] Maps);

/// <param name="Start">What it holds when a new game begins.</param>
internal sealed record NumberedVariable(int Number, int Start, string? Name = null);

internal sealed record MapVariables(string Map, NumberedVariable[] Variables);

/// <summary>The player's journal.</summary>
[SharedDocument("talk.quests")]
internal sealed record QuestBook(Quest[] Quests);

/// <param name="Global">The number of the campaign that says how the quest stands.</param>
/// <param name="Shown">The journal shows the quest from this value on.</param>
/// <param name="Done">From this value on it is struck out.</param>
/// <param name="Group">Quests with the same number stand together, as those of one town.</param>
internal sealed record Quest(string Name, int Global, int Shown, int Done, int Group);

/// <summary>The country between the towns: the towns, the ground, and who may be met there.</summary>
[SharedDocument("talk.travel")]
internal sealed record TravelBook(
    [property: Description("How many points of the world map one square is wide and high.")] int SquareSize,
    int Columns, int Rows, GroundKind[] Grounds, CountrySquare[] Squares, Town[] Towns, MeetingTable[] Meetings, MeetingParty[] Parties, RareMeeting[] Rare);

/// <param name="Slowness">How many times longer a step takes here than on easy ground.</param>
/// <param name="Maps">Maps that look like this ground. Whoever is met here is met on one of them.</param>
internal sealed record GroundKind(string Name, int Slowness, string[] Maps);

/// <param name="Chances">
/// How likely a meeting is. Fallout: three dice may not show more than this, once a day. Fallout 2: percent in the morning, the
/// afternoon and at night, once for every 24 points of the world map.
/// </param>
/// <param name="Zone">Who is about: the name of a table of meetings, or in Fallout the number maps ask for when they bring somebody.</param>
/// <param name="Difficulty">Added to the traveller's skill when it is asked whether they see somebody first.</param>
internal sealed record CountrySquare(int Column, int Row, string Ground, int[] Chances, string Zone, int Difficulty);

/// <param name="X">Where it lies on the world map, in its points.</param>
/// <param name="Known">Whether the player knows of it when the campaign begins.</param>
internal sealed record Town(int Number, string Name, bool Known, TownWay[] Ways, int? X = null, int? Y = null);

/// <summary>One way into a town. Floor, tile and direction are missing where the map itself says where one arrives.</summary>
/// <param name="KnownBy">The number of the campaign that says the town is known, where one does.</param>
/// <param name="OpenBy">The number of the campaign that says this way is open, where one does.</param>
internal sealed record TownWay(string Name, string Map, bool Open, int? Floor = null, int? Tile = null, int? Direction = null, int? KnownBy = null, int? OpenBy = null);

/// <param name="Maps">Maps on which these meetings happen, instead of those of the ground.</param>
internal sealed record MeetingTable(string Zone, string[] Maps, Meeting[] Meetings);

/// <param name="Chance">How likely it is among those whose conditions hold.</param>
/// <param name="Uses">How often it can happen, where there is a limit.</param>
/// <param name="Map">The one map on which it happens, where there is one.</param>
/// <param name="FightsAfter">How many of the groups attack the others. As many as there are: they attack the player.</param>
/// <param name="Sight">What the traveller sees from afar.</param>
internal sealed record Meeting(string Name, int Chance, MeetingGroup[] Groups, MeetingCondition[] When, int? Uses = null, string? Map = null, int? FightsAfter = null, string? Sight = null);

internal sealed record MeetingGroup(string Party, int Least, int Most);

/// <param name="Fact">global: a number of the campaign, named by Argument. player: the level. time_of_day: the hour. days_played. rand: at most Argument of a hundred.</param>
internal sealed record MeetingCondition(string Fact, int Argument, string Comparison, int Value);

/// <param name="Formation">How they stand: surrounding the player, or in the shape named.</param>
internal sealed record MeetingParty(string Name, string Formation, int Spacing, PartyMember[] Members, int? Distance = null, int? Team = null);

/// <param name="Share">How much of the party is of this kind, in percent. Without it there is exactly one.</param>
internal sealed record PartyMember(string Critter, bool Dead, CarriedThing[] Carries, MeetingCondition[] When, int? Share = null, int? Distance = null, string? Talk = null);

internal sealed record CarriedThing(string Item, int Least, int Most, bool Worn);

/// <summary>A place that is found once, by luck.</summary>
/// <param name="Share">How likely it is among those not found yet.</param>
internal sealed record RareMeeting(string Map, int Share);
