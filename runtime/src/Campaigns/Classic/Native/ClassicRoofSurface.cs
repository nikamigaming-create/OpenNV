using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// One roof for one building: the outline of all its tiles together, with straight edges, a real thickness and a lining underneath.
/// Canvas and hides are stretched over the poles, higher in the middle, and hang down a little at the rim. Holes stay holes.
/// </summary>
internal static class ClassicRoofSurface
{
    internal const float Thickness = .18f;
    private const int Fine = 24, Paint = 48;

    /// <summary>A mesh around the building's own first tile, or nothing when none of it is drawn.</summary>
    internal static (ArrayMesh Mesh, Vector3 At)? Build(IReadOnlyList<int> squares, Func<int, string> path, ClassicArtCache art, ClassicFinishes finishes, StandardMaterial3D lining, float radius)
    {
        int left = squares.Min(index => index % 100), right = squares.Max(index => index % 100), top = squares.Min(index => index / 100), bottom = squares.Max(index => index / 100), wide = right - left + 1, deep = bottom - top + 1;
        // A cell more on every side, so that every edge is an edge.
        var filled = new bool[(wide + 2) * Fine, (deep + 2) * Fine]; var paint = new Color[wide * Paint, deep * Paint];
        foreach (var kind in squares.GroupBy(path))
        {
            using var shape = art.FloorImage(kind.Key, Fine, false, false); using var colors = art.FloorImage(kind.Key, Paint, false, false);
            foreach (var index in kind)
            {
                int column = index % 100 - left, row = index / 100 - top;
                for (var x = 0; x < Fine; x++) for (var y = 0; y < Fine; y++) filled[(column + 1) * Fine + x, (row + 1) * Fine + y] = shape.GetPixel(Math.Clamp(x, 1, Fine - 2), Math.Clamp(y, 1, Fine - 2)).A > .5f;
                for (var x = 0; x < Paint; x++) for (var y = 0; y < Paint; y++) if (colors.GetPixel(Math.Clamp(x, 1, Paint - 2), Math.Clamp(y, 1, Paint - 2)) is { A: > .5f } color) paint[column * Paint + x, row * Paint + y] = color with { A = 1 };
            }
        }
        var loops = ClassicOutline.Trace(ClassicOutline.Clean(filled), 1.35f, Fine * Fine * .05f); if (loops.Count == 0) return null;
        ClassicOutline.Square(loops, 3.2f); var tone = Vector3.Zero; var count = 0;
        foreach (var color in paint) if (color.A != 0) { tone += new Vector3(color.R, color.G, color.B); count++; }
        tone /= Math.Max(1, count); ClassicOutline.Spread(paint); using var sheet = Image.CreateEmpty(wide * Paint, deep * Paint, false, Image.Format.Rgba8);
        for (var x = 0; x < wide * Paint; x++) for (var y = 0; y < deep * Paint; y++) sheet.SetPixel(x, y, paint[x, y]);
        // The picture gives the colours and the patches; its grain is only a pattern of dots.
        sheet.GenerateMipmaps(); sheet.Resize(Math.Max(1, wide * Paint / 6), Math.Max(1, deep * Paint / 6), Image.Interpolation.Trilinear); sheet.GenerateMipmaps();
        var finish = finishes.Of(path(squares.GroupBy(path).MaxBy(group => group.Count())!.First())); var canvas = finish?.Canvas == true;
        var across = 2 * Fo1HexMath.ColumnSpacingMeters / Fine; const float along = 2f / Fine; var metres = loops.Select(loop => loop.Select(point => new Vector2((point.X - Fine) * across, (point.Y - Fine) * along)).ToArray()).ToList();
        var rims = metres.SelectMany(loop => loop.Select((from, at) => (From: from, To: loop[(at + 1) % loop.Length]))).ToArray();
        float Rise(Vector2 at)
        {
            if (!canvas) return 0; var near = rims.Min(rim => Geometry2D.GetClosestPointToSegment(at, rim.From, rim.To).DistanceTo(at)); var share = Math.Min(near / 3.1f, 1);
            return -.16f + 1.05f * (1 - (1 - share) * (1 - share)) - .05f * MathF.Abs(MathF.Sin(at.X * 1.9f)) * share + .03f * MathF.Sin(at.Y * 2.7f + at.X);
        }
        var origin = Fo1HexMath.FloorPatchCenter(top * 100 + left) + new Vector3(Fo1HexMath.ColumnSpacingMeters, 0, -1);
        Vector3 At(float x, float y, float lift) => new(-x, lift, y); var thick = canvas ? .035f : Thickness; Vector2 Spot(float x, float y) => new(Math.Clamp(x / (wide * across * Fine), .002f, .998f), Math.Clamp(y / (deep * along * Fine), .002f, .998f));
        var above = new Faces(); var below = new Faces(); var edge = new Faces(); var step = canvas ? .42f : float.PositiveInfinity;
        foreach (var (from, to, high, low) in ClassicOutline.Pieces(metres, step))
        {
            var parts = canvas ? Math.Max(1, (int)MathF.Ceiling(Math.Max(low.X - high.X, low.Y - high.Y) / step)) : 1;
            for (var part = 0; part < parts; part++)
            {
                Vector2 a = new(from, Mathf.Lerp(high.X, low.X, part / (float)parts)), b = new(to, Mathf.Lerp(high.Y, low.Y, part / (float)parts)), c = new(to, Mathf.Lerp(high.Y, low.Y, (part + 1f) / parts)), d = new(from, Mathf.Lerp(high.X, low.X, (part + 1f) / parts));
                Vector3 p = At(a.X, a.Y, Rise(a)), q = At(b.X, b.Y, Rise(b)), r = At(c.X, c.Y, Rise(c)), s = At(d.X, d.Y, Rise(d)); var up = canvas ? (r - p).Cross(q - s).Normalized() : Vector3.Up; if (up.Y < 0) up = -up; if (!up.IsFinite() || up == Vector3.Zero) up = Vector3.Up;
                var over = Vector3.Up * thick; above.Quad(p + over, q + over, r + over, s + over, up, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(c.X, c.Y), Spot(d.X, d.Y));
                below.Quad(p, q, r, s, -up, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(c.X, c.Y), Spot(d.X, d.Y));
            }
        }
        foreach (var (from, to) in rims)
        {
            var parts = canvas ? Math.Max(1, (int)MathF.Ceiling(from.DistanceTo(to) / step)) : 1;
            for (var part = 0; part < parts; part++)
            {
                Vector2 a = from.Lerp(to, part / (float)parts), b = from.Lerp(to, (part + 1f) / parts); if (a.DistanceTo(b) < .002f) continue; var way = (b - a).Normalized(); var outward = new Vector3(-way.Y, 0, -way.X);
                // A plain roof ends in a board; canvas in a hem that hangs unevenly.
                float drop = canvas ? .09f + .07f * MathF.Abs(MathF.Sin(a.X * 3.1f + a.Y * 2.3f)) : .05f, next = canvas ? .09f + .07f * MathF.Abs(MathF.Sin(b.X * 3.1f + b.Y * 2.3f)) : .05f;
                Vector3 p = At(a.X, a.Y, Rise(a)), q = At(b.X, b.Y, Rise(b)); edge.Quad(p + Vector3.Up * thick, q + Vector3.Up * thick, q - Vector3.Up * next, p - Vector3.Up * drop, outward, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(b.X, b.Y), Spot(a.X, a.Y));
                edge.Quad(p + Vector3.Up * thick - outward * .03f, q + Vector3.Up * thick - outward * .03f, q - Vector3.Up * next - outward * .03f, p - Vector3.Up * drop - outward * .03f, -outward, Spot(a.X, a.Y), Spot(b.X, b.Y), Spot(b.X, b.Y), Spot(a.X, a.Y));
            }
        }
        var roofing = ClassicWallCutaway.From(new StandardMaterial3D { AlbedoTexture = ImageTexture.CreateFromImage(sheet), Roughness = .9f }, radius, true); finishes.Apply(roofing, finish);
        Material lined = canvas ? roofing : ClassicWallCutaway.From(lining, radius);
        var board = ClassicWallCutaway.From(new StandardMaterial3D { AlbedoColor = new Color(tone.X, tone.Y, tone.Z).Darkened(.18f), Roughness = .94f }, radius); finishes.Apply(board, finish);
        var mesh = new ArrayMesh(); above.Close(mesh, roofing); below.Close(mesh, lined); edge.Close(mesh, canvas ? roofing : board); return (mesh, origin);
    }
}
