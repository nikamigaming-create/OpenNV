using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Sections of a rigid object, authored in the tile's measures. A
/// ring can be round, folded or rectangular. Adjacent sections share the edge,
/// leaving the object solid when seen from behind or below.</summary>
internal sealed partial class TacticsFitting : ITacticsForm
{
    private readonly record struct Corner(Vector3 Position, Vector3 Normal, float Shade);
    private readonly List<Corner> _corners = [];
    private readonly List<int> _indices = [];
    private readonly int _quarter;
    private readonly Vector3 _centre;
    private readonly TacticsPoint _size;

    internal TacticsFitting(TacticsSolidRow row, TacticsPoint size)
    {
        _quarter = row.Quarter;
        _size = size;
        _centre = new(size.X * .5f, 0, size.Z * .5f);
        var width = (_quarter & 1) == 0 ? size.X : size.Z;
        var depth = (_quarter & 1) == 0 ? size.Z : size.X;
        switch (row.Shape)
        {
            case TacticsShape.RotaryVent: RotaryVent(width, size.Y); break;
            case TacticsShape.Hood: Hood(width, size.Y); break;
            case TacticsShape.Breather: Breather(); break;
            case TacticsShape.Grille: Grille(); break;
            case TacticsShape.Blower: Blower(); break;
            case TacticsShape.MeshScreen: Screen(depth, size.Y); break;
            case TacticsShape.ElectricFence:
            case TacticsShape.ElectricPost:
            case TacticsShape.ElectricCorner:
                Fence(width, row.Shape);
                break;
            case TacticsShape.ElectricTower: Tower(); break;
            default: throw new InvalidDataException($"No sections for {row.Shape}.");
        }
    }

    private Vector3 Facing(Vector3 q) => _quarter switch
    {
        0 => q,
        1 => new(q.Z, q.Y, -q.X),
        2 => new(-q.X, q.Y, -q.Z),
        3 => new(-q.Z, q.Y, q.X),
        _ => throw new InvalidDataException("No orientation for a fitting."),
    };

    private int Vertex(Vector3 pos, Vector3 normal, float shade)
    {
        _corners.Add(new(_centre + Facing(pos), Facing(normal), shade));
        return _corners.Count - 1;
    }

    private void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 d, float shade)
    {
        var n = (b - a).Cross(c - a).Normalized();
        var start = Vertex(a, n, shade);
        Vertex(b, n, shade);
        Vertex(c, n, shade);
        Vertex(d, n, shade);
        Quad(start, start + 1, start + 2, start + 3);
    }

    private void Quad(int a, int b, int c, int d)
    {
        _indices.Add(a);
        _indices.Add(b);
        _indices.Add(c);
        _indices.Add(a);
        _indices.Add(c);
        _indices.Add(d);
    }

    private void Cap(Vector3[] ring, bool bottom, float shade)
    {
        var n = (ring[1] - ring[0]).Cross(ring[2] - ring[0]).Normalized();
        var offset = _corners.Count;
        foreach (var point in ring) Vertex(point, bottom ? n : -n, shade);
        for (int i = 2; i < ring.Length; i++)
        {
            _indices.Add(offset);
            _indices.Add(offset + (bottom ? i - 1 : i));
            _indices.Add(offset + (bottom ? i : i - 1));
        }
    }

    private void Join(Vector3[] lower, Vector3[] upper, float shade, bool round)
    {
        var count = lower.Length;
        if (round)
        {
            var start = _corners.Count;
            for (int i = 0; i < count; i++)
            {
                var tangent = lower[(i + 1) % count] - lower[(i + count - 1) % count];
                var normal = (upper[i] - lower[i]).Cross(tangent).Normalized();
                Vertex(lower[i], normal, shade);
                Vertex(upper[i], normal, shade);
                var a = start + 2 * i;
                var b = start + 2 * ((i + 1) % count);
                Quad(a, a + 1, b + 1, b);
            }
            return;
        }
        for (int i = 0; i < count; i++)
        {
            var j = (i + 1) % count;
            Face(lower[i], upper[i], upper[j], lower[j], shade);
        }
    }

    private void Sweep(Vector3[][] rings, float shade = 1, bool round = false)
    {
        Cap(rings[0], true, shade);
        for (int i = 1; i < rings.Length; i++) Join(rings[i - 1], rings[i], shade, round);
        Cap(rings[^1], false, shade);
    }

    private static Vector3[] Rect(Vector3 c, float x, float z, float cut = 0)
    {
        if (cut == 0)
            return [c + new Vector3(x, 0, z), c + new Vector3(-x, 0, z), c + new Vector3(-x, 0, -z), c + new Vector3(x, 0, -z)];
        Vector3 P(float a, float b) => c + new Vector3(a, 0, b);
        return [P(x, z - cut), P(x - cut, z), P(-x + cut, z), P(-x, z - cut), P(-x, -z + cut),
            P(-x + cut, -z), P(x - cut, -z), P(x, -z + cut)];
    }

    private void Box(float x, float z, float low, float high, float width, float depth, float bevel = 0, float shade = 1)
    {
        Vector3[] Ring(float y) => Rect(new(x, y, z), width * .5f, depth * .5f, bevel);
        Sweep([Ring(low), Ring(high)], shade);
    }

    private static Vector3[] Circle(Vector3 c, Vector3 x, Vector3 z, float radius, int sides)
    {
        var ring = new Vector3[sides];
        for (int i = 0; i < sides; i++)
        {
            var angle = Mathf.Tau * i / sides;
            ring[i] = c + (x * MathF.Cos(angle) + z * MathF.Sin(angle)) * radius;
        }
        return ring;
    }

    private void Turned(float x, float z, int sides, params (float Up, float Radius)[] profile)
    {
        var rings = new Vector3[profile.Length][];
        for (int i = 0; i < rings.Length; i++)
        {
            var (up, radius) = profile[i];
            rings[i] = Circle(new(x, up, z), Vector3.Right, Vector3.Back, radius, sides);
        }
        Sweep(rings, round: true);
    }

    private void Rod(Vector3 from, Vector3 to, float radius, int sides = 8, float shade = 1)
    {
        var axis = (to - from).Normalized();
        var x = axis.Cross(Math.Abs(axis.Y) > .9f ? Vector3.Back : Vector3.Up).Normalized();
        var z = x.Cross(axis);
        Sweep([Circle(from, x, z, radius, sides), Circle(to, x, z, radius, sides)], shade, true);
    }

    public void Build(TacticsFabric fabric, TacticsPlacement placed, TacticsSheetPlace picture, int stuff)
    {
        if (placed.To - placed.From != _size)
            throw new InvalidDataException("Recorded dimensions do not fit the body.");
        var offset = -1;
        foreach (var corner in _corners)
        {
            var q = corner.Position;
            var p = TacticsWorldShape.Metres(placed.From.X + q.X, placed.From.Y + q.Y, placed.From.Z + q.Z);
            var uv = picture.Dot(q);
            if (picture.Picture.HasArea())
                uv = uv.Clamp((picture.Picture.Position + Vector2.One * .5f) / TacticsSheets.Side,
                    (picture.Picture.End - Vector2.One * .5f) / TacticsSheets.Side);
            var index = fabric.Point(p, corner.Normal with { Z = -corner.Normal.Z }, uv, stuff, corner.Shade);
            if (offset == -1) offset = index;
        }
        for (int i = 0; i < _indices.Count; i += 3)
            fabric.Triangle(offset + _indices[i], offset + _indices[i + 1], offset + _indices[i + 2]);
    }
}
