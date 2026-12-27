using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// The country and town floors are clipped in the material. Read the actual
/// atlas and material offsets after the uncut height test. Rescan the aperture
/// against its own rock, bed, talus and suspended walking surface.
/// </summary>
internal sealed partial class LandGround
{
    internal sealed record CutReport(string Place, int Rays, int Discarded, int Missed, int Extra, int Bottomless, float Depth,
        int BridgeRays, int Supported, float LongestBreak, float MaxDeviation, bool Registered);

    internal List<CutReport> Cutaways(ClassicCountry country, LandTowns towns, Transform3D toSquare, LandShapes shapes, List<LandFinding> findings, List<LandFinding> checks)
    {
        var results = new List<CutReport>();
        var live = towns.Whole.Where(pair => pair.Value.Gorge is not null).ToArray();
        if (live.Length == 0) return results;
        var ground = country.Land.Ground;
        int count = ground.GetShaderParameter("gorge_count").AsInt32();
        var origin = ground.GetShaderParameter("country_origin").AsVector2();
        var width = ground.GetShaderParameter("gorge_width").AsSingle();
        using var banks = (ground.GetShaderParameter("banks").AsGodotObject() as Texture2D)?.GetImage();
        using var atlas = (ground.GetShaderParameter("gorge").AsGodotObject() as Texture2D)?.GetImage();
        var world = toSquare.AffineInverse();
        foreach (var (place, town) in live)
        {
            var gorge = town.Gorge!;
            var root = gorge.Landform ?? throw new InvalidDataException("No mesh for an active land cut.");
            var pieces = LandThings.Pieces(root).ToArray();
            if (!pieces.Any(p => Reaches(_metres, toSquare * p.At, p.Mesh))) continue;
            var at = toSquare * town.GlobalTransform;
            var toTown = at.AffineInverse();
            var expected = ClassicGorge.Origin + new Vector2(town.GlobalPosition.X, town.GlobalPosition.Z);
            int slot = -1;
            Vector2 start = default;
            if (banks is not null && atlas is not null && count > 0 && banks.GetWidth() == count &&
                width == ClassicGorge.MaskWidth && atlas.GetWidth() == ClassicGorge.MaskSide * count && atlas.GetHeight() == ClassicGorge.MaskSide)
            {
                for (var i = 0; i < count; i++)
                {
                    var bank = banks.GetPixel(i, 0);
                    var actual = origin + new Vector2(bank.R, bank.G);
                    if (actual.DistanceSquaredTo(expected) > .0001f) continue;
                    slot = i;
                    start = actual;
                    break;
                }
            }

            int rays = 0, discarded = 0, missed = 0, extra = 0;
            var cut = new List<int>();
            var clip = new Aabb(new(ClassicGorge.Origin.X, 0, ClassicGorge.Origin.Y), new(ClassicGorge.MaskWidth, 0, ClassicGorge.MaskWidth));
            var bounds = at * clip;
            for (var r = Ray(bounds.Position.Z, _rows); r <= Ray(bounds.End.Z, _rows); r++)
                for (var c = Ray(bounds.Position.X, _columns); c <= Ray(bounds.End.X, _columns); c++)
                {
                    var p = new Vector3(Spot(c), 0, Spot(r));
                    var local = toTown * p;
                    var here = world * p;
                    var uv = (new Vector2(here.X, here.Z) - start) / width;
                    var open = slot >= 0 && Sample(atlas!, slot, uv);
                    var inside = gorge.Inside(local);
                    bool inner = p.X >= 0 && p.Z >= 0 && p.X < _metres.X && p.Z < _metres.Y;
                    if (inner)
                    {
                        rays++;
                        if (inside > .25f && !open) missed++;
                        if (inside < -.25f && open) extra++;
                    }
                    if (!open) continue;
                    var ray = r * _columns + c;
                    _heights[ray] = float.NaN;
                    if (inner)
                    {
                        discarded++;
                        cut.Add(ray);
                    }
                }

            Add(toSquare, pieces, shapes);
            var depth = cut.Where(i => float.IsFinite(_heights[i])).Select(i => at.Origin.Y - _heights[i]).DefaultIfEmpty(0).Max();
            int empty = cut.Count(i => !float.IsFinite(_heights[i]));
            var deck = gorge.Span is { } bridge ? LandThings.Pieces(bridge).ToArray() : [];
            var (tests, supported, gap, error) = TraceDeck(gorge, town.GlobalTransform.AffineInverse(), deck, shapes);
            var centre = gorge.Bridge.HasArea() ? gorge.Bridge.GetCenter() : ClassicGorge.Origin + Vector2.One * ClassicGorge.MaskWidth / 2;
            var aim = at * new Vector3(centre.X, 0, centre.Y);
            var size = new Vector3(gorge.Bridge.Size.X, 0, gorge.Bridge.Size.Y);
            var axis = at.Basis * Vector3.Back;
            if (new Rect2(Vector2.Zero, _metres).HasPoint(new(aim.X, aim.Z)))
                checks.Add(new LandFinding("deck", place.Name, root.Name, "bridge", aim, size, gap) { ViewAxis = axis });
            void Flag(string kind, float amount)
            {
                findings.Add(new LandFinding(kind, place.Name, root.Name, "", aim, size, amount) { ViewAxis = axis });
            }
            if (slot < 0 || missed + extra > 0) Flag("cut-registration", (missed + extra) * Step);
            if (empty > 0) Flag("missing-bed", MathF.Sqrt(empty) * Step);
            if (tests > 0 && (gap > .16f || error > .15f)) Flag("bridge-support", Math.Max(gap, error));
            results.Add(new(place.Name, rays, discarded, missed, extra, empty, depth, tests, supported, gap, error, slot >= 0));
        }
        return results;
    }

    private static bool Sample(Image image, int slot, Vector2 uv)
    {
        if (uv.X < 0 || uv.Y < 0 || uv.X >= 1 || uv.Y >= 1) return false;
        const int side = ClassicGorge.MaskSide;
        var p = uv.Clamp(Vector2.One * .0005f, Vector2.One * .9995f) * side - Vector2.One * .5f;
        var x = Mathf.FloorToInt(p.X) + slot * side;
        var y = Mathf.FloorToInt(p.Y);
        float t = p.X - Mathf.Floor(p.X);
        float a = Mathf.Lerp(image.GetPixel(x, y).R, image.GetPixel(x + 1, y).R, t);
        float b = Mathf.Lerp(image.GetPixel(x, y + 1).R, image.GetPixel(x + 1, y + 1).R, t);
        return Mathf.Lerp(a, b, p.Y - y) > .5f;
    }

    // Follow the centre and both sides of a player's footprint at 4 cm
    // intervals. Intersect each rendered triangle only with the lanes and
    // stations in its bounds. Gaps between boards remain visible in the data.
    private static (int Tests, int Hit, float Gap, float Error) TraceDeck(ClassicGorge gorge, Transform3D inverse, LandPiece[] parts, LandShapes shapes)
    {
        var area = gorge.Bridge;
        if (!area.HasArea()) return default;
        const int lanes = 3;
        int count = Mathf.CeilToInt(area.Size.Y / .04f);
        float stride = area.Size.Y / count;
        var errors = new float[count * lanes];
        Array.Fill(errors, float.PositiveInfinity);
        float X(int lane) => area.GetCenter().X + (lane - 1) * Math.Min(.29f, area.Size.X * .32f);
        float Z(int i) => area.Position.Y + (i + .5f) * stride;
        int Row(float z) => Math.Clamp(Mathf.FloorToInt((z - area.Position.Y) / stride), 0, count - 1);
        foreach (var part in parts)
        {
            var corners = shapes.Corners(part.Mesh);
            var at = inverse * part.At;
            for (int i = 0; i + 2 < corners.Length; i += 3)
            {
                var a = at * corners[i];
                var b = at * corners[i + 1];
                var c = at * corners[i + 2];
                var u = b - a;
                var v = c - a;
                float det = u.X * v.Z - u.Z * v.X;
                if (Math.Abs(det) < 1e-8f) continue;
                int low = Row(Math.Min(a.Z, Math.Min(b.Z, c.Z))), high = Row(Math.Max(a.Z, Math.Max(b.Z, c.Z)));
                for (var lane = 0; lane < lanes; lane++)
                {
                    var x = X(lane);
                    if (x < Math.Min(a.X, Math.Min(b.X, c.X)) || x > Math.Max(a.X, Math.Max(b.X, c.X))) continue;
                    for (var j = low; j <= high; j++)
                    {
                        var z = Z(j);
                        float s = ((x - a.X) * v.Z - (z - a.Z) * v.X) / det;
                        float t = (u.X * (z - a.Z) - u.Z * (x - a.X)) / det;
                        if (s < -.0001f || t < -.0001f || s + t > 1.0001f) continue;
                        float y = a.Y + u.Y * s + v.Y * t;
                        var index = lane * count + j;
                        errors[index] = Math.Min(errors[index], Math.Abs(y + gorge.Sag(new(x, 0, z))));
                    }
                }
            }
        }
        int hit = 0, longest = 0;
        float peak = 0;
        for (var lane = 0; lane < lanes; lane++)
        {
            int run = 0;
            for (var i = 0; i < count; i++)
            {
                float error = errors[lane * count + i];
                if (float.IsFinite(error))
                {
                    hit++;
                    peak = Math.Max(error, peak);
                    run = 0;
                }
                else longest = Math.Max(longest, ++run);
            }
        }
        return (errors.Length, hit, longest * stride, peak);
    }
}
