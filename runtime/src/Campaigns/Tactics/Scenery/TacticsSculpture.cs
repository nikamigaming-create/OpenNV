using OpenNV.Runtime.Formats.Tactics;
using V = System.Numerics.Vector3;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// A three-dimensional intersection of the directional artwork for a placed object.
/// Surfaces invisible in every view and recessed features cannot be recovered by this method.
/// Keep the source coverage for each view so failures remain measurable.
/// </summary>
internal sealed class TacticsSculpture
{
    private static readonly string[] Directions = ["SE", "SW", "NW", "NE"];
    internal V[] Points { get; }
    internal int[] Order { get; }
    internal V[] Normals { get; }
    internal V[] Tints { get; }
    internal byte[] Visible { get; }
    internal float[] Coverage { get; }
    internal TacticsSilhouette[] Views { get; }
    internal float Minimum => Coverage.Min();
    internal bool Supported => Points.Length > 0 && Minimum >= .82f;

    internal static int TurnOf(string name)
    {
        if (name.Length < 7 || name[^7] != '_' || !name.EndsWith(".til", StringComparison.OrdinalIgnoreCase)) return -1;
        for (var i = 0; i < Directions.Length; i++)
            if (Directions[i].Equals(name[^6..^4], StringComparison.OrdinalIgnoreCase)) return i;
        return -1;
    }

    internal static TacticsSilhouette[] Read(TacticsInstall install, string name)
    {
        if (TurnOf(name) < 0) return [];
        var views = new List<TacticsSilhouette>(4);
        for (var i = 0; i < Directions.Length; i++)
        {
            var path = name[..^6] + Directions[i] + ".til";
            if (!install.Has(path)) continue;
            var tile = TacticsTile.Read(install.Read(path), path, shadows: false);
            views.Add(new(i, tile));
        }
        return [.. views];
    }

    internal static TacticsSculpture? Carve(TacticsSilhouette[] views, float density = 1, float allowance = .25f)
    {
        if (views.Length < 2 || views.Any(p => p.Opaque == 0) || views.All(p => p.Turn % 2 == views[0].Turn % 2)) return null;
        TacticsSilhouette.Register(views);
        // Start with the body standing on its base. Arms, handles and sloping debris may
        // protrude much farther than the collision footprint. Relax a constraint only when
        // reproducing every source view justifies the extra geometry.
        var model = Make(density, allowance, 0);
        if (model.Minimum < .9f)
        {
            var larger = Make(density, allowance, 1);
            if (larger.Minimum > model.Minimum + .01f) model = larger;
        }
        if (model.Minimum < .84f)
        {
            var fine = Make(.57f * density, .35f, 2);
            if (fine.Minimum > model.Minimum + .01f) model = fine;
        }
        return model;

        TacticsSculpture Make(float spacing, float margin, int mode)
        {
            var (points, order) = new TacticsContour(views, spacing).Build(margin, mode);
            return new(views, points, order);
        }
    }

    private TacticsSculpture(TacticsSilhouette[] views, V[] points, int[] order)
    {
        Views = views;
        Points = points;
        Order = order;
        Coverage = new float[views.Length];
        Tints = new V[points.Length];
        Visible = new byte[points.Length];
        Normals = new V[points.Length];
        for (var i = 0; i < Order.Length; i += 3)
        {
            var (a, b, c) = (Order[i], Order[i + 1], Order[i + 2]);
            var area = V.Cross(Points[b] - Points[a], Points[c] - Points[a]);
            Normals[a] += area;
            Normals[b] += area;
            Normals[c] += area;
        }
        for (var i = 0; i < points.Length; i++)
            Normals[i] = Normals[i].LengthSquared() > 1e-14f ? V.Normalize(Normals[i]) : V.UnitZ;
        var weights = new float[points.Length];
        for (var i = 0; i < views.Length; i++) Coverage[i] = Inspect(views[i], weights, i);
        for (var i = 0; i < points.Length; i++)
            if (weights[i] > 0) Tints[i] /= weights[i];
    }

    private float Inspect(TacticsSilhouette view, float[] weights, int index)
    {
        var width = view.Width;
        var height = view.Height;
        var rgba = view.Tile.Picture.Rgba;
        var screen = new V[Points.Length];
        for (var i = 0; i < Points.Length; i++)
        {
            var (u, d) = view.Project(Points[i]);
            screen[i] = new(u - .5f, d - .5f, V.Dot(Points[i], view.Eye));
        }
        var depth = new float[width * height];
        Array.Fill(depth, float.NegativeInfinity);
        for (var i = 0; i < Order.Length; i += 3)
            Raster(screen[Order[i]], screen[Order[i + 1]], screen[Order[i + 2]], depth, width, height);
        var hits = 0;
        var misses = 0;
        for (var i = 0; i < depth.Length; i++)
        {
            if (float.IsNegativeInfinity(depth[i])) continue;
            if (rgba[i * 4 + 3] >= 128) hits++;
            else misses++;
        }
        for (var i = 0; i < screen.Length; i++)
        {
            var at = screen[i];
            var x = Math.Clamp((int)MathF.Round(at.X), 0, width - 1);
            var y = Math.Clamp((int)MathF.Round(at.Y), 0, height - 1);
            var look = Math.Max(0, V.Dot(view.Eye, Normals[i]));
            var weight = .015f + look * look * look;
            if (depth[x + y * width] > at.Z + 2) weight *= .05f;
            else Visible[i] |= (byte)(1 << index);
            var sample = (x + y * width) * 4;
            if (rgba[sample + 3] < 128)
            {
                sample = Nearest(rgba, width, height, x, y);
                if (sample < 0) continue;
                weight *= .25f;
            }
            weights[i] += weight;
            Tints[i] += new V(rgba[sample], rgba[sample + 1], rgba[sample + 2]) * (weight / 255);
        }
        return (float)hits / (view.Opaque + misses);
    }

    private static int Nearest(byte[] rgba, int width, int height, int x, int y)
    {
        var best = -1;
        var distance = 100;
        for (var j = Math.Max(0, y - 3); j <= Math.Min(y + 3, height - 1); j++)
            for (var i = Math.Max(0, x - 3); i <= Math.Min(x + 3, width - 1); i++)
            {
                var at = (i + j * width) * 4;
                var square = (i - x) * (i - x) + (j - y) * (j - y);
                if (square >= distance || rgba[at + 3] < 128) continue;
                best = at;
                distance = square;
            }
        return best;
    }

    private static void Raster(V a, V b, V c, float[] depth, int width, int height)
    {
        var (u, v) = (b - a, c - a);
        var area = u.X * v.Y - u.Y * v.X;
        if (area > -1e-7f) return;
        var lo = V.Max(V.Zero, V.Min(a, V.Min(b, c)));
        var hi = V.Min(new(width - 1, height - 1, 0), V.Max(a, V.Max(b, c)));
        for (var y = (int)MathF.Ceiling(lo.Y); y <= hi.Y; y++)
            for (var x = (int)MathF.Ceiling(lo.X); x <= hi.X; x++)
            {
                var s = ((x - a.X) * v.Y - (y - a.Y) * v.X) / area;
                var t = (u.X * (y - a.Y) - u.Y * (x - a.X)) / area;
                if (s < -1e-5f || t < -1e-5f || s + t > 1.00001f) continue;
                var at = y * width + x;
                depth[at] = Math.Max(depth[at], a.Z + u.Z * s + v.Z * t);
            }
    }
}
