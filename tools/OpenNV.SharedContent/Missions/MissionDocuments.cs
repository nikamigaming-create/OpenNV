using System.ComponentModel;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>One mission: the scenery and everybody and everything that lives, lies or happens in it.</summary>
/// <param name="File">Its file in the owned game.</param>
/// <param name="Game">What kind of game it is made for. The campaign knows only the first.</param>
/// <param name="Name">The key of its name, or the name itself.</param>
/// <param name="FromHour">The hour at which it begins, when it does not go on with the hour of the world map.</param>
/// <param name="ForgetsTriggers">Its triggers are gone once the squad leaves.</param>
/// <param name="Hidden">Things without a place that nobody carries: traps, which containers and doors link to, what somebody had before the mission gave them something else, and what belongs to nobody.</param>
/// <param name="Orders">The orders of sides and of single people.</param>
[SharedDocument("missions.mission", Dense = true)]
internal sealed record MissionDocument(string Id, string File, TacticsGame Game, int MostPlayers, bool IsBunker, bool AllowsVehicles, bool ForgetsTriggers, MissionLight Light, MissionScenery Scenery,
    MissionTeam[] Teams, MissionPlayer[] Players, TacticsSeat[] Seats, MissionZone[] Zones, MissionPerson[] People, MissionItem[] Items, MissionItem[] Hidden, MissionFixture[] Fixtures, SideOrders[] Orders, MissionTrigger[] Triggers,
    MissionSpeech[] Speeches, SpokenText[] Reports, MapMark[] Marks, MissionSound[] Sounds, string[] Stingers, string? Name = null, SpokenText? Briefing = null, string? Music = null, int? FromHour = null);

/// <param name="Along">The way the light goes. Which of the two colours is the light and which the shadow is not known.</param>
internal sealed record MissionLight(float[] First, float[] Second, float[] Along);

/// <summary>Every tile and every place where one stands. All lists are equally long and speak of the same places.</summary>
/// <param name="Tiles">The files of the tiles in the owned game. The places name them by their number in this list.</param>
/// <param name="From">The corner with the lowest numbers of the box a tile fills there, in metres, and <paramref name="To"/> the opposite one.</param>
/// <param name="Traits">1 is the nothing over and around rooms, 8 is not solid, 16 can be climbed, 32 leaves the mission, 128 is solid and never seen. They add up.</param>
/// <param name="Group">The number of the tiles that belong together, or 0.</param>
internal sealed record MissionScenery(SceneryTile[] Tiles, SharedArray Tile, SharedArray From, SharedArray To, SharedArray Traits, SharedArray Group);

/// <param name="Size">Of the box it fills, in metres.</param>
/// <param name="Kind">Missing where the game's file holds a number that stands for nothing. The same holds for <paramref name="Matter"/>.</param>
internal sealed record SceneryTile(string File, float[] Size, TacticsTileKind? Kind = null, TacticsMatter? Matter = null);

/// <param name="Feelings">What it thinks of every team by its number, from -10 for an enemy to 10 for a friend. It need not be mutual.</param>
internal sealed record MissionTeam(int Number, string Name, bool Enabled, int[] Feelings);

/// <summary>One side. Everybody belongs to a player, and every player to a team.</summary>
internal sealed record MissionPlayer(int Number, string Name, TacticsControl Control, int Team);

/// <summary>A box that has a name, so that triggers, people and sounds can speak of it.</summary>
/// <param name="Sound">The number of what the zone does to sounds.</param>
internal sealed record MissionZone(string Name, float[] From, float[] To, int Sound);

/// <summary>When all of its conditions hold, all of its actions happen one after another.</summary>
/// <param name="Period">The seconds between two looks at the conditions.</param>
/// <param name="Again">It can go off more than once.</param>
internal sealed record MissionTrigger(string Name, float Period, bool Again, MissionStep[] Conditions, MissionStep[] Actions);

/// <summary>One condition or action. What it means stands in missions/steps.json.</summary>
internal sealed record MissionStep(string Do, StepValue[]? With = null);

/// <summary>One value of a step, in the one of the forms that fits it.</summary>
/// <param name="Mission">The mission that <paramref name="Text"/> names by its file.</param>
internal sealed record StepValue(string Name, string? Text = null, double? Number = null, bool? Switch = null, string[]? Texts = null, TacticsSideOf? Side = null, TacticsAmount? Amount = null,
    TacticsTimeChange? Time = null, TacticsQuantity? Quantity = null, string? Mission = null);

/// <summary>What somebody says when spoken to or in passing. One of the lines is picked at random.</summary>
/// <param name="InWindow">Said in a window while the game waits, and not floating over the head.</param>
/// <param name="Speakers">The tags of all who may give it, or their names where they have no tag.</param>
/// <param name="Event">What the triggers call it when any of the lines was said.</param>
internal sealed record MissionSpeech(string Name, bool InWindow, SpokenText[] Lines, string[] Speakers, string? Event = null);

/// <param name="Voice">The recording in the owned game.</param>
/// <param name="Event">What the triggers call it when it was said.</param>
internal sealed record SpokenText(string? Key = null, string? Text = null, string? Voice = null, string? Event = null);

/// <summary>A mark on the small map, with something to read about the place.</summary>
/// <param name="Size">Small, medium or large, from nothing to two.</param>
/// <param name="Kind">remark, goal or start.</param>
/// <param name="Number">Which goal it is.</param>
internal sealed record MapMark(int X, int Y, string Text, int Size, string Kind, int Number);

/// <summary>A sound that belongs to a place and not to a thing. Distances, volumes and pauses are in the game's own numbers.</summary>
/// <param name="Shuffled">The files are played in any order.</param>
/// <param name="Position">Where it is heard. Missing where it is heard everywhere.</param>
/// <param name="Least">The shortest pause between two of them, and <paramref name="Most"/> the longest.</param>
/// <param name="Except">It is heard at any time but the named one.</param>
/// <param name="Zone">It is heard only by somebody in this zone.</param>
/// <param name="Silent">The zones in which it is not heard.</param>
internal sealed record MissionSound(string Name, string[] Files, bool Shuffled, int Volume, float VolumeSpread, float PitchSpread, bool Looping, int Least, int Most, TacticsTimeOfDay Time, bool Except, string[] Silent,
    string? Zone = null, [property: Description("Metres from the mission's origin.")] float[]? Position = null, int? Near = null, int? Far = null);

/// <summary>Everything a trigger can ask for or do, in our words.</summary>
[SharedDocument("missions.steps")]
internal sealed record StepBook(StepWord[] Conditions, StepWord[] Actions);

/// <param name="With">What it is given.</param>
internal sealed record StepWord(string Name, string[] With, string Does);
