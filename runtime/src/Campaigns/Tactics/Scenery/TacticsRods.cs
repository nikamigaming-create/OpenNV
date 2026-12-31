using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>One round pipe or square beam. It goes along its corners.</summary>
/// <param name="Thick">How thick it is, in units.</param>
internal sealed record TacticsRod(Vector3[] Way, float Thick, bool IsRound);

/// <summary>Something made of pipes or beams, such as a scaffold, a ladder or a length of water pipe.</summary>
internal sealed class TacticsRods : ITacticsForm
{
    private const float Beam = .32f, Bar = .16f;

    private readonly IReadOnlyList<TacticsRod> _rods;

    private TacticsRods(IReadOnlyList<TacticsRod> rods) => _rods = rods;

    /// <summary>A frame of beams along all edges of a box, with a cross on each upright side.</summary>
    internal static TacticsRods Truss(TacticsPoint size)
    {
        const float In = Beam / 2;
        var (from, to) = (Vector3.One * In, new Vector3(size.X - In, size.Y - In, size.Z - In));
        Vector3 At(int right, int up, int back) => new(right > 0 ? to.X : from.X, up > 0 ? to.Y : from.Y, back > 0 ? to.Z : from.Z);
        var rods = new List<TacticsRod>();
        for (var one = 0; one < 2; one++)
            for (var other = 0; other < 2; other++)
            {
                rods.Add(Straight(At(0, one, other), At(1, one, other), Beam));
                rods.Add(Straight(At(one, other, 0), At(one, other, 1), Beam));
                rods.Add(Straight(At(one, 0, other), At(one, 1, other), Beam));
            }
        for (var side = 0; side < 2; side++)
        {
            rods.Add(Straight(At(0, 0, side), At(1, 1, side), Bar));
            rods.Add(Straight(At(1, 0, side), At(0, 1, side), Bar));
            rods.Add(Straight(At(side, 0, 0), At(side, 1, 1), Bar));
            rods.Add(Straight(At(side, 1, 0), At(side, 0, 1), Bar));
        }
        return new(rods);
    }

    /// <summary>Two rails and a rung for every unit of height.</summary>
    internal static TacticsRods Ladder(TacticsPoint size)
    {
        var frame = new TacticsFrame(size);
        var middle = frame.Depth / 2;
        var rods = new List<TacticsRod>
        {
            Straight(frame.At(Bar, 0, middle), frame.At(Bar, frame.Height, middle), Bar * 1.3f),
            Straight(frame.At(frame.Length - Bar, 0, middle), frame.At(frame.Length - Bar, frame.Height, middle), Bar * 1.3f),
        };
        for (var rung = 0; rung < (int)frame.Height; rung++) rods.Add(new([frame.At(Bar, rung + .5f, middle), frame.At(frame.Length - Bar, rung + .5f, middle)], Bar, true));
        return new(rods);
    }

    /// <summary>A fence of upright bars between two rails.</summary>
    internal static TacticsRods Bars(TacticsPoint size)
    {
        const float Apart = .75f;
        var frame = new TacticsFrame(size);
        var middle = frame.Depth / 2;
        var many = Math.Max(1, Mathf.RoundToInt(frame.Length / Apart));
        var rods = new List<TacticsRod>();
        foreach (var height in (float[])[.12f, .82f]) rods.Add(Straight(frame.At(0, frame.Height * height, middle), frame.At(frame.Length, frame.Height * height, middle), Bar));
        for (var bar = 0; bar < many; bar++)
        {
            var along = (bar + .5f) * frame.Length / many;
            rods.Add(new([frame.At(along, 0, middle), frame.At(along, frame.Height * .98f, middle)], Bar * .8f, true));
        }
        return new(rods);
    }

    /// <summary>A pipe that goes straight through its box or bends in it. Of all ways it could go, it is the one that looks most like the picture.</summary>
    internal static TacticsRods Pipe(TacticsTile tile)
    {
        var size = tile.Shape.Size;
        float[] sizes = [size.X, size.Y, size.Z];
        var order = Enumerable.Range(0, 3).OrderBy(axis => sizes[axis]).ToArray();
        var (least, middle) = (sizes[order[0]], sizes[order[1]]);
        // A flat box is the flange at the end of a pipe.
        if (least * 2 <= middle) return new([new(Through(size, order[0]), middle * .96f, true)]);
        // A box that is longer one way and square across has room for nothing but a straight pipe.
        if (least == middle && sizes[order[2]] > middle) return new([new(Through(size, order[2]), least * .96f, true)]);
        var ways = Enumerable.Range(0, 3).Where(axis => sizes[axis] >= middle).Select(axis => Through(size, axis)).Concat(Bends(size, least));
        var best = ways.MaxBy(way => Likeness(tile, way, least))!;
        return new([new(best, least * .96f, true)]);
    }

    // Scenery is built off the engine thread. Stay in value types, including
    // the end-on case in which a projected rod shrinks to one dot.
    internal static float SegmentDistanceSquared(Vector2 dot, Vector2 start, Vector2 end)
    {
        var delta = end - start;
        var length = delta.LengthSquared();
        var t = length == 0 ? 0 : Math.Clamp((dot - start).Dot(delta) / length, 0, 1);
        return dot.DistanceSquaredTo(start + delta * t);
    }

    private static float Likeness(TacticsTile tile, Vector3[] way, float thick)
    {
        // A ball of one unit is as wide as this on the picture.
        const float Wide = 8.2f;
        var (dots, reach) = (Array.ConvertAll(way, place => TacticsGuess.Dot(tile, place)), thick / 2 * Wide);
        return TacticsGuess.Likeness(tile, dot =>
        {
            for (var part = 0; part + 1 < dots.Length; part++)
                if (SegmentDistanceSquared(dot, dots[part], dots[part + 1]) <= reach * reach) return true;
            return false;
        });
    }

    private static TacticsRod Straight(Vector3 from, Vector3 to, float thick) => new([from, to], thick, false);

    private static Vector3[] Through(TacticsPoint size, int axis)
    {
        var from = new Vector3(size.X, size.Y, size.Z) / 2;
        var to = from;
        from[axis] = 0;
        to[axis] = axis == 0 ? size.X : axis == 1 ? size.Y : size.Z;
        return [from, to];
    }

    /// <summary>All ways to come in at one side of a box and go out at one beside it.</summary>
    private static IEnumerable<Vector3[]> Bends(TacticsPoint box, float thick)
    {
        const int Parts = 7;
        var size = new Vector3(box.X, box.Y, box.Z);
        for (var first = 0; first < 3; first++)
            for (var second = first + 1; second < 3; second++)
                for (var corner = 0; corner < 4; corner++)
                {
                    var (isFar, isHigh) = (corner % 2 == 1, corner / 2 == 1);
                    // It goes round the corner of the box that both its ends are nearest to.
                    var hub = size / 2;
                    hub[first] = isFar ? size[first] : 0;
                    hub[second] = isHigh ? size[second] : 0;
                    var (one, other) = (Vector3.Zero, Vector3.Zero);
                    one[first] = (isFar ? -1 : 1) * (size[first] - thick / 2);
                    other[second] = (isHigh ? -1 : 1) * (size[second] - thick / 2);
                    var way = new Vector3[Parts + 1];
                    for (var part = 0; part <= Parts; part++)
                    {
                        var angle = Mathf.Pi / 2 * part / Parts;
                        way[part] = hub + one * Mathf.Cos(angle) + other * Mathf.Sin(angle);
                    }
                    yield return way;
                }
    }

    public void Build(TacticsFabric fabric, TacticsPlacement placed, TacticsSheetPlace picture, int stuff)
    {
        var origin = new Vector3(placed.From.X, placed.From.Y, placed.From.Z);
        foreach (var rod in _rods) new TacticsTube(rod, origin, picture).Build(fabric, stuff);
    }
}
