using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What the drifting bushes have to know about the land under them. All places are metres on the ground of the land.</summary>
internal interface IClassicWindyGround
{
    float HeightAt(Vector2 at);
    /// <summary>Whether nothing solid stands there for something so many metres wide.</summary>
    bool Open(Vector2 at, float girth);
    /// <summary>Whether a dry bush can lie there at all: no town, no water.</summary>
    bool Wild(Vector2 at);
}

/// <summary>One dry bush that has come loose.</summary>
internal sealed class ClassicTumbleweed(float round)
{
    /// <summary>Half as wide as it is, in metres.</summary>
    internal float Round => round;
    internal Vector3 At, Speed;
    internal Basis Turned = Basis.Identity;
    /// <summary>The axis it spins round, as long as it is fast, in radians a second.</summary>
    internal Vector3 Spin;
    /// <summary>For how many seconds more a branch or a post holds it.</summary>
    internal float Held;
    internal float Age;
}

/// <summary>
/// Dry bushes the wind drives over the open land. A gust takes them along, they roll, spring over stones, hang on whatever stands
/// in their way, shake there and come loose again. A few of them drift round whoever looks.
/// </summary>
internal sealed class ClassicTumbleweeds(IClassicWindyGround ground, int seed)
{
    internal const int Most = 9;
    /// <summary>Farther away than this nobody sees them.</summary>
    internal const float Reach = 190;
    // The way the bushes of the land bend, too.
    private static readonly Vector2 Downwind = new Vector2(.035f, .018f).Normalized();
    // Metres and seconds.
    private const float Weight = 9.8f, Breeze = 4.6f, Gust = 4.2f, HoldOfTheWind = .85f, HoldInTheAir = .5f, Springs = .46f, RollsOut = .35f;
    private const float LongestStep = 1 / 60f, SecondsBetween = 2.5f, LongThere = 60;
    private readonly Random _dice = new(seed);
    private readonly List<ClassicTumbleweed> _all = [];
    private Vector2? _eye;
    private float _clock, _next;

    internal IReadOnlyList<ClassicTumbleweed> All => _all;

    internal void Advance(float seconds, Vector2 eye)
    {
        // Whoever comes to another part of the land finds them there already.
        var fresh = _eye is not { } before || before.DistanceTo(eye) > Reach;
        _eye = eye;
        _all.RemoveAll(weed => fresh || Flat(weed.At).DistanceTo(eye) > Reach * 1.1f || !ground.Wild(Flat(weed.At)));
        if (fresh) for (var one = 0; one < Most; one++) Loosen(eye + Vector2.FromAngle(Between(0, MathF.Tau)) * Reach * MathF.Sqrt(_dice.NextSingle()));
        if (fresh) foreach (var weed in _all) weed.Age = LongThere;
        for (var left = seconds; left > 0; left -= LongestStep)
        {
            var step = Math.Min(left, LongestStep);
            _clock += step;
            foreach (var weed in _all) Drift(weed, step);
        }
        if (_all.Count >= Most || (_next -= seconds) > 0) return;
        _next = Between(.5f, 1.5f) * SecondsBetween;
        // New ones come with the wind, from as far as one can see them.
        Loosen(eye - Downwind.Rotated(Between(-1.2f, 1.2f)) * Reach);
    }

    private static Vector2 Flat(Vector3 at) => new(at.X, at.Z);
    private float Between(float least, float most) => least + _dice.NextSingle() * (most - least);

    private void Loosen(Vector2 at)
    {
        if (!ground.Wild(at) || !ground.Open(at, 1)) return;
        var weed = new ClassicTumbleweed(Between(.34f, .6f)) { Turned = Basis.FromEuler(new(Between(0, 6), Between(0, 6), Between(0, 6))) };
        weed.At = new(at.X, ground.HeightAt(at) + weed.Round, at.Y);
        weed.Speed = Wind(at) * .5f;
        _all.Add(weed);
    }

    /// <summary>How the wind blows at a spot now. Gusts run over the land one after another, with lulls between them.</summary>
    internal Vector3 Wind(Vector2 at)
    {
        var along = at.Dot(Downwind) * .035f - _clock * .42f;
        var gust = MathF.Sin(along) + .6f * MathF.Sin(along * 2.3f + 1.7f) + .35f * MathF.Sin(along * 5.1f + at.Y * .03f);
        var way = Downwind.Rotated(.3f * MathF.Sin(_clock * .11f + at.X * .008f));
        return new Vector3(way.X, 0, way.Y) * Math.Max(0, Breeze + Gust * gust);
    }

    private void Drift(ClassicTumbleweed weed, float seconds)
    {
        weed.Age += seconds;
        var at = Flat(weed.At);
        var wind = Wind(at);
        if (weed.Held > 0)
        {
            Shake(weed, wind, seconds);
            return;
        }
        var touches = weed.At.Y <= ground.HeightAt(at) + weed.Round + .02f;
        weed.Speed += (wind - weed.Speed with { Y = 0 }) * (touches ? HoldOfTheWind : HoldInTheAir) * seconds;
        weed.Speed += Vector3.Down * Weight * seconds;
        if (touches) weed.Speed -= weed.Speed with { Y = 0 } * RollsOut * seconds;
        var to = weed.At + weed.Speed * seconds;
        if (!ground.Open(Flat(to), weed.Round * .7f))
        {
            Catch(weed);
            return;
        }
        weed.At = to;
        Land(weed);
        weed.Turned = (new Basis(Axis(weed.Spin), weed.Spin.Length() * seconds) * weed.Turned).Orthonormalized();
    }

    private static Vector3 Axis(Vector3 spin) => spin.LengthSquared() > .0001f ? spin.Normalized() : Vector3.Right;

    // On the ground it rolls as far as it goes. It is no ball: every half turn a branch throws it up a little.
    private void Land(ClassicTumbleweed weed)
    {
        var at = Flat(weed.At);
        var deep = ground.HeightAt(at) + weed.Round - weed.At.Y;
        if (deep < 0) return;
        weed.At.Y += deep;
        const float beside = .5f;
        float High(Vector2 off) => ground.HeightAt(at + off);
        var up = new Vector3(High(Vector2.Left * beside) - High(Vector2.Right * beside), 2 * beside, High(Vector2.Up * beside) - High(Vector2.Down * beside)).Normalized();
        var into = weed.Speed.Dot(up);
        if (into < 0) weed.Speed -= up * into * (into < -.7f ? 1 + Springs : 1);
        weed.Spin = up.Cross(weed.Speed) / weed.Round;
        var turns = weed.Spin.Length() / MathF.PI;
        if (weed.Speed.Length() > 1.4f && _dice.NextSingle() < turns * LongestStep) weed.Speed += up * weed.Speed.Length() * Between(.12f, .42f);
    }

    private void Catch(ClassicTumbleweed weed)
    {
        // It flies back from what it hits hard, and hangs on what it only leans against.
        var hard = weed.Speed.Length() > 3 && _dice.Next(3) > 0;
        weed.Held = hard ? 0 : Between(2, 11);
        var back = weed.Speed with { Y = 0 } * -.3f;
        var side = back.Rotated(Vector3.Up, _dice.Next(2) == 0 ? 1.2f : -1.2f);
        weed.Speed = (hard ? back : side) + Vector3.Up * Between(.2f, 1.1f);
        weed.Spin *= hard ? .4f : 0;
    }

    private void Shake(ClassicTumbleweed weed, Vector3 wind, float seconds)
    {
        // Only a gust pulls it free.
        weed.Held -= seconds * wind.Length() / Breeze;
        var strain = wind.Length() / (Breeze + Gust);
        var axis = Vector3.Up.Cross(wind).Normalized();
        if (axis.IsNormalized()) weed.Turned = (new Basis(axis, MathF.Sin(weed.Age * 17) * strain * .9f * seconds) * weed.Turned).Orthonormalized();
        if (weed.Held > 0) return;
        weed.Speed = wind.Rotated(Vector3.Up, _dice.Next(2) == 0 ? 1.1f : -1.1f) * .5f + Vector3.Up * 1.2f;
    }
}
