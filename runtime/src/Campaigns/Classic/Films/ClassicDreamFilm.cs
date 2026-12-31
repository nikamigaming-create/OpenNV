using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The village's shaman comes to whoever left it in a dream. He speaks out of drifting clouds, and from dream to dream the
/// night round him grows darker and more restless.
/// </summary>
/// <param name="need">How badly things stand at home, from 0 to 1.</param>
internal sealed partial class ClassicDreamFilm(ClassicFilmSet set, float length, float need) : ClassicCutFilm(set, length, darkens: 1.4f)
{
    private const string Dream = "Dream";
    private const float Moon = 1.25f;
    private static readonly Vector3 Face = new(0, 1.62f, 0);

    private const string Noise = """
        shader_type spatial;
        render_mode unshaded, cull_disabled, depth_draw_never;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float smoke(vec2 p, int layers) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < layers; turn++) { sum += grain(p) * share; p = mat2(vec2(.8, .6), vec2(-.6, .8)) * p * 2.03 + 7.; share *= .5; }
            return sum;
        }
        """;

    // Banks of cloud drawn out by the wind, heavy on the side the light comes from and torn open on the other. Where a cloud is
    // thinner toward the light than here, the light reaches it.
    private const string Sky = Noise + """
        uniform vec3 deep : source_color;
        uniform vec3 pale : source_color;
        uniform vec3 shade : source_color;
        float cloud(vec2 at) {
            vec2 bend = vec2(smoke(at * 1.7 + 3.1, 3), smoke(at * 1.7 + 8.4, 3));
            float open = .40 + .15 * smoothstep(2.2, 3.6, at.x - TIME * .035);
            return smoothstep(open, open + .26, smoke(at + bend * .9, 6));
        }
        void fragment() {
            vec2 at = UV * vec2(5., 7.5) + vec2(TIME * .035, 0.);
            float here = cloud(at), toward = cloud(at + vec2(-.16, -.24));
            float lit = clamp(.16 + (here - toward) * 1.9, 0., 1.);
            vec3 open = deep * mix(.5, 1.5, UV.y);
            ALBEDO = mix(open, mix(shade, pale, lit * lit), here * .94);
        }
        """;

    // Mist that drifts before the speaker. It takes his shoulders and the ends of his horns, and leaves his face alone.
    private const string Mist = Noise + """
        uniform vec3 pale : source_color;
        uniform float thick;
        void fragment() {
            vec2 at = UV * vec2(3.4, 2.4), wind = vec2(TIME * .06, TIME * .012);
            float bend = smoke(at * 1.3 - wind, 3);
            float mist = smoothstep(.38, .82, smoke(at + bend * 1.3 + wind, 5));
            float face = mix(.16, 1., smoothstep(.10, .34, length((UV - vec2(.5, .47)) * vec2(1.25, 1.))));
            vec2 edge = smoothstep(vec2(0.), vec2(.2), UV) * smoothstep(vec2(1.), vec2(.8), UV);
            ALBEDO = pale;
            ALPHA = mist * thick * face * edge.x * edge.y;
        }
        """;

    protected override ClassicShot[] Shots { get; } =
        [new(0, Dream, Face + new Vector3(.03f, .05f, .9f), Face + new Vector3(.014f, .045f, 0), Face + new Vector3(.014f, .045f, .84f - .08f * need), Face + new Vector3(.014f, .045f, 0), 21)];

    // The ends of his horns and antlers, which shine in the dream, from the joint that carries them.
    private static readonly (string Joint, Vector3 From)[] Tips =
    [
        ("Bip01 Head", new(-.21f, .19f, 0)), ("Bip01 Head", new(.21f, .19f, 0)),
        ("Bip01 Neck", new(-.21f, .16f, 0)), ("Bip01 Neck", new(-.27f, .13f, 0)), ("Bip01 Neck", new(.21f, .16f, 0)), ("Bip01 Neck", new(.27f, .13f, 0)),
    ];

    // More of how he always holds himself: bent over whom he speaks to, the head low and a little aside. The words push it forward.
    private static readonly ClassicBearing[] Looming =
    [
        new("Bip01 Spine", new(-3, 0, 0), Wanders: new(1, 0, 1.6f)),
        new("Bip01 Spine1", new(-3, 2, 0), Stresses: new(-2, 0, 0), Wanders: new(1, 2, 1)),
        new("Bip01 Spine2", new(-4, 3, -1), Stresses: new(-3, 0, 0), Wanders: new(1.4f, 2, 1)),
        new("Bip01 L Clavicle", new(0, 0, -3)),
        new("Bip01 R Clavicle", new(0, 0, 2)),
        new("Bip01 Neck", new(-3, 0, 0), Stresses: new(-3, 0, 0), Wanders: new(1, 1, .5f)),
        new("Bip01 Head", new(6, 0, 0), Stresses: new(-4, 1, 0), Wanders: new(1.5f, 2, 1)),
    ];

    // Only the face is in focus. His horns, his shoulders and the sky swim.
    private readonly CameraAttributesPractical _lens = NativeHold.Keep(new CameraAttributesPractical
    {
        DofBlurFarEnabled = true,
        DofBlurFarTransition = .22f,
        DofBlurNearEnabled = true,
        DofBlurNearTransition = .12f,
        DofBlurAmount = .13f,
    });
    private readonly ClassicFilmVoice _voice = new();
    private ClassicPlayerBody _shaman = null!;
    private SpotLight3D _moon = null!;
    private ClassicActing _acting = null!;
    private Vector3? _stands;
    private float _shown;

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _voice.Hear(sound, format);

    protected override void Build()
    {
        var air = Indoors(new Color("6fa2bf"), .22f - .08f * need);
        // Everything has a shine about it in a dream, and its colours are not quite those of the day.
        (air.GlowIntensity, air.GlowBloom, air.AdjustmentSaturation) = (1.1f, .12f, 1);
        (air.GlowHdrThreshold, air.TonemapExposure) = (.8f, 1);
        Camera.Attributes = _lens;
        var scene = Place(Dream, air);
        _shaman = Person("fallout-2", "ahhakun", "art/critters/narobeaa.frm");
        scene.AddChild(_shaman);
        _shaman.Publish(false, 0, Vector3.Back);
        _acting = new(_shaman, Looming);
        var pale = new Color("b4d3dc").Lerp(new Color("8a4326"), need);
        var sky = Sheet(scene, Sky, new(0, Face.Y + .35f, -3.6f), wide: 5.4f);
        sky.SetShaderParameter("deep", new Color("15446f").Lerp(new Color("170906"), need));
        sky.SetShaderParameter("pale", pale);
        sky.SetShaderParameter("shade", new Color("274b5e").Lerp(new Color("1d0f0c"), need));
        foreach (var (z, wide, thick) in new[] { (-.35f, 1.9f, .34f), (.3f, .92f, .36f) })
        {
            var mist = Sheet(scene, Mist, new(0, Face.Y, z), wide);
            mist.SetShaderParameter("pale", pale);
            mist.SetShaderParameter("thick", thick);
        }
        scene.AddChild(_moon = Beam(Face + new Vector3(-1.7f, 1.0f, .55f), Face, new Color("fff0cb").Lerp(new Color("bcd4ff"), need), energy: Moon, angle: 26, haze: .1f));
        // The light in a dream has no hard edges.
        _moon.LightSize = .35f;
        // The sky behind him runs along his horns, his antlers and the edge of the mask until they burn white.
        foreach (var side in new[] { -1, 1 })
            scene.AddChild(Beam(Face + new Vector3(1.1f * side, .75f, -1.2f), Face + new Vector3(.12f * side, .08f, -.05f), new Color("d6e8ff").Lerp(new Color("d8553c"), need), energy: 2.4f, angle: 30, haze: .08f));
        var shine = new Color("ffdcd2").Lerp(new Color("ff5a30"), need);
        foreach (var (joint, from) in Tips) _shaman.Wear(Halo(Vector3.Zero, size: .07f, shine with { A = .16f }), joint, Basis.Identity, from);
        scene.AddChild(Sparkles(Face + new Vector3(0, .02f, .05f), around: new(.40f, .2f, .15f), shine));
    }

    private static ShaderMaterial Sheet(Node3D scene, string code, Vector3 at, float wide)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = code }) });
        scene.AddChild(new MeshInstance3D { Position = at, Mesh = NativeHold.Keep(new QuadMesh { Size = new(wide, wide * .625f), Material = look }), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        return look;
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var passed = Math.Max(0, seconds - _shown);
        _shown = seconds;
        Cut(seconds);
        // Far lightning, more of it the worse things are.
        var storm = MathF.Pow(Math.Max(0, Mathf.Sin(seconds * 1.31f) * Mathf.Sin(seconds * 2.17f + 1)), 14);
        _moon.LightEnergy = Moon * (.92f + .08f * Mathf.Sin(seconds * 1.1f)) + 8 * need * storm;
        _acting.Play(seconds, seconds < Lasts - 1.5f ? _voice.Loudness(at) : 0);
        _shaman.AttendTo(Camera.Position, passed);
        _shaman.Say(seconds < Lasts - 1.5f ? seconds : null, Lasts);
        _shaman.Shape(_voice.At(at));
        // Bent forward, he stands so much farther back that the camera finds his face where it looks.
        _stands ??= Face + Vector3.Down * .02f - (_shaman.FacePosition - _shaman.Position);
        _shaman.Position = _stands.Value;
        var near = Camera.Position.DistanceTo(Face);
        (_lens.DofBlurNearDistance, _lens.DofBlurFarDistance) = (near - .2f, near + .02f);
    }
}
