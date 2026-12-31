using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// One roof for one building: the outline of all its tiles together, with straight edges, a real thickness and a lining underneath.
/// Canvas and hides are stretched over the poles, higher in the middle, and hang down a little at the rim. Holes stay holes.
/// </summary>
internal static partial class ClassicRoofSurface
{
    internal const float Thickness = .18f;
    private const int Fine = 24, Paint = 48;

    /// <summary>
    /// A mesh around the building's own first tile, or nothing when none of it is drawn. The drawn edge stands wherever the picture
    /// was cut; the walls that carry it say where it really ends and how high it lies, and what is open above a low one is closed.
    /// </summary>
    internal static (ArrayMesh Mesh, Vector3 At, int Carried)? Build(IReadOnlyList<int> squares, IReadOnlyList<(Vector2 From, Vector2 To, float Height)> walls, float usual, Func<int, string> path, ClassicArtCache art, ClassicFinishes finishes, StandardMaterial3D lining, float radius, ClassicCanvasCover cover)
    {
        int left = squares.Min(index => index % 100), right = squares.Max(index => index % 100), top = squares.Min(index => index / 100), bottom = squares.Max(index => index / 100), wide = right - left + 1, deep = bottom - top + 1;
        // A cell more on every side, so that every edge is an edge.
        var filled = new bool[(wide + 2) * Fine, (deep + 2) * Fine];
        var paint = new Color[wide * Paint, deep * Paint];
        foreach (var kind in squares.GroupBy(path))
        {
            using var shape = art.FloorImage(kind.Key, Fine, false, false);
            using var colors = art.FloorImage(kind.Key, Paint, false, false);
            if (finishes.Of(kind.Key)?.Canvas != true) Plain(colors);
            foreach (var index in kind)
            {
                int column = index % 100 - left, row = index / 100 - top;
                // Black cover was only ever dots of black. The roof it stands for has no holes.
                if (finishes.Of(kind.Key)?.Whole == true)
                {
                    for (var x = 0; x < Fine; x++) for (var y = 0; y < Fine; y++) filled[(column + 1) * Fine + x, (row + 1) * Fine + y] = true;
                    for (var x = 0; x < Paint; x++) for (var y = 0; y < Paint; y++) paint[column * Paint + x, row * Paint + y] = new Color(.2f, .2f, .2f);
                    continue;
                }
                for (var x = 0; x < Fine; x++) for (var y = 0; y < Fine; y++) filled[(column + 1) * Fine + x, (row + 1) * Fine + y] = shape.GetPixel(Math.Clamp(x, 1, Fine - 2), Math.Clamp(y, 1, Fine - 2)).A > .5f;
                for (var x = 0; x < Paint; x++) for (var y = 0; y < Paint; y++) if (colors.GetPixel(Math.Clamp(x, 1, Paint - 2), Math.Clamp(y, 1, Paint - 2)) is { A: > .5f } color) paint[column * Paint + x, row * Paint + y] = color with { A = 1 };
            }
        }
        filled = ClassicOutline.Clean(filled);
        var stretched = finishes.Of(path(squares.GroupBy(path).MaxBy(group => group.Count())!.First()))?.Canvas == true;
        if (!stretched)
        {
            var solid = ClassicOutline.Open(filled, 5);
            int all_ = 0, left_ = 0;
            foreach (var cell in filled) if (cell) all_++;
            foreach (var cell in solid) if (cell) left_++;
            if (left_ > all_ * .55f) filled = solid;
        }
        var loops = ClassicOutline.Trace(filled, 1.35f, Fine * Fine * .05f);
        if (loops.Count == 0) return null;
        ClassicOutline.Slant(loops, Fine * .55f);
        ClassicOutline.Square(loops, 3.2f);
        var tone = Vector3.Zero;
        var count = 0;
        foreach (var color in paint) if (color.A != 0)
        {
            tone += new Vector3(color.R, color.G, color.B);
            count++;
        }
        tone /= Math.Max(1, count);
        // Soot and shadow are drawn black along the rims; the roof goes on there all the same.
        if (!stretched)
            for (var x = 0; x < paint.GetLength(0); x++)
                for (var y = 0; y < paint.GetLength(1); y++)
                    if (paint[x, y] is { A: not 0 } was && (was.R + was.G + was.B) / Math.Max(.01f, tone.X + tone.Y + tone.Z) is < .5f and var share) paint[x, y] = was.Lerp(new Color(tone.X * .62f, tone.Y * .62f, tone.Z * .62f), 1 - share * 1.6f) with { A = 1 };
        ClassicOutline.Spread(paint);
        using var sheet = Image.CreateEmpty(wide * Paint, deep * Paint, false, Image.Format.Rgba8);
        var finish = finishes.Of(path(squares.GroupBy(path).MaxBy(group => group.Count())!.First()));
        var vault = finish?.Vault is { } shape_ && wide >= shape_.Columns[1] && deep >= shape_.Rows[1] ? shape_ : null;
        var plaster = finish?.Plaster == true;
        for (var x = 0; x < wide * Paint; x++) for (var y = 0; y < deep * Paint; y++) sheet.SetPixel(x, y, finish?.Tone is { } flat ? new Color(flat[0], flat[1], flat[2], paint[x, y].A) : vault is null ? Calm(paint[x, y]) : paint[x, y]);
        // The same few pictures side by side make a chequered roof: their blotches stay, as a hint.
        Color Calm(Color one) => finish is null || one.A == 0 ? one : new Color(tone.X, tone.Y, tone.Z, one.A).Lerp(one, .2f) with { A = one.A };
        // The picture gives the colours and the patches; its grain is only a pattern of dots.
        sheet.GenerateMipmaps();
        if (vault is null) sheet.Resize(Math.Max(1, wide * Paint / 6), Math.Max(1, deep * Paint / 6), Image.Interpolation.Trilinear);
        sheet.GenerateMipmaps();
        var canvas = finish?.Canvas == true;
        var across = 2 * Fo1HexMath.ColumnSpacingMeters / Fine;
        const float along = 2f / Fine;
        var metres = loops.Select(loop => loop.Select(point => new Vector2((point.X - Fine) * across, (point.Y - Fine) * along)).ToArray()).ToList();
        var origin = Fo1HexMath.FloorPatchCenter(top * 100 + left) + new Vector3(Fo1HexMath.ColumnSpacingMeters, 0, -1);
        var carried = Rest(metres, [.. walls.Where(wall => wall.Height is > 1.5f and < 4.2f).Select(wall => (new Vector2(origin.X - wall.From.X, wall.From.Y - origin.Z), new Vector2(origin.X - wall.To.X, wall.To.Y - origin.Z), wall.Height))], !canvas, plaster ? -ClassicMudBrickWall.RoofWithin : .15f);
        if (plaster) Square(metres);
        var all = carried.Sum(row => row.Length);
        var level = usual;
        if (all >= 4)
        {
            var passed = 0f;
            foreach (var row in carried.OrderBy(row => row.Height))
            {
                level = row.Height;
                if ((passed += row.Length) >= all * .6f) break;
            }
            level = Math.Clamp(level - (plaster ? Thickness + ClassicMudBrickWall.RoofBelow : .03f), 1.95f, 3.6f);
        }
        if (vault is not null) return (Barrel(vault, wide, deep, sheet, tone, finish, finishes, lining, radius), origin + Vector3.Up * level, carried.Count);
        var rims = metres.SelectMany(loop => loop.Select((from, at) => (From: from, To: loop[(at + 1) % loop.Length]))).ToArray();
        float Rise(Vector2 at)
        {
            if (!canvas) return 0;
            var near = rims.Min(rim => Geometry2D.GetClosestPointToSegment(at, rim.From, rim.To).DistanceTo(at));
            var share = Math.Min(near / 3.1f, 1);
            return -.16f + 1.05f * (1 - (1 - share) * (1 - share)) - .05f * MathF.Abs(MathF.Sin(at.X * 1.9f)) * share + .03f * MathF.Sin(at.Y * 2.7f + at.X);
        }
        Vector3 At(float x, float y, float lift) => new(-x, lift, y);
        var thick = canvas ? .035f : Thickness;
        Vector2 Spot(float x, float y) => new(Math.Clamp(x / (wide * across * Fine), .002f, .998f), Math.Clamp(y / (deep * along * Fine), .002f, .998f));
        var above = new Faces();
        var below = new Faces();
        var edge = new Faces();
        var step = canvas ? .42f : float.PositiveInfinity;
        foreach (var (from, to, high, low) in ClassicOutline.Pieces(metres, step))
        {
            var parts = canvas ? Math.Max(1, (int)MathF.Ceiling(Math.Max(low.X - high.X, low.Y - high.Y) / step)) : 1;
            for (var part = 0; part < parts; part++)
            {
                Vector2 a = new(from, Mathf.Lerp(high.X, low.X, part / (float)parts)), b = new(to, Mathf.Lerp(high.Y, low.Y, part / (float)parts)), c = new(to, Mathf.Lerp(high.Y, low.Y, (part + 1f) / parts)), d = new(from, Mathf.Lerp(high.X, low.X, (part + 1f) / parts));
                Vector3 p = At(a.X, a.Y, Rise(a)), q = At(b.X, b.Y, Rise(b)), r = At(c.X, c.Y, Rise(c)), s = At(d.X, d.Y, Rise(d));
                var up = canvas ? (r - p).Cross(q - s).Normalized() : Vector3.Up;
                if (up.Y < 0) up = -up;
                if (!up.IsFinite() || up == Vector3.Zero) up = Vector3.Up;
                var over = Vector3.Up * thick;
                if (!plaster) above.Quad(p + over, q + over, r + over, s + over, up, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(c.X, c.Y), Spot(d.X, d.Y));
                if (canvas)
                {
                    var start = origin + Vector3.Up * level;
                    cover.Add(start + p, start + q, start + r);
                    cover.Add(start + p, start + r, start + s);
                }
                below.Quad(p, q, r, s, -up, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(c.X, c.Y), Spot(d.X, d.Y));
            }
        }
        foreach (var (from, to) in rims)
        {
            var parts = canvas ? Math.Max(1, (int)MathF.Ceiling(from.DistanceTo(to) / step)) : 1;
            for (var part = 0; part < parts; part++)
            {
                Vector2 a = from.Lerp(to, part / (float)parts), b = from.Lerp(to, (part + 1f) / parts);
                if (a.DistanceTo(b) < .002f) continue;
                var way = (b - a).Normalized();
                var outward = new Vector3(-way.Y, 0, -way.X);
                // A plain roof ends in a board; canvas in a hem that hangs unevenly.
                float drop = canvas ? .09f + .07f * MathF.Abs(MathF.Sin(a.X * 3.1f + a.Y * 2.3f)) : .05f, next = canvas ? .09f + .07f * MathF.Abs(MathF.Sin(b.X * 3.1f + b.Y * 2.3f)) : .05f;
                Vector3 p = At(a.X, a.Y, Rise(a)), q = At(b.X, b.Y, Rise(b));
                edge.Quad(p + Vector3.Up * thick, q + Vector3.Up * thick, q - Vector3.Up * next, p - Vector3.Up * drop, outward, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(b.X, b.Y), Spot(a.X, a.Y));
                edge.Quad(p + Vector3.Up * thick - outward * .03f, q + Vector3.Up * thick - outward * .03f, q - Vector3.Up * next - outward * .03f, p - Vector3.Up * drop - outward * .03f, -outward, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(b.X, b.Y), Spot(a.X, a.Y));
            }
        }
        var number = 0;
        // A low wall under a higher roof: boards close what is left between them.
        if (!canvas)
            foreach (var (from, to, height, length) in Joined(carried))
            {
                // Boards that run on over one another stand a hair apart.
                if (height > level - .03f || length < .1f) continue;
                var side = (to - from).Normalized().Orthogonal() * (.075f + .0023f * (number++ % 7));
                Vector2[] round = [from + side, to + side, to - side, from - side];
                var middle = (from + to) / 2;
                var low = height - level - .03f;
                for (var at = 0; at < 4; at++)
                {
                    Vector2 one = round[at], two = round[(at + 1) % 4];
                    var off = ((one + two) / 2 - middle).Normalized();
                    edge.Quad(At(one.X, one.Y, .01f), At(two.X, two.Y, .01f), At(two.X, two.Y, low), At(one.X, one.Y, low), new(-off.X, 0, off.Y), Spot(one.X, one.Y), Spot(two.X, two.Y), Spot(two.X, two.Y), Spot(one.X, one.Y));
                }
            }
        // A flat roof has a low wall round it.
        if (finish?.Parapet is > 0 and var rim)
            foreach (var (from, to) in rims)
            {
                var length = from.DistanceTo(to);
                if (length < .3f) continue;
                var way = (to - from) / length;
                var out2 = new Vector2(way.Y, -way.X);
                if (Inside(from.Lerp(to, .5f) + out2 * .1f)) out2 = -out2;
                void Block(Vector2 a, Vector2 b, float outer, float inner, float low, float high)
                {
                    var hair = .0019f * (number++ % 6);
                    high += hair;
                    outer += hair;
                    Vector2 p = a + out2 * outer, q = b + out2 * outer, r = b - out2 * inner, s = a - out2 * inner;
                    Vector2[] round = [p, q, r, s];
                    edge.Quad(At(p.X, p.Y, high), At(q.X, q.Y, high), At(r.X, r.Y, high), At(s.X, s.Y, high), Vector3.Up, Spot(p.X, p.Y), Spot(q.X, q.Y), Spot(r.X, r.Y), Spot(s.X, s.Y));
                    edge.Quad(At(p.X, p.Y, low), At(q.X, q.Y, low), At(r.X, r.Y, low), At(s.X, s.Y, low), Vector3.Down, Spot(p.X, p.Y), Spot(q.X, q.Y), Spot(r.X, r.Y), Spot(s.X, s.Y));
                    for (var side = 0; side < 4; side++)
                    {
                        Vector2 one = round[side], two = round[(side + 1) % 4];
                        var middle = (p + q + r + s) / 4;
                        var off = (one + two) / 2 - middle;
                        var line = (two - one).Normalized();
                        var face = new Vector2(line.Y, -line.X);
                        if (face.Dot(off) < 0) face = -face;
                        edge.Quad(At(one.X, one.Y, high), At(two.X, two.Y, high), At(two.X, two.Y, low), At(one.X, one.Y, low), new(-face.X, 0, face.Y), Spot(one.X, one.Y), Spot(two.X, two.Y), Spot(two.X, two.Y), Spot(one.X, one.Y));
                    }
                }
                Block(from - way * .06f, to + way * .06f, .06f, .24f, -.06f, thick + rim);
            }
        bool Inside(Vector2 at)
        {
            var crossed = false;
            foreach (var (from, to) in rims) if (from.Y > at.Y != to.Y > at.Y && at.X < (to.X - from.X) * (at.Y - from.Y) / (to.Y - from.Y) + from.X) crossed = !crossed;
            return crossed;
        }
        var roofing = ClassicWallCutaway.From(NativeHold.Keep(new StandardMaterial3D { AlbedoTexture = NativeHold.Keep(ImageTexture.CreateFromImage(sheet)), Roughness = .9f }), radius, true);
        finishes.Apply(roofing, finish);
        Material lined = canvas ? roofing : ClassicWallCutaway.From(lining, radius);
        var board = ClassicWallCutaway.From(NativeHold.Keep(new StandardMaterial3D { AlbedoColor = finish?.Rim is { } wall_ ? new Color(wall_[0], wall_[1], wall_[2]) : new Color(tone.X, tone.Y, tone.Z).Darkened(.18f), Roughness = .94f }), radius);
        finishes.Apply(board, finish);
        var mesh = NativeHold.Keep(new ArrayMesh());
        if (plaster) Plastered(metres, rims, new(origin.X, origin.Z)).Close(mesh, ClassicTownSurface.Wear(ClassicWallCutaway.From(NativeHold.Keep(new StandardMaterial3D()), radius)));
        else above.Close(mesh, roofing);
        below.Close(mesh, lined);
        edge.Close(mesh, canvas ? roofing : board);
        return (mesh, origin + Vector3.Up * level, carried.Count);
    }

    // The tiles leave out the corner of a house; its walls do not. Where a short slant joins two edges, they run on to where they meet.
    private static void Square(List<Vector2[]> loops)
    {
        const float straight = .03f, slant = 1.8f;
        for (var number = 0; number < loops.Count; number++)
        {
            var loop = loops[number];
            for (var index = 0; index < loop.Length; index++)
            {
                int next = (index + 1) % loop.Length, before = (index + loop.Length - 1) % loop.Length, after = (index + 2) % loop.Length;
                Vector2 a = loop[index], b = loop[next];
                if (a.DistanceTo(b) > slant || Math.Abs(a.X - b.X) < straight || Math.Abs(a.Y - b.Y) < straight) continue;
                if (Math.Abs(loop[before].X - a.X) < straight && Math.Abs(loop[after].Y - b.Y) < straight) loop[index] = loop[next] = new(a.X, b.Y);
                else if (Math.Abs(loop[before].Y - a.Y) < straight && Math.Abs(loop[after].X - b.X) < straight) loop[index] = loop[next] = new(b.X, a.Y);
            }
            loops[number] = [.. loop.Where((point, index) => point != loop[(index + 1) % loop.Length])];
        }
    }

    // Mud smoothed by hand: a little higher in the middle, so that the rain runs off, and nowhere quite even.
    private static ClassicTownMesh Plastered(List<Vector2[]> metres, (Vector2 From, Vector2 To)[] rims, Vector2 origin)
    {
        const float step = .8f;
        float High(Vector2 at)
        {
            var inward = Math.Min(rims.Min(rim => Geometry2D.GetClosestPointToSegment(at, rim.From, rim.To).DistanceTo(at)) / 2.5f, 1);
            Vector2 place = new(origin.X - at.X, origin.Y + at.Y);
            return Thickness + inward * (.05f + .022f * MathF.Sin(place.X * 1.3f + place.Y * .7f) + .014f * MathF.Sin(place.Y * 2.3f - place.X * .9f));
        }
        ClassicTownCorner Spot(Vector2 at) => new(new(-at.X, High(at), at.Y), new(origin.X - at.X, origin.Y + at.Y));
        Vector3 Up(Vector2 at)
        {
            const float hair = .1f;
            return new Vector3(High(at + new Vector2(hair, 0)) - High(at - new Vector2(hair, 0)), 2 * hair, High(at - new Vector2(0, hair)) - High(at + new Vector2(0, hair))).Normalized();
        }
        var mesh = new ClassicTownMesh();
        foreach (var (from, to, high, low) in ClassicOutline.Pieces(metres, step))
        {
            var parts = Math.Max(1, (int)MathF.Ceiling(Math.Max(low.X - high.X, low.Y - high.Y) / step));
            for (var part = 0; part < parts; part++)
            {
                Vector2 At(bool right, float share) => new(right ? to : from, right ? Mathf.Lerp(high.Y, low.Y, share) : Mathf.Lerp(high.X, low.X, share));
                Vector2 a = At(false, part / (float)parts), b = At(true, part / (float)parts), c = At(true, (part + 1f) / parts), d = At(false, (part + 1f) / parts);
                mesh.Face(Spot(a), Spot(b), Spot(c), Spot(d), Up(a), Up(b), Up(c), Up(d), new(ClassicTownStuff.Adobe, ClassicTownLie.Loose, ClassicMudBrickWall.Plaster));
            }
        }
        return mesh;
    }

    // The ribs drawn on a tile are finer than what is kept of it and would come out as broad waves. The material has its own.
    private static void Plain(Image tile)
    {
        int width = tile.GetWidth(), height = tile.GetHeight();
        var across = new Vector4[width];
        var down = new Vector4[height];
        var all = Vector4.Zero;
        for (var x = 0; x < width; x++)
            for (var y = 0; y < height; y++) if (tile.GetPixel(x, y) is { A: > .5f } color)
            {
                var one = new Vector4(color.R, color.G, color.B, 1);
                across[x] += one;
                down[y] += one;
                all += one;
            }
        if (all.W < 1) return;
        all /= all.W;
        for (var x = 0; x < width; x++)
            for (var y = 0; y < height; y++)
            {
                if (tile.GetPixel(x, y) is not { A: > .5f } color) continue;
                var off = Vector4.Zero;
                if (across[x].W > 4) off += across[x] / across[x].W - all;
                if (down[y].W > 4) off += down[y] / down[y].W - all;
                tile.SetPixel(x, y, new(Math.Clamp(color.R - off.X, 0, 1), Math.Clamp(color.G - off.Y, 0, 1), Math.Clamp(color.B - off.Z, 0, 1), color.A));
            }
    }

    // Moves every straight edge out to the wall that runs along it, and tells which walls carry the roof.
    // Two walls that all but meet do meet: each is carried on to the line of the one across it, so no daylight comes in at the corner.
    private static IEnumerable<(Vector2 From, Vector2 To, float Height, float Length)> Joined(List<(Vector2 From, Vector2 To, float Height, float Length)> walls)
    {
        const float reach = 1.3f;
        foreach (var wall in walls)
        {
            var way = (wall.To - wall.From).Normalized();
            if (wall.Length < .1f)
            {
                yield return wall;
                continue;
            }
            float Further(Vector2 end, Vector2 on)
            {
                var most = 0f;
                foreach (var other in walls)
                {
                    var across = (other.To - other.From).Normalized();
                    if (other.Length < .1f || Math.Abs(across.Dot(on)) > .3f) continue;
                    var gap = (other.From - end).Dot(on);
                    if (gap <= 0 || gap > reach) continue;
                    // Only where the other one really comes that near.
                    var along = (end + on * gap - other.From).Dot(across);
                    if (along < -reach || along > other.Length + reach) continue;
                    most = Math.Max(most, gap + .07f);
                }
                return most;
            }
            var from = wall.From - way * Further(wall.From, -way);
            var to = wall.To + way * Further(wall.To, way);
            yield return (from, to, wall.Height, from.DistanceTo(to));
        }
    }

    private static List<(Vector2 From, Vector2 To, float Height, float Length)> Rest(List<Vector2[]> loops, (Vector2 From, Vector2 To, float Height)[] walls, bool move, float beyond)
    {
        var carried = new List<(Vector2, Vector2, float, float)>();
        var before = loops.Select(loop => loop.ToArray()).ToArray();
        bool Inside(Vector2 at)
        {
            var crossed = false;
            foreach (var loop in before) for (var index = 0; index < loop.Length; index++)
            {
                Vector2 from = loop[index], to = loop[(index + 1) % loop.Length];
                if (from.Y > at.Y != to.Y > at.Y && at.X < (to.X - from.X) * (at.Y - from.Y) / (to.Y - from.Y) + from.X) crossed = !crossed;
            }
            return crossed;
        }
        for (var number = 0; number < loops.Count; number++)
            for (var index = 0; index < loops[number].Length; index++)
            {
                var next = (index + 1) % loops[number].Length;
                Vector2 a = before[number][index], b = before[number][next];
                var length = a.DistanceTo(b);
                if (length < .6f) continue;
                var level = Math.Abs(a.Y - b.Y) < .03f;
                if (!level && Math.Abs(a.X - b.X) > .03f) continue;
                float Along(Vector2 at) => level ? at.X : at.Y;
                float Across(Vector2 at) => level ? at.Y : at.X;
                var outward = Inside(a.Lerp(b, .5f) + (level ? Vector2.Down : Vector2.Right) * .06f) ? -1 : 1;
                float first = Math.Min(Along(a), Along(b)), last = Math.Max(Along(a), Along(b));
                var beside = walls.Where(wall => Math.Abs(Across(wall.From) - Across(wall.To)) < .12f).Select(wall => (Wall: wall, Off: (Across(wall.From) - Across(a)) * outward, From: Math.Max(first - .5f, Math.Min(Along(wall.From), Along(wall.To))), To: Math.Min(last + .5f, Math.Max(Along(wall.From), Along(wall.To)))))
                    .Where(row => row.To - row.From > .05f && row.Off is > -1.3f and < 1.75f).ToArray();
                if (beside.Length == 0) continue;
                // The one line of wall that goes along most of the edge.
                var line = beside.Select(row => row.Off).Distinct().Select(off => (Off: off, Rows: beside.Where(row => Math.Abs(row.Off - off) < .2f).ToArray())).MaxBy(row => row.Rows.Sum(part => part.To - part.From) - length * .22f * Math.Abs(row.Off));
                var held = line.Rows.Sum(row => row.To - row.From);
                foreach (var row in line.Rows) carried.Add((level ? new(row.From, Across(row.Wall.From)) : new(Across(row.Wall.From), row.From), level ? new(row.To, Across(row.Wall.From)) : new(Across(row.Wall.From), row.To), row.Wall.Height, row.To - row.From));
                if (!move || held < length * .3f) continue;
                var by = line.Off + beyond;
                if (beyond > 0 && by is < 0 and > -.45f) continue;
                var to = Across(a) + outward * by;
                if (level) loops[number][index].Y = loops[number][next].Y = to; else loops[number][index].X = loops[number][next].X = to;
            }
        return carried;
    }
}
