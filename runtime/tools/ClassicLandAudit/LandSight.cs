using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>Find a clear view of a measured point, without moving or hiding any part of the scene.</summary>
internal sealed class LandSight
{
    private sealed record Surface(string Name, Aabb Bounds, Transform3D Local, Vector3[] Triangles);
    private readonly Surface[] _surfaces;

    internal LandSight(LandThing[] things, LandShapes shapes)
    {
        var surfaces = new List<Surface>();
        foreach (var thing in things)
            foreach (var p in thing.Pieces)
            {
                if (p.At.Basis.Determinant() == 0) continue;
                surfaces.Add(new(thing.Name, (p.At * p.Mesh.GetAabb()).Grow(.015f), p.At.AffineInverse(), shapes.Corners(p.Mesh)));
            }
        _surfaces = [.. surfaces];
    }

    internal (Vector3 Eye, Vector3 Aim) View(ClassicCountry country, Vector3 target, Vector3 axis, float range, bool field, bool raised, string? subject)
    {
        var radius = range * 2 + 2;
        var box = new Aabb(target - Vector3.One * radius, Vector3.One * (2 * radius));
        var near = _surfaces.Where(s => s.Bounds.Intersects(box)).ToArray();
        var sea = country.Position.Y + ClassicCountryMap.Sea;
        var low = Math.Max(country.Foot(target).Y, sea);
        var aim = target with { Y = field ? low + 1.18f : Math.Max(target.Y, low + .24f) };
        var best = float.NegativeInfinity;
        var shot = Vector3.Zero;
        foreach (var further in new[] { 1f, 1.6f, .74f })
            for (var i = 0; i <= 12; i++)
            {
                var angle = (i % 2 == 0 ? -1 : 1) * ((i + 1) / 2) * Mathf.Tau / 16;
                var away = axis.Rotated(Vector3.Up, angle);
                var from = aim + away * range * further;
                var ground = Math.Max(country.Foot(from).Y, sea);
                from.Y = raised ? Math.Max(ground, aim.Y) + range * further * .52f : ground + 1.65f;
                // Keep both directions distinct and preserve the first angle whenever clear.
                var score = -Math.Abs(angle) * .32f - Math.Abs(further - 1) - Math.Abs(from.Y - aim.Y) / range * .16f;
                if (score <= best) continue;
                bool Clear(Vector3 to)
                {
                    var along = to - from;
                    var length = along.Length();
                    var stops = field ? .81f : .987f;
                    var end = from + along * stops;
                    var corridor = new Aabb(from, Vector3.Zero).Expand(end).Grow(.01f);
                    foreach (var obstacle in near)
                    {
                        if (!corridor.Intersects(obstacle.Bounds)) continue;
                        var tip = obstacle.Name == subject ? from + along * .15f : end;
                        if (LandWalls.Obscured(obstacle.Local * from, obstacle.Local * tip, obstacle.Triangles)) return false;
                    }
                    var steps = Math.Max(1, Mathf.CeilToInt(length * 2));
                    for (var n = 1; n <= steps; n++)
                    {
                        var at = from.Lerp(end, (float)n / steps);
                        if (country.Foot(at).Y > at.Y - .07f) return false;
                    }
                    return true;
                }
                if (!Clear(aim)) score -= 8;
                if (score <= best) continue;
                var right = away.Cross(Vector3.Up) * (field ? 1.35f : Math.Min(.32f, range * .05f));
                if (!Clear(aim + right)) score -= 2;
                if (!Clear(aim - right)) score -= 2;
                if (score <= best) continue;
                best = score;
                shot = from;
            }
        if (!float.IsFinite(best)) throw new InvalidDataException("No finite view of a survey point.");
        return (shot, aim);
    }
}
