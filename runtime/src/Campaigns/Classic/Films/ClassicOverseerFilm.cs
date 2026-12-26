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
    private const float DoorPulls = 84.8f, DoorRolls = 85.8f, DoorSticks = 87.4f, DoorFrees = 92.4f, DoorRests = 95.6f;
    private const float LeafSlides = 1.06f;
    // The shaft ends at the wall with the wheel, which is smaller than the great one of the hall.
    private const float Wall = -14.5f, WheelSize = .62f;
    private const string Corridor = "Corridor", Chip = "Chip", Plant = "Plant", Note = "Note", Map = "Map", Inner = "Inner", Entrance = "Entrance";
    private static readonly Vector3 Face = new(0, 1.86f, 0), Leaves = new(0, 1.75f, 0);
    private static readonly Color Tube = new("dfe9ff"), Warm = new("ffdcaa"), Ember = new("ff9a45"), Alarm = new("ff2f1c"), Rust = new("ff8a70"), Day = new("8fa8d2");

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Corridor, Before(.07f, -.08f, .70f), Before(.02f, .0f, 0), Before(.03f, -.07f, .62f), Before(.01f, .01f, 0), 30),
        new(8.9f, Chip, new(.05f, .07f, .58f), new(0, -.005f, 0), new(-.03f, .05f, .50f), new(0, .0f, 0), 34),
        new(19.5f, Plant, new(.30f, 1.5f, .6f), new(0, 1.5f, -9), new(.1f, 1.5f, 2.2f), new(.1f, 1.45f, -9), 66),
        new(26.6f, Corridor, Before(-.14f, -.06f, .74f), Before(-.03f, -.02f, 0), Before(-.06f, -.05f, .61f), Before(0, .01f, 0), 30),
        new(41, Note, new(-.06f, .02f, .86f), new(-.07f, .01f, 0), new(-.10f, .03f, .68f), new(-.11f, .03f, 0), 40),
        new(49, Map, new(.02f, .01f, .88f), new(.01f, .01f, 0), new(-.04f, .02f, .70f), new(-.04f, .02f, 0), 38),
        new(54.5f, Corridor, Before(.05f, -.07f, .61f), Before(.0f, .015f, 0), Before(.08f, -.08f, .74f), Before(.02f, -.01f, 0), 30),
        new(63, Inner, new(-.10f, 1.50f, 2.8f), Leaves + new Vector3(.0f, .02f, 0), new(-.06f, 1.52f, 2.4f), Leaves, 46),
        new(69, Entrance, new(0, 1.45f, 7.6f), new(0, 1.45f, -14), new(0, 1.45f, 5.4f), new(0, 1.45f, -14), 48),
        new(79, Entrance, new(.90f, 1.45f, 6.30f), new(-1.65f, 1.38f, 6.0f), new(.82f, 1.44f, 6.27f), new(-1.65f, 1.38f, 5.97f), 40),
        new(82, Entrance, new(.55f, 1.05f, 6.2f), new(-.2f, 1.6f, -14), new(.45f, 1.1f, 5.4f), new(-.2f, 1.6f, -14), 48),
        new(84, Entrance, new(-.75f, 1.0f, -12.7f), new(.12f, 1.52f, Wall), new(-.7f, 1.05f, -12.8f), new(.16f, 1.5f, Wall), 66),
        new(94, Entrance, new(0, 1.35f, 4.5f), new(0, 1.42f, Wall), new(0, 1.35f, -17.2f), new(0, 1.2f, -30), 52),
    ];

    private static Vector3 Before(float x, float y, float z) => Face + new Vector3(x, y, z);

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

    // Text that types itself at the foot of the glass and pushes what was there upward.
    private const string Typed = """
        shader_type spatial;
        uniform sampler2D text : filter_linear, repeat_disable;
        uniform float line;
        const float PITCH = 51. / 1024., FIRST = 34. / 1024., SHOWN = .72;
        varying vec2 spot;
        void vertex() { spot = vec2(VERTEX.x / .28, -VERTEX.y / .21) + .5; }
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
    private readonly List<(OmniLight3D Light, ShaderMaterial Tube)> _lamps = [];
    private readonly List<(OmniLight3D Light, SpotLight3D Beam, ShaderMaterial Glass)> _warnings = [];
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
    private Node3D _chip = null!, _left = null!, _right = null!;
    private OmniLight3D _screen = null!, _tired = null!;
    private SpotLight3D _behind = null!, _dim = null!, _onWheel = null!;
    private SpotLight3D[] _turning = [];
    private ShaderMaterial _map = null!, _text = null!, _heat = null!, _glasses = null!, _tiredTube = null!;
    private StandardMaterial3D _bright = null!;
    private ClassicGearDoor _door = null!;
    private Vector3? _stands;
    private float _shown;

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _voice.Hear(sound, format);

    protected override void Build()
    {
        // Whoever has lived for eighty years without a sun is pale.
        var office = Indoors(new Color("3c4650"), .05f);
        (office.AdjustmentEnabled, office.AdjustmentSaturation) = (true, .70f);
        Office(Place(Corridor, office));
        Board(Place(Chip, Indoors(new Color("6a665c"), .22f)));
        WaterPlant(Place(Plant, Gloom()));
        Reminder(Place(Note, Indoors(new Color("35404c"), .08f)));
        MapTable(Place(Map, Indoors(new Color("35404c"), .10f)));
        InnerDoor(Place(Inner, Indoors(new Color("4a524e"), .16f)));
        var shaft = Indoors(new Color("8c9080"), 2.1f);
        (shaft.AdjustmentEnabled, shaft.AdjustmentSaturation) = (true, .68f);
        WayOut(Place(Entrance, shaft));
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
        _overseer.AttendTo((Camera.Position + new Vector3(.02f, .02f, 0)).Lerp(Face + new Vector3(-.12f, -.38f, .75f), down), passed);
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
        _tired.LightEnergy = fails ? .02f : .10f;
        _tiredTube.SetShaderParameter("power", fails ? .2f : 1.5f);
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
            _turning[lamp].LightEnergy = 4 * (1 - dark);
        }
        _glasses.SetShaderParameter("power", 2.6f * (1 - dark) * (.6f + .4f * Mathf.Sin(seconds * 6.8f)));
        _dim.LightEnergy = 6.5f * (1 - dark);
        // Behind the gap it stays dark until the lamps on this side have gone out.
        var comes = dark;
        _behind.LightEnergy = 13 * comes;
        _bright.EmissionEnergyMultiplier = 5 * comes;
    }

    private void LightTheWay(float seconds)
    {
        var alarm = Mathf.SmoothStep(AlarmBegins, AlarmBegins + .3f, seconds);
        for (var lamp = 0; lamp < _lamps.Count; lamp++)
        {
            var since = seconds - LampsBegin - lamp * LampEvery;
            // A tube blinks twice before it burns, and none of them outlives the alarm by much.
            var burns = since < 0 ? 0 : since < .5f && since * 8 % 1 > .4f ? .1f : 1;
            var (light, tube) = _lamps[lamp];
            light.LightEnergy = .22f * burns * (1 - .95f * alarm);
            tube.SetShaderParameter("power", 1.3f * burns * (1 - .95f * alarm));
        }
        for (var warning = 0; warning < _warnings.Count; warning++)
        {
            var (light, beam, glass) = _warnings[warning];
            var beats = .55f + .45f * Mathf.Sin(seconds * 5 + warning * 2.4f);
            light.LightEnergy = 1.8f * alarm * beats;
            glass.SetShaderParameter("power", .1f + 4 * alarm * beats);
            beam.LightEnergy = 5 * alarm;
            beam.Rotation = new(-.35f, seconds * 3.1f + warning * 2, 0);
        }
        _onWheel.LightEnergy = 2.6f * alarm * (.75f + .25f * Mathf.Sin(seconds * 5));
        _screen.LightEnergy = .05f * (.9f + .1f * Mathf.Sin(seconds * 31));
    }

    // The wheel is pushed out of the wall into the cave and rolls aside behind it. Before it is out of the way it sticks for a while.
    private void MoveDoor(float seconds)
    {
        const float Part = .20f;
        var rolled = Part * Mathf.SmoothStep(DoorRolls, DoorSticks, seconds) + (1 - Part) * Mathf.SmoothStep(DoorFrees, DoorRests, seconds);
        _door.Move(-8 * Mathf.SmoothStep(DoorPulls, DoorRolls + .4f, seconds), rolled);
    }

    private void Office(Node3D scene)
    {
        var corridor = Stand(scene, "film_overseer_corridor", Vector3.Zero, 0);
        Shine(corridor, "lamp_glow").SetShaderParameter("power", 1.5f);
        foreach (var lamp in Named(corridor, "lamp_*"))
        {
            var light = new OmniLight3D
            {
                Position = lamp.Position * new Vector3(.86f, .98f, 1),
                LightColor = Tube,
                LightEnergy = .10f,
                OmniRange = 3.4f,
                LightVolumetricFogEnergy = .6f,
            };
            scene.AddChild(light);
            if (lamp.Name == "lamp_4l") (_tired, _tiredTube) = (light, Shine(lamp, "lamp_glow"));
        }
        _overseer = Person("fallout-1", "over", "art/critters/nmvaltaa.frm");
        scene.AddChild(_overseer);
        _overseer.Publish(false, 0, Vector3.Back);
        _speech = new(_overseer, Weary);
        Camera.Attributes = _lens;
        // One weak warm lamp, high and to the side: his brows keep his eyes in the dark, and half of his face lies in shadow.
        scene.AddChild(Beam(Before(-.98f, .98f, .62f), Before(0, -.10f, 0), Warm, energy: 1.5f, angle: 24, haze: .1f));
        // The tubes behind him only just part his head and shoulders from the dark.
        scene.AddChild(Beam(Before(1.25f, .75f, -1.3f), Face, Tube, energy: 1.1f, angle: 28, haze: .1f));
        scene.AddChild(Beam(Before(-1.25f, .75f, -1.5f), Face, Tube, energy: .5f, angle: 28, haze: .1f));
        scene.AddChild(Specks(Face + new Vector3(0, 0, -.7f), around: new(.9f, .5f, .5f)));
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
            AlbedoColor = new("b4b4ae"),
            Roughness = .9f,
            MetallicSpecular = .2f,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
        });
        var size = new Vector2(High * picture.GetWidth() / picture.GetHeight(), High);
        scene.AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(new QuadMesh { Size = size, Material = paper }), Position = new(0, 0, Behind) });
        scene.AddChild(Beam(new(-.75f, .95f, .95f), Vector3.Zero, new("fff0dc"), energy: 1.7f, angle: 26, haze: .1f));
        scene.AddChild(Beam(new(.7f, .1f, .25f), new(0, 0, .02f), new("7fb4ff"), energy: .4f, angle: 24, haze: 0));
        scene.AddChild(Specks(new(0, 0, .12f), around: new(.35f, .22f, .08f)));
    }

    private void WaterPlant(Node3D scene)
    {
        scene.AddChild(_plant = new(Stage, left: 1, lamps: .16f));
        _engineer = Stage.Assets.Humanoid(
            "art/critters/nmvaltaa.frm",
            who: new("film-engineer", 3, false, ClassicKind.Man, false, null)) ?? throw new InvalidOperationException("The vault has no engineer.");
        _engineer.Position = new(1.0f, 0, -3.2f);
        scene.AddChild(_engineer);
        _work = new(_engineer, Busy);
        // What they read by, and the gauges shine in it.
        scene.AddChild(Beam(new(1.55f, 2.15f, -2.75f), new(1.05f, 1.2f, -3.2f), Ember, energy: 1.6f, angle: 34, haze: .4f));
        scene.AddChild(new OmniLight3D { Position = new(1.35f, 1.5f, .1f), LightColor = Ember, LightEnergy = .30f, OmniRange = 2.6f, ShadowEnabled = true });
        // Another warm one lies low on the left, and the great pipes there show their rounds.
        scene.AddChild(new OmniLight3D { Position = new(-.95f, 1.0f, -2.2f), LightColor = Ember, LightEnergy = .20f, OmniRange = 3, ShadowEnabled = true });
    }

    private static Godot.Environment Gloom()
    {
        var air = ClassicWaterFilm.Air();
        (air.AmbientLightEnergy, air.TonemapExposure, air.VolumetricFogDensity) = (.10f, .85f, .02f);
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
        scene.AddChild(Beam(new(-.62f, .66f, .78f), new(-.12f, .02f, 0), new("f2e2c4"), energy: .85f, angle: 27, haze: .1f));
        scene.AddChild(Beam(new(.9f, .25f, .6f), new(.3f, 0, 0), new("8fb0d8"), energy: .35f, angle: 30, haze: .2f));
        foreach (var x in new[] { -.28f, -.09f, .10f })
        {
            var ember = new OmniLight3D { Position = new(x, -.24f, -.05f), LightColor = Ember, OmniRange = .55f, ShadowEnabled = true, LightVolumetricFogEnergy = .8f };
            _embers.Add(ember);
            scene.AddChild(ember);
        }
        scene.AddChild(Specks(new(0, 0, .2f), around: new(.4f, .25f, .1f)));
    }

    private void MapTable(Node3D scene)
    {
        var console = Stand(scene, "film_map_console", Vector3.Zero, 0);
        Shine(console, "lamp_glow").SetShaderParameter("power", 2.4f);
        _map = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Phosphor }) });
        _map.SetShaderParameter("land", Picture("desert_map"));
        Dress(console, "screen", _map);
        scene.AddChild(Beam(new(-.55f, .75f, .60f), new(.05f, 0, 0), Warm, energy: .9f, angle: 34, haze: .1f));
        scene.AddChild(Beam(new(.8f, -.1f, .5f), new(.3f, 0, 0), new("8fb0d8"), energy: .3f, angle: 30, haze: .2f));
        scene.AddChild(new OmniLight3D { Position = new(-.10f, .03f, .22f), LightColor = new("6dff9a"), LightEnergy = .10f, LightSpecular = 0, OmniRange = .7f });
        scene.AddChild(Specks(new(0, 0, .2f), around: new(.4f, .25f, .1f)));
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
            Position = new(x, 3.0f, .75f), LightColor = Alarm, SpotRange = 9, SpotAngle = 38, SpotAngleAttenuation = .8f, ShadowEnabled = true, LightVolumetricFogEnergy = 1.2f,
        })];
        foreach (var lamp in _turning) scene.AddChild(lamp);
        scene.AddChild(_dim = Beam(new(2.3f, 2.5f, 2.1f), new(-.1f, 1.5f, 0), new("b2aea2"), energy: 3, angle: 44, haze: .3f));
        _bright = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = Colors.Black, EmissionEnabled = true, Emission = new("dcefe8") });
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh { Size = new(6, 5), Material = _bright }),
            Position = new(0, 1.6f, -5),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        scene.AddChild(_behind = Beam(new(.2f, 2.4f, -4.4f), new(-.1f, 1.0f, 1.4f), new("e4f5ee"), energy: 13, angle: 30, haze: 5));
        scene.AddChild(Specks(new(0, 1.6f, 1), around: new(1, 1, .8f)));
    }

    // A long shaft of rusty steel. At its end the wheel stands in the wall, and behind the wheel is the cave.
    private void WayOut(Node3D scene)
    {
        // The model is open where it begins and shut where it ends, so it stands with its beginning at the wall.
        const float OpensAt = 2.5f;
        var shaft = Stand(scene, "film_overseer_corridor", new(0, 0, Wall + OpensAt), Mathf.Pi);
        foreach (var lamp in Named(shaft, "lamp_*").OrderBy(lamp => lamp.Position.Z))
        {
            var light = new OmniLight3D
            {
                Position = shaft.Transform * (lamp.Position * new Vector3(.86f, .98f, 1)),
                LightColor = Tube,
                OmniRange = 3.4f,
                LightVolumetricFogEnergy = .5f,
            };
            scene.AddChild(light);
            _lamps.Add((light, Shine(lamp, "lamp_glow")));
        }
        scene.AddChild(_door = new(Stage) { Position = new(0, 0, Wall), Scale = Vector3.One * WheelSize });
        // In the shaft nothing burns but its own lamps.
        _door.Burn(above: 0, floor: 0, box: 0);
        foreach (var z in new[] { .4f, -11.3f }) _warnings.Add(HangWarning(scene, new(0, 3.02f, z)));
        // The wall round the wheel stands in the red of the last lamp.
        scene.AddChild(_onWheel = Beam(new(1.1f, 2.7f, Wall + 3), new(0, 1.5f, Wall), new("ff5a40"), energy: 2.6f, angle: 48, haze: .4f));
        Terminal(scene, new(-1.34f, 1.32f, 7.45f));
        // What little day the shaft has falls on the wall beside the box.
        scene.AddChild(Beam(new(1.2f, 2.5f, 6.6f), new(-1.5f, 1.3f, 5.7f), new("a8b09c"), energy: 3.4f, angle: 46, haze: .1f));
        Cave(scene);
    }

    private (OmniLight3D Light, SpotLight3D Beam, ShaderMaterial Glass) HangWarning(Node3D scene, Vector3 at)
    {
        // It was made to stand. Here it hangs, and its light begins below the cage.
        var lamp = Stand(scene, "cage_lamp", at, 0);
        lamp.Rotation = new(Mathf.Pi, 0, 0);
        var light = new OmniLight3D { Position = at + Vector3.Down * .6f, LightColor = Rust, OmniRange = 9, ShadowEnabled = true, LightVolumetricFogEnergy = 1.2f };
        // The mirror behind the bulb turns, and its beam wanders over the walls.
        var beam = new SpotLight3D
        {
            Position = light.Position,
            LightColor = Rust,
            SpotRange = 13,
            SpotAngle = 32,
            ShadowEnabled = true,
            LightVolumetricFogEnergy = 1.4f,
        };
        scene.AddChild(light);
        scene.AddChild(beam);
        return (light, beam, Shine(lamp, "glow_warm"));
    }

    // The box that moves the door. What it does, it writes on its glass.
    private void Terminal(Node3D scene, Vector3 at)
    {
        const float Turned = .95f, Grown = 1.25f;
        var glass = new Vector3(-.13f, .085f, .014f);
        var box = Stand(scene, "film_door_panel", at, Turned);
        box.Scale = Vector3.One * Grown;
        Shine(box, "lamp_glow").SetShaderParameter("power", .8f);
        _text = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Typed }) });
        _text.SetShaderParameter("text", Picture("door_terminal"));
        box.AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(new QuadMesh { Size = new(.28f, .21f), Material = _text }), Position = glass });
        scene.AddChild(_screen = new OmniLight3D
        {
            Position = box.Transform * (glass + Vector3.Back * .3f),
            LightColor = new("6dff9a"),
            LightSpecular = 0,
            OmniRange = 1.6f,
        });
    }

    // Outside it is cold and nearly black. A little of the day finds its way down between the rocks.
    private void Cave(Node3D scene)
    {
        var entrance = Stage.Own("film_vault_entrance");
        var cave = entrance.GetNode<Node3D>("cave");
        entrance.RemoveChild(cave);
        entrance.QueueFree();
        // The cave was cut for the larger gate of its own model.
        cave.Position = new(0, -.35f, Wall + 10);
        scene.AddChild(cave);
        foreach (var (model, x, z, turn, size) in new[]
        {
            ("boulders_3", 1.3f, -5.2f, .4f, .8f),
            ("boulders_1", -1.9f, -7.5f, 2.1f, 1f),
            ("boulders_5", .9f, -10f, 1.2f, 1.1f),
        })
            Stand(scene, model, new(x, -.55f, Wall + z), turn).Scale = Vector3.One * size;
        scene.AddChild(Beam(new(1.6f, 5.2f, Wall - 13), new(-.3f, -.4f, Wall - 5.5f), Day, energy: 12, angle: 38, haze: .9f));
        scene.AddChild(Beam(new(-1.8f, 2.6f, Wall - 1.6f), new(.6f, .8f, Wall - 9), Day, energy: 5, angle: 48, haze: .1f));
        scene.AddChild(Specks(new(0, 1.6f, Wall - 5), around: new(2, 1.6f, 4)));
    }

    private static Texture2D Picture(string name) => GD.Load<Texture2D>($"res://assets/classic/films/{name}.png") ?? throw new FileNotFoundException("The film has no picture " + name);
    private static IEnumerable<Node3D> Named(Node3D model, string pattern) => model.FindChildren(pattern, nameof(Node3D), true, false).OfType<Node3D>();
}
