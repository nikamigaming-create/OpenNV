using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Triangles to be drawn together, gathered away from the main thread.</summary>
internal sealed class TacticsFabric
{
    private readonly List<Vector3> _points = [];
    private readonly List<Vector3> _normals = [];
    private readonly List<Vector2> _dots = [];
    private readonly List<Vector2> _stuffs = [];
    private readonly List<int> _corners = [];

    internal bool IsEmpty => _corners.Count == 0;
    internal int CornerCount => _corners.Count;
    internal Vector3 Position(int corner) => _points[_corners[corner]];
    internal Vector3 Normal(int corner) => _normals[_corners[corner]];

    /// <param name="dot">Where the painted picture shows this place.</param>
    /// <param name="stuff">The number of what it is made of.</param>
    /// <param name="shade">How much light reaches it: less where it lies inside something.</param>
    internal int Point(Vector3 point, Vector3 normal, Vector2 dot, int stuff, float shade = 1)
    {
        _points.Add(point);
        _normals.Add(normal);
        _dots.Add(dot);
        _stuffs.Add(new(stuff, shade));
        return _points.Count - 1;
    }

    /// <summary>Adds a triangle whose corners go round with the clock for whoever sees its front.</summary>
    internal void Triangle(int a, int b, int c)
    {
        _corners.Add(a);
        _corners.Add(b);
        _corners.Add(c);
    }

    internal void Square(int a, int b, int c, int d)
    {
        Triangle(a, b, c);
        Triangle(a, c, d);
    }

    internal ArrayMesh Mesh(Material material)
    {
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Godot.Mesh.ArrayType.Max);
        arrays[(int)Godot.Mesh.ArrayType.Vertex] = _points.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.Normal] = _normals.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.TexUV] = _dots.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.TexUV2] = _stuffs.ToArray();
        arrays[(int)Godot.Mesh.ArrayType.Index] = _corners.ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }
}
