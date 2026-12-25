using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Puts all the far shapes of a block of country together into as few meshes as they fit, and what they keep the sun away with into one.</summary>
internal sealed class NativeFarBlockMesh(bool fewerFacesFarOff)
{
    // Corners are counted in sixteen bits.
    private const int MostCorners = 65000;
    private const Mesh.ArrayFormat Format = Mesh.ArrayFormat.FlagCompressAttributes | (Mesh.ArrayFormat)(
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom0Shift |
        (ulong)Mesh.ArrayCustomFormat.RgbaHalf << (int)Mesh.ArrayFormat.FormatCustom1Shift |
        (ulong)Mesh.ArrayCustomFormat.Rgba8Unorm << (int)Mesh.ArrayFormat.FormatCustom2Shift);

    private readonly List<Vector3> _points = [], _normals = [];
    private readonly List<float> _tangents = [];
    private readonly List<Vector2> _uv = [];
    private readonly List<Color> _colors = [];
    private readonly List<byte> _looks = [], _stands = [], _shines = [];
    private readonly List<int> _faces = [], _fewerFaces = [];
    private readonly List<ArrayMesh> _meshes = [];
    private readonly List<Vector3> _shadePoints = [];
    private readonly List<int> _shadeFaces = [];

    internal int Corners { get; private set; }

    /// <param name="stands">Where the thing stands within the block.</param>
    /// <param name="picture">The place of its picture in the stack; <paramref name="relief"/> is that of its relief, or less than nothing.</param>
    internal void Add(NativeFarShape shape, Basis turned, Vector3 stands, float reach, int picture, int relief)
    {
        if (_points.Count + shape.Corners.Length > MostCorners) Finish();
        var turn = turned.Orthonormalized(); var first = _points.Count; var firstShade = _shadePoints.Count;
        foreach (var corner in shape.Corners)
        {
            var point = turned * corner.Point + stands; var along = turn * new Vector3(corner.Tangent.X, corner.Tangent.Y, corner.Tangent.Z);
            _points.Add(point); _shadePoints.Add(point);
            _normals.Add(turn * corner.Normal);
            _tangents.AddRange([along.X, along.Y, along.Z, corner.Tangent.W]);
            _uv.Add(corner.Uv); _colors.Add(corner.Color);
            _looks.AddRange([(byte)picture, (byte)(picture >> 8), Share(shape.Cut), Share(shape.BothSides ? 1 : 0)]);
            _shines.AddRange([Share(shape.Shine.R), Share(shape.Shine.G), Share(shape.Shine.B), Share(shape.Shine.A)]);
            foreach (var value in (ReadOnlySpan<float>)[stands.X, stands.Z, reach, relief]) _stands.AddRange(BitConverter.GetBytes((Half)value));
        }
        foreach (var corner in shape.Faces) _faces.Add(first + corner);
        if (fewerFacesFarOff) foreach (var corner in shape.FewerFaces) _fewerFaces.Add(first + corner);
        // Wire and leaves let about half of the sun through: every other triangle of them stands in its way.
        for (var face = 0; face < shape.Faces.Length; face += shape.Cut > 0 ? 6 : 3) Shade(shape.Faces.AsSpan(face, 3), firstShade);
    }

    /// <summary>Something that is drawn elsewhere but keeps the sun away here: three corners for each triangle.</summary>
    internal void AddShade(IEnumerable<Vector3> corners)
    {
        foreach (var corner in corners) { _shadeFaces.Add(_shadePoints.Count); _shadePoints.Add(corner); }
    }

    private void Shade(ReadOnlySpan<int> face, int first) { foreach (var corner in face) _shadeFaces.Add(first + corner); }

    internal (ArrayMesh[] Meshes, ArrayMesh Shade) Build()
    {
        Finish();
        var shade = NativeHold.Keep(new ArrayMesh());
        RayTracing.NativeRayShape.Attach(shade, [.. _shadePoints], [.. _shadeFaces]);
        return ([.. _meshes], shade);
    }

    private void Finish()
    {
        if (_faces.Count == 0) return;
        using var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = _points.ToArray(); arrays[(int)Mesh.ArrayType.Normal] = _normals.ToArray();
        arrays[(int)Mesh.ArrayType.Tangent] = _tangents.ToArray(); arrays[(int)Mesh.ArrayType.TexUV] = _uv.ToArray();
        arrays[(int)Mesh.ArrayType.Color] = _colors.ToArray(); arrays[(int)Mesh.ArrayType.Custom0] = _looks.ToArray();
        arrays[(int)Mesh.ArrayType.Custom1] = _stands.ToArray(); arrays[(int)Mesh.ArrayType.Custom2] = _shines.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = _faces.ToArray();
        using var choices = new Godot.Collections.Dictionary();
        if (_fewerFaces.Count != 0 && _fewerFaces.Count < _faces.Count) choices.Add(NativeFarShape.Coarse, _fewerFaces.ToArray());
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, lods: choices, flags: Format);
        _meshes.Add(mesh); Corners += _points.Count;
        _points.Clear(); _normals.Clear(); _tangents.Clear(); _uv.Clear(); _colors.Clear(); _looks.Clear(); _stands.Clear(); _shines.Clear();
        _faces.Clear(); _fewerFaces.Clear();
    }

    private static byte Share(float value) => (byte)MathF.Round(value * byte.MaxValue);
}
