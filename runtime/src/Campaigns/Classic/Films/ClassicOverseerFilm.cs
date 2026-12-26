using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// How Fallout begins: the Overseer of Vault 13 tells somebody that the water chip has failed, where another might be found
/// and how long the vault can wait. Then the way out opens.
/// </summary>
internal sealed partial class ClassicOverseerFilm(ClassicFilmSet set) : ClassicCutFilm(set, length: 112, darkens: 5)
{
    private const float Speaks = 1.6f, FallsSilent = 60.7f;
    private const float Unlocks = 63.7f, Parts = 64.6f, Apart = 68.6f, LightsFail = 66.8f;
    private const float LampsBegin = 69.5f, LampEvery = 1.05f, Types = 78.6f, AlarmBegins = 82;
    private const float DoorPulls = 84.6f, DoorRolls = 88.2f, DoorRests = 93.5f;
    private const float WheelRadius = 1.98f, PullsBy = .9f, RollsBy = 4.4f, LeafSlides = 1.06f;
    private const string Corridor = "Corridor", Chip = "Chip", Plant = "Plant", Note = "Note", Map = "Map", Inner = "Inner", Entrance = "Entrance";
    private static readonly Vector3 Face = new(0, 1.58f, 0), DoorWay = new(0, 2.1f, -10), Leaves = new(0, 1.75f, 0);
    private static readonly Color Tube = new("dfe9ff"), Warm = new("ffd9a0"), Ember = new("ff9a45"), Alarm = new("ff2f1c"), Day = new("b9c6d8");

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(
            0,
            Corridor,
            Face + new Vector3(.10f, -.07f, 1.02f),
            Face + new Vector3(.02f, -.03f, 0),
            Face + new Vector3(.05f, -.06f, .90f),
            Face + new Vector3(.01f, -.02f, 0),
            28),
        new(8.9f, Chip, new(.05f, .05f, .62f), new(0, -.005f, 0), new(-.03f, .03f, .54f), new(0, .0f, 0), 34),
        new(19.5f, Plant, new(.42f, 1.5f, -3.6f), new(0, 1.55f, -9), new(.1f, 1.5f, .9f), new(.1f, 1.5f, -9), 40),
        new(
            26.6f,
            Corridor,
            Face + new Vector3(-.20f, -.05f, 1.12f),
            Face + new Vector3(-.03f, -.04f, 0),
            Face + new Vector3(-.08f, -.04f, .80f),
            Face + new Vector3(0, -.01f, 0),
            28),
        new(41, Note, new(-.06f, .02f, .92f), new(-.07f, .01f, 0), new(-.10f, .03f, .70f), new(-.11f, .03f, 0), 40),
        new(49, Map, new(.02f, .01f, .88f), new(.01f, .01f, 0), new(-.04f, .02f, .70f), new(-.04f, .02f, 0), 38),
        new(
            54.5f,
            Corridor,
            Face + new Vector3(.06f, -.06f, .86f),
            Face + new Vector3(.0f, -.02f, 0),
            Face + new Vector3(.12f, -.07f, 1.16f),
            Face + new Vector3(.02f, -.05f, 0),
            28),
        new(63, Inner, new(-.32f, 1.50f, 3.0f), Leaves + new Vector3(.05f, .20f, 0), new(-.16f, 1.52f, 2.5f), Leaves + new Vector3(.03f, .12f, 0), 44),
        new(69, Entrance, new(0, 1.42f, 9.4f), new(0, 1.72f, -10), new(0, 1.46f, 7.2f), new(0, 1.8f, -10), 48),
        new(79, Entrance, new(-.35f, 1.5f, 3.1f), new(-1.5f, 1.25f, 2), new(-.45f, 1.45f, 2.9f), new(-1.5f, 1.25f, 2), 38),
        new(82, Entrance, new(.5f, 1.35f, 5.2f), new(0, 2.0f, -10), new(.42f, 1.38f, 4.7f), new(0, 2.0f, -10), 44),
        new(84, Entrance, new(-1.25f, 1.55f, -5.4f), new(.7f, 2.0f, -10), new(-1.2f, 1.6f, -5.8f), new(1.1f, 2.0f, -10), 58),
        new(94, Entrance, new(0, 1.62f, -2), new(0, 1.8f, -14), new(0, 1.62f, -13.6f), new(0, 1.7f, -26), 54),
    ];

    // Heavy and tired: he hangs from his shoulders and looks up from under his brows. The words that matter push his head forward.
    private static readonly ClassicBearing[] Weary =
    [
        new("Bip01 Spine", new(-3, 0, 0), Wanders: new(.8f, 0, 1.4f)),
        new("Bip01 Spine1", new(-6, 3, 0), Stresses: new(-2, 0, 0), Wanders: new(1, 1.6f, 1)),
        new("Bip01 Spine2", new(-8, 4, 2), Stresses: new(-3, 0, 0), Wanders: new(1.2f, 1.6f, 1)),
        new("Bip01 L Clavicle", new(0, 0, 5)),
        new("Bip01 R Clavicle", new(0, 0, -3)),
        new("Bip01 Neck", new(-7, -3, -2), Stresses: new(-5, 0, 0), Wanders: new(1, 2, 1.2f)),
        new("Bip01 Head", new(9, -4, -4), Stresses: new(-6, 2, 1), Wanders: new(2.2f, 4, 2.6f)),
    ];

    // Bent over the gauges, one hand at a valve.
    private static readonly ClassicBearing[] Busy =
    [
        new("Bip01 Spine", new(-14, 0, 0), Wanders: new(1.5f, 1, 1)),
        new("Bip01 Spine1", new(-10, 0, 0), Wanders: new(1.5f, 2, 1)),
        new("Bip01 Neck", new(-8, 0, 0)),
        new("Bip01 Head", new(4, 8, 0), Wanders: new(6, 9, 3)),
        new("Bip01 R UpperArm", new(46, 0, 0), Wanders: new(5, 2, 3)),
        new("Bip01 R Forearm", new(38, 0, 0), Wanders: new(8, 0, 4)),
        new("Bip01 L UpperArm", new(28, 0, 0), Wanders: new(3, 0, 2)),
        new("Bip01 L Forearm", new(52, 0, 0), Wanders: new(5, 0, 2)),
    ];

    // When he cannot look at whom he sends out, and for how long: before he begins, before the bad news, and at the end.
    private static readonly (float From, float To)[] LooksDown = [(-1, 1.2f), (6.9f, 8.0f), (27.0f, 28.3f), (34.6f, 35.8f), (58.0f, 59.0f), (61.2f, 64)];

    // The country above as an old tube draws it, line by line. The way to go comes last.
    private const string Phosphor = """
        shader_type spatial;
        uniform sampler2D land : filter_linear;
        uniform float drawn;
        uniform float gone;
        const vec3 GREEN = vec3(.26, 1., .42), AMBER = vec3(1., .62, .16);
        const vec2 THERE = vec2(.8125, .3259);
        void fragment() {
            vec3 map = texture(land, UV).rgb;
            float here = step(UV.y, drawn);
            float beam = exp(-abs(UV.y - drawn) * 60.) * step(drawn, 1.);
            float way = step(.06, map.b) * step(map.b, gone);
            float beat = fract(TIME * .7);
            float far = length((UV - THERE) * vec2(1.333, 1.));
            float ring = smoothstep(.007, .0, abs(far - .03 - .12 * beat)) * (1. - beat) * step(1., gone);
            float lines = .80 + .20 * sin(UV.y * 1900.);
            vec3 light = GREEN * (map.r * .55 + map.g * 1.1 + .035) * here + GREEN * beam * .7 + AMBER * (way * 1.5 + ring * 1.6);
            vec2 rim = UV - .5;
            ALBEDO = vec3(.012, .02, .015);
            ROUGHNESS = .10;
            SPECULAR = .6;
            EMISSION = light * lines * (1. - 1.1 * dot(rim, rim)) * (.95 + .05 * sin(TIME * 53.));
        }
        """;

    // Text that types itself at the foot of the glass and pushes what was there upward. The glass leans, so it is measured along its own edges.
    private const string Typed = """
        shader_type spatial;
        uniform sampler2D text : filter_linear, repeat_disable;
        uniform float line;
        const vec3 ACROSS = vec3(.8829, 0., .4695), UP = vec3(.0734, .9877, -.1381);
        const float PITCH = 51. / 1024., FIRST = 34. / 1024., SHOWN = .72;
        varying vec2 spot;
        void vertex() { spot = vec2(dot(VERTEX, ACROSS) / .325, -dot(VERTEX, UP) / .245) + .5; }
        void fragment() {
            float row = floor(line), top = max(0., (row + 2.) * PITCH - SHOWN);
            vec2 at = vec2((spot.x - .06) / .98, top + (spot.y - .06) * SHOWN);
            float mine = floor((at.y - FIRST) / PITCH);
            float seen = step(mine, row - .5) + step(abs(mine - row), .5) * step(at.x, fract(line) * 1.3);
            float ink = texture(text, at).r * clamp(seen, 0., 1.) * step(0., at.x) * step(at.x, 1.) * step(0., at.y) * step(at.y, 1.);
            float lines = .82 + .18 * sin(spot.y * 700.);
            ALBEDO = vec3(.01, .02, .012);
            ROUGHNESS = .12;
            EMISSION = vec3(.22, 1., .36) * (ink * 1.7 + .045) * lines;
        }
        """;

    private readonly ClassicFilmVoice _voice = new();
    private readonly List<(OmniLight3D Light, ShaderMaterial Tube)> _lamps = [], _warnings = [];
    private readonly List<OmniLight3D> _embers = [];
    private readonly CameraAttributesPractical _lens = NativeHold.Keep(new CameraAttributesPractical
    {
        DofBlurFarDistance = 1.7f,
        DofBlurFarTransition = 3.5f,
        DofBlurAmount = .055f,
    });
    private ClassicPlayerBody _overseer = null!, _engineer = null!;
    private ClassicActing _speech = null!, _work = null!;
    private ClassicWaterRoom _plant = null!;
    private Node3D _chip = null!, _door = null!, _left = null!, _right = null!;
    private OmniLight3D _screen = null!, _tired = null!;
    private SpotLight3D _behind = null!, _dim = null!;
    private SpotLight3D[] _turning = [];
    private ShaderMaterial _map = null!, _text = null!, _heat = null!, _glasses = null!, _tiredTube = null!;
    private StandardMaterial3D _bright = null!;
    private Transform3D _shut;
    private Vector3? _stands;
    private float _shown;

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _voice.Hear(sound, format);

    protected override void Build()
    {
        Office(Place(Corridor, Indoors(new Color("3c4650"), .10f)));
        Board(Place(Chip, Indoors(new Color("6a665c"), .22f)));
        WaterPlant(Place(Plant, Gloom()));
        Reminder(Place(Note, Indoors(new Color("35404c"), .14f)));
        MapTable(Place(Map, Indoors(new Color("35404c"), .14f)));
        InnerDoor(Place(Inner, Indoors(new Color("39434e"), .10f)));
        WayOut(Place(Entrance, Indoors(new Color("39434e"), .16f)));
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var passed = Math.Max(0, seconds - _shown);
        _shown = seconds;
        Cut(seconds);
        // Only the face is sharp. Everywhere else one wants to see how far it goes.
        _lens.DofBlurFarEnabled = Face.DistanceTo(Camera.Position) < 1.6f && Shot(seconds) == Corridor;
        Speak(at, seconds, passed);
        _chip.Rotation = new(.42f, -.75f + .11f * (seconds - 8.9f), .06f);
        _work.Play(seconds, 0);
        _engineer.Publish(false, seconds / 3 % 1, Vector3.Right, passed);
        _plant.Advance(seconds);
        Glow(seconds);
        _map.SetShaderParameter("drawn", (seconds - 49) / 1.7f);
        _map.SetShaderParameter("gone", Mathf.Clamp((seconds - 51) / 1.8f, 0, 1.01f));
        _text.SetShaderParameter("line", Math.Max(0, seconds - Types) * 5.6f);
        PartLeaves(seconds);
        LightTheWay(seconds);
        MoveDoor(seconds);
    }

    private static string Shot(float seconds) => Array.FindLast(Cuts, shot => shot.From <= seconds).Place;

    private void Speak(TimeSpan at, float seconds, float passed)
    {
        var speaks = seconds is > Speaks and < FallsSilent;
        _speech.Play(seconds, speaks ? _voice.Loudness(at) : 0);
        var down = LooksDown.Max(row => Mathf.SmoothStep(row.From - .35f, row.From + .35f, seconds) * (1 - Mathf.SmoothStep(row.To - .25f, row.To + .25f, seconds)));
        _overseer.AttendTo((Camera.Position + new Vector3(.02f, .02f, 0)).Lerp(Face + new Vector3(-.12f, -.75f, .75f), down), passed);
        _overseer.Say(speaks ? seconds : null, FallsSilent);
        _overseer.Shape(_voice.At(at));
        // Bent forward, he stands so much farther back that the camera finds his face where it looks.
        _stands ??= Face + Vector3.Down * .03f - (_overseer.FacePosition - _overseer.Position);
        _overseer.Position = _stands.Value;
    }

    // One tube in the corridor is about to go, and the valves behind the mesh breathe with the current.
    private void Glow(float seconds)
    {
        var fails = Mathf.Sin(seconds * 2.3f) + Mathf.Sin(seconds * 5.9f + 1) > 1.25f && Mathf.Sin(seconds * 61) > 0;
        _tired.LightEnergy = fails ? .06f : .5f;
        _tiredTube.SetShaderParameter("power", fails ? .3f : 5);
        var current = .92f + .05f * Mathf.Sin(seconds * 3.1f) + .03f * Mathf.Sin(seconds * 47);
        foreach (var ember in _embers) ember.LightEnergy = .42f * current;
        _heat.SetShaderParameter("power", 3.4f * current);
    }

    // The bolts let go with a jolt, the leaves draw apart, and then nothing is left but the light behind them.
    private void PartLeaves(float seconds)
    {
        var jolt = .025f * Mathf.SmoothStep(Unlocks, Unlocks + .08f, seconds);
        var slid = jolt + LeafSlides * Mathf.SmoothStep(Parts, Apart, seconds);
        var shakes = seconds > Parts && seconds < Apart ? .0016f * Mathf.Sin(seconds * 71) : 0;
        (_left.Position, _right.Position) = (new(-slid, shakes, 0), new(slid, -shakes, 0));
        var dark = Mathf.SmoothStep(LightsFail, LightsFail + .25f, seconds);
        for (var lamp = 0; lamp < _turning.Length; lamp++)
        {
            _turning[lamp].Rotation = new(-.55f, seconds * 3.4f + lamp * Mathf.Pi, 0);
            _turning[lamp].LightEnergy = 16 * (1 - dark);
        }
        _glasses.SetShaderParameter("power", 2.6f * (1 - dark) * (.6f + .4f * Mathf.Sin(seconds * 6.8f)));
        _dim.LightEnergy = 1.5f * (1 - dark);
        var comes = Mathf.SmoothStep(Parts, LightsFail, seconds) * .3f + dark;
        _behind.LightEnergy = 13 * comes;
        _bright.EmissionEnergyMultiplier = .1f + 5 * comes;
    }

    private void LightTheWay(float seconds)
    {
        for (var lamp = 0; lamp < _lamps.Count; lamp++)
        {
            var since = seconds - LampsBegin - lamp * LampEvery;
            // A tube blinks twice before it burns.
            Burn(_lamps[lamp], since < 0 ? 0 : since < .5f ? (since * 8 % 1 < .4f ? 1.6f : .1f) : 1.5f);
        }
        var alarm = Mathf.SmoothStep(AlarmBegins, AlarmBegins + .3f, seconds);
        for (var warning = 0; warning < _warnings.Count; warning++)
            Burn(_warnings[warning], 5 * alarm * MathF.Pow(.5f + .5f * Mathf.Sin(seconds * 5 + warning * 2.4f), 2));
        _screen.LightEnergy = .5f * (.9f + .1f * Mathf.Sin(seconds * 31));
    }

    private static void Burn((OmniLight3D Light, ShaderMaterial Tube) lamp, float energy)
    {
        lamp.Light.LightEnergy = energy;
        lamp.Tube.SetShaderParameter("power", energy * 1.8f);
    }

    // The wheel is pulled out of the wall and then rolls aside, as far as it turns.
    private void MoveDoor(float seconds)
    {
        var pulled = PullsBy * Mathf.SmoothStep(DoorPulls, DoorPulls + 2.4f, seconds);
        var rolled = RollsBy * Mathf.SmoothStep(DoorRolls, DoorRests, seconds);
        _door.Transform = new(new Basis(Vector3.Back, -rolled / WheelRadius) * _shut.Basis, _shut.Origin + new Vector3(rolled, 0, pulled));
    }

    private void Office(Node3D scene)
    {
        var corridor = Stand(scene, "film_overseer_corridor", Vector3.Zero, 0);
        Shine(corridor, "lamp_glow").SetShaderParameter("power", 5);
        foreach (var lamp in Named(corridor, "lamp_*"))
        {
            var light = new OmniLight3D
            {
                Position = lamp.Position * new Vector3(.86f, .98f, 1),
                LightColor = Tube,
                LightEnergy = .5f,
                OmniRange = 4.2f,
                LightVolumetricFogEnergy = .9f,
            };
            scene.AddChild(light);
            if (lamp.Name == "lamp_4l") (_tired, _tiredTube) = (light, Shine(lamp, "lamp_glow"));
        }
        _overseer = Person("fallout-1", "over", "art/critters/nmvaltaa.frm");
        scene.AddChild(_overseer);
        _overseer.Publish(false, 0, Vector3.Back);
        _speech = new(_overseer, Weary);
        Camera.Attributes = _lens;
        // One hard lamp, high before him: his brows keep his eyes in the dark. The tubes behind him cut out his head and shoulders.
        scene.AddChild(Beam(Face + new Vector3(-.62f, 1.18f, .82f), Face + new Vector3(0, -.04f, 0), Warm, energy: 7, angle: 24, haze: .6f));
        scene.AddChild(Beam(Face + new Vector3(1.25f, .75f, -1.3f), Face, Tube, energy: 7, angle: 28, haze: .5f));
        scene.AddChild(Beam(Face + new Vector3(-1.25f, .75f, -1.5f), Face, Tube, energy: 3.5f, angle: 28, haze: .5f));
        scene.AddChild(new OmniLight3D { Position = Face + new Vector3(.45f, -.55f, .8f), LightColor = Warm, LightEnergy = .10f, OmniRange = 2 });
        scene.AddChild(Motes(Face + new Vector3(0, 0, -.7f), around: new(.9f, .5f, .5f)));
    }

    // The broken chip turns before the sheet it was once built from, and throws its shadow on it.
    private void Board(Node3D scene)
    {
        const float High = .62f, Behind = -.17f;
        _chip = Stand(scene, "film_water_chip", Vector3.Zero, 0);
        Shine(_chip, "valve_glow").SetShaderParameter("power", 3);
        Glaze(_chip, "valve_glass");
        var picture = Picture("chip_drawing");
        var paper = NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoTexture = picture,
            Roughness = .9f,
            MetallicSpecular = .2f,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
        });
        var size = new Vector2(High * picture.GetWidth() / picture.GetHeight(), High);
        scene.AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(new QuadMesh { Size = size, Material = paper }), Position = new(0, 0, Behind) });
        scene.AddChild(Beam(new(-.75f, .95f, .95f), Vector3.Zero, Warm, energy: 5, angle: 26, haze: .3f));
        scene.AddChild(Beam(new(.7f, .1f, .25f), new(0, 0, .02f), new("7fb4ff"), energy: 1.6f, angle: 24, haze: 0));
        scene.AddChild(Motes(new(0, 0, .12f), around: new(.35f, .22f, .08f)));
    }

    private void WaterPlant(Node3D scene)
    {
        scene.AddChild(_plant = new(Stage, left: 1));
        // The water's own light is what there is to see by.
        foreach (var lamp in _plant.FindChildren("*", nameof(SpotLight3D), true, false).OfType<SpotLight3D>()) lamp.LightEnergy = 1.6f;
        _engineer = Stage.Assets.Humanoid(
            "art/critters/nmvaltaa.frm",
            who: new("film-engineer", 3, false, ClassicKind.Man, false, null)) ?? throw new InvalidOperationException("The vault has no engineer.");
        _engineer.Position = new(1.0f, 0, -3.2f);
        scene.AddChild(_engineer);
        _work = new(_engineer, Busy);
        // What they read by, and the gauges shine in it.
        scene.AddChild(Beam(new(1.55f, 2.15f, -2.75f), new(1.05f, 1.2f, -3.2f), Ember, energy: 5, angle: 34, haze: .7f));
        scene.AddChild(new OmniLight3D { Position = new(1.35f, 1.5f, .1f), LightColor = Ember, LightEnergy = .8f, OmniRange = 2.2f, ShadowEnabled = true });
    }

    private static Godot.Environment Gloom()
    {
        var air = ClassicWaterFilm.Air();
        (air.AmbientLightEnergy, air.TonemapExposure, air.VolumetricFogDensity) = (.06f, .95f, .03f);
        return air;
    }

    // What there is to do and how long, in his own hand, clipped to the front of an old field set.
    private void Reminder(Node3D scene)
    {
        var cabinet = Stand(scene, "film_notice_cabinet", Vector3.Zero, 0);
        Glaze(cabinet, "valve_glass");
        _heat = Shine(cabinet, "valve_glow");
        Dress(cabinet, "note", NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoTexture = Picture("overseer_note"),
            Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor,
            Roughness = .92f,
            MetallicSpecular = .2f,
            BacklightEnabled = true,
            Backlight = new Color("6a4a22"),
        }));
        scene.AddChild(Beam(new(-.62f, .66f, .78f), new(-.12f, .02f, 0), Warm, energy: 5.5f, angle: 27, haze: .5f));
        scene.AddChild(Beam(new(.9f, .25f, .6f), new(.3f, 0, 0), new("8fb0d8"), energy: 1.1f, angle: 30, haze: .2f));
        foreach (var x in new[] { -.28f, -.09f, .10f })
        {
            var ember = new OmniLight3D { Position = new(x, -.24f, -.05f), LightColor = Ember, OmniRange = .55f, ShadowEnabled = true, LightVolumetricFogEnergy = .8f };
            _embers.Add(ember);
            scene.AddChild(ember);
        }
        scene.AddChild(Motes(new(0, 0, .2f), around: new(.4f, .25f, .1f)));
    }

    private void MapTable(Node3D scene)
    {
        var console = Stand(scene, "film_map_console", Vector3.Zero, 0);
        Shine(console, "lamp_glow").SetShaderParameter("power", 2.4f);
        _map = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Phosphor }) });
        _map.SetShaderParameter("land", Picture("desert_map"));
        Dress(console, "screen", _map);
        scene.AddChild(Beam(new(-.55f, .75f, .60f), new(.05f, 0, 0), Warm, energy: 2.6f, angle: 34, haze: .4f));
        scene.AddChild(Beam(new(.8f, -.1f, .5f), new(.3f, 0, 0), new("8fb0d8"), energy: .8f, angle: 30, haze: .2f));
        scene.AddChild(new OmniLight3D { Position = new(-.10f, .03f, .22f), LightColor = new("6dff9a"), LightEnergy = .10f, OmniRange = .7f });
        scene.AddChild(Motes(new(0, 0, .2f), around: new(.4f, .25f, .1f)));
    }

    private void InnerDoor(Node3D scene)
    {
        var door = Stand(scene, "film_slide_door", Vector3.Zero, 0);
        (_left, _right) = (door.GetNode<Node3D>("leaf_left"), door.GetNode<Node3D>("leaf_right"));
        _glasses = Shine(door, "lamp_glow");
        var ground = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("1c1d1f"), Metallic = .4f, Roughness = .42f });
        scene.AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(new PlaneMesh { Size = new(6.8f, 14), Material = ground }), Position = new(0, -.06f, 0) });
        // Two warning lamps that turn over the door, and a poor cold light on this side of it.
        _turning = [.. new[] { -.235f, .235f }.Select(x => new SpotLight3D
        {
            Position = new(x, 3.0f, .75f), LightColor = Alarm, SpotRange = 9, SpotAngle = 38, SpotAngleAttenuation = .8f, ShadowEnabled = true, LightVolumetricFogEnergy = 1.6f,
        })];
        foreach (var lamp in _turning) scene.AddChild(lamp);
        scene.AddChild(_dim = Beam(new(1.9f, 3.1f, 3.2f), new(.1f, 1.5f, 0), new("9fb4b0"), energy: 1.5f, angle: 34, haze: .2f));
        _bright = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = Colors.Black, EmissionEnabled = true, Emission = new("dcefe8") });
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh { Size = new(6, 5), Material = _bright }),
            Position = new(0, 1.6f, -5),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        scene.AddChild(_behind = Beam(new(.2f, 2.4f, -4.4f), new(-.1f, 1.0f, 1.4f), new("e4f5ee"), energy: 13, angle: 30, haze: 5));
        scene.AddChild(Motes(new(0, 1.6f, 1), around: new(1, 1, .8f)));
    }

    private void WayOut(Node3D scene)
    {
        var way = Stand(scene, "film_vault_entrance", Vector3.Zero, 0);
        _door = way.GetNode<Node3D>("vault_door");
        _shut = _door.Transform;
        _text = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Typed }) });
        _text.SetShaderParameter("text", Picture("door_terminal"));
        Dress(way, "screen", _text);
        foreach (var lamp in Named(way, "lamp_*").OrderByDescending(lamp => lamp.Position.Z)) _lamps.Add(Hang(lamp, Tube, reach: 6.5f, haze: .8f));
        foreach (var warning in Named(way, "warn_*")) _warnings.Add(Hang(warning, Alarm, reach: 13, haze: 2.2f));
        scene.AddChild(_screen = new OmniLight3D { Position = new(-1.2f, 1.35f, 2.1f), LightColor = new("6dff9a"), OmniRange = 2.2f });
        // A little of the day finds its way down through the cave.
        scene.AddChild(Beam(new(1.5f, 6, -27), DoorWay + new Vector3(0, -1.9f, -7), Day, energy: 5, angle: 30, haze: 2));
        scene.AddChild(Motes(DoorWay + new Vector3(0, 0, -5), around: new(2, 1.8f, 5)));

        // The light hangs a little off the wall, clear of the lamp's own housing.
        (OmniLight3D, ShaderMaterial) Hang(Node3D lamp, Color colour, float reach, float haze)
        {
            var light = new OmniLight3D
            {
                Position = lamp.Position * new Vector3(.86f, 1, 1),
                LightColor = colour,
                OmniRange = reach,
                ShadowEnabled = true,
                LightVolumetricFogEnergy = haze,
            };
            scene.AddChild(light);
            return (light, Shine(lamp, "lamp_glow"));
        }
    }

    private static Texture2D Picture(string name) => GD.Load<Texture2D>($"res://assets/classic/films/{name}.png") ?? throw new FileNotFoundException("The film has no picture " + name);
    private static IEnumerable<Node3D> Named(Node3D model, string pattern) => model.FindChildren(pattern, nameof(Node3D), true, false).OfType<Node3D>();
}
