using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Measures models and brings them to the size of what was painted.</summary>
internal static class TacticsShapes
{
    /// <summary>The end of a long thing that is farthest on this way, in the world.</summary>
    internal static Vector3 FarEnd(Node3D thing, Vector3 way)
    {
        // Authored tools can have a bipod, magazine or blade extending beyond the firing point.
        if (thing.FindChild("barrel_tip", true, false) is Node3D socket) return socket.GlobalPosition;
        var bounds = ClassicSceneryPlacement.Bounds(thing);
        var half = Vector3.Zero;
        var axis = (int)bounds.GetLongestAxisIndex();
        half[axis] = bounds.Size[axis] / 2;
        var around = thing.GetParent<Node3D>().GlobalTransform;
        var (one, other) = (around * (bounds.GetCenter() + half), around * (bounds.GetCenter() - half));
        return one.Dot(way) > other.Dot(way) ? one : other;
    }

    /// <summary>Stands a model in a box of this size, turned by so many degrees. The box may stretch it.</summary>
    /// <param name="looksLeft">Whether something as deep as it is wide was painted with its front to the lower left.</param>
    internal static Node3D Fitted(Node3D model, TacticsFit fit, float degrees, Vector3 box, bool looksLeft)
    {
        return Grounded(model, Fitted(ClassicSceneryPlacement.Bounds(model).Size, fit, degrees, box, looksLeft));
    }

    /// <summary>The same for a model of this size: how it has to be turned and stretched.</summary>
    internal static Basis Fitted(Vector3 size, TacticsFit fit, float degrees, Vector3 box, bool looksLeft)
    {
        if (IsAcross(size, box, looksLeft))
        {
            degrees -= 90;
            size = new(size.Z, size.Y, size.X);
        }
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(degrees));
        var scale = Vector3.One;
        if (fit == TacticsFit.Height) scale *= box.Y / size.Y;
        if (fit == TacticsFit.Box) scale = box / size;
        return Basis.FromScale(scale) * turn;
    }

    /// <summary>
    /// Nothing that stands in a mission is turned: the same thing was painted twice, with its front to the lower right, as our models
    /// stand, or to the lower left. Its box tells which of the two it is, unless it is square.
    /// </summary>
    private static bool IsAcross(Vector3 size, Vector3 box, bool looksLeft)
    {
        const float Oblong = 1.2f;
        if (Mathf.IsEqualApprox(box.X, box.Z)) return looksLeft;
        // A model that is much deeper than wide lies along the box with its depth.
        return size.Z > size.X * Oblong != box.Z > box.X;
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
