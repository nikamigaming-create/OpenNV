using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>A piece of a thing: its shape, and where that stands in the scene.</summary>
internal readonly record struct LandPiece(Mesh Mesh, Transform3D At);

/// <summary>Something that stands in the land: the town or site it belongs to, its name there, and the model or picture it is of.</summary>
internal sealed record LandThing(string Place, string Name, string Model, LandPiece[] Pieces)
{
    internal int Tile { get; init; } = -1;
    internal int Serial { get; init; } = -1;
    internal float[]? Footprint { get; init; }
    internal const string OpenLand = "open land";

    /// <summary>Put there by a map or a recipe, and not grown.</summary>
    internal bool Built => Place != OpenLand;

    internal bool IsWall => Built && (Names("wall") || Names("fence"));
    private bool Names(string word) => Name.Contains(word, StringComparison.OrdinalIgnoreCase) || Model.Contains(word, StringComparison.OrdinalIgnoreCase);
}
