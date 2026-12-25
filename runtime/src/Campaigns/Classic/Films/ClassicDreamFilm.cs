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
    private const float Moon = 4.2f;
    private static readonly Vector3 Face = new(0, 1.62f, 0);

    // Smoke seen from one side: noise that is bent by more noise, thinning out towards the edge of its sheet.
    private const string Clouds = """
        shader_type spatial;
        render_mode unshaded, cull_disabled, depth_draw_never;
        uniform vec3 deep : source_color;
        uniform vec3 pale : source_color;
        uniform float thick;
        uniform float pace;
        uniform vec2 from;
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
        void fragment() {
            vec2 at = UV * vec2(4.2, 2.6) + from; float time = TIME * pace;
            vec2 bend = vec2(smoke(at + time * .23, 2), smoke(at + 5.2 - time * .17, 2));
            float cloud = smoke(at + bend * 1.6 + vec2(time * .12, 0.), 5);
            vec2 edge = smoothstep(vec2(0.), vec2(.28), UV) * smoothstep(vec2(1.), vec2(.72), UV);
            ALBEDO = mix(deep, pale, smoothstep(.50, .92, cloud + bend.x * .25));
            ALPHA = smoothstep(.40, .80, cloud) * thick * edge.x * edge.y;
        }
        """;

    protected override ClassicShot[] Shots { get; } =
        [new(0, Dream, Face + new Vector3(.10f, -.05f, .92f), Face + new Vector3(.01f, .015f, 0), Face + new Vector3(-.05f, -.02f, .78f - .08f * need), Face + new Vector3(0, .02f, 0), 24)];

    // The ends of his horns and antlers, which shine in the dream.
    private static readonly Vector3[] Tips = [new(-.19f, .09f, .02f), new(.24f, .09f, .02f), new(-.21f, .01f, 0), new(-.27f, -.02f, 0), new(.22f, -.01f, 0), new(.28f, -.02f, 0)];

    private readonly ClassicFilmVoice _voice = new();
    private ClassicPlayerBody _shaman = null!;
    private SpotLight3D _moon = null!;
    private float _shown;

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _voice.Hear(sound, format);

    protected override void Build()
    {
        var air = Indoors(new Color("5f86bd"), .24f - .04f * need);
        // The sky between the clouds, and the shine that things have in dreams.
        air.BackgroundColor = new Color("1d5fae").Lerp(new Color("0c0504"), need);
        (air.GlowIntensity, air.GlowBloom) = (.7f, .12f);
        var scene = Place(Dream, air);
        _shaman = Person("fallout-2", "ahhakun", "art/critters/narobeaa.frm");
        scene.AddChild(_shaman);
        _shaman.Publish(false, 0, Vector3.Back);
        var night = new Color("0c3a7c").Lerp(new Color("0c0807"), need);
        var glow = new Color("b9d3ec").Lerp(new Color("4c2a1a"), need);
        foreach (var (z, wide, thick, seed) in new[] { (-3.6f, 9f, 1f, 0f), (-1.5f, 5.2f, .75f, 11f), (-.5f, 3.4f, .4f, 23f), (.42f, 1.7f, .2f + .1f * need, 37f) })
            scene.AddChild(Sheet(new(0, Face.Y, z), wide, night, glow, thick, seed));
        scene.AddChild(_moon = Beam(Face + new Vector3(-1.45f, 1.35f, .72f), Face, new Color("fff0d2").Lerp(new Color("bcd4ff"), need), energy: Moon, angle: 26, haze: .4f));
        scene.AddChild(Beam(Face + new Vector3(1.2f, .5f, -1.4f), Face + Vector3.Up * .05f, new Color("cfe2ff").Lerp(new Color("d8553c"), need), energy: 1.8f + 2 * need, angle: 30, haze: .8f));
        var shine = new Color("ffdcd2").Lerp(new Color("ff5a30"), need);
        foreach (var tip in Tips) scene.AddChild(Halo(Face + tip, size: .17f, shine with { A = .16f }));
        scene.AddChild(Sparkles(Face + new Vector3(0, .02f, .05f), around: new(.42f, .2f, .2f), shine with { A = .9f }));
    }

    private static MeshInstance3D Sheet(Vector3 at, float wide, Color deep, Color pale, float thick, float seed)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Clouds }) });
        look.SetShaderParameter("deep", deep);
        look.SetShaderParameter("pale", pale);
        look.SetShaderParameter("thick", thick);
        look.SetShaderParameter("pace", .5f);
        look.SetShaderParameter("from", new Vector2(seed, seed * .7f));
        return new() { Position = at, Mesh = NativeHold.Keep(new QuadMesh { Size = new(wide, wide * .625f), Material = look }), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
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
        _shaman.AttendTo(Camera.Position, passed);
        _shaman.Say(seconds < Lasts - 1.5f ? seconds : null, Lasts);
        _shaman.Shape(_voice.At(at));
        _shaman.Position = new(.012f * Mathf.Sin(seconds * .8f), .010f * Mathf.Sin(seconds * .55f), 0);
    }
}
