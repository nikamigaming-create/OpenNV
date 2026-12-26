using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The end of the Enclave: the tanker gets away over a black sea, and behind it the oil rig goes up in the light of its own reactor.</summary>
internal sealed partial class ClassicRigFilm(ClassicFilmSet set) : ClassicCutFilm(set, Length, darkens: 6)
{
    private const string Sea = "sea";
    private const float Length = 64.9f, Flash = 16.6f, Knots = 12.5f;

    private static readonly Vector3 Rig = new(-28, 0, -2100);
    private static readonly Vector3 Start = new(75, 0, -380), Course = new Vector3(.82f, 0, .57f).Normalized();
    private static readonly Color Fire = new("ffe6cc"), Violet = new("ff9ae8"), Lightning = new("a9bcff"), Ember = new("ff9a3c");
    private static readonly float[] Strokes = [9, 15.1f];

    // A wall of spray that runs over the water in front of the blast.
    private const string Spray = """
        shader_type spatial;
        render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
        uniform float strength;
        uniform sampler2D rough : repeat_enable;
        void fragment() {
            float torn = texture(rough, UV * vec2(5., .3)).r * .7 + texture(rough, UV * vec2(17., .8)).r * .3;
            ALBEDO = vec3(.55, .62, .85) * strength;
            // Seen along the wall, at its two ends, there is nothing behind it to hide how thin it is.
            float facing = smoothstep(.05, .7, abs(dot(NORMAL, VIEW)));
            ALPHA = facing * smoothstep(.45, 1.45, UV.y + torn * .5) * .8;
        }
        """;

    private readonly ClassicStormSky _heaven = new(zenith: new("050d3a"), horizon: new("0a1c6e"), cloud: new("060b28"), cover: .60f);
    private readonly ClassicFilmSea _water = new(swell: .7f, new Color("0b2a78"));
    private readonly ClassicBombCloud _cloud = new(tall: 1180) { Position = Rig };
    private readonly OmniLight3D _blast = new() { Position = Rig + Vector3.Up * 190, OmniRange = 9000, OmniAttenuation = .15f, LightSpecular = 3 };
    private MeshInstance3D _ring = null!;
    private ShaderMaterial _spray = null!;
    private Node3D _ship = null!, _rig = null!;

    protected override ClassicShot[] Shots { get; } = [new(0, Sea, new(0, 13, 0), new(0, 178, -2100), new(0, 13, 0), new(0, 335, -2100), 31)];

    protected override void Build()
    {
        var air = _heaven.Air(haze: .00016f, far: new Color("081650"));
        var scene = Place(Sea, air);
        scene.AddChild(_water);
        _ship = Stand(scene, "film_tanker", Start, Mathf.Atan2(Course.X, Course.Z));
        _rig = Stand(scene, "film_rig", Rig, turn: .5f);
        foreach (var (model, power) in new[] { (_ship, 6f), (_rig, 30f) })
        {
            Shine(model, "lamp_glow").SetShaderParameter("power", power);
            Shine(model, "lamp_glow.red").SetShaderParameter("power", power * 2);
        }
        _rig.AddChild(Halo(new(-89.4f, 93, -30.5f), size: 20, new Color("ff9a4a")));
        scene.AddChild(_cloud);
        scene.AddChild(_blast);
        var rough = NativeHold.Keep(new NoiseTexture2D { Seamless = true, Width = 512, Height = 128, Noise = NativeHold.Keep(new FastNoiseLite { Frequency = .02f }) });
        _spray = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Spray }) });
        _spray.SetShaderParameter("rough", rough);
        var wall = NativeHold.Keep(new CylinderMesh { TopRadius = 1, BottomRadius = 1, Height = 1, RadialSegments = 160, CapTop = false, CapBottom = false, Material = _spray });
        scene.AddChild(_ring = new() { Mesh = wall, Position = Rig, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        var since = seconds - Flash;
        _water.Show(seconds, Camera.Position);
        _ship.Position = Start + Course * Knots * seconds + Vector3.Up * _water.Height(new(Start.X, Start.Z), seconds) * .15f;
        _ship.Visible = since < 0;
        _rig.Visible = since < .3f;
        Glow(seconds, since);
        _cloud.Show(since - .4f);
        Run(since);
    }

    /// <summary>What lights sea and sky: far lightning before the blast, then a flash that turns from white to violet to fire.</summary>
    private void Glow(float seconds, float since)
    {
        if (since < 0)
        {
            var stroke = Strokes.Max(when => seconds < when ? 0 : MathF.Exp(-(seconds - when) * 5) * (.6f + .4f * Mathf.Sin((seconds - when) * 60)));
            _heaven.Light(new Vector3(.35f, .12f, -1), Lightning, power: .25f + 5 * stroke);
            _heaven.Drift(seconds * .0015f);
            _blast.LightEnergy = 0;
            return;
        }
        var flash = MathF.Exp(-since / .38f);
        var burning = .42f + 1.6f * MathF.Exp(-since / 3.5f);
        _heaven.Light(new Vector3(Rig.X, 230, Rig.Z), Fire.Lerp(Violet, Mathf.Clamp(since / .5f, 0, 1) * MathF.Exp(-since / 1.6f)), power: burning + 40 * flash);
        // The blast drives the clouds before it, ever more slowly.
        _heaven.Drift(Flash * .0015f + .22f * (1 - MathF.Exp(-since / 9)) + since * .002f);
        _water.Mirror(Rig, wide: 90, tall: MathF.Min(200 + since * 60, 1000), Ember, power: burning * 5 + 20 * flash);
        (_blast.LightColor, _blast.LightEnergy) = (Fire.Lerp(Violet, flash), burning * 2.4f + 60 * flash);
    }

    private void Run(float since)
    {
        const float ringFades = 4.5f;
        _ring.Visible = since is > .3f and < ringFades;
        if (!_ring.Visible) return;
        var radius = 40 + 210 * since;
        var height = 26 + 5 * since;
        (_ring.Scale, _ring.Position) = (new(radius, height, radius), Rig + Vector3.Up * height / 2);
        _spray.SetShaderParameter("strength", .8f * (1 - since / ringFades));
    }
}
