using OpenNV.Runtime.Campaigns.Tactics.Bodies;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>How paving stones lie, for patterns that no owned picture shows.</summary>
internal enum TacticsLaying
{
    /// <summary>The picture is used as it is.</summary>
    AsPictured,
    /// <summary>Stones twice as long as wide, aslant to the tiles.</summary>
    Herringbone,
    /// <summary>Square stones in even rows.</summary>
    Squares,
}

/// <summary>What something is made of, by a picture of the owned later game.</summary>
/// <param name="Picture">The file with its colours. Its bumps lie beside it in a file that ends in "_n".</param>
/// <param name="Metres">How wide and how high the part of the picture is in the world.</param>
/// <param name="Part">Which part of the picture shows it: left, top, right and bottom, as shares. A part is folded back on itself where it ends.</param>
/// <param name="Colour">What colour it has on the whole in Fallout Tactics, which tells it from what it blends into.</param>
/// <param name="Laid">Whether it was laid in rows, such as planks. Everything else lies in patches that repeat nowhere.</param>
/// <param name="Paved">Whether people made it, so that it is even and has true edges.</param>
/// <param name="Guided">How far the painted colours of a tile show through.</param>
/// <param name="Blur">How far the painted colours are blurred, in halvings of the picture. Less than usual shows what was painted on a floor, such as stripes.</param>
/// <param name="Contrast">The share of fine variation the picture keeps over the painted colours.</param>
/// <param name="Laying">How stones are laid that are cut from the picture, when it shows plain stone.</param>
internal sealed record TacticsStuff(string Picture, float[] Metres, float[]? Part = null, string? Bumps = null, string? Colour = null, float Rough = .95f, float Metal = 0, float Relief = 1, bool Laid = false, bool Paved = false, float Guided = .9f, float Blur = 3, float Contrast = 1, TacticsLaying Laying = TacticsLaying.AsPictured)
{
    /// <summary>Whether both are the same but for their colour. Open ground carries its colour itself.</summary>
    internal bool IsLike(TacticsStuff other) =>
        this with { Metres = other.Metres, Part = other.Part, Colour = other.Colour } == other &&
        Metres.SequenceEqual(other.Metres) && (Part ?? []).SequenceEqual(other.Part ?? []);
}

/// <summary>What grows on a kind of ground.</summary>
/// <param name="Each">How many stand on one tile.</param>
internal sealed record TacticsGrowth(string[] Models, float Each);

/// <summary>Floors that are open ground. All of them together make one land.</summary>
/// <param name="Stuffs">What lies there. Of two, the colours of the tile say which lies where.</param>
/// <param name="Cliff">What its edges are made of where it ends above lower ground.</param>
/// <param name="Ragged">Whether its two stuffs end sharply against each other, though neither is paved.</param>
internal sealed record TacticsGroundRow(string[] Tiles, string[] Stuffs, TacticsGrowth? Growth = null, string Cliff = "rock", bool Ragged = false);

/// <summary>How something fills the box of its tile.</summary>
internal enum TacticsShape
{
    Block,
    /// <summary>A sheet that lies aslant, as roofs do. Its picture says which way.</summary>
    Sloped,
    /// <summary>A pipe that goes through or bends, as its picture says.</summary>
    Pipe,
    /// <summary>A frame of beams.</summary>
    Truss,
    Ladder,
    /// <summary>A fence of iron bars.</summary>
    Bars,
    RotaryVent,
    Hood,
    Breather,
    Grille,
    Blower,
    MeshScreen,
    ElectricFence,
    ElectricPost,
    ElectricCorner,
    ElectricTower,
}

/// <summary>Pieces of buildings: walls, caps, steps and built floors.</summary>
/// <param name="Core">What shows where the piece is broken. Null for things that are the same all through.</param>
/// <param name="Breaks">Whether the piece ends where its picture does. Otherwise it is whole.</param>
/// <param name="Thick">How thick it is, in units, where its tile takes more room than the piece itself: a sheet of iron, or cloth. It stands in the middle of that room.</param>
/// <param name="Profile">The shape of both faces from the bottom to the top: how high, as a share, and how far they stand back, in metres.</param>
/// <param name="Ground">Materials to use for a continuous pour where the same tile lies flat at outdoor grade.</param>
internal sealed record TacticsSolidRow(string[] Tiles, string Face, string? Core = null, bool Breaks = false, float? Thick = null, TacticsShape Shape = TacticsShape.Block, float[][]? Profile = null, string[]? Ground = null)
{
    internal bool Fitted => Shape is TacticsShape.RotaryVent or TacticsShape.Hood or TacticsShape.Breather or
        TacticsShape.Grille or TacticsShape.Blower or TacticsShape.MeshScreen or TacticsShape.ElectricFence or
        TacticsShape.ElectricPost or TacticsShape.ElectricCorner or TacticsShape.ElectricTower;
    internal int Quarter { get; init; }
}

/// <summary>What closes the rooms of a bunker above the walls. The game shows them only from above and has nothing there.</summary>
/// <param name="Beam">What the beams under the ceiling are made of.</param>
/// <param name="Lamp">The model that hangs wherever a mission has a light.</param>
internal sealed record TacticsRoomsRow(string Ceiling, string Beam, string Lamp);

/// <summary>Things that are models: plants, rocks, furniture.</summary>
/// <param name="Models">One of them stands for each tile, chosen by where it stands.</param>
/// <param name="Loose">Whether it was turned by nature: then each stands another way, and is a little larger or smaller.</param>
/// <param name="ByFoot">Whether its tile is only its foot or one part of it, as with a lamp on an arm or a train painted in sections. The origin of such a model is the middle of the floor of its tile, and only the name of the tile and the row turn it.</param>
/// <param name="Hangs">Whether it hangs from its place instead of standing on it.</param>
/// <param name="Plant">Whether it goes on growing beyond the edge of the mission.</param>
internal sealed record TacticsThingRow(string[] Tiles, string[] Models, TacticsFit Fit = TacticsFit.None, float Turn = 0, float Scale = 1, bool Loose = false, bool Plant = false, bool Hangs = false, string? Remaining = null, bool ByFoot = false);

/// <summary>What nobody has a model of yet. It stays painted.</summary>
internal sealed record TacticsMissingRow(string[] Tiles, string What);

/// <summary>Paint that belongs to a wall, including writing that spans several different tiles.</summary>
internal sealed record TacticsWallPaintRow(string[] Tiles);

/// <summary>An electric discharge along a wall or across a passage.
/// One-cell lengths need the axis from the source orientation.</summary>
internal sealed record TacticsPowerRow(string[] Tiles, bool AlongZ);

internal enum TacticsCraterPart { Base, Segment, Rim, Lip }

/// <summary>One radial course drawn in pieces in a blast hollow.</summary>
internal sealed record TacticsCraterRow(string[] Tiles, TacticsCraterPart Part);

/// <param name="Hidden">Tiles that only covered seams of the painted ground, or are part of a neighbour.</param>
/// <remarks>Tiles are given by patterns of their names. Of all rows, in the order written here, the first that fits counts.</remarks>
internal sealed record TacticsSceneryRows(string Schema, Dictionary<string, TacticsStuff> Stuffs, TacticsRoomsRow Rooms, string[] Hidden, TacticsMissingRow[] Missing, TacticsThingRow[] Things, TacticsGroundRow[] Grounds, TacticsSolidRow[] Solids,
    TacticsWallPaintRow? WallPaint = null, TacticsCraterRow[]? Craters = null, TacticsPowerRow[]? Power = null);
