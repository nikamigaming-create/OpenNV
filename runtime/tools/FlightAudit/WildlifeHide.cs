using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>Something that grows or lies on the land and may stand in the way of a look: a round body from the ground up.</summary>
internal readonly record struct WildlifeScreen(Vector3 Middle, Vector3 Half)
{
    internal bool Holds(Vector3 point, float room)
    {
        var off = (point - Middle) / (Half + Vector3.One * room);
        return off.LengthSquared() < 1;
    }

    /// <summary>Whether it stands between an eye and something so far along a way.</summary>
    internal bool Between(Vector3 eye, Vector3 way, float length)
    {
        var along = Math.Clamp((Middle - eye).Dot(way), 0, Math.Max(0, length - .4f));
        return Holds(eye + way * along, .1f);
    }
}

/// <summary>Finds the place from which something can be watched best, as somebody does who has come to know the ground.</summary>
/// <param name="floor">How high the ground is at a spot.</param>
/// <param name="open">Whether neither ground nor walls hide a body from an eye.</param>
/// <param name="free">Whether a camera can stand there.</param>
/// <param name="sun">The way to the sun.</param>
internal sealed class WildlifeHide(Func<Vector3, float> floor, Func<Vector3, Vector3, bool> open, Func<Vector3, bool> free, Vector3 sun)
{
    private const int Ways = 24;
    private const float RoundTheLens = 1.3f;
    private static readonly float[] Heights = [1.1f, 1.8f, 2.9f];
    private static readonly float[] Raised = [1.8f, 2.9f, 4.4f, 6.5f, 9f];
    private static readonly float[] Distances = [10, 15, 22, 32];

    /// <param name="Clear">The share of the time in which nothing hides what is watched.</param>
    internal sealed record Place(Vector3 Eye, float Clear, float Good);

    /// <summary>The best place to watch from, or nothing if there is none.</summary>
    /// <param name="first">The way of the most important body, a few places in even steps of time.</param>
    /// <param name="second">The same for the next one, or once more the first.</param>
    /// <param name="screens">What grows round there.</param>
    /// <param name="room">How far off to keep: one for something as tall as a dog, more for bigger ones.</param>
    /// <param name="last">Where the camera stood before, if it was at the same animal. It should look quite different now.</param>
    /// <param name="portrait">The second path follows the head. Prefer a three-quarter view and keep both flanks in sight.</param>
    /// <param name="elevation">Preferred angle above the animal in degrees. Small animals are often below grass height.</param>
    /// <param name="standingLevel">Lowest useful camera footing when the subject is above the terrain on a bridge or pier.</param>
    internal Place? Find(Vector3[] first, Vector3[] second, float seconds, WildlifeScreen[] screens, float room, Vector3? last = null, bool portrait = false, float elevation = 0, float? standingLevel = null)
    {
        var middle = first.Aggregate(Vector3.Zero, (sum, at) => sum + at) / first.Length;
        var spread = first.Max(at => at.DistanceTo(middle));
        var near = screens.Where(screen => screen.Middle.DistanceTo(middle) < spread + 70).ToArray();
        Place? best = null;
        foreach (var distance in Distances)
            for (var way = 0; way < Ways; way++)
            {
                var angle = way * MathF.Tau / Ways;
                var foot = middle + new Vector3(MathF.Sin(angle), 0, MathF.Cos(angle)) * (distance * room + spread * .7f);
                foot.Y = Math.Max(floor(foot), standingLevel ?? float.NegativeInfinity);
                foreach (var height in elevation > 0 ? Raised : Heights)
                {
                    var eye = foot + Vector3.Up * height;
                    if (first.Min(at => at.DistanceTo(eye)) < distance * room * .45f) continue;
                    var angleAbove = Mathf.RadToDeg(Mathf.Asin(Mathf.Clamp((eye - middle).Normalized().Y, -1, 1)));
                    var angleCost = elevation > 0 ? .105f * Math.Abs(angleAbove - elevation) : height * .25f;
                    var most = 10 + Light(eye, middle) - Hurry(eye, first, seconds) - angleCost - distance * .02f - Alike(eye, middle, last);
                    if (portrait)
                    {
                        var direction = ((eye - middle) with { Y = 0 }).Normalized();
                        var alignment = first.Zip(second, (body, head) => direction.Dot((head - body).Normalized())).Average();
                        if (alignment < .42f) continue;
                        most -= 6 * Math.Abs(alignment - .876f);
                    }
                    if (best is not null && most <= best.Good) continue;
                    if (near.Any(screen => screen.Holds(eye, RoundTheLens))) continue;
                    var clear = Seen(eye, first, near) * .75f + Seen(eye, second, near) * .25f;
                    if (portrait)
                    {
                        var flank = (eye - middle).Cross(Vector3.Up).Normalized() * (room * .28f);
                        var lower = Vector3.Down * (room * .16f);
                        clear = Math.Min(clear, second.Average(at =>
                            Sees(eye, at + lower - flank, near) && Sees(eye, at + lower + flank, near) ? 1f : 0f));
                    }
                    var good = most - 10 + clear * 10;
                    if (best is not null && good <= best.Good || !free(eye)) continue;
                    best = new(eye, clear, good);
                }
            }
        return best;
    }

    private float Seen(Vector3 eye, Vector3[] path, WildlifeScreen[] near) => path.Average(at => Sees(eye, at, near) ? 1f : 0);

    /// <summary>Whether nothing hides a body from an eye.</summary>
    internal bool Sees(Vector3 eye, Vector3 body, WildlifeScreen[] near)
    {
        var way = body - eye;
        var length = way.Length();
        return !near.Any(screen => screen.Between(eye, way / length, length)) && open(eye, body);
    }

    // The sun from the side models a body; from behind the camera it is flat, and against it the animal is a black shape.
    private float Light(Vector3 eye, Vector3 at)
    {
        var from = new Vector2(eye.X - at.X, eye.Z - at.Z);
        var angle = Math.Abs(Mathf.RadToDeg(from.AngleTo(new(sun.X, sun.Z))));
        return angle < 35 ? .6f : angle < 105 ? 1.4f : angle < 135 ? .7f : 0;
    }

    // Nobody can follow what rushes past the lens.
    private static float Hurry(Vector3 eye, Vector3[] path, float seconds)
    {
        var most = 0f;
        for (var at = 1; at < path.Length; at++) most = Math.Max(most, (path[at] - eye).AngleTo(path[at - 1] - eye));
        var degrees = Mathf.RadToDeg(most) / (seconds / Math.Max(1, path.Length - 1));
        return Math.Max(0, degrees - 14) * .12f;
    }

    // Two shots of the same animal from nearly the same side look like a mistake.
    private static float Alike(Vector3 eye, Vector3 at, Vector3? last)
    {
        if (last is not { } before) return 0;
        var angle = Mathf.RadToDeg(((eye - at) with { Y = 0 }).AngleTo((before - at) with { Y = 0 }));
        return angle < 35 ? 3 : angle > 150 ? 1.5f : 0;
    }
}
