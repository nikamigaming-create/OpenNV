using Godot;

namespace OpenNV.Runtime.Tools;

internal sealed record LandWallEnd(int Tile, int Serial, float[]? Footprint)
{
    internal static LandWallEnd From(LandThing wall) => new(wall.Tile, wall.Serial, wall.Footprint);
}
internal sealed record LandWallPair(LandWallEnd First, LandWallEnd Next);

/// <summary>
/// Looks for daylight between walls. Level rays, a hand apart, run through the square a metre above the foot of what they
/// meet. A ray is followed the whole way through, so that the one from the north is also the one from the south and the
/// walls behind the first are looked at too. Where a wall ends and another goes on in its line a few rays later, there is a gap.
/// </summary>
internal static class LandWalls
{
    private const float Step = .1f, High = 1;
    // Nobody fits through. What is wider is a doorway or a lane.
    private const float Widest = .8f;
    // Two walls are in one line when the rays beside the gap meet them at depths no farther apart than this.
    private const float Line = .5f;

    private readonly record struct Hit(float Depth, int Thing, float Height);

    internal static IEnumerable<LandFinding> Faults(IEnumerable<LandThing> things, LandGround ground, Vector2 metres, Transform3D toSquare, LandShapes shapes)
    {
        var built = things.Where(thing => thing.Built).ToArray();
        var gaps = new Dictionary<(int, int), LandFinding>();
        var fromNorth = new List<Hit>[Mathf.CeilToInt(metres.X / Step)];
        var fromWest = new List<Hit>[Mathf.CeilToInt(metres.Y / Step)];
        for (var index = 0; index < built.Length; index++)
            foreach (var (from, to) in Cut(built[index], ground, toSquare, shapes))
            {
                Cross(fromNorth, from.X, from.Z, to.X, to.Z, index, from.Y);
                Cross(fromWest, from.Z, from.X, to.Z, to.X, index, from.Y);
            }
        Search(fromNorth, (ray, depth, height) => new(ray, height, depth));
        Search(fromWest, (ray, depth, height) => new(depth, height, ray));
        var square = new Rect2(Vector2.Zero, metres);
        if (gaps.Count == 0) return [];
        var bounds = new List<(Aabb, Transform3D, Mesh)>();
        foreach (var piece in built.SelectMany(thing => thing.Pieces))
        {
            var pose = toSquare * piece.At;
            if (Math.Abs(pose.Basis.Determinant()) > 1e-12f) bounds.Add((pose * piece.Mesh.GetAabb(), pose, piece.Mesh));
        }
        return gaps.Values.Where(gap => square.HasPoint(new(gap.At.X, gap.At.Z))).Select(gap =>
        {
            var across = gap.ViewAxis.Z == 0 ? gap.Size.Z : gap.Size.X;
            return gap with { ClearRays = ClearRays(gap.At, gap.ViewAxis, (across - Step) * .31f, bounds, shapes) };
        });

        void Search(List<Hit>[] rays, Func<float, float, float, Vector3> spot)
        {
            for (var ray = 0; ray + 1 < rays.Length; ray++)
                foreach (var end in rays[ray] ?? [])
                {
                    if (!built[end.Thing].IsWall || IsFence(built[end.Thing]) || Next(rays, ray + 1, end) is not null) continue;
                    for (var farther = 2; farther * Step <= Widest + Step && ray + farther < rays.Length; farther++)
                    {
                        if (Next(rays, ray + farther, end) is not { } other) continue;
                        // A gap in one and the same wall is painted that way. A gap that a post or a door fills is none.
                        if (other.Thing != end.Thing && built[other.Thing].IsWall && !IsFence(built[other.Thing])) Note(end, other, spot(ray * Step, end.Depth, end.Height), spot((ray + farther) * Step, other.Depth, other.Height), spot(0, 1, 0));
                        break;
                    }
                }
        }

        // Seen aslant a gap looks wider than it is, so the narrowest view of it counts.
        void Note(Hit end, Hit other, Vector3 from, Vector3 to, Vector3 axis)
        {
            var pair = (Math.Min(end.Thing, other.Thing), Math.Max(end.Thing, other.Thing));
            var wide = from.DistanceTo(to) - Step;
            if (wide > Widest || gaps.TryGetValue(pair, out var known) && known.Metres <= wide) return;
            var wall = built[end.Thing];
            gaps[pair] = new("gap", wall.Place, wall.Name, wall.Model, (from + to) / 2, (to - from).Abs(), wide, $"{built[other.Thing].Name} {built[other.Thing].Model}".Trim())
            {
                ViewAxis = axis,
                Walls = new(LandWallEnd.From(wall), LandWallEnd.From(built[other.Thing])),
            };
        }
    }

    // Test the opening itself against triangles. A projected break in one surface can have a
    // second wall, jamb or post immediately behind it. Count unobstructed paths at three heights.
    private static int ClearRays(Vector3 at, Vector3 axis, float span, List<(Aabb Bounds, Transform3D At, Mesh Mesh)> bounds, LandShapes shapes)
    {
        var horizontal = axis.Cross(Vector3.Up);
        var window = new Aabb(at - Vector3.One * 1.6f, Vector3.One * 3.2f);
        var candidates = bounds.Where(row => window.Intersects(row.Bounds)).Select(row =>
            (Local: row.At.AffineInverse(), Face: shapes.Corners(row.Mesh))).ToArray();
        var mask = 0;
        for (var level = 0; level < 3; level++)
            for (var place = -1; place <= 1; place++)
            {
                var middle = at + horizontal * (place * span) + Vector3.Up * (level == 0 ? -.55f : level == 2 ? .65f : 0f);
                if (!candidates.Any(row => Obscured(row.Local * (middle - axis * 1.5f), row.Local * (middle + axis * 1.5f), row.Face)))
                    mask |= 1 << (level * 3 + place + 1);
            }
        return mask;
    }

    internal static bool Obscured(Vector3 start, Vector3 stop, Vector3[] corners)
    {
        // Segment-triangle intersection. Two sided, and the segment has finite length.
        var direction = stop - start;
        for (var i = 0; i + 2 < corners.Length; i += 3)
        {
            var one = corners[i + 1] - corners[i];
            var two = corners[i + 2] - corners[i];
            var cross = direction.Cross(two);
            var div = one.Dot(cross);
            if (Math.Abs(div) < 1e-9f) continue;
            var relative = start - corners[i];
            var u = relative.Dot(cross) / div;
            if (u < 0 || u > 1) continue;
            var back = relative.Cross(one);
            var v = direction.Dot(back) / div;
            if (v < 0 || u + v > 1) continue;
            if (two.Dot(back) / div is >= 0 and <= 1) return true;
        }
        return false;
    }

    // Fences, of wire or of wood, are made of gaps.
    private static bool IsFence(LandThing thing) => Path.GetFileName(thing.Model) is { } name && (name.StartsWith("fen", StringComparison.OrdinalIgnoreCase) || name.StartsWith("vgat0", StringComparison.OrdinalIgnoreCase));

    // What the next ray meets in the line of a wall: the nearest to it in depth.
    private static Hit? Next(List<Hit>[] rays, int ray, Hit wall)
    {
        Hit? next = null;
        foreach (var hit in rays[ray] ?? [])
            if (Math.Abs(hit.Depth - wall.Depth) < Line && (next is not { } known || Math.Abs(hit.Depth - wall.Depth) < Math.Abs(known.Depth - wall.Depth))) next = hit;
        return next;
    }

    // The outline of a thing at the height of the rays: one line for every triangle that reaches through it.
    private static IEnumerable<(Vector3 From, Vector3 To)> Cut(LandThing thing, LandGround ground, Transform3D toSquare, LandShapes shapes)
    {
        foreach (var piece in thing.Pieces)
        {
            var at = toSquare * piece.At;
            var middle = at * piece.Mesh.GetAabb().GetCenter();
            var height = ground.HeightAt(middle.X, middle.Z) + High;
            if (float.IsNaN(height)) continue;
            var corners = shapes.Corners(piece.Mesh);
            for (var corner = 0; corner + 2 < corners.Length; corner += 3)
            {
                Vector3 a = at * corners[corner], b = at * corners[corner + 1], c = at * corners[corner + 2];
                Vector3? ab = Through(a, b), bc = Through(b, c), ca = Through(c, a);
                if ((ab ?? bc) is { } from && (ca ?? bc) is { } to && from != to) yield return (from, to);
            }

            Vector3? Through(Vector3 one, Vector3 other) => one.Y < height == other.Y < height ? null : one.Lerp(other, (height - one.Y) / (other.Y - one.Y));
        }
    }

    // Lets every ray that crosses a line meet it.
    private static void Cross(List<Hit>[] rays, float from, float depthFrom, float to, float depthTo, int thing, float height)
    {
        if (from > to) (from, depthFrom, to, depthTo) = (to, depthTo, from, depthFrom);
        for (var ray = Math.Max(0, Mathf.CeilToInt(from / Step)); ray < rays.Length && ray * Step <= to; ray++)
            (rays[ray] ??= []).Add(new(to - from < 1e-6f ? depthFrom : Mathf.Lerp(depthFrom, depthTo, (ray * Step - from) / (to - from)), thing, height));
    }
}
