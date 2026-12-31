using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Missions;

/// <summary>Everybody and everything that has a file of its own, as recruits, forces, supplies and missions use them.</summary>
[SharedDocument("missions.entities", Dense = true)]
internal sealed record EntityCatalog(EntityFile[] Entities);

/// <param name="File">Its file in the owned game.</param>
/// <param name="Description">What the game says about it.</param>
internal sealed record EntityFile(string Id, string File, string? Description = null, MissionPerson? Person = null, MissionItem? Item = null, MissionFixture? Fixture = null, SideOrders? Orders = null);

/// <summary>The rules of the game as far as its files state them. Prices in action points, the reputation for a rank and other usual values stand in none.</summary>
/// <param name="Stats">The ranges of the seven abilities by the kind they are for: strength, perception, endurance, charisma, intelligence, agility, luck.</param>
/// <param name="HitPlaces">For each body, which part is hit in which of eight directions.</param>
/// <param name="Demeanours">How much each way to behave is liked at first, and <paramref name="Reactions"/> what an event adds to that.</param>
/// <param name="Ranks">From the lowest to the highest.</param>
[SharedDocument("missions.rules")]
internal sealed record GameRules(TacticsRace[] Races, IReadOnlyDictionary<string, TacticsStatRange> Stats, IReadOnlyDictionary<string, IReadOnlyList<int>> HitPlaces, TacticsBlow[] Punches, TacticsBlow[] Kicks,
    TacticsSkill[] Skills, TacticsNamed[] Perks, TacticsNamed[] Traits, TacticsNamed[] Ranks, IReadOnlyDictionary<string, int> Demeanours, TacticsNature[] Natures, TacticsNature[] Reactions);

/// <summary>The texts that belong to no single mission.</summary>
[SharedDocument("missions.texts", Dense = true)]
internal sealed record GameTexts(TextFile[] Files);

/// <param name="Texts">By their keys. Where a key has several, any of them will do.</param>
internal sealed record TextFile(string Name, IReadOnlyDictionary<string, string[]> Texts);

/// <summary>The story: its world map, its missions and everybody and everything that joins it on the way. Places on the map are in dots from its upper left corner.</summary>
/// <param name="View">Where the map is looked at first, and <paramref name="Squad"/> where the squad is.</param>
/// <param name="Nodes">The missions in the order of the story, among them the bunkers.</param>
/// <param name="Specials">Missions the squad comes upon by chance.</param>
/// <param name="Landscapes">The missions in which a force is met.</param>
/// <param name="Characters">Those somebody can begin with instead of making their own.</param>
/// <param name="Stages">Which part of the story, A to F, a mission or film belongs to.</param>
[SharedDocument("missions.campaign")]
internal sealed record CampaignDocument(string First, float[] View, float[] Squad, CampaignSquares Squares, CampaignNode[] Nodes, CampaignNode[] Specials, string[] Landscapes, CampaignForce[] Forces, EntityName[] Characters,
    CampaignSupply[] Supplies, CampaignOffer[] Offers, IReadOnlyDictionary<string, string> Stages);

/// <summary>The squares of the world map, row by row. Each list holds for every square one chance for every force, special mission or landscape.</summary>
/// <param name="Side">In dots of the map.</param>
internal sealed record CampaignSquares(int Columns, int Rows, int Side, SharedArray Forces, SharedArray Specials, SharedArray Landscapes);

/// <param name="Name">The key of its name in the texts of generic_mission.</param>
/// <param name="StaysOnMap">Once found it keeps its place on the map.</param>
internal sealed record CampaignNode(string Mission, int Radius, bool IsBunker, bool StaysOnMap, string? Name = null, float[]? Place = null, string? State = null);

/// <param name="Entity">The kind of somebody or something. Missing where the owned game has no such file, although it names one.</param>
internal sealed record EntityName(string File, string? Entity = null);

/// <param name="Feeling">What they think of the squad.</param>
/// <param name="Stage">From which part of the story on they are met.</param>
internal sealed record CampaignForce(string Name, string Feeling, int Least, int Most, bool Enabled, string Stage, ForceMember[] Members);

internal sealed record ForceMember(EntityName Who, int Level, int Chance);

/// <summary>What the quartermaster gets once a trigger names the tag. A count below zero takes things away.</summary>
internal sealed record CampaignSupply(string Tag, EntityName What, int Count);

/// <summary>Who can be recruited once a trigger names the tag.</summary>
internal sealed record CampaignOffer(string Tag, EntityName Who, string Operation);

/// <summary>The sounds of the owned game by what they are for. Where there are several for one thing, any of them will do.</summary>
/// <param name="Effects">The names are made of what makes the sound and what happens to it.</param>
/// <param name="Music">A piece for a fight has one of the same name with _END, which ends it.</param>
[SharedDocument("missions.sounds")]
internal sealed record GameSounds(IReadOnlyDictionary<string, IReadOnlyList<string>> Effects, string[] Ambience, string[] Music);

/// <summary>The films: first those the program shows itself, then the others in the order of the story.</summary>
[SharedDocument("missions.films")]
internal sealed record GameFilms(GameFilm[] Films);

/// <param name="Title">The key of its name in the archive of films, for those that are kept there.</param>
/// <param name="Shown">The missions and triggers that show it.</param>
internal sealed record GameFilm(string Id, string File, string[] Shown, string? Title = null);
