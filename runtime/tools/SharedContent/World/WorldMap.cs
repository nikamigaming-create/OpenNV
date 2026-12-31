using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("One map of the original with all its floors.")]
[SharedDocument("world.map")]
internal sealed record WorldMap(
    string Id,
    [property: Description("Its path in the original.")] string File,
    string Title,
    WorldSpot Entrance,
    WorldFloor[] Floors,
    SharedScene Scene,
    [property: Description("The program that runs the map.")] string? Script = null);

[Description("Where somebody arrives. Without a map it is this one.")]
internal sealed record WorldSpot(int Floor, int Tile, int Rotation, string? Map = null);

[Description("One floor. Its things stand where the original has them; Seen says what they and everything around them look like.")]
internal sealed record WorldFloor(int Floor, string Name, bool Outdoors, WorldGround Ground, WorldThing[] Things, WorldDweller[] Dwellers, WorldSeen[] Seen,
    WorldDoor[] Doors, WorldWay[] Ways, WorldTrigger[] Triggers, SharedLight[] Lights,
    [property: Description("Named rows of numbers for haze, ambient light and the finished picture.")] SortedDictionary<string, float[]> Air);

[Description("Where one can go. Walkable and Solid are lists of tiles. Nobody gets onto a solid tile, so each is a column of its whole hexagon. Solid holds the tiles of closed " +
    "doors and of people too, as they are when the map is first entered.")]
internal sealed record WorldGround(
    SharedArray Walkable,
    SharedArray Solid,
    [property: Description("For each square of the floor its picture in Pictures, or 65535.")] SharedArray Squares,
    [property: Description("The same for the roof, which only the original draws. The roofs that are built here are in Seen.")] SharedArray Roofs,
    WorldSquare[] Pictures);

[Description("One picture of the original's floors.")]
internal sealed record WorldSquare(
    string Picture,
    [property: Description("Open country: where a map lies on the land, the land itself takes its place.")] bool Wild);

[Description("Something the original's map holds.")]
internal sealed record WorldThing(
    string Id,
    [property: Description("\"item\", \"container\", \"door\", \"stairs\", \"elevator\", \"ladder up\", \"ladder down\", \"scenery\", \"wall\" or \"marker\".")] string Kind,
    [property: Description("The number that all things of its kind share.")] int Prototype,
    string Picture,
    int Tile,
    float[] At,
    int Rotation,
    [property: Description("It is there, but not to be seen until a program shows it.")] bool Hidden,
    [property: Description("Nobody gets onto its tile. Wide things also take the six tiles around it.")] bool Solid,
    bool Wide,
    [property: Description("Shots fly past it.")] bool ShotsPass,
    [property: Description("What it is, for things that can be carried.")] string? Item = null,
    int? Quantity = null,
    string? Script = null,
    WorldContent[]? Holds = null);

[Description("Things inside a thing.")]
internal sealed record WorldContent(string Item, int Quantity, WorldContent[]? Holds = null);

[Description("Somebody who is on this floor when the map is first entered. The modules people and creatures say who that is.")]
internal sealed record WorldDweller(string Who, int Tile, float[] At, int Rotation, bool Hidden, string? Script = null);

[Description("A shape and its place, a row of the scene's Places.")]
internal sealed record WorldSeen(
    [property: Description("What it is to us: a floor, a ceiling, a wall, a thing.")] string Name,
    int Shape,
    int Place,
    [property: Description("The placed thing it shows.")] string? Thing = null,
    [property: Description("What it was made of: our own models, and those of the player's New Vegas data by their path in it.")] string[]? Models = null);

[Description("A door. It goes through its frames one after the other when it opens and back when it closes.")]
internal sealed record WorldDoor(
    string Thing,
    bool Open,
    bool Locked,
    [property: Description("Which frame it stands in when the map is first entered. The first is closed and the last open.")] int Frame,
    int Frames,
    [property: Description("The frame from which on one can get through.")] int FreeFrom,
    int FramesPerSecond,
    [property: Description("Its shape in each frame, for as many shapes as Seen shows it with. Not there if it does not move in OpenNV.")] int[][]? Shapes = null);

[Description("A way out of a floor.")]
internal sealed record WorldWay(
    [property: Description("\"edge\" is taken by stepping onto the tile, \"stairs\", \"ladder\" and \"elevator\" by using them.")] string Kind,
    int Tile,
    [property: Description("Where it leads. Without it, an edge opens the map of the whole land.")] WorldSpot? To = null,
    string? Thing = null,
    [property: Description("Elevators of the same line lead to one another, each to its Stop.")] int? Line = null,
    int? Stop = null);

[Description("A program that runs when somebody comes as near to the tile as Radius tiles.")]
internal sealed record WorldTrigger(int Tile, int Radius, string Script);
