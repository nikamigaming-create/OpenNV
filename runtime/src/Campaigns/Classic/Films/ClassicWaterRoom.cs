using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The passage before the vault's water tank.</summary>
/// <param name="left">How much water there is: 1 is full, 0 is none.</param>
/// <param name="lamps">How bright its lamps burn. 1 is a working day.</param>
internal sealed partial class ClassicWaterRoom(ClassicFilmSet set, float left, float lamps = 1) : Node3D
{
    private const float Bottom = -.55f, Brim = 3.3f, Quarter = -Mathf.Pi / 2;
    private static readonly Color Deep = new("3f8fb0"), Bare = new("d9d3c4"), Alarm = new("ff3a24"), Calm = new("e9e4d2");

    // Light that falls through moving water wanders over it in bright threads.
    private const string Water = """
        shader_type spatial;
        render_mode cull_disabled, depth_draw_opaque;
        uniform vec3 colour : source_color;
        varying vec3 spot;
        vec2 drift(vec2 cell) {
            vec2 seed = fract(sin(vec2(dot(cell, vec2(127.1, 311.7)), dot(cell, vec2(269.5, 183.3)))) * 43758.5);
            return .5 + .42 * sin(TIME * .8 + 6.283 * seed);
        }
        // Bright where two drifting cells meet, dark within them.
        float thread(vec2 at) {
            at += .22 * sin(at.yx * 1.7 + TIME * .4);
            vec2 cell = floor(at);
            float nearest = 9., next = 9.;
            for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
                vec2 other = cell + vec2(float(x), float(y));
                float far = distance(at, other + drift(other));
                next = min(next, max(far, nearest));
                nearest = min(nearest, far);
            }
            return pow(1. - smoothstep(0., .42, next - nearest), 2.4);
        }
        void vertex() { spot = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz; }
        void fragment() {
            // Two nets of light, one over the other: only where both are bright is it really bright, and less so the deeper it lies.
            float threads = sqrt(thread(spot.xy * 3.1 + spot.z) * thread(spot.xy * 5.2 - spot.z * .6 + 7.));
            float deep = smoothstep(3.2, -.4, spot.y);
            // Light stands in the water in slanting shafts that drift.
            float shafts = .5 + .5 * sin(spot.x * 2.6 + spot.y * .8 + sin(spot.x * 5.3 - TIME * .35) + TIME * .22);
            ALBEDO = colour * mix(.30, .12, deep);
            EMISSION = colour * (mix(.50, .16, deep) + mix(.30, .10, deep) * shafts + mix(.16, .04, deep) * threads);
            ALPHA = .80;
            ROUGHNESS = .08;
            SPECULAR = .6;
        }
        """;

    private OmniLight3D _warning = null!, _tank = null!;
    private Node3D[] _needles = [];

    public override void _Ready()
    {
        var room = set.Own("film_water_room");
        AddChild(room);
        _needles = [.. Enumerable.Range(1, 6).Select(number => room.GetNode<Node3D>($"needle_{number}"))];
        // The lamp's own cage would throw its bars over the whole passage.
        foreach (var part in room.GetNode("lamp").FindChildren("*", nameof(MeshInstance3D), owned: false).Append(room.GetNode("lamp")).OfType<MeshInstance3D>())
            part.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        AddChild(Beam(new(.2f, 2.62f, 1.5f), new(.05f, 0, 1.2f), Calm, energy: 6.5f * lamps, angle: 62, haze: .5f / lamps));
        AddChild(new OmniLight3D { Position = new(.2f, 2.35f, 1.5f), LightColor = Calm, LightEnergy = .55f * lamps, OmniRange = 7, ShadowEnabled = true });
        AddChild(_warning = new OmniLight3D { Position = new(1.35f, 2.2f, -7.6f), LightColor = left > 0 ? Calm : Alarm, OmniRange = 6, ShadowEnabled = true, LightVolumetricFogEnergy = 1.4f });
        AddChild(_tank = new OmniLight3D { Position = new(0, Brim - .4f, -10.6f), LightColor = left > 0 ? Deep : Bare, OmniRange = 9, ShadowEnabled = true, LightSpecular = 0, LightVolumetricFogEnergy = 1.6f });
        if (left > 0) Fill();
    }

    internal void Advance(float seconds)
    {
        _tank.LightEnergy = (left > 0 ? 3.4f : 2.2f) * (.94f + .06f * Mathf.Sin(seconds * 1.9f));
        // While there is water the lamp only burns. Once there is none it turns on and off.
        _warning.LightEnergy = left > 0 ? .8f * lamps : 2.6f * lamps * Mathf.SmoothStep(-.3f, .5f, Mathf.Sin(seconds * 4.4f));
        for (var number = 0; number < _needles.Length; number++)
            _needles[number].Rotation = new(0, Quarter, Mathf.DegToRad(236 * left - 118) + .03f * Mathf.Sin(seconds * (5 + number) + number));
    }

    private void Fill()
    {
        var tall = (Brim - Bottom) * left;
        var look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Water }) });
        look.SetShaderParameter("colour", Deep);
        AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new BoxMesh { Size = new(4.98f, tall, 3.9f), Material = look }),
            Position = new(0, Bottom + tall / 2, -11.3f),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        AddChild(Motes(new(0, Bottom + tall / 2, -10.2f), around: new(1.6f, tall / 2, .8f)));
    }
}
