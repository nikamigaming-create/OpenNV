using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the Military Base, seen from the catwalk between the vats: one blast at the left, one that tears the catwalk
/// apart, and a last one that brings the roof down and fills the hall with fire. After that it is only heard.
/// </summary>
internal sealed partial class ClassicVatBlastFilm(ClassicFilmSet set) : ClassicCutFilm(set, length: 21.9f, darkens: .5f)
{
    private const string Hall = "Hall";
    // The blasts, at the moments at which the film's own sound has them.
    private const float First = 3.75f, Above = 9.8f, Second = 11.45f, Third = 18.65f, Last = 19.5f;
    private const float Breaks = 11.7f, GivesWay = 13.9f, CraneFalls = 19.7f;
    private const float Weight = 9.8f, Floor = .25f, LooseEnd = 4.5f;
    private static readonly Color Fire = new("ffc27c");

    protected override ClassicShot[] Shots => Cuts;
    // The film is one shot, so its fires have to be named: they are drawn once before anybody sees them.
    internal override IEnumerable<TimeSpan> Rehearsal => [.. base.Rehearsal, TimeSpan.FromSeconds(First + .5f), TimeSpan.FromSeconds(Last + .5f)];
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Hall, new(.10f, 5.62f, 10.4f), new(.0f, 4.35f, -2), new(.05f, 5.58f, 9.7f), new(.05f, 4.3f, -2), 52),
    ];

    /// <summary>A blast: its fire, its light, and how hard it shakes the hall.</summary>
    private sealed record Blast(float At, ClassicBlastFire Ball, OmniLight3D Light, float Energy, float Strength);

    /// <summary>Something that a blast throws: from where, how fast, about what it turns, and when it lets go.</summary>
    private sealed record Thrown(Node3D Node, Transform3D Rest, Vector3 Throw, Vector3 Axis, float Spin, float At);

    /// <summary>A length of deck or railing between the two ends that hold.</summary>
    private sealed record Length(Node3D Node, Transform3D Rest, int Number);

    private readonly ClassicFilmVoice _sound = new();
    private readonly List<Blast> _blasts = [];
    private readonly List<Thrown> _thrown = [];
    private readonly List<(GpuParticles3D Cloud, float At)> _clouds = [];
    private readonly List<(Node3D Flames, OmniLight3D Light, float At, float Energy)> _fires = [];
    private Length[] _catwalk = [];
    private ClassicVatHall _hall = null!;

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _sound.Hear(sound, format);

    protected override void Build()
    {
        var scene = Place(Hall, ClassicVatHall.Air(Indoors(new Color("6a6656"), .14f)));
        scene.AddChild(_hall = new(Stage));
        var stand = _hall.Loose("stand");
        (stand.Position, stand.Rotation) = (_hall.Podium(-6.4f), new(0, .4f, 0));
        scene.AddChild(stand);
        scene.AddChild(Beam(new(1.8f, 11.5f, -3.5f), stand.Position, ClassicVatHall.Lamp, energy: 15, angle: 16, haze: 1.2f));
        _catwalk = [.. Enumerable.Range(0, 18).Select(number => _hall.Part($"walk_{number:00}")).Select((node, number) => new Length(node, node.Transform, number % 6))];
        SetBlasts(scene);
        SetFires(scene);
        LoosenRoof(scene);
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        var shock = _blasts.Where(blast => seconds > blast.At).Select(blast => blast.Strength * MathF.Exp(-(seconds - blast.At) * 1.5f)).DefaultIfEmpty(0).Max();
        _hall.Shaken = Math.Min(1, shock + .25f * _sound.Loudness(at));
        // After every blast the lamps fail for a while, and fewer of them come back.
        var failing = shock > .06f && Mathf.Sin(seconds * 47) * Mathf.Sin(seconds * 31) > -.1f;
        _hall.Power = failing ? .08f : seconds < First ? .55f : seconds < Second ? .42f : .22f;
        _hall.Advance(seconds);
        _hall.Fluid(4).Fallen(new(5.6f, 0, .6f), seconds - Second - .6f);
        // The first blast breaks the vat at the left. It never shines again.
        _hall.Live(3, 1 - Mathf.SmoothStep(First, First + .6f, seconds));
        _hall.Live(5, 1 - .7f * Mathf.SmoothStep(Second, Second + 1, seconds));
        DropCrane(seconds);
        foreach (var blast in _blasts)
        {
            blast.Ball.Show(seconds - blast.At);
            blast.Light.LightEnergy = blast.Energy * Pulse(seconds - blast.At) * Flicker(seconds * 3);
        }
        foreach (var (cloud, begins) in _clouds) if (seconds >= begins && seconds < begins + .3f && !cloud.Emitting) cloud.Restart();
        foreach (var (flames, light, begins, energy) in _fires)
        {
            var burns = Mathf.SmoothStep(begins, begins + 1.2f, seconds);
            flames.Visible = burns > 0;
            flames.Scale = Vector3.One * Math.Max(burns, .01f);
            light.LightEnergy = energy * burns * Flicker(seconds * 1.4f + begins);
        }
        foreach (var piece in _thrown) Fly(piece, seconds);
        foreach (var length in _catwalk) length.Node.Transform = Sagged(length.Number, seconds) * length.Rest;
        Shake(seconds, shock);
    }

    // The flash is there at once. What burns afterwards goes on giving light for a while.
    private static float Pulse(float since) => since < 0 ? 0 : Mathf.SmoothStep(0, .05f, since) * (.75f * MathF.Exp(-since * 3.2f) + .25f * MathF.Exp(-since * .9f));

    // Whoever holds the camera stands on that catwalk.
    private void Shake(float seconds, float shock)
    {
        var strength = .0022f + .030f * shock;
        Camera.Position += new Vector3(Mathf.Sin(seconds * 23), Mathf.Sin(seconds * 29 + 1), 0) * strength * .9f;
        Camera.RotateObjectLocal(Vector3.Right, strength * (Mathf.Sin(seconds * 31) + .6f * Mathf.Sin(seconds * 47 + 2)));
        Camera.RotateObjectLocal(Vector3.Up, strength * .8f * Mathf.Sin(seconds * 27 + 4));
        Camera.RotateObjectLocal(Vector3.Forward, strength * .9f * Mathf.Sin(seconds * 19 + 1) + .035f * Mathf.SmoothStep(GivesWay, GivesWay + 1.2f, seconds));
    }

    // The catwalk breaks in the middle. The near half hangs from the end that holds and swings; the far half tears off and falls.
    private static Transform3D Sagged(int number, float seconds)
    {
        var near = number < 3;
        var cracked = Math.Max(0, seconds - Breaks);
        var gone = Math.Max(0, seconds - GivesWay - (near ? .25f : 0));
        var settles = 1 - MathF.Exp(-gone * 2.1f) * Mathf.Cos(gone * 4.6f);
        var sinks = 1 - MathF.Exp(-cracked * 5) * Mathf.Cos(cracked * 9);
        var last = Mathf.SmoothStep(Last, Last + .9f, seconds);
        if (near)
        {
            var hinge = new Vector3(0, ClassicVatHall.Deck, LooseEnd);
            var bend = -(.035f * sinks + .15f * settles + .45f * last) * (1 + .22f * number);
            var roll = -(.02f * sinks + .26f * settles) * (.5f + .35f * number);
            return About(hinge, new Basis(Vector3.Right, bend) * new Basis(Vector3.Back, roll));
        }
        var end = new Vector3(0, ClassicVatHall.Deck, -LooseEnd);
        var tips = About(end, new Basis(Vector3.Right, .03f * sinks + .95f * Math.Min(1, gone * gone * 1.3f)) * new Basis(Vector3.Back, .22f * Math.Min(1, gone)));
        var falls = Math.Min(Weight * MathF.Pow(Math.Max(0, gone - .7f), 2) / 2, 1.3f);
        return new Transform3D(Basis.Identity, Vector3.Down * falls) * tips;
    }

    private static Transform3D About(Vector3 point, Basis turn) => new(turn, point - turn * point);

    // The crane's rope parts at the last blast, then its bridge comes off one runway and after that off the other.
    private void DropCrane(float seconds)
    {
        var swing = .10f * _hall.Shaken;
        _hall.Hang(new(Across: .9f, Along: -3.2f, Head: 8.7f, Closed: .2f, new(.02f * Mathf.Sin(seconds * 1.5f) + swing * Mathf.Sin(seconds * 2.1f), .015f * Mathf.Sin(seconds * 1.3f) + swing * Mathf.Sin(seconds * 1.8f + 1))));
        var since = Math.Max(0, seconds - CraneFalls);
        if (since == 0) return;
        var tips = About(new(-9.3f, ClassicVatHall.BridgeHeight, -3.2f), new Basis(Vector3.Back, -Math.Min(.85f, since * since * .9f)));
        var drops = new Transform3D(Basis.Identity, Vector3.Down * Math.Min(8, Weight * MathF.Pow(Math.Max(0, since - .55f), 2) / 2)) * tips;
        foreach (var part in new[] { "claw_rail", "claw_trolley", "claw_cable", "claw_head", "claw_1", "claw_2", "claw_3" }) _hall.Part(part).Transform = drops * _hall.Part(part).Transform;
    }

    private void SetBlasts(Node3D scene)
    {
        Explode(scene, First, new(-4.9f, 3.5f, .8f), reach: 3.2f, energy: 16, strength: .75f);
        Explode(scene, Above, new(-.6f, 9.4f, -.6f), reach: 2.4f, energy: 12, strength: .5f);
        Explode(scene, Second, new(.7f, 3.6f, 1.8f), reach: 5.2f, energy: 26, strength: 1);
        Explode(scene, Third, new(-4.9f, 3.8f, 1.4f), reach: 3.6f, energy: 18, strength: .9f);
        Explode(scene, Last, new(-.9f, 5.2f, -.4f), reach: 6.4f, energy: 34, strength: 1.4f);
    }

    private void Explode(Node3D scene, float at, Vector3 where, float reach, float energy, float strength)
    {
        var ball = new ClassicBlastFire(reach, burns: 1.1f + reach * .16f, own: at) { Position = where };
        var light = new OmniLight3D { Position = where + new Vector3(0, .6f, .8f), LightColor = Fire, OmniRange = 18 + reach * 2.4f, OmniAttenuation = .9f, ShadowEnabled = true, LightVolumetricFogEnergy = 1.1f, LightSpecular = .4f };
        scene.AddChild(light);
        scene.AddChild(ball);
        _blasts.Add(new(at, ball, light, energy, strength));
        Cloud(scene, Sparks(where, throws: 5 + reach * 1.6f), at);
    }

    private void Cloud(Node3D scene, GpuParticles3D cloud, float begins)
    {
        scene.AddChild(cloud);
        _clouds.Add((cloud, begins));
    }

    private void SetFires(Node3D scene)
    {
        foreach (var (at, begins, high) in new[]
        {
            (new Vector3(-5.6f, 2.2f, .3f), First + .2f, 1.9f), (new(-7.0f, 2.2f, -.9f), First + .5f, 1.3f), (new(-4.0f, .1f, -3.4f), First + .8f, 1.2f),
            (new(2.6f, .1f, -2.8f), Second + .4f, 2.4f), (new(3.6f, .1f, 1.8f), Second + .7f, 1.5f), (new(.3f, .1f, -5.2f), GivesWay + 1.2f, 1.9f), (new(8.6f, .2f, -4.2f), Second + 1.2f, 2.6f),
        })
        {
            var flames = ClassicFilmFire.Flames(at, high);
            var light = new OmniLight3D { Position = at + Vector3.Up * high * .6f, LightColor = new("ff8a3c"), OmniRange = 4 + high * 2, LightVolumetricFogEnergy = .4f };
            // One flame is a candle. Several of different heights are a fire.
            foreach (var (aside, share) in new[] { (-.75f, .62f), (.65f, .74f), (.2f, .5f) }) flames.AddChild(ClassicFilmFire.Flames(new(aside * high * .6f, 0, aside * high * .3f), high * share));
            scene.AddChild(flames);
            scene.AddChild(light);
            _fires.Add((flames, light, begins, 1.3f * high));
            var smoke = Smoke(at + Vector3.Up * high * .7f, size: high * .55f);
            ColourSmoke(smoke);
            scene.AddChild(smoke);
            smoke.Emitting = false;
            _clouds.Add((smoke, begins));
        }
    }

    // Near the flames the smoke glows with them. Higher up it is black.
    private static void ColourSmoke(GpuParticles3D smoke)
    {
        var ramp = NativeHold.Keep(new Gradient { Offsets = [0, .35f, 1], Colors = [new(.62f, .25f, .07f), new(.17f, .09f, .05f), new(.035f, .03f, .027f)] });
        ((ParticleProcessMaterial)smoke.ProcessMaterial).ColorRamp = NativeHold.Keep(new GradientTexture1D { Gradient = ramp });
        ((StandardMaterial3D)((QuadMesh)smoke.DrawPass1).Material).AlbedoColor = new(1, 1, 1, .26f);
    }

    // What the blasts shake loose from the roof: something for each of them, and most of it at the end.
    private void LoosenRoof(Node3D scene)
    {
        var dice = new Random(23);
        float Either(float most) => (dice.NextSingle() * 2 - 1) * most;
        string[] kinds = ["beam_1", "tin", "beam_2", "pipe"];
        foreach (var (at, count, middle, wide) in new[] { (First, 4, new Vector3(-4.5f, 9, 0), 2.2f), (Second, 7, new Vector3(1.6f, 10.5f, -1), 3f), (Third, 4, new Vector3(-3.5f, 10.5f, -1), 2.5f), (Last, 16, new Vector3(0, 11.8f, .5f), 6) })
            for (var piece = 0; piece < count; piece++)
            {
                var node = _hall.Loose(kinds[(piece + count) % kinds.Length]);
                var from = middle + new Vector3(Either(wide), Either(.8f), Either(wide));
                node.Transform = new(Basis.FromEuler(new(Either(.5f), Either(3), Either(.5f))), from);
                scene.AddChild(node);
                _thrown.Add(new(node, node.Transform, new(Either(1.6f), Either(1.2f), Either(1.6f)), new Vector3(Either(1), Either(.4f), Either(1) + .01f).Normalized(), Either(2.6f), at + .12f + dice.NextSingle() * (at == Last ? 1.1f : .8f)));
            }
    }

    // Until it lets go nothing of it is seen: the roof is dark and full of beams. Then it falls, and lies where it comes down.
    private static void Fly(Thrown piece, float seconds)
    {
        var since = seconds - piece.At;
        piece.Node.Visible = since > 0;
        if (since <= 0) return;
        var lands = (piece.Throw.Y + MathF.Sqrt(piece.Throw.Y * piece.Throw.Y + 2 * Weight * (piece.Rest.Origin.Y - Floor))) / Weight;
        var time = Math.Min(since, lands);
        piece.Node.Transform = new(new Basis(piece.Axis, piece.Spin * time) * piece.Rest.Basis, piece.Rest.Origin + piece.Throw * time + Vector3.Down * (Weight * time * time / 2));
    }
}
