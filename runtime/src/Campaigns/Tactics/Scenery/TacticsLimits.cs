using OpenNV.Runtime.Formats.Tactics;
using V = System.Numerics.Vector3;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// Ground silhouettes put an upper bound on how far the body projects in each of the four
/// horizontal directions. The full-size tile supplies the scale and the uncertainty when a
/// base is narrower than the overhang or the art is blank on one side. Never fill empty space.
/// </summary>
internal readonly record struct TacticsLimits(float West, float North, float East, float South, float Top)
{
    private const float SqrtHalf = .7071067812f;
    private const float Scale = TacticsSilhouette.Scale;
    internal static TacticsLimits From(TacticsSilhouette[] views)
    {
        var contacts = new List<float>[] { [], [], [], [] };
        var caps = new List<float>[] { [], [], [], [] };
        foreach (var v in views)
        {
            var picture = v.Tile.Picture;
            var (x0, z0) = (float.NegativeInfinity, float.NegativeInfinity);
            var (x1, z1) = (float.PositiveInfinity, float.PositiveInfinity);
            for (var y = 0; y < v.Height; y++)
                for (var x = 0; x < v.Width; x++)
                {
                    if (picture.Rgba[(y * v.Width + x) * 4 + 3] < 192) continue;
                    var u = x + .5f - v.Left;
                    var d = y + .5f - v.Top;
                    x0 = Math.Max(x0, d - .5f * u);
                    z0 = Math.Max(z0, d + .5f * u);
                    x1 = Math.Min(x1, d - .5f * u);
                    z1 = Math.Min(z1, d + .5f * u);
                }
            if (!float.IsFinite(x0)) continue;
            contacts[v.Turn].Add(x0 / SqrtHalf);
            contacts[(v.Turn + 1) % 4].Add(z0 / SqrtHalf);
            caps[v.Turn].Add(x1);
            caps[(v.Turn + 1) % 4].Add(z1);
        }
        var size = views[0].Tile.Shape.Size;
        var (across, along) = views[0].Turn % 2 == 0 ? (size.X, size.Z) : (size.Z, size.X);
        var xHalf = .5f * across * Scale;
        var zHalf = .5f * along * Scale;
        Span<float> range = stackalloc float[4];
        var estimated = 0f;
        for (var side = 0; side < 4; side++)
        {
            var half = side % 2 == 0 ? xHalf : zHalf;
            var observations = contacts[side];
            var foot = observations.Count > 0 ? observations.Average() : half;
            // For round and tapered bases keep room for the shoulder of the object.
            range[side] = Math.Max(half, foot + .5f);
            foreach (var cap in caps[(side + 2) % 4])
                estimated = Math.Max(estimated, (-cap - half * SqrtHalf) / TacticsSilhouette.Vertical);
        }
        var height = Math.Max(Scale * size.Y, estimated);
        return new(range[0], range[1], range[2], range[3], height);
    }

    internal float Depth(V p)
    {
        var x = (p.X + p.Y) * SqrtHalf;
        var z = (p.Y - p.X) * SqrtHalf;
        var a = Math.Min(West + x, East - x);
        var b = Math.Min(North + z, South - z);
        return Math.Min(Math.Min(a, b), Math.Min(p.Z, Top - p.Z));
    }
}
