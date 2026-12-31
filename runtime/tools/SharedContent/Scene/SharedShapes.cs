using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("Triangles that are all made of one thing. Three numbers of Order are one triangle, clockwise as it is seen from its front. 32767 in Normals and 255 in Tones and " +
    "Shares stand for one. Bones and Shares hold four for each corner, or eight.")]
internal sealed record SharedPiece(
    SharedArray Points,
    SharedArray Order,
    float[] Low,
    float[] High,
    SharedArray? Normals = null,
    SharedArray? Uvs = null,
    [property: Description("What the surface asks for besides: how far the corners of a card of leaves stand off from its middle.")] SharedArray? Uvs2 = null,
    SharedArray? Tones = null,
    SharedArray? Bones = null,
    SharedArray? Shares = null);

/// <summary>Collects the pieces of a document, each once. Large ones have a file of their own, which every document that needs one shares.</summary>
internal sealed class SharedPieces(SharedPart part, SharedArrays own)
{
    private const int Large = 64 * 1024;
    private readonly Dictionary<(ulong Mesh, int Surface), int?> _known = [];
    private readonly Dictionary<string, int> _same = [];
    private readonly List<Mesh> _held = [];

    internal List<SharedPiece> All { get; } = [];

    /// <summary>The number of one surface of a mesh, or nothing where it has no triangles.</summary>
    internal int? Number(Mesh mesh, int surface)
    {
        var key = (mesh.GetInstanceId(), surface);
        if (_known.TryGetValue(key, out var known)) return known;
        _held.Add(mesh);
        return _known[key] = Once(new Corners(mesh, surface));
    }

    private int? Once(Corners corners)
    {
        if (corners.Order.Length < 3) return null;
        var name = corners.Hash();
        if (_same.TryGetValue(name, out var number)) return number;
        if (corners.Bytes < Large) All.Add(corners.Write(own));
        else
        {
            using var file = part.Arrays($"pieces/{name}", SharedOrigin.Local);
            All.Add(corners.Write(file));
        }
        return _same[name] = All.Count - 1;
    }

    /// <summary>The corners of one surface, in the types they are written in.</summary>
    private sealed class Corners
    {
        private readonly Vector3[] _points;
        private readonly short[] _normals;
        private readonly Vector2[] _uvs, _uvs2;
        private readonly byte[] _tones, _shares;
        private readonly ushort[] _bones;
        internal int[] Order { get; }

        internal Corners(Mesh mesh, int surface)
        {
            using var arrays = mesh.SurfaceGetArrays(surface);
            var triangles = mesh is not ArrayMesh made || made.SurfaceGetPrimitiveType(surface) == Mesh.PrimitiveType.Triangles;
            _points = triangles && arrays.Count > 0 ? arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array() : [];
            if (_points.Length == 0) { (_normals, _uvs, _uvs2, _tones, _shares, _bones, Order) = ([], [], [], [], [], [], []); return; }
            _normals = [.. arrays[(int)Mesh.ArrayType.Normal].AsVector3Array().SelectMany(way => way.Row()).Select(Signed)];
            _uvs = arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array();
            _uvs2 = arrays[(int)Mesh.ArrayType.TexUV2].AsVector2Array();
            _tones = [.. arrays[(int)Mesh.ArrayType.Color].AsColorArray().SelectMany(tone => tone.Row()).Select(Share)];
            _bones = [.. arrays[(int)Mesh.ArrayType.Bones].AsInt32Array().Select(bone => (ushort)bone)];
            _shares = [.. arrays[(int)Mesh.ArrayType.Weights].AsFloat32Array().Select(Share)];
            Order = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (Order.Length == 0) Order = [.. Enumerable.Range(0, _points.Length)];
        }

        private static short Signed(float value) => (short)MathF.Round(Math.Clamp(value, -1, 1) * short.MaxValue);
        private static byte Share(float value) => (byte)MathF.Round(Math.Clamp(value, 0, 1) * byte.MaxValue);

        internal long Bytes => _points.Length * 12L + _normals.Length * 2 + (_uvs.Length + _uvs2.Length) * 8L + _tones.Length + _bones.Length * 2 + _shares.Length + Order.Length * 4L;

        internal string Hash()
        {
            using var sum = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            void Add<T>(T[] values) where T : unmanaged
            {
                sum.AppendData(BitConverter.GetBytes(values.Length));
                sum.AppendData(MemoryMarshal.AsBytes(values.AsSpan()));
            }
            Add(_points); Add(_normals); Add(_uvs); Add(_uvs2); Add(_tones); Add(_bones); Add(_shares); Add(Order);
            return Convert.ToHexStringLower(sum.GetHashAndReset())[..20];
        }

        internal SharedPiece Write(SharedArrays file)
        {
            SharedArray? Optional<T>(T[] values, int width) where T : unmanaged => values.Length == 0 ? null : file.Add<T>(values, width);
            var (low, high) = _points.Aggregate((Low: _points[0], High: _points[0]), (box, point) => (box.Low.Min(point), box.High.Max(point)));
            return new(file.Add(MemoryMarshal.Cast<Vector3, float>(_points), 3),
                _points.Length <= ushort.MaxValue ? file.Add<ushort>([.. Order.Select(corner => (ushort)corner)]) : file.Add<int>(Order), low.Row(), high.Row(),
                Optional(_normals, 3), Optional([.. _uvs.SelectMany(at => at.Row())], 2), Optional([.. _uvs2.SelectMany(at => at.Row())], 2), Optional(_tones, 4),
                Optional(_bones, 4), Optional(_shares, 4));
        }
    }
}

[Description("A piece and what it is made of. It stands in Count places, which are rows of the scene's Places from the row Place on, within the shape. Where Tones is given, it is " +
    "the first of as many rows of the scene's Tones. Custom marks shader data such as an atlas rectangle. Otherwise these are instance colours. When both streams are present, Colours gives the additional colour rows.")]
internal sealed record SharedLayer(int Piece, int Place, int? Surface = null, int Count = 1, int? Tones = null, bool? Custom = null, int? Colours = null);

/// <summary>Collects whole things. A thing that stands in several places is one shape.</summary>
/// <param name="shown">The render layers of what is seen. Whatever lies only on others belongs to the old pictures or to a tool.</param>
internal sealed class SharedShapes(SharedPieces pieces, SharedSurfaces surfaces, uint shown)
{
    private readonly Dictionary<string, int> _same = [];
    private readonly List<float> _places = [], _tones = [];

    internal List<SharedLayer[]> All { get; } = [];
    internal ReadOnlySpan<float> Places => CollectionsMarshal.AsSpan(_places);
    internal ReadOnlySpan<float> Tones => CollectionsMarshal.AsSpan(_tones);

    /// <summary>Notes a place and returns its row.</summary>
    internal int Place(Transform3D at)
    {
        _places.AddRange(at.Row());
        return _places.Count / SharedNumbers.PlaceLength - 1;
    }

    /// <summary>The shape of a thing about its own middle, or nothing where there is nothing to see of it. Whether the thing itself is shown just now does not matter.</summary>
    /// <param name="left">What of it is told elsewhere and stays out.</param>
    internal int? Number(Node3D thing, Func<Node3D, bool> left)
    {
        if (left(thing)) return null;
        var layers = new List<Layer>();
        Visit(thing, Transform3D.Identity);
        return Number(layers);

        void Visit(Node node, Transform3D at)
        {
            if (node is GeometryInstance3D { CastShadow: not GeometryInstance3D.ShadowCastingSetting.ShadowsOnly } drawn && (drawn.Layers & shown) != 0) layers.AddRange(Layers(drawn, at));
            // What a viewport holds stands in a world of its own.
            foreach (var child in node.GetChildren().Where(child => child is not Viewport))
                if (child is not Node3D below) Visit(child, at);
                else if (below.Visible && !left(below)) Visit(below, at * below.Transform);
        }
    }

    /// <summary>Why something that is seen is not told as a shape, or nothing where it is.</summary>
    internal static string? LeftOut(Node3D node) => node switch
    {
        RuntimeNifParticleSystem => "Its smoke, sparks or dust are left out: they belong to a file of the later games.",
        ReflectionProbe => "The reflections of its surroundings are left out: an engine takes its own.",
        Sprite3D or Label3D or CpuParticles3D or Decal or FogVolume => $"Its {node.GetClass()} is left out.",
        _ => null,
    };

    /// <summary>The shape of a mesh that stands in many places.</summary>
    internal int? Number(Mesh mesh, IReadOnlyList<Transform3D> places) =>
        Number([.. Of(mesh, mesh.SurfaceGetMaterial, [.. places.SelectMany(place => place.Row())], [])]);

    private int? Number(List<Layer> layers)
    {
        if (layers.Count == 0) return null;
        var name = string.Join(';', layers.Select(layer => layer.Name));
        if (_same.TryGetValue(name, out var number)) return number;
        // The layers of one mesh stand in the same places.
        var rows = layers.GroupBy(layer => layer.Places).ToDictionary(group => group.Key, group => Keep(group.First()));
        All.Add([.. layers.Select(layer => rows[layer.Places] with { Piece = layer.Piece, Surface = layer.Surface })]);
        return _same[name] = All.Count - 1;
    }

    private SharedLayer Keep(Layer layer)
    {
        int place = _places.Count / SharedNumbers.PlaceLength, tones = _tones.Count / SharedNumbers.ToneLength;
        _places.AddRange(layer.Places);
        _tones.AddRange(layer.Tones);
        int? colours = null;
        if (layer.Colours.Length > 0)
        {
            colours = _tones.Count / SharedNumbers.ToneLength;
            _tones.AddRange(layer.Colours);
        }
        return new(layer.Piece, place, layer.Surface, layer.Places.Length / SharedNumbers.PlaceLength,
            layer.Tones.Length == 0 ? null : tones, layer.Custom ? true : null, colours);
    }

    private IEnumerable<Layer> Layers(GeometryInstance3D drawn, Transform3D at) => drawn switch
    {
        MeshInstance3D { Mesh: { } mesh } one => Of(mesh, surface => one.MaterialOverride ?? one.GetActiveMaterial(surface), at.Row(), []),
        MultiMeshInstance3D { Multimesh: { Mesh: { } mesh } many } crowd => Of(mesh, surface => crowd.MaterialOverride ?? mesh.SurfaceGetMaterial(surface), PlacesOf(many, at), TonesOf(many), many.UseCustomData, AdditionalColours(many)),
        _ => [],
    };

    private IEnumerable<Layer> Of(Mesh mesh, Func<int, Material?> look, float[] places, float[] tones,
        bool custom = false, float[]? colours = null)
    {
        if (places.Length == 0) yield break;
        for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
            if (pieces.Number(mesh, surface) is { } piece)
                yield return new(piece, look(surface) is { } material ? surfaces.Number(material) : null, places, tones, custom, colours ?? []);
    }

    private static int Count(MultiMesh many) => many.VisibleInstanceCount < 0 ? many.InstanceCount : many.VisibleInstanceCount;

    private static float[] PlacesOf(MultiMesh many, Transform3D at) =>
        [.. Enumerable.Range(0, Count(many)).SelectMany(index => (at * many.GetInstanceTransform(index)).Row())];

    private static float[] TonesOf(MultiMesh many) => !many.UseCustomData && !many.UseColors ? []
        : [.. Enumerable.Range(0, Count(many)).SelectMany(index => (many.UseCustomData ? many.GetInstanceCustomData(index) : many.GetInstanceColor(index)).Row())];

    private static float[] AdditionalColours(MultiMesh many) => !many.UseCustomData || !many.UseColors ? []
        : [.. Enumerable.Range(0, Count(many)).SelectMany(index => many.GetInstanceColor(index).Row())];

    /// <summary>A layer whose rows are not in the scene yet.</summary>
    private readonly record struct Layer(int Piece, int? Surface, float[] Places, float[] Tones, bool Custom, float[] Colours)
    {
        // A tenth of a millimetre makes no other thing of it.
        internal string Name => $"{Piece}:{Surface}:{Custom}:{Places.Length}:{Tones.Length}:{Convert.ToHexString(SHA256.HashData(MemoryMarshal.AsBytes<float>([.. Places.Select(value => MathF.Round(value, 4) + 0f), .. Tones, .. Colours])))}";
    }
}
