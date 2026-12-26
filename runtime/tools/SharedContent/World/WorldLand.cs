using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("The open land between the towns: the whole map of the world as one piece of ground. Places in it are cells [x, y]. A cell is the ground at x * East + y * South " +
    "metres, where a row [a, b] is a along X and b along Z.")]
[SharedDocument("world.land")]
internal sealed record WorldLand(
    int Width,
    int Height,
    [property: Description("How long a cell is.")] float Metres,
    [property: Description("The height of the water.")] float Sea,
    float[] East,
    float[] South,
    WorldCells Cells,
    [property: Description("The surface of the ground, one of the scene's.")] int Look,
    WorldTown[] Towns,
    WorldPlot Plot,
    WorldRoad[] Roads,
    WorldSite[] Sites,
    WorldSeen[] Seen,
    WorldGrowth[] Growth,
    WorldGrass Grass,
    WorldWildlife Wildlife,
    SharedLight Sun,
    SortedDictionary<string, float[]> Air,
    SharedScene Scene,
    [property: Description("What Seen and Growth are made of, by their path in the player's New Vegas data.")] string[] Models);

[Description("One number for each cell, row by row.")]
internal sealed record WorldCells(
    [property: Description("Metres.")] SharedArray Heights,
    [property: Description("Cells to the middle of the nearest road.")] SharedArray Road,
    [property: Description("One where the original's map has water.")] SharedArray Water,
    [property: Description("How much of the bed of a dry stream it is, from 0 to 1.")] SharedArray Washes,
    [property: Description("How many metres it lies below what is around it.")] SharedArray Hollow,
    [property: Description("How rough it is, from 0 to 1.")] SharedArray Rugged,
    [property: Description("What the ground looks like there from above with neither light nor shade on it, stored as in a picture (sRGB): red, green, blue.")] SharedArray Colours);

[Description("How the map of a town lies on the land. It is neither turned nor sized: the axes of a map are those of the land.")]
internal sealed record WorldPlot(
    string Rule,
    [property: Description("The point of every map, in its own metres, that lies over the town's At.")] float[] Middle,
    [property: Description("How far the ground of a map reaches from there along East and along South, in metres. The land is level under it, unless the town lies under the " +
        "ground.")] float[] Half,
    [property: Description("How many metres the ground of a map lies above the town's Level.")] float Above);

[Description("A town, vault or other place.")]
internal sealed record WorldTown(
    string Name,
    float[] At,
    [property: Description("The height of the levelled ground there.")] float Level,
    [property: Description("All of it lies under the ground, and only a way in is seen.")] bool Under,
    [property: Description("Neither road nor foot goes there.")] bool AtSea,
    WorldEntry[] Entries);

[Description("One of the ways into a town.")]
internal sealed record WorldEntry(string Name, WorldSpot Spot, bool KnownAtFirst);

[Description("The middle of a road from place to place.")]
internal sealed record WorldRoad(float[][] Way);

[Description("A spot that we made by hand, and what happened there.")]
internal sealed record WorldSite(
    string Name,
    string Story,
    float[] At,
    float Turn,
    [property: Description("The height of the ground at At.")] float Level,
    [property: Description("Nothing grows within so many metres of At.")] float Clear);

[Description("One kind of plant, rock or wreck that the land is strewn with. All of them are the places of one shape.")]
internal sealed record WorldGrowth(
    string Model,
    int Shape,
    int Count,
    [property: Description("The radius nobody walks through at its full size, or 0.")] float Solid);

[Description("Grass is not placed, because it is only there around whoever looks.")]
internal sealed record WorldGrass(string Rule, WorldGrassKind[] Kinds);

internal sealed record WorldGrassKind(
    string Model,
    [property: Description("One chance in each square of so many metres.")] float Every,
    [property: Description("The smallest it gets, as a share of its model.")] float Least,
    float Most);

[Description("The animals of the land live by themselves. Only where which pack may live is told.")]
internal sealed record WorldWildlife(
    string Rule,
    [property: Description("The side of a square in cells.")] int Square,
    int Columns,
    [property: Description("For each square, row by row, which of the Packs may live there: a row of Choices.")] int[] Squares,
    int[][] Choices,
    WorldPack[] Packs,
    WorldBeast[] Beasts);

internal sealed record WorldPack(
    [property: Description("Its share of the chances of all packs that may live in the same square.")] int Chance,
    int Least,
    int Most,
    WorldPackKind[] Kinds);

internal sealed record WorldPackKind(string Creature, int Share);

internal sealed record WorldBeast(
    string Creature,
    [property: Description("Metres in a second.")] float Walk,
    float Run,
    [property: Description("The room it needs, as a radius in metres.")] float Girth,
    [property: Description("It runs from people.")] bool Timid,
    string[] Hunts);
