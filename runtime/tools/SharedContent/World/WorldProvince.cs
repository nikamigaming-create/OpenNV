using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("Where everything lies in a land that is too large to be built as one: every place, every road and the pieces that are built. Places are cells [x, y] of the whole land. A cell is the ground " +
    "at x * East + y * South metres, where a row [a, b] is a along X and b along Z.")]
[SharedDocument("world.province")]
internal sealed record WorldProvince(
    int Width,
    int Height,
    [property: Description("How long a cell is.")] float Metres,
    float[] East,
    float[] South,
    WorldPlace[] Places,
    WorldRoute[] Roads,
    [property: Description("The roads that leave the whole land. Each begins at a place or branches off a road.")] WorldLeaving[] Leaving,
    WorldPiece[] Pieces);

[Description("One place of the land. Its axes are those of the land.")]
internal sealed record WorldPlace(
    [property: Description("The mission that is played there.")] string Mission,
    [property: Description("Where the middle of the mission lies.")] float[] At,
    [property: Description("The height of its ground.")] float Level,
    [property: Description("Half of what the mission takes up along x and z, in metres.")] float[] Half,
    [property: Description("Where the point 0, 0, 0 of the mission lies, in metres.")] float[] Origin,
    [property: Description("All of it lies under the ground, and only a way in is seen.")] bool Under,
    WorldGate[] Gates,
    [property: Description("What the game's own map calls it, if it has a name there.")] string? Name = null);

[Description("A spot at the edge of a place where one gets in from the land.")]
internal sealed record WorldGate(
    float[] At,
    [property: Description("Which way one leaves the place there, along x and z.")] float[] Outward,
    [property: Description("Whether the game painted a road there.")] bool Paved);

internal sealed record WorldRoute(string From, string To, float[][] Way);

internal sealed record WorldLeaving(string Name, string From, float[][] Way);

[Description("A piece of the land that is built and has a document of its own.")]
internal sealed record WorldPiece(
    string Land,
    [property: Description("The cell it begins with.")] int[] Corner,
    int Width,
    int Height,
    [property: Description("The missions that stand in it with their houses.")] string[] Towns,
    [property: Description("The missions that lie under it.")] string[] Under);
