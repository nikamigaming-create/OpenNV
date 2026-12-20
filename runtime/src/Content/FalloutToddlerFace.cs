using System.Numerics;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Content;

// The player has already chosen an identity. Keep its FaceGen, hair and
// expression deltas together in head space. Use the fitted eye positions as
// landmarks so the same age adjustment works for different source heads.
internal sealed class FalloutToddlerFace
{
    private readonly Vector3 _center;
    private readonly float _halfSpan;

    private FalloutToddlerFace(Vector3 left, Vector3 right)
    {
        _center = (left + right) * .5f;
        _halfSpan = MathF.Abs(right.X - left.X) * .5f;
        if (!float.IsFinite(_halfSpan) || _halfSpan <= 0 ||
            MathF.Abs(right.Z - left.Z) > _halfSpan || MathF.Abs(right.Y - left.Y) > _halfSpan)
            throw new NotSupportedException("The child eye geometry is outside the common face coordinate system.");
    }

    internal static FalloutNpcPreparedGeometry Fit(FalloutNpcPreparedGeometry original)
    {
        var fit = new FalloutToddlerFace(Eye("eye-left"), Eye("eye-right"));
        return original with { Parts = original.Parts.Select(fit.Adjust).ToArray() };

        Vector3 Eye(string role)
        {
            var eye = original.Parts.Single(part => part.Part.Role == role);
            var points = Surfaces(eye).SelectMany(row => row.Mesh.Vertices).ToArray();
            if (points.Length == 0) throw new InvalidDataException("Missing child eye surface.");
            return points.Aggregate(Vector3.Zero, (total, point) => total + Read(point)) / points.Length;
        }
    }

    private static Vector3 Read(FalloutNifVector3 p) => new(p.X, p.Y, p.Z);
    private static FalloutNifVector3 Write(Vector3 p) => new(p.X, p.Y, p.Z);

    private static IEnumerable<(int Index, FalloutNifMeshData Mesh)> Surfaces(FalloutNpcPreparedPart part)
    {
        foreach (var block in part.Model.Blocks)
        {
            if (block.TypeName is not ("NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")) continue;
            var shape = part.Model.ReadGeometry(block.Index);
            if (part.SelectedShape is { } selected && !selected.Equals(shape.Name, StringComparison.OrdinalIgnoreCase)) continue;
            yield return (block.Index, part.Geometry.TryGetValue(block.Index, out var mesh)
                ? mesh : part.Model.ReadMeshData(shape.Data));
        }
    }

    private Vector3 Shape(Vector3 p)
    {
        var q = (p - _center) / _halfSpan;
        static float Bell(float value) => MathF.Exp(-value * value);
        float x = Math.Abs(q.X);
        float face = Bell((q.Y - .1f) * .68f);
        float cheeks = Bell((q.Z + 1.38f) / 1.16f) * face;
        float socket = Bell((x - 1) * 1.45f) * Bell(q.Z * 1.48f) * face;
        float skull = Bell((q.Z - 1.62f) / 2.7f);
        float nose = Bell(q.X * 1.92f) * Bell((q.Z + .87f) * 1.8f) * face;
        // Round the temples and cheeks. Shorten the nose and lower the eye
        // line relative to the crown, leaving the neck and collars in place.
        return _center + _halfSpan * new Vector3(
            q.X * (1 + .095f * skull + cheeks * .085f) + (q.X - MathF.Tanh(6 * q.X)) * .072f * socket,
            q.Y + .103f * cheeks * Bell((x - 1.19f) * 1.16f) - .125f * nose - .079f * face + .13f * skull * q.Y * .25f,
            q.Z + .125f * skull * Math.Max(0, q.Z) - .425f * Bell(q.Z / 1.99f) * face + .205f * socket * q.Z);
    }

    private FalloutNpcPreparedPart Adjust(FalloutNpcPreparedPart part)
    {
        if (part.Part.Role is not ("head" or "mouth" or "teeth-lower" or "teeth-upper" or "tongue" or
            "eye-left" or "eye-right" or "ears" or "hair")) return part;
        var geometry = new Dictionary<int, FalloutNifMeshData>();
        var targets = new Dictionary<int, IReadOnlyDictionary<string, Vector3[]>>();
        foreach (var (index, source) in Surfaces(part))
        {
            var before = source.Vertices.Select(Read).ToArray();
            var after = before.Select(Shape).ToArray();
            var normals = new FalloutNifVector3[source.Normals.Length];
            var tangents = new FalloutNifVector3[source.Tangents.Length];
            var bitangents = new FalloutNifVector3[source.Bitangents.Length];
            for (int i = 0; i < before.Length; i++)
            {
                var p = before[i];
                Vector3 Derivative(Vector3 axis) => (Shape(p + axis * .008f) - Shape(p - axis * .008f)) / .016f;
                var dx = Derivative(Vector3.UnitX);
                var dy = Derivative(Vector3.UnitY);
                var dz = Derivative(Vector3.UnitZ);
                static Vector3 Unit(Vector3 v) => v.LengthSquared() > 1e-10f ? Vector3.Normalize(v) : Vector3.Zero;
                Vector3 Map(Vector3 v) => Unit(dx * v.X + dy * v.Y + dz * v.Z);
                if (i < normals.Length)
                {
                    var n = Read(source.Normals[i]);
                    normals[i] = Write(Unit(Vector3.Cross(dy, dz) * n.X + Vector3.Cross(dz, dx) * n.Y + Vector3.Cross(dx, dy) * n.Z));
                }
                if (i < tangents.Length) tangents[i] = Write(Map(Read(source.Tangents[i])));
                if (i < bitangents.Length) bitangents[i] = Write(Map(Read(source.Bitangents[i])));
            }
            var center = Read(source.Center);
            var radius = Math.Max(source.Radius, after.Max(point => Vector3.Distance(point, center)));
            geometry.Add(index, source with
            {
                Vertices = after.Select(Write).ToArray(),
                Radius = radius,
                Normals = normals,
                Tangents = tangents,
                Bitangents = bitangents
            });
            if (part.Morphs.TryGetValue(index, out var deltas))
                targets.Add(index, deltas.ToDictionary(pair => pair.Key, pair =>
                    pair.Value.Select((offset, i) => Shape(before[i] + offset) - after[i]).ToArray(), StringComparer.OrdinalIgnoreCase));
        }
        return part with { Geometry = geometry, Morphs = targets };
    }
}
