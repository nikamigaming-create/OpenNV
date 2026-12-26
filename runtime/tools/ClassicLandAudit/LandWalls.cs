using Godot;

namespace OpenNV.Runtime.Tools;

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
        return gaps.Values.Where(gap => square.HasPoint(new(gap.At.X, gap.At.Z)));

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
                        if (other.Thing != end.Thing && built[other.Thing].IsWall && !IsFence(built[other.Thing])) Note(end, other, spot(ray * Step, end.Depth, end.Height), spot((ray + farther) * Step, other.Depth, other.Height));
                        break;
                    }
                }
        }

        // Seen aslant a gap looks wider than it is, so the narrowest view of it counts.
        void Note(Hit end, Hit other, Vector3 from, Vector3 to)
        {
            var pair = (Math.Min(end.Thing, other.Thing), Math.Max(end.Thing, other.Thing));
            var wide = from.DistanceTo(to) - Step;
            if (wide > Widest || gaps.TryGetValue(pair, out var known) && known.Metres <= wide) return;
            var wall = built[end.Thing];
            gaps[pair] = new("gap", wall.Place, wall.Name, wall.Model, (from + to) / 2, (to - from).Abs(), wide, $"{built[other.Thing].Name} {built[other.Thing].Model}".Trim());
        }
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
