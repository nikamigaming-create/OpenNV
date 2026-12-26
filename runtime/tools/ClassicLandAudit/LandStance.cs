using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>How the things of a square stand on its ground: what hangs in the air above it, and what has sunk into it.</summary>
internal static class LandStance
{
    // A hand of air under a stone is hidden by the grass. This is not.
    private const float Clear = .25f;
    // What is lower than this is a mat or a puddle, and lies in the ground by right.
    private const float Flat = .3f;
    // Nearly gone is what shows no more than this share of its height, or a hand of it.
    private const float LeastShare = .12f, LeastShown = .1f;
    // Two things bear one another when some of their points lie in the same or in neighbouring boxes of this size.
    private const float Touch = .3f;

    /// <summary>Lowest and highest: how far above the ground right under it a thing has its lowest and its highest point.</summary>
    private sealed record Stance(LandThing Thing, (Vector3[] Points, Transform3D At)[] Solid, Aabb Box, float Lowest, float Highest)
    {
        internal IEnumerable<Vector3I> Boxes => Solid.SelectMany(part => part.Points.Select(point => (Vector3I)(part.At * point / Touch).Floor())).Distinct();
        internal LandFinding Finding(string kind, float metres) => new(kind, Thing.Place, Thing.Name, Thing.Model, Box.GetCenter(), Box.Size, metres);
    }

    internal static IEnumerable<LandFinding> Faults(IReadOnlyCollection<LandThing> things, LandGround ground, Vector2 metres, Transform3D toSquare, LandShapes shapes)
    {
        // The engine is asked for the shapes from here alone; only the measuring is shared out.
        var solids = things.Select(thing => (Thing: thing, Solid: thing.Pieces.Select(piece => (shapes.Points(piece), toSquare * piece.At)).ToArray())).ToArray();
        var stances = solids.AsParallel().AsOrdered().Select(row => Measure(row.Thing, row.Solid, ground)).Where(stance => float.IsFinite(stance.Lowest)).ToArray();
        var square = new Rect2(Vector2.Zero, metres);
        bool Within(Stance stance) => square.HasPoint(new(stance.Box.GetCenter().X, stance.Box.GetCenter().Z));

        foreach (var stance in Unborne(stances).Where(Within)) yield return stance.Finding("hanging", stance.Lowest);
        foreach (var stance in stances.Where(Within))
            if (!Stone(stance.Thing) && stance.Box.Size.Y > Flat && stance.Highest < Math.Max(LeastShown, stance.Box.Size.Y * LeastShare)) yield return stance.Finding("sunk", stance.Box.Size.Y - Math.Max(0, stance.Highest));
    }

    // Rock grows out of the ground, however little of it shows.
    private static bool Stone(LandThing thing) => thing.Model.Contains("rock", StringComparison.OrdinalIgnoreCase) || thing.Model.Contains("boulder", StringComparison.OrdinalIgnoreCase);

    private static Stance Measure(LandThing thing, (Vector3[] Points, Transform3D At)[] solid, LandGround ground)
    {
        var low = Vector3.Inf;
        var high = -Vector3.Inf;
        float lowest = float.PositiveInfinity, highest = float.NegativeInfinity;
        foreach (var (points, at) in solid)
            foreach (var point in points)
            {
                var spot = at * point;
                low = low.Min(spot);
                high = high.Max(spot);
                var above = spot.Y - ground.HeightAt(spot.X, spot.Z);
                if (float.IsNaN(above)) continue;
                lowest = Math.Min(lowest, above);
                highest = Math.Max(highest, above);
            }
        return new(thing, solid, new(low, high - low), lowest, highest);
    }

    // What does not reach the ground may lie on something that does, or on something that lies on that.
    private static List<Stance> Unborne(Stance[] stances)
    {
        var hanging = stances.Where(stance => stance.Lowest > Clear).ToList();
        if (hanging.Count == 0) return hanging;
        var near = hanging.Select(stance => stance.Box.Grow(2 * Touch)).ToArray();
        var borne = new HashSet<Vector3I>();
        foreach (var stance in stances.Where(stance => stance.Lowest <= Clear && near.Any(stance.Box.Intersects))) borne.UnionWith(stance.Boxes);
        var boxes = hanging.ToDictionary(stance => stance, stance => stance.Boxes.ToArray());
        for (var changed = true; changed;)
        {
            changed = false;
            foreach (var stance in hanging.Where(stance => boxes[stance].Any(Borne)).ToArray())
            {
                borne.UnionWith(boxes[stance]);
                hanging.Remove(stance);
                changed = true;
            }
        }
        return hanging;

        bool Borne(Vector3I box)
        {
            for (var x = -1; x <= 1; x++)
                for (var y = -1; y <= 1; y++)
                    for (var z = -1; z <= 1; z++)
                        if (borne.Contains(box + new Vector3I(x, y, z))) return true;
            return false;
        }
    }
}
