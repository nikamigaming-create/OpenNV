using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools.SharedContent;

internal sealed partial class WorldFloorLook
{
    private sealed record Receiver(Mesh Mesh, Transform3D At, Aabb Bounds, uint Layers);
    private sealed record FaceData(Vector3[] Points, Vector3[] Normals, int[] Indices);
    private readonly List<Receiver> _receivers = [];
    private readonly Dictionary<(ulong Mesh, int Surface), FaceData> _triangles = [];
    private bool _collected;

    private void Collect(Node node, Transform3D parent)
    {
        if (node is Viewport or ClassicWallPaint or Sprite3D or Node3D { Visible: false }) return;
        var at = node is Node3D n ? parent * n.Transform : parent;
        if (node is GeometryInstance3D { CastShadow: not GeometryInstance3D.ShadowCastingSetting.ShadowsOnly } visual)
        {
            var layers = visual.Layers & (ClassicWorldPreview.SharedLayer | ClassicWorldPreview.ModelView | ClassicWorldPreview.CaveCeilingLayer);
            if (layers != 0)
            {
                void Add(Mesh geometry, Transform3D where)
                {
                    _receivers.Add(new(geometry, where, where * geometry.GetAabb(), layers));
                }
                if (node is MeshInstance3D { Mesh: { } mesh, Skin: null }) Add(mesh, at);
                else if (node is MultiMeshInstance3D { Multimesh: { Mesh: { } piece } many })
                {
                    var count = many.VisibleInstanceCount < 0 ? many.InstanceCount : many.VisibleInstanceCount;
                    for (var i = 0; i < count; ++i) Add(piece, at * many.GetInstanceTransform(i));
                }
            }
        }
        foreach (var child in node.GetChildren()) Collect(child, at);
    }

    private FaceData Triangles(Mesh mesh, int surface)
    {
        var key = (mesh.GetInstanceId(), surface);
        if (_triangles.TryGetValue(key, out var data)) return data;
        using var arrays = mesh.SurfaceGetArrays(surface);
        var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array();
        var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
        if ((indices.Length > 0 ? indices.Length : points.Length) % 3 != 0 ||
            normals.Length > 0 && normals.Length != points.Length)
            throw new InvalidDataException("A wall paint receiver has incomplete triangle data.");
        return _triangles[key] = new(points, normals, indices);
    }

    private void Project(WorldPaintClip clip, Mesh mesh, Transform3D local)
    {
        var determinant = local.Basis.Determinant();
        if (determinant == 0) throw new InvalidDataException("Cannot paint a collapsed surface.");
        var normal = local.Basis.Inverse().Transposed();
        for (var s = 0; s < mesh.GetSurfaceCount(); ++s)
        {
            if (mesh is ArrayMesh made && made.SurfaceGetPrimitiveType(s) != Mesh.PrimitiveType.Triangles) continue;
            var (points, normals, order) = Triangles(mesh, s);
            var count = order.Length == 0 ? points.Length : order.Length;
            WorldPaintClip.Corner Corner(int i)
            {
                var j = order.Length == 0 ? i : order[i];
                return new(local * points[j], normals.Length == 0 ? Vector3.Zero : (normal * normals[j]).Normalized());
            }
            for (var i = 0; i < count; i += 3)
                if (determinant > 0) clip.Add(Corner(i), Corner(i + 1), Corner(i + 2));
                else clip.Add(Corner(i), Corner(i + 2), Corner(i + 1));
        }
    }

    private WorldSeen? Paint(ClassicWallPaint paint)
    {
        if (!_collected)
        {
            foreach (var top in _nodes) Collect(top, Transform3D.Identity);
            _collected = true;
        }
        var box = (paint.Transform * new Aabb(-paint.Size * .5f, paint.Size)).Grow(.00001f);
        var local = paint.Transform.AffineInverse();
        var clip = new WorldPaintClip(paint.Size, paint.NormalFade);
        foreach (var receiver in _receivers)
            if ((receiver.Layers & paint.CullMask) != 0 && box.Intersects(receiver.Bounds))
                Project(clip, receiver.Mesh, local * receiver.At);
        if (clip.Positions.Count == 0 || paint.TextureAlbedo is null || clip.Opacity.TrueForAll(v => v == 0))
        {
            Say(Thing(paint) ?? Here, "Wall paint has no facing triangles or visible strokes within its projection volume.");
            return null;
        }
        using var values = new Godot.Collections.Array();
        values.Resize((int)Mesh.ArrayType.Max);
        values[(int)Mesh.ArrayType.Vertex] = clip.Positions.ToArray();
        values[(int)Mesh.ArrayType.Normal] = clip.Normals.ToArray();
        values[(int)Mesh.ArrayType.TexUV] = clip.Coordinates.ToArray();
        values[(int)Mesh.ArrayType.Color] = clip.Opacity.Select(a => new Color(1, 1, 1, a)).ToArray();
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, values);
        mesh.SurfaceSetMaterial(0, new StandardMaterial3D
        {
            AlbedoTexture = paint.TextureAlbedo,
            AlbedoColor = paint.Modulate with { A = paint.Modulate.A * paint.AlbedoMix },
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            VertexColorUseAsAlbedo = true,
            Roughness = 1,
        });
        var shape = _book.Shapes.Number(mesh, [Transform3D.Identity])
            ?? throw new InvalidDataException("Lost a clipped wall paint layer.");
        return new("WallPaint", shape, _book.Shapes.Place(paint.Transform), Thing(paint));
    }
}
