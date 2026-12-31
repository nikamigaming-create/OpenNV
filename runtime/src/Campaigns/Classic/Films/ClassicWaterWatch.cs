using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Whoever watches the vault's water, at two screens before the tank: at work, in despair, or dead of thirst.</summary>
/// <param name="left">How much water there is: 1 is full, 0 is none.</param>
internal sealed partial class ClassicWaterWatch(ClassicFilmSet set, float left) : Node3D
{
    private const string Seated = "idleanims/dynamicidle_chairsit.kf", Trade = "art/critters/nmvaltaa.frm";
    private static readonly Color Paper = new("dbe8f2"), Alarm = new("ff2a16"), FromBelow = new("2f7fe6");
    // The desk stands a little askew, so that its screens are seen from the passage.
    private static readonly Vector3 Looks = new Vector3(1, 0, -.42f).Normalized(), Chair = new(.28f, 0, -5.2f);
    private const float DeskFrom = .40f, DeskAside = .10f, AlarmBegins = 5.8f, Glows = 1.4f;

    // Bent to the lower screen, both hands at the keys.
    private static readonly ClassicBearing[] Works =
    [
        new("Bip01 Spine", new(-8, 0, 0), Wanders: new(.8f, 0, .6f)),
        new("Bip01 Spine1", new(-9, 0, 0), Wanders: new(1, 1.2f, .6f)),
        new("Bip01 Spine2", new(-9, 0, 0), Wanders: new(1, 1.6f, .8f)),
        new("Bip01 Neck", new(-6, 0, 0), Wanders: new(2, 2, 1)),
        new("Bip01 Head", new(2, 0, 0), Wanders: new(7, 5, 2)),
        new("Bip01 L UpperArm", new(36, 0, 0), Wanders: new(2, 3, 0)),
        new("Bip01 R UpperArm", new(36, 0, 0), Wanders: new(3, 4, 0)),
        new("Bip01 L Forearm", new(36, 0, 0), Wanders: new(4, 6, 0)),
        new("Bip01 R Forearm", new(36, 0, 0), Wanders: new(6, 8, 0)),
    ];

    // Sunk together over the keys, the forehead in one hand, and now and then a slow shake of the head.
    private static readonly ClassicBearing[] Despairs =
    [
        new("Bip01 Spine", new(-12, 0, 0), Wanders: new(1, 0, .8f)),
        new("Bip01 Spine1", new(-13, 0, 0), Wanders: new(1.5f, 1, .8f)),
        new("Bip01 Spine2", new(-12, 0, -3), Wanders: new(1.5f, 1, .8f)),
        new("Bip01 Neck", new(-10, 0, 0), Wanders: new(1, 2, 1)),
        new("Bip01 Head", new(-8, 0, -6), Wanders: new(2, 3, 1.5f)),
        new("Bip01 R UpperArm", new(52, 0, -14), Wanders: new(1, 1, 0)),
        new("Bip01 R Forearm", new(92, 0, -10), Wanders: new(2, 0, 0)),
        new("Bip01 L UpperArm", new(44, 0, 0)),
        new("Bip01 L Forearm", new(40, 0, 0), Wanders: new(1, 2, 0)),
    ];

    // Thrown back over the chair with an open throat, one arm hanging to the floor. Nothing stirs any more.
    private static readonly ClassicBearing[] Lies =
    [
        new("Bip01 Spine", new(20, 0, 4)),
        new("Bip01 Spine1", new(14, 0, 4)),
        new("Bip01 Spine2", new(12, 0, 3)),
        new("Bip01 Neck", new(26, 0, 6)),
        new("Bip01 Head", new(28, 8, 6)),
        new("Bip01 L UpperArm", new(-40, 0, 0)),
        new("Bip01 L Forearm", new(-20, 0, 0)),
        new("Bip01 R UpperArm", new(-78, 0, -12)),
        new("Bip01 R Forearm", new(-42, 0, 0)),
        new("Bip01 L Thigh", new(4, 0, 0)),
        new("Bip01 L Calf", new(26, 0, 0)),
        new("Bip01 R Calf", new(32, 0, 0)),
    ];

    // Lines of figures that climb. An alarm drowns them in one colour.
    private const string Figures = """
        shader_type spatial;
        uniform vec3 colour : source_color;
        uniform float alarm;
        uniform float power;
        uniform float pace;
        float spot(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
        void fragment() {
            vec2 at = UV * vec2(26., 17.);
            float row = floor(at.y + floor(TIME * pace));
            vec2 cell = vec2(floor(at.x), row), part = vec2(fract(at.x), fract(at.y));
            float ink = step(.42, spot(cell)) * step(at.x, 6. + 18. * spot(vec2(row, 3.))) * step(1., at.x);
            ink *= step(.2, part.x) * step(part.x, .85) * step(.25, part.y) * step(part.y, .8);
            vec3 light = colour * (1. - .72 * ink) * (.93 + .07 * sin(UV.y * 420.));
            vec2 rim = UV - .5;
            ALBEDO = vec3(.01);
            ROUGHNESS = .12;
            EMISSION = mix(light, vec3(1., .06, .02) * (.45 + .55 * ink), alarm) * (1. - .9 * dot(rim, rim)) * power;
        }
        """;

    private ClassicPlayerBody _watcher = null!;
    private ClassicActing _acting = null!;
    private ShaderMaterial _low = null!;
    private OmniLight3D _lowShine = null!;
    private readonly List<OmniLight3D> _below = [];
    private float _shown;

    public override void _Ready()
    {
        var turn = Basis.LookingAt(Looks, Vector3.Up);
        var furniture = set.Own("film_watch_desk");
        AddChild(furniture);
        furniture.GetNode<Node3D>("chair").Transform = new(turn, Chair);
        var desk = new Transform3D(turn, Chair + turn * new Vector3(DeskAside, 0, -DeskFrom));
        foreach (var part in new[] { "desk", "screen_low", "screen_high" }) furniture.GetNode<Node3D>(part).Transform = desk;
        Dress(furniture, "screen_high", Glass(pace: 1.2f, power: 2));
        Dress(furniture, "screen_low", _low = Glass(pace: 3.4f, power: 2));
        AddChild(_lowShine = Shine(desk * new Vector3(-.10f, 1.00f, -.02f)));
        AddChild(Shine(desk * new Vector3(-.10f, 1.45f, -.02f)));
        _watcher = set.Assets.Humanoid(Trade, who: new("film-watcher", 5, false, ClassicKind.Man, false, null), idle: Seated) ?? throw new InvalidOperationException("Nobody watches the water.");
        AddChild(_watcher);
        _watcher.Position = Chair;
        _acting = new(_watcher, left >= 1 ? Works : left > 0 ? Despairs : Lies);
        Below();
    }

    internal void Advance(float seconds)
    {
        // Whoever is dead does not even breathe.
        var passed = left > 0 ? Math.Max(0, seconds - _shown) : 0;
        _shown = seconds;
        _acting.Play(seconds, 0);
        _watcher.Publish(false, 0, Looks, passed);
        var alarm = left < 1 && seconds > AlarmBegins ? Mathf.SmoothStep(-.7f, -.2f, Mathf.Sin((seconds - AlarmBegins) * 5.2f)) : 0;
        _low.SetShaderParameter("alarm", alarm);
        (_lowShine.LightColor, _lowShine.LightEnergy) = (Paper.Lerp(Alarm, alarm), Glows + 2.1f * alarm);
        for (var lamp = 0; lamp < _below.Count; lamp++) _below[lamp].LightEnergy = (.55f + .55f * left) * (.9f + .1f * Mathf.Sin(seconds * 1.6f + lamp * 1.9f));
    }

    private static ShaderMaterial Glass(float pace, float power)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Figures }) });
        look.SetShaderParameter("colour", Paper);
        look.SetShaderParameter("pace", pace);
        look.SetShaderParameter("power", power);
        return look;
    }

    private static OmniLight3D Shine(Vector3 at) => new() { Position = at, LightColor = Paper, LightEnergy = Glows, OmniRange = 2.6f, ShadowEnabled = true, LightVolumetricFogEnergy = .6f };

    // The channel under the floor leads to the tank: blue light stands in it and shines up through the grating.
    private void Below()
    {
        var glow = NativeHold.Keep(new StandardMaterial3D { ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, AlbedoColor = FromBelow * (.22f + .36f * left) });
        var slot = NativeHold.Keep(new BoxMesh { Size = new(.40f, .004f, .034f), Material = glow });
        var slots = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = slot, InstanceCount = 9 * 2 * 6 });
        for (var number = 0; number < slots.InstanceCount; number++)
        {
            var (field, side, line) = (number / 12, number / 6 % 2, number % 6);
            slots.SetInstanceTransform(number, new(Basis.Identity, new(side == 0 ? -.56f : .56f, .003f, -7.9f + field * 1.5f + line * .10f)));
        }
        AddChild(new MultiMeshInstance3D { Multimesh = slots, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        foreach (var far in new[] { -7.4f, -4.4f, -1.4f, 1.6f })
        {
            var lamp = new OmniLight3D { Position = new(0, .25f, far), LightColor = FromBelow, OmniRange = 2.4f, LightSpecular = 0, LightVolumetricFogEnergy = .8f };
            AddChild(lamp);
            _below.Add(lamp);
        }
    }
}
