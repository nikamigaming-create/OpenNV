using OpenNV.Runtime.Formats.Tactics;
using V = System.Numerics.Vector3;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// A single texture page for one object. Choose the most visible source view for each connected
/// surface patch. The choice and all UVs are fixed in object coordinates when the mesh is made.
/// </summary>
internal sealed class TacticsCarvedSurface
{
    private const int Gutter = 8;
    internal TacticsPicture Page { get; }
    internal V[] Points { get; }
    internal V[] Normals { get; }
    internal System.Numerics.Vector2[] Uvs { get; }
    internal int[] Order { get; }

    internal TacticsCarvedSurface(TacticsSculpture body)
    {
        var views = body.Views;
        var sx = views.Max(p => p.Width) + 2 * Gutter;
        var sy = views.Max(p => p.Height) + 2 * Gutter;
        var width = sx * 2;
        var height = sy * ((views.Length + 1) / 2);
        Page = new(width, height, new byte[checked(width * height * 4)]);
        for (var i = 0; i < views.Length; i++) Paint(views[i].Tile.Picture, (i % 2) * sx, (i / 2) * sy, sx, sy);

        var points = new List<V>();
        var normals = new List<V>();
        var uvs = new List<System.Numerics.Vector2>();
        var own = new Dictionary<(int Picture, int Point), int>();
        var facet = V.Zero;
        Order = new int[body.Order.Length];
        var front = Facing(body);
        for (var i = 0; i < Order.Length; i++)
        {
            var id = body.Order[i];
            var picture = front[i / 3];
            if (i % 3 == 0)
            {
                var a = body.Points[id];
                var cross = V.Cross(body.Points[body.Order[i + 1]] - a, body.Points[body.Order[i + 2]] - a);
                if (cross.LengthSquared() < 1e-16f) throw new InvalidDataException("A carved triangle has no area.");
                facet = V.Normalize(cross);
            }
            // Never smooth a normal past a fold. Keep the same position and chart across this crease.
            var hard = V.Dot(body.Normals[id], facet) <= .015f;
            if (hard || !own.TryGetValue((picture, id), out var vertex))
            {
                vertex = points.Count;
                if (!hard) own[(picture, id)] = vertex;
                var v = views[picture];
                var (u, d) = v.Project(body.Points[id]);
                points.Add(body.Points[id]);
                normals.Add(hard ? facet : body.Normals[id]);
                uvs.Add(new((u + (picture % 2) * sx + Gutter) / width, (d + (picture / 2) * sy + Gutter) / height));
            }
            Order[i] = vertex;
        }
        Points = [.. points];
        Normals = [.. normals];
        Uvs = [.. uvs];
    }

    private static int[] Facing(TacticsSculpture body)
    {
        var count = body.Order.Length / 3;
        var score = new float[count];
        var weight = new float[body.Points.Length];
        var degree = new int[weight.Length];
        foreach (var id in body.Order) degree[id]++;
        var best = new float[count];
        var front = new int[count];
        Array.Fill(best, float.NegativeInfinity);
        for (var view = 0; view < body.Views.Length; view++)
        {
            var look = body.Views[view].Eye;
            for (var face = 0; face < count; face++)
            {
                var i = face * 3;
                var a = body.Order[i];
                var b = body.Order[i + 1];
                var c = body.Order[i + 2];
                var n = body.Normals[a] + body.Normals[b] + body.Normals[c];
                var visible = body.Visible[a] & body.Visible[b] & body.Visible[c];
                // Small bias breaks ties on level surfaces. Keep a single chart across the top.
                var dot = V.Dot(look, n) / Math.Max(1e-6f, n.Length());
                var cost = (visible & (1 << view)) == 0 ? .54f : 0;
                score[face] = dot + (view == 0 ? .14f : 0) - cost;
            }
            // Vote between neighbouring faces across smooth edges. This prevents speckling
            // where a flat panel is seen equally well from two directions.
            for (var pass = 0; pass < 5; pass++)
            {
                Array.Clear(weight);
                for (var i = 0; i < body.Order.Length; i++) weight[body.Order[i]] += score[i / 3];
                for (var i = 0; i < weight.Length; i++) weight[i] /= Math.Max(1, degree[i]);
                for (var face = 0; face < count; face++)
                {
                    var i = face * 3;
                    var sum = weight[body.Order[i]] + weight[body.Order[i + 1]] + weight[body.Order[i + 2]];
                    score[face] = .25f * (score[face] + sum);
                }
            }
            for (var i = 0; i < count; i++)
                if (score[i] > best[i]) (best[i], front[i]) = (score[i], view);
        }
        return front;
    }

    // Fill the uncovered texels from the nearest opaque ones in this chart alone. The
    // projection is on a solid surface and the edge must not turn black at lower mip levels.
    private void Paint(TacticsPicture source, int x, int y, int width, int height)
    {
        var pixels = Page.Rgba;
        var queue = new Queue<int>();
        for (var row = 0; row < source.Height; row++)
            for (var col = 0; col < source.Width; col++)
            {
                var index = (row * source.Width + col) * 4;
                if (source.Rgba[index + 3] < 128) continue;
                var pos = (row + y + Gutter) * Page.Width + col + x + Gutter;
                source.Rgba.AsSpan(index, 3).CopyTo(pixels.AsSpan(pos * 4, 3));
                pixels[pos * 4 + 3] = 255;
                queue.Enqueue(pos);
            }
        while (queue.TryDequeue(out var spot))
        {
            var (col, row) = (spot % Page.Width, spot / Page.Width);
            if (col > x) Extend(spot, spot - 1);
            if (col + 1 < x + width) Extend(spot, spot + 1);
            if (row > y) Extend(spot, spot - Page.Width);
            if (row + 1 < y + height) Extend(spot, spot + Page.Width);
        }

        void Extend(int from, int to)
        {
            if (pixels[to * 4 + 3] != 0) return;
            pixels.AsSpan(from * 4, 4).CopyTo(pixels.AsSpan(to * 4, 4));
            queue.Enqueue(to);
        }
    }
}
