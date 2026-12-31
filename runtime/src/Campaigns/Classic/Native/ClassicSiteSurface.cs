using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The triangles of a country model, in its own coordinates. Each placement meets a different patch of ground.</summary>
internal sealed class ClassicSiteSurface(Aabb bounds, Vector3[] faces)
{
    internal const float Cell = .25f;
    private const float Knee = .45f, Head = 1.75f;
    internal Aabb Bounds => bounds;
    internal Vector3[] Faces => faces;

    /// <summary>At a laid-out model the origin is the survey mark. An explicit rise sets the pivot of a tilted model.
    /// Otherwise an overturned object rests on its actual surface, which may be far from its former feet.</summary>
    internal float Foot(ClassicSiteThing thing, Vector2 ground, Basis stands, Func<Vector2, float> height)
    {
        if (ClassicPropPiece.IsLaidOut(thing.Model)) return height(ground);
        if ((thing.Value(5) != 0 || thing.Value(6) != 0) && thing.Value(3) == 0 && faces.Length != 0)
        {
            var bottom = float.PositiveInfinity;
            foreach (var vertex in faces) bottom = Math.Min(bottom, (stands * vertex).Y);
            var on = float.PositiveInfinity;
            foreach (var vertex in faces)
            {
                var point = stands * vertex;
                if (point.Y <= bottom + .02f) on = Math.Min(on, height(ground + new Vector2(point.X, point.Z)));
            }
            return on - bottom;
        }

        // Use the lowest part of the ground under the base to avoid exposing a foundation on a slope.
        const int steps = 4;
        var lowest = (new Transform3D(stands, Vector3.Zero) * bounds).Position.Y;
        var level = float.PositiveInfinity;
        for (var x = 0; x <= steps; x++)
            for (var z = 0; z <= steps; z++)
                for (var end = 0; end <= 1; end++)
                {
                    var point = stands * (bounds.Position + bounds.Size * new Vector3(x / (float)steps, end, z / (float)steps));
                    if (point.Y < lowest + .5f) level = Math.Min(level, height(ground + new Vector2(point.X, point.Z)));
                }
        return level;
    }

    /// <summary>Cut each face against the same two ground triangles per map cell as the renderer. Only the band
    /// between knee and head obstructs a walker. No sampling of the upper storeys or the underside of the footings.</summary>
    internal (int, int)[] Solid(Transform3D pose, Func<int, int, float> height)
    {
        if (faces.Length == 0) return [];
        var world = pose * bounds;
        var centre = ClassicCountryMap.Map(new(world.GetCenter().X, world.GetCenter().Z));
        var size = new Vector2(world.Size.X, world.Size.Z);
        var half = new Vector2(size.Dot(ClassicCountryMap.East.Abs()), size.Dot(ClassicCountryMap.South.Abs())) / (2 * ClassicCountryMap.Metres);
        var low = float.PositiveInfinity;
        var high = float.NegativeInfinity;
        for (var x = Mathf.FloorToInt(centre.X - half.X); x <= Mathf.CeilToInt(centre.X + half.X); x++)
            for (var z = Mathf.FloorToInt(centre.Y - half.Y); z <= Mathf.CeilToInt(centre.Y + half.Y); z++)
            {
                var level = height(x, z);
                low = Math.Min(low, level + Knee);
                high = Math.Max(high, level + Head);
            }

        if (world.Position.Y >= high || world.End.Y <= low) return [];
        var cells = new HashSet<(int, int)>();
        for (var i = 0; i + 2 < faces.Length; i += 3)
        {
            Vector3 a = pose * faces[i], b = pose * faces[i + 1], c = pose * faces[i + 2];
            if (a.Y <= low && b.Y <= low && c.Y <= low || a.Y >= high && b.Y >= high && c.Y >= high) continue;
            a = Project(a);
            b = Project(b);
            c = Project(c);
            var first = a.Min(b).Min(c).Floor();
            var last = a.Max(b).Max(c).Floor();
            for (var x = (int)first.X; x <= (int)last.X; x++)
                for (var y = (int)first.Y; y <= (int)last.Y; y++)
                {
                    Vector3 corner = new(x, y, 0);
                    var east = height(x + 1, y);
                    var south = height(x, y + 1);
                    Cover(cells, a - corner, b - corner, c - corner, new(x, y), false, height(x, y), east, south);
                    Vector3 opposite = new(x + 1, y + 1, 0);
                    Vector3 Back(Vector3 point) => new(opposite.X - point.X, opposite.Y - point.Y, point.Z);
                    Cover(cells, Back(a), Back(b), Back(c), new(x + 1, y + 1), true, height(x + 1, y + 1), south, east);
                }
        }
        return [.. cells];
    }

    private static Vector3 Project(Vector3 point)
    {
        var at = ClassicCountryMap.Map(new(point.X, point.Z));
        return new(at.X, at.Y, point.Y);
    }

    // Work in the horizontal axes of this terrain triangle, with the third coordinate holding the height.
    private static void Cover(HashSet<(int, int)> cells, Vector3 a, Vector3 b, Vector3 c, Vector2 corner, bool reverse,
        float origin, float east, float south)
    {
        if (a.X < 0 && b.X < 0 && c.X < 0 || a.Y < 0 && b.Y < 0 && c.Y < 0 ||
            a.X + a.Y > 1 && b.X + b.Y > 1 && c.X + c.Y > 1) return;
        // Each clipping plane can add at most one corner to a convex polygon.
        Span<Vector3> p = stackalloc Vector3[10];
        Span<Vector3> q = stackalloc Vector3[10];
        p[0] = a;
        p[1] = b;
        p[2] = c;
        var n = Clip(p[..3], q, Vector3.Right, 0);
        n = Clip(q[..n], p, Vector3.Up, 0);
        n = Clip(p[..n], q, new(-1, -1, 0), 1);
        if (n == 0) return;
        var min = float.PositiveInfinity;
        var max = float.NegativeInfinity;
        for (var i = 0; i < n; i++)
        {
            var h = q[i].Z - (origin + (east - origin) * q[i].X + (south - origin) * q[i].Y);
            q[i].Z = h;
            min = Math.Min(min, h);
            max = Math.Max(max, h);
        }
        if (min >= Head || max <= Knee) return;
        n = Clip(q[..n], p, Vector3.Back, -Knee);
        n = Clip(p[..n], q, Vector3.Forward, Head);
        if (n == 0) return;
        var first = int.MaxValue;
        var last = int.MinValue;
        for (var i = 0; i < n; i++)
        {
            var at = new Vector2(q[i].X, q[i].Y);
            var point = ClassicCountryMap.Ground(reverse ? corner - at : corner + at) / Cell;
            q[i] = new(point.X, point.Y, 0);
            var row = Mathf.FloorToInt(point.Y);
            first = Math.Min(first, row);
            last = Math.Max(last, row);
        }
        Span<Vector3> strip = stackalloc Vector3[10];
        for (var row = first; row <= last; row++)
        {
            var count = Clip(q[..n], p, Vector3.Up, -row);
            count = Clip(p[..count], strip, Vector3.Down, row + 1);
            if (count == 0) continue;
            var left = strip[0].X;
            var right = left;
            for (var i = 1; i < count; i++)
            {
                left = Math.Min(left, strip[i].X);
                right = Math.Max(right, strip[i].X);
            }
            for (var x = Mathf.FloorToInt(left); x <= Mathf.FloorToInt(right); x++) cells.Add((x, row));
        }
    }

    private static int Clip(ReadOnlySpan<Vector3> input, Span<Vector3> output, Vector3 normal, float bias)
    {
        if (input.IsEmpty) return 0;
        var count = 0;
        var previous = input[^1];
        var before = normal.Dot(previous) + bias;
        foreach (var point in input)
        {
            var after = normal.Dot(point) + bias;
            if (before < 0 && after > 0 || before > 0 && after < 0)
                output[count++] = previous.Lerp(point, before / (before - after));
            if (after >= 0) output[count++] = point;
            previous = point;
            before = after;
        }
        return count;
    }
}
