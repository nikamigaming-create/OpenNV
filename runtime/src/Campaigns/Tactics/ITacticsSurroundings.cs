using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>What stands round the squad while it is somewhere: a mission by itself, or a mission as part of the land. Places are given as the squad counts them there.</summary>
internal interface ITacticsSurroundings
{
    /// <summary>The doors by the numbers of their entities.</summary>
    IReadOnlyDictionary<int, TacticsDoor> Doors { get; }

    /// <summary>Where the ground really lies under a place, for that counts only in steps.</summary>
    Vector3 Ground(Vector3 place);

    /// <summary>Shows it to somebody who looks from above and may cut it off at a height, or to somebody who stands in it.</summary>
    /// <param name="from">Where they look from.</param>
    /// <param name="cut">Above which height everything is left out. Null shows all of it.</param>
    void Show(Vector3 from, bool isFromAbove, float? cut);
}
