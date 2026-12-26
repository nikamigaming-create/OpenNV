using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Looks at the box of a piece as a face with a depth. Of a wall the face is the long side the painter saw, of a floor its top. Along and
/// Up run across the face, and Deep goes into the piece, all in the units of the game.
/// </summary>
internal readonly struct TacticsFrame
{
    private readonly Vector3 _origin, _along, _up, _deep;

    internal float Length { get; }
    internal float Height { get; }
    internal float Depth { get; }
    internal bool LiesFlat { get; }

    /// <param name="thick">How thick the piece itself is. Null when it fills its box.</param>
    internal TacticsFrame(TacticsPoint size, float? thick = null)
    {
        const int Thin = 2;
        LiesFlat = size.Y <= Thin && size.X > size.Y && size.Z > size.Y;
        if (LiesFlat)
        {
            (_origin, _along, _up, _deep) = (new(0, size.Y, 0), Vector3.Right, Vector3.Back, Vector3.Down);
            (Length, Height, Depth) = (size.X, size.Z, size.Y);
        }
        else if (size.X >= size.Z)
        {
            (_along, _up, _deep) = (Vector3.Right, Vector3.Up, Vector3.Back);
            (Length, Height, Depth) = (size.X, size.Y, size.Z);
        }
        else
        {
            (_along, _up, _deep) = (Vector3.Back, Vector3.Up, Vector3.Right);
            (Length, Height, Depth) = (size.Z, size.Y, size.X);
        }
        if (thick is not { } thin) return;
        _origin += _deep * ((Depth - thin) / 2);
        Depth = thin;
    }

    /// <summary>A place of the piece in units from its corner at From.</summary>
    internal Vector3 At(float along, float up, float deep) => _origin + _along * along + _up * up + _deep * deep;

    /// <summary>A direction of the frame in the world, where the axis Z points the other way.</summary>
    internal Vector3 Way(float along, float up, float deep)
    {
        var way = _along * along + _up * up + _deep * deep;
        return new(way.X, way.Y, -way.Z);
    }

    /// <summary>The end of the piece that the painter saw, going up its face: the top of a wall, and the near edge of a floor.</summary>
    internal float SeenEnd => LiesFlat ? 0 : Height;
}
