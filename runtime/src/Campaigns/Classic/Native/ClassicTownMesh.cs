using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One corner of a face: where it is, and where on its surface it lies, in metres to the right and up.</summary>
internal readonly record struct ClassicTownCorner(Vector3 At, Vector2 Spot);

/// <summary>Collects the faces of walls and roofs into one mesh with one material.</summary>
internal sealed class ClassicTownMesh
{
    private readonly List<Vector3> _points = [];
    private readonly List<Vector3> _normals = [];
    private readonly List<float> _tangents = [];
    private readonly List<Vector2> _spots = [];
    private readonly List<Vector2> _stuffs = [];
    private readonly List<Color> _tints = [];
    private readonly List<int> _order = [];

    internal int Triangles => _order.Count / 3;

    /// <summary>A flat face with four corners in turn.</summary>
    internal void Face(ClassicTownCorner a, ClassicTownCorner b, ClassicTownCorner c, ClassicTownCorner d, Vector3 normal, ClassicTownCoat coat) =>
        Face(a, b, c, d, normal, normal, normal, normal, coat);

    /// <summary>A face that belongs to something round: every corner has a direction of its own.</summary>
    internal void Face(ClassicTownCorner a, ClassicTownCorner b, ClassicTownCorner c, ClassicTownCorner d, Vector3 na, Vector3 nb, Vector3 nc, Vector3 nd, ClassicTownCoat coat)
    {
        var first = _points.Count;
        var (right, above) = Lie(a, b, d);
        Corner(a, na, right, above, coat);
        Corner(b, nb, right, above, coat);
        Corner(c, nc, right, above, coat);
        Corner(d, nd, right, above, coat);
        var clockwise = (c.At - a.At).Cross(b.At - a.At).Dot(na + nc) > 0;
        int[] order = clockwise ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2];
        foreach (var corner in order) _order.Add(first + corner);
    }

    /// <summary>
    /// A squared timber, board or block: its middle, its three half edges, and the way its grain runs (the first edge).
    /// Where on the surface it was cut from is thrown with the given number, so no two are alike.
    /// </summary>
    internal void Block(Vector3 middle, Vector3 along, Vector3 high, Vector3 deep, ClassicTownCoat coat, int number, bool ends = true)
    {
        var from = new Vector2(ClassicCountryMap.Hash(number, 3, 51), ClassicCountryMap.Hash(number, 7, 53)) * ClassicTownSurface.Repeat;
        Side(middle, along, high, deep, from, coat);
        Side(middle, along, high, -deep, from + new Vector2(.7f, .31f), coat);
        Side(middle, along, deep, high, from + new Vector2(1.3f, .53f), coat);
        Side(middle, along, deep, -high, from + new Vector2(1.9f, .83f), coat);
        if (!ends) return;
        Side(middle, deep, high, along, from, coat);
        Side(middle, deep, high, -along, from, coat);
    }

    // One side of a block, looking out along the last edge.
    private void Side(Vector3 middle, Vector3 right, Vector3 above, Vector3 outward, Vector2 from, ClassicTownCoat coat)
    {
        var centre = middle + outward;
        var size = new Vector2(right.Length(), above.Length());
        ClassicTownCorner At(int x, int y) => new(centre + right * x + above * y, from + new Vector2(size.X * x, size.Y * y));
        Face(At(-1, 1), At(1, 1), At(1, -1), At(-1, -1), outward.Normalized(), coat);
    }

    internal ArrayMesh Close(Material material)
    {
        var mesh = NativeHold.Keep(new ArrayMesh());
        if (_points.Count == 0) return mesh;
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = _points.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = _normals.ToArray();
        arrays[(int)Mesh.ArrayType.Tangent] = _tangents.ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = _spots.ToArray();
        arrays[(int)Mesh.ArrayType.TexUV2] = _stuffs.ToArray();
        arrays[(int)Mesh.ArrayType.Color] = _tints.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = _order.ToArray();
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }

    // Which way on the face its surface runs to the right, and which way up.
    private static (Vector3 Right, Vector3 Above) Lie(ClassicTownCorner a, ClassicTownCorner b, ClassicTownCorner d)
    {
        Vector3 one = b.At - a.At, two = d.At - a.At;
        Vector2 first = b.Spot - a.Spot, second = d.Spot - a.Spot;
        var turn = first.Cross(second);
        if (Math.Abs(turn) < 1e-9f) return (one.Normalized(), two.Normalized());
        var right = (one * second.Y - two * first.Y) / turn;
        var above = (two * first.X - one * second.X) / turn;
        return (right.Normalized(), above.Normalized());
    }

    private void Corner(ClassicTownCorner corner, Vector3 normal, Vector3 right, Vector3 above, ClassicTownCoat coat)
    {
        var tangent = (right - normal * normal.Dot(right)).Normalized();
        _points.Add(corner.At);
        _normals.Add(normal);
        _tangents.Add(tangent.X);
        _tangents.Add(tangent.Y);
        _tangents.Add(tangent.Z);
        _tangents.Add(normal.Cross(tangent).Dot(above) < 0 ? -1 : 1);
        _spots.Add(corner.Spot);
        _stuffs.Add(new Vector2((int)coat.Stuff, (int)coat.Lie));
        // The shader doubles the tint, so that a face can also be made brighter.
        _tints.Add(new Color(coat.Tint.R / 2, coat.Tint.G / 2, coat.Tint.B / 2, coat.Open));
    }
}
