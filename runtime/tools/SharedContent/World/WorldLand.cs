using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>
/// The open land between the towns: the whole map of the world as one piece of ground. Places in it are cells [x, y]. A cell is
/// the ground at x * East + y * South metres, where a row [a, b] is a along X and b along Z.
/// </summary>
/// <param name="Metres">How long a cell is.</param>
/// <param name="Sea">The height of the water.</param>
/// <param name="Look">The surface of the ground, one of the scene's.</param>
/// <param name="Models">What Seen and Growth are made of, by their path in the player's New Vegas data.</param>
[SharedDocument("world.land")]
internal sealed record WorldLand(int Width, int Height, float Metres, float Sea, float[] East, float[] South, WorldCells Cells, int Look, WorldTown[] Towns, WorldPlot Plot,
    WorldRoad[] Roads, WorldSite[] Sites, WorldSeen[] Seen, WorldGrowth[] Growth, WorldGrass Grass, WorldWildlife Wildlife, SharedLight Sun,
    SortedDictionary<string, float[]> Air, SharedScene Scene, string[] Models);

/// <summary>One number for each cell, row by row.</summary>
/// <param name="Heights">Metres.</param>
/// <param name="Road">Cells to the middle of the nearest road.</param>
/// <param name="Water">One where the original's map has water.</param>
/// <param name="Washes">How much of the bed of a dry stream it is, from 0 to 1.</param>
/// <param name="Hollow">How many metres it lies below what is around it.</param>
/// <param name="Rugged">How rough it is, from 0 to 1.</param>
/// <param name="Colours">What the ground looks like there from above with neither light nor shade on it, stored as in a picture (sRGB): red, green, blue.</param>
internal sealed record WorldCells(SharedArray Heights, SharedArray Road, SharedArray Water, SharedArray Washes, SharedArray Hollow, SharedArray Rugged, SharedArray Colours);

/// <summary>How the map of a town lies on the land. It is neither turned nor sized: the axes of a map are those of the land.</summary>
/// <param name="Middle">The point of every map, in its own metres, that lies over the town's At.</param>
/// <param name="Half">How far the ground of a map reaches from there along East and along South, in metres. The land is level
/// under it, unless the town lies under the ground.</param>
/// <param name="Above">How many metres the ground of a map lies above the town's Level.</param>
internal sealed record WorldPlot(string Rule, float[] Middle, float[] Half, float Above);

/// <summary>A town, vault or other place.</summary>
/// <param name="Level">The height of the levelled ground there.</param>
/// <param name="Under">All of it lies under the ground, and only a way in is seen.</param>
/// <param name="AtSea">Neither road nor foot goes there.</param>
internal sealed record WorldTown(string Name, float[] At, float Level, bool Under, bool AtSea, WorldEntry[] Entries);

/// <summary>One of the ways into a town.</summary>
internal sealed record WorldEntry(string Name, WorldSpot Spot, bool KnownAtFirst);

/// <summary>The middle of a road from place to place.</summary>
internal sealed record WorldRoad(float[][] Way);

/// <summary>A spot that we made by hand, and what happened there.</summary>
/// <param name="Level">The height of the ground at At.</param>
/// <param name="Clear">Nothing grows within so many metres of At.</param>
internal sealed record WorldSite(string Name, string Story, float[] At, float Turn, float Level, float Clear);

/// <summary>One kind of plant, rock or wreck that the land is strewn with. All of them are the places of one shape.</summary>
/// <param name="Solid">The radius nobody walks through at its full size, or 0.</param>
internal sealed record WorldGrowth(string Model, int Shape, int Count, float Solid);

/// <summary>Grass is not placed, because it is only there around whoever looks.</summary>
internal sealed record WorldGrass(string Rule, WorldGrassKind[] Kinds);

/// <param name="Every">One chance in each square of so many metres.</param>
/// <param name="Least">The smallest it gets, as a share of its model.</param>
internal sealed record WorldGrassKind(string Model, float Every, float Least, float Most);

/// <summary>The animals of the land live by themselves. Only where which pack may live is told.</summary>
/// <param name="Square">The side of a square in cells.</param>
/// <param name="Squares">For each square, row by row, which of the Packs may live there: a row of Choices.</param>
internal sealed record WorldWildlife(string Rule, int Square, int Columns, int[] Squares, int[][] Choices, WorldPack[] Packs, WorldBeast[] Beasts);

/// <param name="Chance">Its share of the chances of all packs that may live in the same square.</param>
internal sealed record WorldPack(int Chance, int Least, int Most, WorldPackKind[] Kinds);

internal sealed record WorldPackKind(string Creature, int Share);

/// <param name="Walk">Metres in a second.</param>
/// <param name="Girth">The room it needs, as a radius in metres.</param>
/// <param name="Timid">It runs from people.</param>
internal sealed record WorldBeast(string Creature, float Walk, float Run, float Girth, bool Timid, string[] Hunts);
