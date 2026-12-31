using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The rocks of the later games are shells: open wherever their makers buried them. Out in the open every hole is closed
/// with the same stone, so that a rock is a rock from all sides.
/// </summary>
internal static class ClassicRockShell
{
    private const float Weld = 50;

    /// <summary>Closes a rock that stands there as a whole model.</summary>
    internal static void Close(Node3D root)
    {
        var parts = new List<(Mesh, Transform3D)>();
        Visit(root, Transform3D.Identity);
        var closed = Close([.. parts]);
        if (closed.Length > parts.Count) root.AddChild(new MeshInstance3D { Name = "RockBack", Mesh = closed[^1].Mesh });
        void Visit(Node3D node, Transform3D at)
        {
            if (node is MeshInstance3D { Layers: not 0, Mesh: { } mesh, Skin: null } shown)
            {
                var own = (Mesh)mesh.Duplicate();
                for (var surface = 0; surface < own.GetSurfaceCount(); surface++) own.SurfaceSetMaterial(surface, shown.GetActiveMaterial(surface));
                parts.Add((own, at));
            }
            foreach (var child in node.GetChildren().OfType<Node3D>()) if (child.Visible) Visit(child, at * child.Transform);
        }
    }

    internal static (Mesh Mesh, Transform3D At)[] Close((Mesh Mesh, Transform3D At)[] parts)
    {
        var points = new List<Vector3>();
        var known = new Dictionary<Vector3I, int>();
        var edges = new Dictionary<(int From, int To), int>();
        var tint = Vector4.Zero;
        double shown = 0, painted = 0;
        Material? stone = null;
        var most = 0f;
        int Point(Vector3 at)
        {
            var key = (Vector3I)(at * Weld).Round();
            if (known.TryGetValue(key, out var index)) return index;
            known.Add(key, index = points.Count);
            points.Add(at);
            return index;
        }
        foreach (var (mesh, at) in parts)
            for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
            {
                using var arrays = mesh.SurfaceGetArrays(surface);
                var corners = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                var order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                var uv = arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array();
                var colours = arrays[(int)Mesh.ArrayType.Color].AsColorArray();
                if (order.Length == 0) order = [.. Enumerable.Range(0, corners.Length)];
                var turned = at.Basis.Determinant() < 0;
                var wide = 0f;
                for (var index = 0; index + 2 < order.Length; index += 3)
                {
                    int i = order[index], j = order[index + 1], k = order[index + 2];
                    if (turned) (j, k) = (k, j);
                    Vector3 p = at * corners[i], q = at * corners[j], r = at * corners[k];
                    int a = Point(p), b = Point(q), c = Point(r);
                    if (a == b || b == c || a == c) continue;
                    var size = (q - p).Cross(r - p).Length();
                    wide += size;
                    if (uv.Length != 0)
                    {
                        shown += size;
                        painted += Math.Abs((uv[j] - uv[i]).Cross(uv[k] - uv[i]));
                    }
                    foreach (var edge in new[] { (a, b), (b, c), (c, a) }) edges[edge] = edges.GetValueOrDefault(edge) + 1;
                }
                foreach (var colour in colours) tint += new Vector4(colour.R, colour.G, colour.B, 1);
                if (wide > most)
                {
                    most = wide;
                    stone = mesh.SurfaceGetMaterial(surface);
                }
            }
        var open = new Dictionary<int, List<int>>();
        foreach (var ((from, to), count) in edges)
            for (var left = count - edges.GetValueOrDefault((to, from)); left > 0; left--)
            {
                if (!open.TryGetValue(from, out var next)) open.Add(from, next = []);
                next.Add(to);
            }
        if (open.Count < 3 || stone is null) return parts;

        var spread = shown > 0 && painted > 0 ? (float)Math.Sqrt(painted / shown) : .3f;
        var hue = tint.W > 0 ? new Color(tint.X / tint.W, tint.Y / tint.W, tint.Z / tint.W) : Colors.White;
        var vertices = new List<Vector3>();
        var normals = new List<Vector3>();
        var faces = new List<int>();
        while (open.Count > 0)
        {
            var start = open.Keys.First();
            var loop = new List<int>();
            var here = start;
            while (open.TryGetValue(here, out var onward))
            {
                loop.Add(here);
                var next = onward[^1];
                onward.RemoveAt(onward.Count - 1);
                if (onward.Count == 0) open.Remove(here);
                here = next;
                if (here == start) break;
            }
            if (loop.Count >= 3) Fill([.. loop.Select(index => points[index])]);
        }
        if (faces.Count == 0) return parts;
        using var made = new Godot.Collections.Array();
        made.Resize((int)Mesh.ArrayType.Max);
        // Every face carries the stone from the side it looks to, so that none is stretched.
        var corners3 = new Vector3[faces.Count];
        var leans = new Vector3[faces.Count];
        var marks = new Vector2[faces.Count];
        var along = new float[faces.Count * 4];
        for (var index = 0; index < faces.Count; index += 3)
        {
            var look = normals[faces[index]] + normals[faces[index + 1]] + normals[faces[index + 2]];
            var size = look.Abs();
            var (right, down) = size.Y > size.X && size.Y > size.Z ? (Vector3.Right, Vector3.Back) : size.X > size.Z ? (Vector3.Back, Vector3.Down) : (Vector3.Right, Vector3.Down);
            for (var corner = 0; corner < 3; corner++)
            {
                var at = index + corner;
                corners3[at] = vertices[faces[at]];
                leans[at] = normals[faces[at]];
                marks[at] = new Vector2(corners3[at].Dot(right), corners3[at].Dot(down)) * spread;
                var line = (right - leans[at] * leans[at].Dot(right)).Normalized();
                (along[at * 4], along[at * 4 + 1], along[at * 4 + 2], along[at * 4 + 3]) = (line.X, line.Y, line.Z, 1);
            }
        }
        made[(int)Mesh.ArrayType.Vertex] = corners3;
        made[(int)Mesh.ArrayType.Normal] = leans;
        made[(int)Mesh.ArrayType.TexUV] = marks;
        made[(int)Mesh.ArrayType.Tangent] = along;
        made[(int)Mesh.ArrayType.Color] = Enumerable.Repeat(hue, faces.Count).ToArray();
        made[(int)Mesh.ArrayType.Index] = Enumerable.Range(0, faces.Count).ToArray();
        var cap = NativeHold.Keep(new ArrayMesh());
        cap.AddTriangles(made);
        cap.SurfaceSetMaterial(0, stone);
        return [.. parts, (cap, Transform3D.Identity)];

        void Fill(Vector3[] rim)
        {
            var middle = rim.Aggregate(Vector3.Zero, (sum, point) => sum + point) / rim.Length;
            var reach = rim.Average(point => point.DistanceTo(middle));
            if (reach < .06f) return;
            // The filling runs the other way round than the edge it closes; faces are seen from the side they go clockwise on.
            var outward = Vector3.Zero;
            for (var index = 0; index < rim.Length; index++) outward += (middle - rim[(index + 1) % rim.Length]).Cross(rim[index] - rim[(index + 1) % rim.Length]);
            if (outward.LengthSquared() < 1e-8f) return;
            outward = outward.Normalized();
            // Underneath it stays flat, everywhere else it bulges like the rest of the rock.
            var bulge = outward.Y < -.7f ? 0 : reach * .3f;
            const int Rings = 4;
            var first = vertices.Count;
            for (var ring = 0; ring <= Rings; ring++)
                for (var index = 0; index < rim.Length; index++)
                {
                    var share = ring / (float)Rings;
                    var at = rim[index].Lerp(middle, share);
                    var rough = MathF.Sin(at.X * 3.1f + at.Y * 1.7f) * MathF.Sin(at.Z * 2.7f - at.Y * 2.3f);
                    at += outward * bulge * ((1 - (1 - share) * (1 - share)) + .35f * rough * share * (1 - share) * 4 * (ring == Rings ? 0 : 1));
                    vertices.Add(at);
                    normals.Add(Vector3.Zero);
                }
            for (var ring = 0; ring < Rings; ring++)
                for (var index = 0; index < rim.Length; index++)
                {
                    int one = first + ring * rim.Length + index, two = first + ring * rim.Length + (index + 1) % rim.Length, over = one + rim.Length, beside = two + rim.Length;
                    Face(two, one, over);
                    if (ring < Rings - 1) Face(two, over, beside);
                }
            for (var index = first; index < normals.Count; index++) normals[index] = normals[index].LengthSquared() > 1e-10f ? normals[index].Normalized() : outward;
        }
        void Face(int a, int b, int c)
        {
            var away = (vertices[c] - vertices[a]).Cross(vertices[b] - vertices[a]);
            if (away.LengthSquared() < 1e-12f) return;
            faces.AddRange([a, b, c]);
            normals[a] += away;
            normals[b] += away;
            normals[c] += away;
        }
    }
}
