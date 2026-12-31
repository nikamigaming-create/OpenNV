using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Some twin fittings hang from machinery in the middle of a room. Use the seats of
/// both plugs and the actual faces of the neighbouring solids. Keep the cable and plugs rigid.</summary>
internal static class ClassicTwinMount
{
    internal static bool Place(Node3D parent, Node3D anchor, Node3D mount)
    {
        var points = new HashSet<Vector3>();
        var faces = new List<Vector3>();
        Visit(mount, mount.Transform.AffineInverse(), true);
        if (points.Count == 0) return false;
        var back = points.Min(p => p.Z);
        var ends = points.Where(p => p.Z - back < .002f).ToArray();
        if (ends.Length < 6) return false;
        var middle = (ends.Min(p => p.X) + ends.Max(p => p.X)) * .5f;
        var left = Centre(ends.Where(p => p.X < middle));
        var right = Centre(ends.Where(p => p.X > middle));
        if (left is not { } a || right is not { } b || b.X - a.X < .06f) return false;
        var initial = anchor.Transform * mount.Transform;
        var at = initial * ((a + b) * .5f);
        foreach (var other in parent.GetChildren().OfType<Node3D>())
        {
            if (other == anchor || !other.Visible || !other.HasMeta("source_tile") || other is Sprite3D or Light3D ||
                other.Position.DistanceSquaredTo(at) > 36 || other.HasMeta("insert_surface")) continue;
            if (ClassicSceneryPlacement.Extent(other) is not { } box || box.Size.Y < .4f || !box.Grow(2).HasPoint(at)) continue;
            Visit(other, Transform3D.Identity, false);
        }
        if (Fit(initial, a, b, points.Min(p => p.Y), faces) is not { } pose) return false;
        mount.Transform = anchor.Transform.AffineInverse() * pose;
        mount.SetMeta("socket_contacts", 2);
        return true;

        void Visit(Node node, Transform3D pose, bool own)
        {
            if (node is Node3D spatial) pose *= spatial.Transform;
            if (node is MeshInstance3D { Mesh: { } mesh, Visible: true })
            {
                if (own)
                    foreach (var p in ClassicSceneryPlacement.Points(mesh)) points.Add(pose * p);
                else
                {
                    var triangles = mesh.GetFaces();
                    var mirror = pose.Basis.Determinant() < 0;
                    for (var i = 0; i < triangles.Length; i += 3)
                    {
                        faces.Add(pose * triangles[i]);
                        faces.Add(pose * triangles[i + (mirror ? 2 : 1)]);
                        faces.Add(pose * triangles[i + (mirror ? 1 : 2)]);
                    }
                }
            }
            foreach (var child in node.GetChildren()) Visit(child, pose, own);
        }
    }

    private static Vector3? Centre(IEnumerable<Vector3> group)
    {
        Aabb? bounds = null;
        foreach (var p in group) bounds = bounds?.Expand(p) ?? new Aabb(p, Vector3.Zero);
        return bounds is { } box && box.Size.X > .01f && box.Size.Y > .01f ? box.GetCenter() : null;
    }

    private readonly record struct Triangle(Vector3 A, Vector3 B, Vector3 C)
    {
        internal bool Supports(Vector3 p, Vector3 normal)
        {
            if (Math.Abs((p - A).Dot(normal)) > .007f) return false;
            return (B - A).Cross(p - A).Dot(normal) <= 1e-5f &&
                (C - B).Cross(p - B).Dot(normal) <= 1e-5f &&
                (A - C).Cross(p - C).Dot(normal) <= 1e-5f;
        }
    }

    internal static Transform3D? Fit(Transform3D original, Vector3 left, Vector3 right, float bottom, List<Vector3> faces)
    {
        var mid = (left + right) * .5f;
        var from = original * mid;
        var eye = ClassicSceneryPlacement.ScreenY(0).Normalized();
        var best = float.PositiveInfinity;
        Transform3D? result = null;
        var surfaces = new Dictionary<(int, int, int), List<Triangle>>();
        for (var i = 0; i < faces.Count; i += 3)
        {
            var (a, b, c) = (faces[i], faces[i + 1], faces[i + 2]);
            var area = (c - a).Cross(b - a);
            if (area.LengthSquared() < 1e-8f) continue;
            var normal = area.Normalized();
            if (Math.Abs(normal.Y) > .002f || normal.Dot(eye) < .12f) continue;
            var distance = (a - from).Dot(normal);
            if (Math.Abs(distance) > 1.7f) continue;
            var key = (Mathf.RoundToInt(normal.X * 1000), Mathf.RoundToInt(normal.Z * 1000), Mathf.RoundToInt(distance * 100));
            if (!surfaces.TryGetValue(key, out var group)) surfaces.Add(key, group = []);
            group.Add(new(a, b, c));
        }
        foreach (var group in surfaces.Values)
        {
            var first = group[0];
            var normal = (first.C - first.A).Cross(first.B - first.A).Normalized();
            var along = Vector3.Up.Cross(normal).Normalized();
            var basis = new Basis(along * (original.Basis.Determinant() < 0 ? -1 : 1), Vector3.Up, normal) * Basis.FromScale(original.Basis.Scale.Abs());
            var centre = from + normal * (first.A - from).Dot(normal);
            var gap = basis * (right - left) * .5f;
            var turn = .035f * (1 - normal.Dot(original.Basis.Z.Normalized()));
            var min = float.PositiveInfinity;
            var max = float.NegativeInfinity;
            foreach (var triangle in group)
            {
                Include(triangle.A);
                Include(triangle.B);
                Include(triangle.C);
            }
            if (max - min < Math.Abs(2 * gap.Dot(along)) + .08f) continue;
            for (var side = -24; side <= 24; side++)
                for (var up = -18; up <= 22; up++)
                {
                    var p = centre + .05f * (along * side + Vector3.Up * up);
                    if (p.Y - (mid.Y - bottom) * basis.Y.Y < -.02f) continue;
                    var delta = p - from;
                    var score = turn + Project(delta) + .06f * delta.LengthSquared();
                    if (score >= best || delta.LengthSquared() > 3.3f || !Wide(p - gap) || !Wide(p + gap)) continue;
                    best = score;
                    result = new(basis, p - basis * mid);
                }

            void Include(Vector3 point)
            {
                var position = along.Dot(point);
                min = Math.Min(position, min);
                max = Math.Max(position, max);
            }
            bool Wide(Vector3 p) => On(p) && On(p + along * .06f) && On(p - along * .06f) && On(p + Vector3.Up * .06f) && On(p - Vector3.Up * .06f);
            bool On(Vector3 p)
            {
                foreach (var triangle in group)
                    if (triangle.Supports(p, normal)) return true;
                return false;
            }
        }
        return result;

        static float Project(Vector3 delta)
        {
            var u = ClassicSceneryPlacement.ScreenX.Dot(delta);
            var v = ClassicSceneryPlacement.ScreenY(43.11f).Dot(delta);
            return (u * u + v * v) / 1024;
        }
    }
}
