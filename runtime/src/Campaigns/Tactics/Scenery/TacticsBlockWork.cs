using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Adds the sides of one piece to what is drawn, in the measures of its frame: along, up and deep.</summary>
internal sealed class TacticsBlockWork(TacticsFabric fabric, TacticsPlacement placed, TacticsSheetPlace picture, float? thick)
{
    internal TacticsFabric Fabric => fabric;
    internal TacticsPlacement Placed => placed;
    internal TacticsFrame Frame { get; } = new(placed.To - placed.From, thick);

    internal Vector3 World(Vector3 place)
    {
        var at = Frame.At(place.X, place.Y, place.Z);
        return TacticsWorldShape.Metres(placed.From.X + at.X, placed.From.Y + at.Y, placed.From.Z + at.Z);
    }

    /// <summary>A flat side with four corners, given in turn.</summary>
    internal void Side(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, int stuff)
    {
        Triangle(a, b, c, normal, stuff);
        Triangle(a, c, d, normal, stuff);
    }

    /// <summary>A flat side with any number of corners, bent outwards everywhere.</summary>
    internal void Flat(ReadOnlySpan<Vector3> corners, Vector3 normal, int stuff)
    {
        for (var corner = 2; corner < corners.Length; corner++) Triangle(corners[0], corners[corner - 1], corners[corner], normal, stuff);
    }

    private void Triangle(Vector3 a, Vector3 b, Vector3 c, Vector3 normal, int stuff)
    {
        // Seen from the front, corners go round with the clock.
        if ((World(b) - World(a)).Cross(World(c) - World(a)).Dot(normal) > 0) (b, c) = (c, b);
        fabric.Triangle(Point(a, normal, stuff), Point(b, normal, stuff), Point(c, normal, stuff));
    }

    /// <summary>The painter saw the front, the end at From and the top. The other sides have the same colours.</summary>
    private int Point(Vector3 place, Vector3 normal, int stuff)
    {
        var seen = place;
        var (along, deep) = (Math.Abs(Frame.Way(1, 0, 0).Dot(normal)), Math.Abs(Frame.Way(0, 0, 1).Dot(normal)));
        if (deep > .5f) seen.Z = 0;
        else if (along > .5f) seen.X = 0;
        else seen.Y = Frame.SeenEnd;
        var at = Frame.At(seen.X, seen.Y, seen.Z);
        var (right, down) = TacticsCamera.Dot(at.X, at.Y, at.Z);
        return fabric.Point(World(place), normal, (picture.Corner + new Vector2(right, down)) / TacticsSheets.Side, stuff);
    }
}
