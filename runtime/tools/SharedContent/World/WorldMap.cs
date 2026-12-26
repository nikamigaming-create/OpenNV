using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>One map of the original with all its floors.</summary>
/// <param name="File">Its path in the original.</param>
/// <param name="Script">The program that runs the map.</param>
[SharedDocument("world.map")]
internal sealed record WorldMap(string Id, string File, string Title, WorldSpot Entrance, WorldFloor[] Floors, SharedScene Scene, string? Script = null);

/// <summary>Where somebody arrives. Without a map it is this one.</summary>
internal sealed record WorldSpot(int Floor, int Tile, int Rotation, string? Map = null);

/// <summary>One floor. Its things stand where the original has them; Seen says what they and everything around them look like.</summary>
internal sealed record WorldFloor(int Floor, string Name, bool Outdoors, WorldGround Ground, WorldThing[] Things, WorldDweller[] Dwellers, WorldSeen[] Seen,
    WorldDoor[] Doors, WorldWay[] Ways, WorldTrigger[] Triggers, SharedLight[] Lights,
    [property: Description("Named rows of numbers for haze, ambient light and the finished picture.")] SortedDictionary<string, float[]> Air);

/// <summary>
/// Where one can go. Walkable and Solid are lists of tiles. Nobody gets onto a solid tile, so each is a column of its whole hexagon.
/// Solid holds the tiles of closed doors and of people too, as they are when the map is first entered.
/// </summary>
/// <param name="Squares">For each square of the floor its picture in Pictures, or 65535.</param>
/// <param name="Roofs">The same for the roof, which only the original draws. The roofs that are built here are in Seen.</param>
internal sealed record WorldGround(SharedArray Walkable, SharedArray Solid, SharedArray Squares, SharedArray Roofs, WorldSquare[] Pictures);

/// <summary>One picture of the original's floors.</summary>
/// <param name="Wild">Open country: where a map lies on the land, the land itself takes its place.</param>
internal sealed record WorldSquare(string Picture, bool Wild);

/// <summary>Something the original's map holds.</summary>
/// <param name="Kind">"item", "container", "door", "stairs", "elevator", "ladder up", "ladder down", "scenery", "wall" or "marker".</param>
/// <param name="Prototype">The number that all things of its kind share.</param>
/// <param name="Hidden">It is there, but not to be seen until a program shows it.</param>
/// <param name="Solid">Nobody gets onto its tile. Wide things also take the six tiles around it.</param>
/// <param name="ShotsPass">Shots fly past it.</param>
/// <param name="Item">What it is, for things that can be carried.</param>
internal sealed record WorldThing(string Id, string Kind, int Prototype, string Picture, int Tile, float[] At, int Rotation, bool Hidden, bool Solid, bool Wide,
    bool ShotsPass, string? Item = null, int? Quantity = null, string? Script = null, WorldContent[]? Holds = null);

/// <summary>Things inside a thing.</summary>
internal sealed record WorldContent(string Item, int Quantity, WorldContent[]? Holds = null);

/// <summary>Somebody who is on this floor when the map is first entered. The modules people and creatures say who that is.</summary>
internal sealed record WorldDweller(string Who, int Tile, float[] At, int Rotation, bool Hidden, string? Script = null);

/// <summary>A shape and its place, a row of the scene's Places.</summary>
/// <param name="Name">What it is to us: a floor, a ceiling, a wall, a thing.</param>
/// <param name="Thing">The placed thing it shows.</param>
/// <param name="Models">What it was made of: our own models, and those of the player's New Vegas data by their path in it.</param>
internal sealed record WorldSeen(string Name, int Shape, int Place, string? Thing = null, string[]? Models = null);

/// <summary>A door. It goes through its frames one after the other when it opens and back when it closes.</summary>
/// <param name="Frame">Which frame it stands in when the map is first entered. The first is closed and the last open.</param>
/// <param name="FreeFrom">The frame from which on one can get through.</param>
/// <param name="Shapes">Its shape in each frame, for as many shapes as Seen shows it with. Not there if it does not move in OpenNV.</param>
internal sealed record WorldDoor(string Thing, bool Open, bool Locked, int Frame, int Frames, int FreeFrom, int FramesPerSecond, int[][]? Shapes = null);

/// <summary>A way out of a floor.</summary>
/// <param name="Kind">"edge" is taken by stepping onto the tile, "stairs", "ladder" and "elevator" by using them.</param>
/// <param name="To">Where it leads. Without it, an edge opens the map of the whole land.</param>
/// <param name="Line">Elevators of the same line lead to one another, each to its Stop.</param>
internal sealed record WorldWay(string Kind, int Tile, WorldSpot? To = null, string? Thing = null, int? Line = null, int? Stop = null);

/// <summary>A program that runs when somebody comes as near to the tile as Radius tiles.</summary>
internal sealed record WorldTrigger(int Tile, int Radius, string Script);
