using System.Numerics;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The architecture of a dialogue set. Coordinates on its elevation are in the units of a
/// 388 by 200 frame. A ray through that elevation intersects a surface at a measured/estimated
/// distance in metres. The result is a stationary mesh, independent of the viewing camera.
/// </summary>
internal sealed partial class ClassicSetGeometry
{
    internal readonly record struct Corner(Vector3 Position, Vector2 Paint, float Shade, float Luminous);

    // A lens of 35 mm on a 36 mm gate, with the height cropped to the dialogue opening.
    internal const float Focal = 388 * 35f / 36;
    internal const float Width = 388, Height = 200;
    internal readonly List<Corner> Corners = [];
    internal int Solids { get; private set; }
    internal string Room { get; }
    internal float NearDepth { get; private set; } = float.PositiveInfinity;
    internal float FarDepth { get; private set; }
    internal int Triangles => Corners.Count / 3;
    private readonly Random _dice = new(24871);

    private ClassicSetGeometry(string room) => Room = room;

    internal static ClassicSetGeometry? Build(string path)
    {
        var set = new ClassicSetGeometry(Path.GetFileNameWithoutExtension(path).ToLowerInvariant());
        switch (set.Room)
        {
            case "hub": set.Hub(); break;
            case "raider": set.Raider(); break;
            case "junktown": set.Junktown(); break;
            case "shady": set.Shady(); break;
            case "boss": set.Ceiling(); break;
            case "wastelnd": set.Basin(); break;
            case "drywash": set.DryWash(); break;
            case "vault": set.Vault(); break;
            case "enclave": set.Enclave(); break;
            case "bhood": set.Bunker(); break;
            case "military": set.Military(); break;
            case "master": set.Terminal(); break;
            case "cath": set.Cathedral(); break;
            case "follow": set.Brick(); break;
            case "necro": set.Ruin(); break;
            case "adobe": set.Adobe(); break;
            case "cave0001": set.Cavern(); break;
            case "tent": set.Tent(); break;
            case "pres": set.Panelling(); break;
            case "rstymetl": set.Siding(); break;
            default: return null;
        }
        return set;
    }

    private static Vector3 Ray(float u, float v, float d) => new((u - Width / 2) * d / Focal, (Height / 2 - v) * d / Focal, -d);
    internal static Vector2 Project(Vector3 p) => new(Width / 2 - Focal * p.X / p.Z, Height / 2 + Focal * p.Y / p.Z);

    private void Point(Vector3 p, float shade, float glow, Vector2? paint)
    {
        if (!float.IsFinite(p.LengthSquared()) || -p.Z < .1f) throw new InvalidDataException($"Invalid vertex in {Room}.");
        var coord = paint ?? Project(p);
        Corners.Add(new(p, new Vector2(coord.X / Width, coord.Y / Height), shade, glow));
        NearDepth = Math.Min(NearDepth, -p.Z);
        FarDepth = Math.Max(FarDepth, -p.Z);
    }

    private void Tri(Vector3 a, Vector3 b, Vector3 c, float shade = 1, float glow = 0, Vector2? paint = null)
    {
        if (Vector3.Cross(b - a, c - a).LengthSquared() < 1e-16f) return;
        Point(a, shade, glow, paint);
        Point(b, shade, glow, paint);
        Point(c, shade, glow, paint);
    }

    private void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 d, float shade = 1, float glow = 0, Vector2? paint = null)
    {
        Tri(a, b, c, shade, glow, paint);
        Tri(a, c, d, shade, glow, paint);
    }

    // Back and reveals are real faces. Newly exposed edges sample the return of their own material.
    private void Solid(Vector3[] edge, float depth, float shade = 1, float glow = 0, Vector2? paint = null, Vector2? edgePaint = null)
    {
        Solids++;
        var offset = new Vector3(0, 0, -depth);
        for (var i = 1; i < edge.Length - 1; i++)
        {
            Tri(edge[0], edge[i], edge[i + 1], shade, glow, paint);
            Tri(edge[0] + offset, edge[i + 1] + offset, edge[i] + offset, shade * .53f, 0, paint);
        }
        for (var i = 0; i < edge.Length; i++)
        {
            var a = edge[i];
            var b = edge[(i + 1) % edge.Length];
            Face(a, a + offset, b + offset, b, shade * .73f, 0, edgePaint ?? paint ?? Project((a + b) * .5f));
        }
    }

    private void Slab(float x, float y, float w, float h, float distance, float depth = .08f, float shade = 1, float glow = 0, Vector2? paint = null) =>
        Solid([Ray(x, y, distance), Ray(x + w, y, distance), Ray(x + w, y + h, distance), Ray(x, y + h, distance)], depth, shade, glow, paint);

    private void Wall(float x1, float top1, float foot1, float d1, float x2, float top2, float foot2, float d2, float depth = .08f, float shade = 1, float glow = 0) =>
        Solid([Ray(x1, top1, d1), Ray(x2, top2, d2), Ray(x2, foot2, d2), Ray(x1, foot1, d1)], depth, shade, glow);

    private void Deck(float y1, float l1, float r1, float d1, float y2, float l2, float r2, float d2, float shade = 1, float glow = 0, Vector2? edgePaint = null) =>
        Solid([Ray(l1, y1, d1), Ray(r1, y1, d1), Ray(r2, y2, d2), Ray(l2, y2, d2)], .06f, shade, glow, edgePaint: edgePaint);

    private void Rail(Vector3 a, Vector3 b, float r, int sides = 9, float shade = 1, float glow = 0, Vector2? paint = null)
    {
        var unit = Vector3.Normalize(b - a);
        var along = Vector3.Normalize(Vector3.Cross(unit, Math.Abs(unit.Z) > .97f ? Vector3.UnitX : Vector3.UnitZ));
        var across = Vector3.Cross(unit, along);
        var previous = along * r;
        for (var j = 1; j <= sides; j++)
        {
            var angle = MathF.Tau * j / sides;
            var next = (along * MathF.Cos(angle) + across * MathF.Sin(angle)) * r;
            Face(a + previous, a + next, b + next, b + previous, shade, glow, paint);
            Tri(a, a + next, a + previous, shade * .85f, glow, paint);
            Tri(b, b + previous, b + next, shade * .85f, glow, paint);
            previous = next;
        }
        Solids++;
    }

    private void Rod(float u, float v, float x, float y, float d, float r, float shade = 1, float glow = 0) =>
        Rail(Ray(u, v, d), Ray(x, y, d), r * d / Focal, 10, shade, glow);

    private void Ring(float u, float v, float a, float b, float depth, float r, int steps = 48, float shade = 1)
    {
        var p = Ray(u + a, v, depth);
        for (var i = 1; i <= steps; i++)
        {
            var t = MathF.Tau * i / steps;
            var q = Ray(u + a * MathF.Cos(t), v + b * MathF.Sin(t), depth);
            Rail(p, q, r * depth / Focal, 8, shade);
            p = q;
        }
    }

    private float Sway(float amplitude = 1) => (2 * _dice.NextSingle() - 1) * amplitude;
}
