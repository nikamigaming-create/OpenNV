using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Measures models and brings them to the size of what was painted.</summary>
internal static class TacticsShapes
{
    /// <summary>The end of a long thing that is farthest on this way, in the world.</summary>
    internal static Vector3 FarEnd(Node3D thing, Vector3 way)
    {
        var bounds = ClassicSceneryPlacement.Bounds(thing);
        var half = Vector3.Zero;
        var axis = (int)bounds.GetLongestAxisIndex();
        half[axis] = bounds.Size[axis] / 2;
        var around = thing.GetParent<Node3D>().GlobalTransform;
        var (one, other) = (around * (bounds.GetCenter() + half), around * (bounds.GetCenter() - half));
        return one.Dot(way) > other.Dot(way) ? one : other;
    }

    /// <summary>Stands a model in a box of this size, turned by so many degrees. The box may stretch it.</summary>
    internal static Node3D Fitted(Node3D model, TacticsFit fit, float degrees, Vector3 box)
    {
        var size = ClassicSceneryPlacement.Bounds(model).Size;
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(degrees));
        var scale = Vector3.One;
        if (fit == TacticsFit.Height) scale *= box.Y / size.Y;
        if (fit == TacticsFit.Box)
        {
            if (size.X > size.Z != box.X > box.Z)
            {
                turn *= new Basis(Vector3.Up, Mathf.Pi / 2);
                size = new(size.Z, size.Y, size.X);
            }
            scale = box / size;
        }
        return Grounded(model, Basis.FromScale(scale) * turn);
    }

    /// <summary>Lays a weapon flat on the ground.</summary>
    internal static Node3D Laid(Node3D weapon)
    {
        var turn = ClassicSceneryPlacement.Bounds(weapon).GetShortestAxisIndex() switch
        {
            Vector3.Axis.X => new Basis(Vector3.Back, Mathf.Pi / 2),
            Vector3.Axis.Z => new Basis(Vector3.Right, Mathf.Pi / 2),
            _ => Basis.Identity,
        };
        return Grounded(weapon, turn);
    }

    private static Node3D Grounded(Node3D model, Basis basis)
    {
        var whole = new Node3D();
        var inside = new Node3D { Basis = basis };
        whole.AddChild(inside);
        inside.AddChild(model);
        var bounds = ClassicSceneryPlacement.Bounds(whole);
        inside.Position = new(-bounds.GetCenter().X, -bounds.Position.Y, -bounds.GetCenter().Z);
        return whole;
    }
}
