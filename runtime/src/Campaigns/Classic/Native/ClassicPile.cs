using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Builds loose heaps - stones, spoil, rubbish, flesh, bones, broken timber - out of separate solid pieces. The pieces lie where the
/// original picture shows something and take its colours there, so the heap keeps its outline from the original view and is a real
/// mound from every other side.
/// </summary>
internal static class ClassicPile
{
    private const float Across = 32, Deep = 14;
    private readonly record struct Kind(string Finish, float Flat, float Long, int Cuts, bool Mixed, float Pieces, float Smooth = 0);
    private static readonly Dictionary<string, Kind> Kinds = new(StringComparer.Ordinal)
    {
        ["stone"] = new("rock", .72f, 1.15f, 8, false, 26),
        ["spoil"] = new("dirt", .6f, 1.2f, 9, false, 44, .055f),
        ["rubbish"] = new("rust", .7f, 1.3f, 6, true, 34),
        ["dung"] = new("dung", .5f, 1.15f, 9, false, 60, .016f),
        ["flesh"] = new("flesh", .75f, 1.3f, 26, false, 90, .028f),
        ["bone"] = new("bone", .6f, 1.7f, 12, false, 60),
        ["timber"] = new("wood_dark", .35f, 2.4f, 0, false, 40),
    };

    internal static bool Known(string kind) => Kinds.ContainsKey(kind);
    internal static string Finish(string kind) => Kinds[kind].Finish;

    internal static void Build(ArrayMesh mesh, string name, Material material, Color grain, ImageTexture picture, Fallout1NativeFrmFrame frame, bool[] mask, float hung, Func<float, float, Vector3> ground, float pixelsPerMeter)
    {
        var kind = Kinds[name];
        int width = frame.Width, height = frame.Height;
        var random = new Random(width * 7919 + height);
        using var image = picture.GetImage();
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgba8);
        var data = image.GetData();
        float originX = -width / 2f + frame.DirectionX + frame.FrameX, originY = -height + frame.DirectionY + frame.FrameY;
        var points = new List<Vector3>();
        var normals = new List<Vector3>();
        var colours = new List<Color>();
        Color Local(float x, float y, float reach)
        {
            var sum = Vector3.Zero;
            var count = 0;
            for (var py = Math.Max(0, (int)(y - reach)); py <= Math.Min(height - 1, y + reach); py++)
                for (var px = Math.Max(0, (int)(x - reach)); px <= Math.Min(width - 1, x + reach); px++)
                    if (mask[py * width + px])
                    {
                        var at = (py * width + px) * 4;
                        sum += new Vector3(data[at], data[at + 1], data[at + 2]) / 255;
                        count++;
                    }
            // The picture holds its own shade. Lit pieces need the colour before that shade.
            var mean = count == 0 ? new Vector3(.4f, .36f, .3f) : sum / count;
            var lit = new Color(mean.X, mean.Y, mean.Z).SrgbToLinear();
            var shake = (name == "flesh" ? .8f : 1.05f) + random.NextSingle() * .4f;
            // Dung keeps only a hint of the red the picture was painted with.
            if (name == "dung")
            {
                var dark = .6f + .8f * lit.Luminance / .1f * .25f;
                lit = lit.Lerp(new Color(.070f * dark, .042f * dark, .021f * dark), .82f);
            }
            return new(Math.Clamp(lit.R * shake / grain.R, 0, 1), Math.Clamp(lit.G * shake / grain.G, 0, 1), Math.Clamp(lit.B * shake / grain.B, 0, 1));
        }
        var soft = new List<(Vector3 At, Vector3 Reach, Vector3 Colour)>();
        // A piece resting at a picture point: how wide it is, and how high its middle lies.
        void Lay(float x, float y, float wide, float lift, Color colour)
        {
            var middle = ground(originX + x, originY + hung + y + lift * pixelsPerMeter) + Vector3.Up * (lift + hung / pixelsPerMeter);
            var form = kind;
            if (kind.Mixed) form = random.Next(4) switch { 0 => kind with { Cuts = 0, Flat = .3f, Long = 1.8f }, 1 => kind with { Cuts = 0, Flat = .8f, Long = 1.2f }, 2 => kind with { Cuts = 18, Flat = .9f, Long = 1.1f }, _ => kind };
            if (kind.Smooth > 0)
            {
                soft.Add((middle, (name == "flesh" ? new Vector3(wide * .62f, wide * 1.15f, wide * .62f) : name == "dung" ? new Vector3(wide * 1.02f, wide * .58f, wide * 1.02f) : new Vector3(wide * .95f, wide * .5f, wide * .95f)), new(colour.R, colour.G, colour.B)));
                return;
            }
            var size = new Vector3(wide * form.Long, wide * form.Flat, wide / MathF.Sqrt(form.Long)) / 2;
            var lean = form.Cuts == 0 ? .5f : .35f;
            var pose = Basis.FromEuler(new((random.NextSingle() - .5f) * lean, random.NextSingle() * Mathf.Tau, (random.NextSingle() - .5f) * lean));
            Piece(form.Cuts, random, points, normals, corner => middle + pose * (corner * size));
            while (colours.Count < points.Count) colours.Add(colour);
        }
        foreach (var part in Parts(mask, width, height))
        {
            int left = part.Min(at => at % width), right = part.Max(at => at % width), top = part.Min(at => at / width), low = part.Max(at => at / width);
            int wide = right - left + 1, tall = low - top + 1;
            if (part.Count < 3) continue;
            if (Math.Max(wide, tall) <= 13)
            {
                var broad = Math.Max(.05f, wide / Across / 1.05f);
                var high = Math.Clamp((tall - Deep * broad) / pixelsPerMeter, broad * .3f, broad);
                Lay((left + right + 1) / 2f, (top + low + 1) / 2f, broad, high * .45f, Local((left + right) / 2f, (top + low) / 2f, 9));
                continue;
            }
            var inside = new HashSet<int>(part);
            var feet = new int[wide];
            var heads = new int[wide];
            Array.Fill(heads, height);
            foreach (var at in part)
            {
                var x = at % width - left;
                feet[x] = Math.Max(feet[x], at / width);
                heads[x] = Math.Min(heads[x], at / width);
            }
            var gap = Math.Clamp(MathF.Sqrt(part.Count / kind.Pieces), 4.2f, 24);
            var share = Math.Clamp(.55f * wide / Across * Deep / tall, .16f, .52f);
            for (var y = top + gap * .5f; y < low + gap * .5f; y += gap * .82f)
                for (var x = left + gap * (.35f + random.NextSingle() * .3f); x < right + 1; x += gap)
                {
                    float px = x + (random.NextSingle() - .5f) * gap * .5f, py = y + (random.NextSingle() - .5f) * gap * .4f;
                    int ix = Math.Clamp((int)px, left, right), iy = Math.Clamp((int)py, top, low);
                    if (!inside.Contains(iy * width + ix)) continue;
                    // Keep a piece within the drawn outline by its size.
                    var room = gap * .95f;
                    while (room > 3 && (!inside.Contains(iy * width + Math.Clamp((int)(px - room * .45f), 0, width - 1)) || !inside.Contains(iy * width + Math.Clamp((int)(px + room * .45f), 0, width - 1)) || !inside.Contains(Math.Clamp((int)(py - room * .4f), 0, height - 1) * width + ix))) room *= .8f;
                    var foot = feet[ix - left];
                    var rise = Math.Max(0, foot - py);
                    var lift = rise * (1 - share) / pixelsPerMeter;
                    var broad = room * 1.5f / Across;
                    var colour = Local(px, py, gap * .55f);
                    Lay(px, py, broad, Math.Max(lift, broad * kind.Flat * .3f), colour);
                    // The far side falls away behind the crest the same way.
                    var back = Math.Max(0, foot - heads[ix - left]) - rise;
                    if (back > gap) Lay(px, foot - rise * (1 - share) - (rise + 2 * back) * share, broad * 1.15f, Math.Max(lift, broad * kind.Flat * .3f), colour);
                }
        }
        if (soft.Count != 0) Skin(soft, kind.Smooth, points, normals, colours);
        if (points.Count == 0) return;
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = normals.ToArray();
        arrays[(int)Mesh.ArrayType.Color] = colours.ToArray();
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
    }

    /// <summary>
    /// One skin around many soft pieces, for things that have no separate stones: growing flesh and heaped earth. The pieces fill a
    /// fine grid with substance, and the skin lies where that reaches a set measure.
    /// </summary>
    private static void Skin(List<(Vector3 At, Vector3 Reach, Vector3 Colour)> soft, float rough, List<Vector3> points, List<Vector3> normals, List<Color> colours)
    {
        Vector3 low = soft[0].At, high = low;
        foreach (var piece in soft)
        {
            low = low.Min(piece.At - piece.Reach);
            high = high.Max(piece.At + piece.Reach);
        }
        var span = high - low;
        var step = Math.Clamp(Math.Max(span.X, Math.Max(span.Y, span.Z)) / 64, .022f, .12f);
        low -= Vector3.One * step * 1.5f;
        span += Vector3.One * step * 3;
        int nx = (int)(span.X / step) + 2, ny = (int)(span.Y / step) + 2, nz = (int)(span.Z / step) + 2;
        var full = new float[nx * ny * nz];
        var tone = new Vector3[full.Length];
        int At(int x, int y, int z) => (z * ny + y) * nx + x;
        foreach (var piece in soft)
        {
            var from = (piece.At - piece.Reach - low) / step;
            var to = (piece.At + piece.Reach - low) / step;
            for (var z = Math.Max(0, (int)from.Z); z <= Math.Min(nz - 1, (int)to.Z + 1); z++) for (var y = Math.Max(0, (int)from.Y); y <= Math.Min(ny - 1, (int)to.Y + 1); y++) for (var x = Math.Max(0, (int)from.X); x <= Math.Min(nx - 1, (int)to.X + 1); x++)
            {
                var away = 1 - ((low + new Vector3(x, y, z) * step - piece.At) / piece.Reach).LengthSquared();
                if (away <= 0) continue;
                var at = At(x, y, z);
                full[at] += away * away;
                tone[at] += piece.Colour * away * away;
            }
        }
        const float edge = .30f;
        float Lump(Vector3 at) => MathF.Sin(at.X * 23 + 2 * MathF.Sin(at.Y * 17)) * MathF.Sin(at.Y * 27 + at.Z * 9) * MathF.Sin(at.Z * 25 + 1.7f * MathF.Sin(at.X * 13));
        for (var z = 0; z < nz; z++) for (var y = 0; y < ny; y++) for (var x = 0; x < nx; x++)
        {
            var at = At(x, y, z);
            if (full[at] > 0)
            {
                tone[at] /= full[at];
                full[at] += Lump(low + new Vector3(x, y, z) * step) * rough * 3;
            }
        }
        var corner = new int[full.Length];
        Array.Fill(corner, -1);
        var skin = new List<Vector3>();
        var lean = new List<Vector3>();
        var paint = new List<Color>();
        var sum = new float[8];
        for (var z = 0; z < nz - 1; z++) for (var y = 0; y < ny - 1; y++) for (var x = 0; x < nx - 1; x++)
        {
            var inside = 0;
            for (var k = 0; k < 8; k++)
            {
                sum[k] = full[At(x + (k & 1), y + (k >> 1 & 1), z + (k >> 2))] - edge;
                if (sum[k] > 0) inside++;
            }
            if (inside is 0 or 8) continue;
            var place = Vector3.Zero;
            var cuts = 0;
            for (var a = 0; a < 8; a++) for (var axis = 0; axis < 3; axis++)
            {
                var b = a | 1 << axis;
                if (b == a || sum[a] > 0 == sum[b] > 0) continue;
                var t = sum[a] / (sum[a] - sum[b]);
                var p = new Vector3(a & 1, a >> 1 & 1, a >> 2);
                p[axis] = t;
                place += p;
                cuts++;
            }
            place /= cuts;
            var rise = new Vector3(sum[0] + sum[2] + sum[4] + sum[6] - sum[1] - sum[3] - sum[5] - sum[7], sum[0] + sum[1] + sum[4] + sum[5] - sum[2] - sum[3] - sum[6] - sum[7], sum[0] + sum[1] + sum[2] + sum[3] - sum[4] - sum[5] - sum[6] - sum[7]);
            var hue = Vector3.Zero;
            var parts = 0;
            for (var k = 0; k < 8; k++)
            {
                var at = At(x + (k & 1), y + (k >> 1 & 1), z + (k >> 2));
                if (tone[at] != Vector3.Zero)
                {
                    hue += tone[at];
                    parts++;
                }
            }
            if (parts > 0) hue /= parts;
            corner[At(x, y, z)] = skin.Count;
            skin.Add(low + (new Vector3(x, y, z) + place) * step);
            lean.Add(rise.LengthSquared() > 1e-12f ? rise.Normalized() : Vector3.Up);
            paint.Add(new(hue.X, hue.Y, hue.Z));
        }
        void Corner(int at)
        {
            points.Add(skin[at]);
            normals.Add(lean[at]);
            colours.Add(paint[at]);
        }
        void Side(int a, int b, int c, int d, bool turn)
        {
            if (a < 0 || b < 0 || c < 0 || d < 0) return;
            if (turn) (b, d) = (d, b);
            Corner(a);
            Corner(b);
            Corner(c);
            Corner(a);
            Corner(c);
            Corner(d);
        }
        for (var z = 1; z < nz - 1; z++) for (var y = 1; y < ny - 1; y++) for (var x = 1; x < nx - 1; x++)
        {
            var here = full[At(x, y, z)] > edge;
            if (here != full[At(x + 1, y, z)] > edge) Side(corner[At(x, y, z)], corner[At(x, y - 1, z)], corner[At(x, y - 1, z - 1)], corner[At(x, y, z - 1)], here);
            if (here != full[At(x, y + 1, z)] > edge) Side(corner[At(x, y, z)], corner[At(x, y, z - 1)], corner[At(x - 1, y, z - 1)], corner[At(x - 1, y, z)], here);
            if (here != full[At(x, y, z + 1)] > edge) Side(corner[At(x, y, z)], corner[At(x - 1, y, z)], corner[At(x - 1, y - 1, z)], corner[At(x, y - 1, z)], here);
        }
    }

    internal static List<List<int>> Parts(bool[] mask, int width, int height)
    {
        var seen = new bool[mask.Length];
        var parts = new List<List<int>>();
        var next = new Queue<int>();
        for (var start = 0; start < mask.Length; start++)
        {
            if (!mask[start] || seen[start]) continue;
            var part = new List<int>();
            next.Enqueue(start);
            seen[start] = true;
            while (next.TryDequeue(out var at))
            {
                part.Add(at);
                int x = at % width, y = at / width;
                for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++)
                {
                    int px = x + dx, py = y + dy;
                    if (px < 0 || py < 0 || px >= width || py >= height) continue;
                    var to = py * width + px;
                    if (mask[to] && !seen[to])
                    {
                        seen[to] = true;
                        next.Enqueue(to);
                    }
                }
            }
            parts.Add(part);
        }
        return parts;
    }

    private static readonly (Vector3[] Corners, int[] Faces) Ball = Round();
    private static (Vector3[], int[]) Round()
    {
        var t = (1 + MathF.Sqrt(5)) / 2;
        var corners = new List<Vector3> { new(-1, t, 0), new(1, t, 0), new(-1, -t, 0), new(1, -t, 0), new(0, -1, t), new(0, 1, t), new(0, -1, -t), new(0, 1, -t), new(t, 0, -1), new(t, 0, 1), new(-t, 0, -1), new(-t, 0, 1) };
        for (var index = 0; index < 12; index++) corners[index] = corners[index].Normalized();
        int[] faces = [0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8, 3, 9, 4, 3, 4, 2, 3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1];
        var halves = new Dictionary<(int, int), int>();
        var finer = new List<int>();
        int Half(int a, int b)
        {
            var key = (Math.Min(a, b), Math.Max(a, b));
            if (halves.TryGetValue(key, out var at)) return at;
            corners.Add((corners[a] + corners[b]).Normalized());
            return halves[key] = corners.Count - 1;
        }
        for (var index = 0; index < faces.Length; index += 3)
        {
            int a = faces[index], b = faces[index + 1], c = faces[index + 2], ab = Half(a, b), bc = Half(b, c), ca = Half(c, a);
            finer.AddRange([a, ab, ca, b, bc, ab, c, ca, bc, ab, bc, ca]);
        }
        return ([.. corners], [.. finer]);
    }

    // A ball cut by flat planes gives a chipped stone; many cuts give something rounder. No cuts at all give a squared piece.
    private static void Piece(int cuts, Random random, List<Vector3> points, List<Vector3> normals, Func<Vector3, Vector3> place)
    {
        void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 outward)
        {
            var normal = (c - a).Cross(b - a);
            if (normal.LengthSquared() < 1e-14f) return;
            normal = normal.Normalized();
            if (normal.Dot(outward) < 0)
            {
                (b, c) = (c, b);
                normal = -normal;
            }
            points.AddRange([a, b, c]);
            normals.AddRange([normal, normal, normal]);
        }
        var heart = place(Vector3.Zero);
        if (cuts == 0)
        {
            Vector3 Corner(int index) => place(new((index & 1) * 2 - 1, (index & 2) - 1, (index & 4) / 2 - 1));
            foreach (var side in new int[][] { [0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5] })
            {
                Vector3 a = Corner(side[0]), b = Corner(side[1]), c = Corner(side[2]), d = Corner(side[3]);
                var outward = (a + c) / 2 - heart;
                Face(a, b, c, outward);
                Face(a, c, d, outward);
            }
            return;
        }
        var planes = Enumerable.Range(0, cuts).Select(_ =>
        {
            float up = random.NextSingle() * 2 - 1, turn = random.NextSingle() * Mathf.Tau, flat = MathF.Sqrt(1 - up * up);
            return (Way: new Vector3(flat * MathF.Cos(turn), up, flat * MathF.Sin(turn)), Far: .68f + random.NextSingle() * .3f);
        }).ToArray();
        var cut = Ball.Corners.Select(way => place(way * planes.Aggregate(1f, (far, plane) =>
        {
            var facing = way.Dot(plane.Way);
            return facing > .05f ? Math.Min(far, plane.Far / facing) : far;
        }))).ToArray();
        for (var index = 0; index < Ball.Faces.Length; index += 3)
        {
            Vector3 a = cut[Ball.Faces[index]], b = cut[Ball.Faces[index + 1]], c = cut[Ball.Faces[index + 2]];
            Face(a, b, c, (a + b + c) / 3 - heart);
        }
    }
}
