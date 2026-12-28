using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("The open land between the towns: the whole map of the world as one piece of ground, or one piece out of a larger one. Places in it are cells [x, y]. A cell is the ground at x * East + y * South " +
    "metres, where a row [a, b] is a along X and b along Z.")]
[SharedDocument("world.land", 1, 1)]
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
    WorldRoad[] Roads,
    WorldSite[] Sites,
    WorldSeen[] Seen,
    WorldGrowth[] Growth,
    WorldGrass Grass,
    WorldWildlife Wildlife,
    SharedLight Sun,
    SortedDictionary<string, float[]> Air,
    SharedScene Scene,
    [property: Description("What Seen and Growth are made of, by their path in the player's New Vegas data.")] string[] Models,
    [property: Description("How every town's map lies on the land. It is missing where each town Stands in a way of its own.")] WorldPlot? Plot = null,
    [property: Description("Where one goes from the land into a place or out of the land.")] WorldPassage[]? Passages = null,
    [property: Description("The cell of the larger land that this piece begins with, as in its province.")] int[]? Corner = null);

[Description("One number for each cell, row by row.")]
internal sealed record WorldCells(
    [property: Description("Metres.")] SharedArray Heights,
    [property: Description("Cells to the middle of the nearest road.")] SharedArray Road,
    [property: Description("One where the original's map has water.")] SharedArray Water,
    [property: Description("How much of the bed of a dry stream it is, from 0 to 1.")] SharedArray Washes,
    [property: Description("How many metres it lies below what is around it.")] SharedArray Hollow,
    [property: Description("How rough it is, from 0 to 1.")] SharedArray Rugged,
    [property: Description("What the ground looks like there from above with neither light nor shade on it, stored as in a picture (sRGB): red, green, blue.")] SharedArray Colours,
    [property: Description("One where a town that Stands here brings its own ground or its Strip. Heights are those one walks at there too. Whoever draws both has to keep the land out of " +
        "sight there.")] SharedArray? Covered = null);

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
    WorldEntry[] Entries,
    WorldStanding? Stands = null);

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

[Description("How a town that has a size of its own stands in the land. Its axes are those of the land.")]
internal sealed record WorldStanding(
    [property: Description("The mission it is the place of.")] string Mission,
    [property: Description("Everything that stands there: a document of districts.")] string District,
    [property: Description("Where the point 0, 0, 0 of the mission lies: x and z along East and South as Cells do, y as high as Heights count.")] float[] Origin,
    [property: Description("The ground it takes up, in metres of the mission: the least x and z.")] float[] From,
    [property: Description("The same: the most x and z.")] float[] To,
    [property: Description("How many metres round that ground the land goes over from the height of the town's rim to its own.")] float Seam,
    [property: Description("The names of the sixteen Materials of the Strip, in their order. The document stuffs says what each is.")] string[] Ground,
    [property: Description("The ground between the floors of the town and the land, in metres of the mission: what the mission left out along its sides, and the seam round them. The " +
        "share of the land's own look in it is smoothstep(0, Seam, metres outside of From and To).")] DistrictMesh Strip);

[Description("A spot where one goes from the land into a place, or from this land to whatever lies beyond.")]
internal sealed record WorldPassage(
    [property: Description("Town: over the edge of a town's ground, with nothing in the way. Door: a door in the hills to a place that lies under them. Out: where a road crosses the edge " +
        "of the land.")] WorldPassageKind Kind,
    [property: Description("The cell.")] float[] At,
    [property: Description("The same spot in metres, with the height of the ground.")] float[] Place,
    [property: Description("Which way one goes through it, along x and z.")] float[] Ahead,
    [property: Description("What it leads into or, for a way out, the next place on that road.")] string? Mission = null,
    [property: Description("The name of a road that leads out of the whole land and to no place of it.")] string? Way = null);

internal enum WorldPassageKind
{
    Town,
    Door,
    Out,
}
