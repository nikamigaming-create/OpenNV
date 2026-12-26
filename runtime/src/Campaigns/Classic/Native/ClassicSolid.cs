using OpenNV.Runtime.SceneGraph;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// One original picture of an object and how a point of the object gets into it. <c>Into</c> turns or mirrors the
/// object before it is looked at from the original view; <c>Sheet</c> is the picture's place in the shared texture.
/// </summary>
internal sealed record ClassicSolidView(Transform3D Into, bool[] Mask, int Width, int Height, Vector2 Origin, Rect2 Sheet)
{
    internal bool Solid(Vector2 pixel)
    {
        int x = (int)MathF.Floor(pixel.X), y = (int)MathF.Floor(pixel.Y);
        return x >= 0 && y >= 0 && x < Width && y < Height && Mask[y * Width + x];
    }
}

/// <summary>
/// Cuts a block down to what every picture of it agrees on, rounds the cut surface off, and lays over each part the
/// picture that shows it best.
/// </summary>
internal sealed class ClassicSolid(Vector3 corner, Vector3 span, Vector3I count, float pixelsPerMeter)
{
    private readonly Vector3 _cell = span / count;
    private readonly Vector3 _across = ClassicSceneryPlacement.ScreenX, _down = ClassicSceneryPlacement.ScreenY(pixelsPerMeter);

    internal Vector2 Pixel(ClassicSolidView view, Vector3 point)
    {
        point = view.Into * point;
        return new Vector2(_across.Dot(point), _down.Dot(point)) - view.Origin;
    }

    // The way towards whoever looks at the picture: moving along it changes nothing in the picture.
    private Vector3 Toward(ClassicSolidView view) => (view.Into.Basis.Transposed() * _down.Cross(_across)).Normalized();

    private int At(int x, int y, int z) => (x * count.Y + y) * count.Z + z;
    private Vector3 Middle(int x, int y, int z) => corner + new Vector3(x + .5f, y + .5f, z + .5f) * _cell;

    /// <summary>The cells that are inside the outline in each of the pictures.</summary>
    internal bool[] Carve(IReadOnlyList<ClassicSolidView> views, int hits)
    {
        var kept = new bool[count.X * count.Y * count.Z];
        Vector3[] spots = [Vector3.Zero, new(-.35f, -.35f, .35f), new(.35f, -.35f, -.35f), new(-.35f, .35f, .35f), new(.35f, .35f, -.35f)];
        for (var x = 0; x < count.X; x++)
            for (var y = 0; y < count.Y; y++)
                for (var z = 0; z < count.Z; z++)
                {
                    var middle = Middle(x, y, z);
                    var inside = true;
                    for (var view = 0; view < views.Count && inside; view++)
                    {
                        var found = 0;
                        foreach (var spot in spots)
                            if (views[view].Solid(Pixel(views[view], middle + spot * _cell)) && ++found >= hits) break;
                        inside = found >= hits;
                    }
                    kept[At(x, y, z)] = inside;
                }
        return kept;
    }

    /// <summary>How much of a picture the cells still fill.</summary>
    internal float Covered(bool[] kept, ClassicSolidView view)
    {
        var painted = new bool[view.Width * view.Height];
        int wide = (int)MathF.Ceiling((_across.Abs() * _cell).Dot(Vector3.One) / 2), tall = (int)MathF.Ceiling((_down.Abs() * _cell).Dot(Vector3.One) / 2);
        for (var x = 0; x < count.X; x++)
            for (var y = 0; y < count.Y; y++)
                for (var z = 0; z < count.Z; z++)
                {
                    if (!kept[At(x, y, z)]) continue;
                    var spot = Pixel(view, Middle(x, y, z));
                    int px = (int)MathF.Floor(spot.X), py = (int)MathF.Floor(spot.Y);
                    for (var v = Math.Max(0, py - tall); v <= Math.Min(view.Height - 1, py + tall); v++)
                        for (var u = Math.Max(0, px - wide); u <= Math.Min(view.Width - 1, px + wide); u++) painted[v * view.Width + u] = true;
                }
        int drawn = 0, filled = 0;
        for (var index = 0; index < painted.Length; index++)
            if (view.Mask[index])
            {
                drawn++;
                if (painted[index]) filled++;
            }
        return drawn == 0 ? 0 : filled / (float)drawn;
    }

    internal bool Close(ArrayMesh mesh, bool[] kept, IReadOnlyList<ClassicSolidView> views, Material material)
    {
        bool Kept(int x, int y, int z) => x >= 0 && y >= 0 && z >= 0 && x < count.X && y < count.Y && z < count.Z && kept[At(x, y, z)];
        var numbers = new Dictionary<int, int>();
        var points = new List<Vector3>();
        var quads = new List<int>();
        int Number(int x, int y, int z)
        {
            var key = (x * (count.Y + 1) + y) * (count.Z + 1) + z;
            if (!numbers.TryGetValue(key, out var number))
            {
                numbers.Add(key, number = points.Count);
                points.Add(corner + new Vector3(x, y, z) * _cell);
            }
            return number;
        }
        for (var x = 0; x < count.X; x++)
            for (var y = 0; y < count.Y; y++)
                for (var z = 0; z < count.Z; z++)
                {
                    if (!kept[At(x, y, z)]) continue;
                    // Each face runs clockwise as seen from outside.
                    if (!Kept(x + 1, y, z)) quads.AddRange([Number(x + 1, y, z), Number(x + 1, y, z + 1), Number(x + 1, y + 1, z + 1), Number(x + 1, y + 1, z)]);
                    if (!Kept(x - 1, y, z)) quads.AddRange([Number(x, y, z), Number(x, y + 1, z), Number(x, y + 1, z + 1), Number(x, y, z + 1)]);
                    if (!Kept(x, y + 1, z)) quads.AddRange([Number(x, y + 1, z), Number(x + 1, y + 1, z), Number(x + 1, y + 1, z + 1), Number(x, y + 1, z + 1)]);
                    if (!Kept(x, y - 1, z)) quads.AddRange([Number(x, y, z), Number(x, y, z + 1), Number(x + 1, y, z + 1), Number(x + 1, y, z)]);
                    if (!Kept(x, y, z + 1)) quads.AddRange([Number(x, y, z + 1), Number(x, y + 1, z + 1), Number(x + 1, y + 1, z + 1), Number(x + 1, y, z + 1)]);
                    if (!Kept(x, y, z - 1)) quads.AddRange([Number(x, y, z), Number(x + 1, y, z), Number(x + 1, y + 1, z), Number(x, y + 1, z)]);
                }
        if (quads.Count == 0) return false;
        // The steps of the cut settle into the smoothest surface that stays within half a cell of them.
        var start = points.ToArray();
        var now = points.ToArray();
        var sums = new Vector3[now.Length];
        var shares = new int[now.Length];
        for (var pass = 0; pass < 8; pass++)
        {
            Array.Clear(sums);
            Array.Clear(shares);
            for (var at = 0; at < quads.Count; at++)
            {
                int one = quads[at], two = quads[at % 4 == 3 ? at - 3 : at + 1];
                sums[one] += now[two];
                sums[two] += now[one];
                shares[one]++;
                shares[two]++;
            }
            for (var index = 0; index < now.Length; index++)
            {
                var moved = now[index].Lerp(sums[index] / shares[index], .6f).Clamp(start[index] - _cell * .5f, start[index] + _cell * .5f);
                if (start[index].Y <= corner.Y + .0001f) moved.Y = start[index].Y;
                now[index] = moved;
            }
        }
        var normals = new Vector3[now.Length];
        for (var at = 0; at < quads.Count; at += 4)
        {
            var normal = (now[quads[at + 3]] - now[quads[at + 1]]).Cross(now[quads[at + 2]] - now[quads[at]]);
            for (var side = 0; side < 4; side++) normals[quads[at + side]] += normal;
        }
        for (var index = 0; index < normals.Length; index++) normals[index] = normals[index].Normalized();
        // What each picture can see: the cell nearest to its eye at every spot.
        var bin = Math.Max(1.5f, _across.Length() * Math.Max(_cell.X, _cell.Z) * .8f);
        var slack = _cell.Length() * 2;
        var toward = views.Select(Toward).ToArray();
        var nearest = views.Select(_ => new Dictionary<(int, int), float>()).ToArray();
        (int, int) Bin(Vector2 pixel) => ((int)MathF.Floor(pixel.X / bin), (int)MathF.Floor(pixel.Y / bin));
        for (var view = 0; view < views.Count; view++)
            foreach (var point in now)
            {
                var spot = Bin(Pixel(views[view], point));
                var depth = point.Dot(toward[view]);
                if (!nearest[view].TryGetValue(spot, out var other) || depth > other) nearest[view][spot] = depth;
            }
        var places = new List<Vector3>();
        var lit = new List<Vector3>();
        var picture = new List<Vector2>();
        var order = new List<int>();
        var used = new Dictionary<(int, int), int>();
        for (var at = 0; at < quads.Count; at += 4)
        {
            var middle = (now[quads[at]] + now[quads[at + 1]] + now[quads[at + 2]] + now[quads[at + 3]]) / 4;
            var normal = (normals[quads[at]] + normals[quads[at + 1]] + normals[quads[at + 2]] + normals[quads[at + 3]]).Normalized();
            var choice = 0;
            var best = float.NegativeInfinity;
            for (var view = 0; view < views.Count; view++)
            {
                var score = normal.Dot(toward[view]) - view * .02f;
                if (!nearest[view].TryGetValue(Bin(Pixel(views[view], middle)), out var front) || middle.Dot(toward[view]) < front - slack) score -= 1.2f;
                if (score > best) (best, choice) = (score, view);
            }
            int Corner(int number)
            {
                if (used.TryGetValue((number, choice), out var known)) return known;
                var view = views[choice];
                var spot = Pixel(view, now[number]).Clamp(new Vector2(.5f, .5f), new Vector2(view.Width - .5f, view.Height - .5f)) / new Vector2(view.Width, view.Height);
                used.Add((number, choice), known = places.Count);
                places.Add(now[number]);
                lit.Add(normals[number]);
                picture.Add(view.Sheet.Position + spot * view.Sheet.Size);
                return known;
            }
            int a = Corner(quads[at]), b = Corner(quads[at + 1]), c = Corner(quads[at + 2]), d = Corner(quads[at + 3]);
            order.AddRange([a, b, c, a, c, d]);
        }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = places.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = lit.ToArray();
        arrays[(int)Mesh.ArrayType.TexUV] = picture.ToArray();
        arrays[(int)Mesh.ArrayType.Index] = order.ToArray();
        mesh.AddTriangles(arrays);
        mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
        return true;
    }
}
