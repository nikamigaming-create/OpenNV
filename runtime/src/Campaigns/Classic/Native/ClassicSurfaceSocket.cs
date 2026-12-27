using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Match an insert to the inclined face of a housing that stands on the same source hex.</summary>
internal static class ClassicSurfaceSocket
{
    internal static bool Seat(Node3D parent, int tile, Node3D anchor, Node3D mount, string finish)
    {
        var direction = mount.Basis.Z.Normalized();
        var capacity = 0f;
        Transform3D? fitted = null;
        var own = mount.Transform.AffineInverse() * ClassicSceneryPlacement.Bounds(mount);
        foreach (var other in parent.GetChildren().OfType<Node3D>())
        {
            if (other == anchor || !other.Visible || !other.HasMeta("source_tile") || other.GetMeta("source_tile").AsInt32() != tile) continue;
            Traverse(other, Transform3D.Identity);
        }
        if (fitted is not { } pose) return false;
        mount.Transform = anchor.Transform.AffineInverse() * pose;
        mount.SetMeta("insert_surface", finish);
        return true;

        void Traverse(Node node, Transform3D pose)
        {
            if (node is Node3D part) pose *= part.Transform;
            if (node is MeshInstance3D { Mesh: { } mesh } visual)
                for (var s = 0; s < mesh.GetSurfaceCount(); s++)
                {
                    var material = mesh.SurfaceGetMaterial(s)?.ResourceName ?? "";
                    var active = visual.GetActiveMaterial(s)?.ResourceName ?? "";
                    if (!IsFinish(material, finish) && !IsFinish(active, finish)) continue;
                    var arrays = mesh.SurfaceGetArrays(s);
                    var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                    for (var i = 0; i < points.Length; i++) points[i] = pose * points[i];
                    if (Fit(own, points, order, direction, mount.Basis.Determinant() < 0) is not { } result || result.Area <= capacity) continue;
                    (fitted, capacity) = result;
                }
            foreach (var child in node.GetChildren()) Traverse(child, pose);
        }
    }

    private static bool IsFinish(string name, string finish) => name.Split('+', '|', '/')[0].Trim().Equals(finish, StringComparison.OrdinalIgnoreCase);

    /// <summary>Measure the flat part of the face without counting chamfers. The front of the insert
    /// stands three millimetres above the receiving plane, with the rest recessed into the frame.</summary>
    internal static (Transform3D Pose, float Area)? Fit(Aabb own, Vector3[] points, int[] order, Vector3 direction, bool mirror)
    {
        if (own.Size.X <= 0 || own.Size.Y <= 0 || points.Length < 3) return null;
        var best = 0f;
        var normal = Vector3.Zero;
        var origin = Vector3.Zero;
        var indexed = order.Length > 0;
        for (var i = 0; i + 2 < (indexed ? order.Length : points.Length); i += 3)
        {
            var a = points[indexed ? order[i] : i];
            var b = points[indexed ? order[i + 1] : i + 1];
            var c = points[indexed ? order[i + 2] : i + 2];
            var cross = (b - a).Cross(c - a);
            var area = cross.Length();
            if (area < 1e-6f) continue;
            var face = cross / area;
            if (direction.Dot(face) < 0) face = -face;
            if (direction.Dot(face) < .8f || Math.Abs(face.Y) > .6f) continue;
            // Prefer the exposed side of a pane with a matching back.
            if (area < best * .95f || area <= best * 1.05f && (a - origin).Dot(normal) <= 0) continue;
            (best, normal, origin) = (area, face, a);
        }
        if (best <= 0) return null;
        var right = Vector3.Up.Cross(normal).Normalized();
        var up = normal.Cross(right);
        var basis = new Basis(right, up, normal);
        var inverse = basis.Transposed();
        var extent = new Aabb(Vector3.Zero, Vector3.Zero);
        foreach (var point in points)
        {
            var local = inverse * (point - origin);
            if (Math.Abs(local.Z) <= .001f) extent = extent.Expand(local);
        }
        var size = extent.Size;
        if (size.X < own.Size.X * .3f || size.Y < own.Size.Y * .3f || size.X > own.Size.X * 2 || size.Y > own.Size.Y * 2) return null;
        var axes = basis * Basis.FromScale(new((mirror ? -1 : 1) * size.X / own.Size.X, size.Y / own.Size.Y, 1));
        var center = origin + basis * extent.GetCenter() + normal * .003f;
        return (new Transform3D(axes, center - axes * (own.GetCenter() with { Z = own.End.Z })), size.X * size.Y);
    }
}
