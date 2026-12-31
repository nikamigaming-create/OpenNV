using Godot;

// Short vertical casts in source coordinates (Z up). LAND alone is often
// several metres below a street or a dock. Only use opaque static faces,
// and never search above the step band for roofs or below it for another floor.
internal sealed class WalkSurface
{
    private const float Bucket = 128;
    private readonly Dictionary<(int, int), List<Face>> buckets = [];
    private readonly record struct Face(Vector3 A, Vector3 B, Vector3 C, float Area);

    internal void Add(Vector3 a, Vector3 b, Vector3 c)
    {
        var ab = b - a;
        var ac = c - a;
        var normal = ab.Cross(ac);
        // Godot triangle winding is clockwise. Reject backs and steep slopes.
        if (normal.Z >= 0 || normal.Z * normal.Z < normal.LengthSquared() * .5f) return;
        var min = a.Min(b).Min(c) / Bucket;
        var max = a.Max(b).Max(c) / Bucket;
        var face = new Face(a, ab, ac, normal.Z);
        for (int y = Mathf.FloorToInt(min.Y); y <= Mathf.FloorToInt(max.Y); y++)
            for (int x = Mathf.FloorToInt(min.X); x <= Mathf.FloorToInt(max.X); x++)
            {
                if (!buckets.TryGetValue((x, y), out var list)) buckets[(x, y)] = list = [];
                list.Add(face);
            }
    }

    internal void Register(ArrayMesh mesh, Transform3D pose)
    {
        for (int i = 0; i < mesh.GetSurfaceCount(); i++)
        {
            if (mesh.SurfaceGetMaterial(i) is BaseMaterial3D material &&
                material.Transparency != BaseMaterial3D.TransparencyEnum.Disabled) continue;
            using var arrays = mesh.SurfaceGetArrays(i);
            var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            for (int j = 0; j < points.Length; j++) points[j] = pose * points[j];
            for (int j = 0; j < indices.Length; j += 3)
                Add(points[indices[j]], points[indices[j + 1]], points[indices[j + 2]]);
        }
    }

    internal float? Below(Vector3 p, float land)
    {
        const float step = 16, drop = 96;
        float top = p.Z + step;
        float best = float.IsFinite(land) && land <= top ? land : float.NegativeInfinity;
        if (buckets.TryGetValue((Mathf.FloorToInt(p.X / Bucket), Mathf.FloorToInt(p.Y / Bucket)), out var list))
            foreach (var face in list)
            {
                var d = p - face.A;
                float s = (d.X * face.C.Y - d.Y * face.C.X) / face.Area;
                float t = (face.B.X * d.Y - face.B.Y * d.X) / face.Area;
                if (s < 0 || t < 0 || s + t > 1) continue;
                float z = face.A.Z + s * face.B.Z + t * face.C.Z;
                if (z <= top && z > best) best = z;
            }
        return best >= p.Z - drop ? best : null;
    }

    internal static void Fixture()
    {
        var surface = new WalkSurface();
        foreach (float h in new[] { 12f, 112f })
            surface.Add(new(-160, -160, h), new(-160, 180, h), new(180, -160, h + 34));
        surface.Add(new(-160, -160, 35), new(180, -160, 35), new(-160, 180, 35));
        if (surface.Below(new(-20, -20, 30), -5) != 26 ||
            surface.Below(new(120, 120, 30), -5) != -5 ||
            surface.Below(new(-20, -20, 300), -5) != null)
            throw new InvalidDataException("Wrong street, terrain or unsupported floor");
    }
}
