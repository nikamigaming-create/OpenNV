using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// Before the Temple of Trials: the Elder of Arroyo tells in her tent what the village suffers from, what could help it
/// and who has to go and find it. What she speaks of is seen on the real land around the village.
/// </summary>
internal sealed partial class ClassicElderFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, Length, darkens: 1.6f)
{
    private const float Length = 77, FallsSilent = Length - 3.5f;
    private const float KitShown = 41.5f, ScreenWakes = 47;
    private const int Flies = 6;
    private const string Seated = "idleanims/dynamicidle_chairsit.kf";
    private const string Tent = "Tent", Garden = "Garden", Village = "Village", Turntable = "Turntable";
    private const uint Skins = 1 << 11;

    // Flat ground south of the village, with the hills of the coast behind it.
    private static readonly Vector2 Field = new(172, 152);
    private static readonly Vector3 Chair = new(0, 0, -1.5f), Face = new(.04f, 1.18f, -1.28f), Hearth = new(1.5f, .12f, -.4f), Pipe = new(.82f, 0, -1.25f);
    private static readonly Vector3 Melon = new(0, .10f, 0), Kit = new(0, .20f, -.05f), Herd = new(16, 0, 3), Children = new(-15, 0, 4), Gate = new(0, 0, -46);
    private static readonly Color Fire = new("ff9a54"), Hides = new("ffc48c"), Daylight = new("d9e2f0"), Night = new("8fa9d6");

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Tent, new(.40f, 1.40f, 3.95f), new(.30f, 1.05f, -1.4f), new(.34f, 1.24f, .75f), new(.36f, 1.02f, -1.4f), 36),
        new(10, Garden, Melon + new Vector3(.34f, .13f, .78f), Melon + new Vector3(.04f, 0, 0), Melon + new Vector3(.22f, .10f, .70f), Melon + new Vector3(.02f, .01f, 0), 34, Dissolves: 1.2f),
        new(14, Village, Herd + new Vector3(.75f, .42f, 2.9f), Herd + new Vector3(.25f, 1.0f, 0), Herd + new Vector3(.55f, .40f, 2.7f), Herd + new Vector3(.22f, 1.0f, 0), 38),
        new(18.7f, Village, Children + new Vector3(.10f, .92f, 1.05f), Children + new Vector3(.02f, 1.0f, 0), Children + new Vector3(.06f, .86f, 1.45f), Children + new Vector3(.02f, .98f, 0), 32, Dissolves: 1.1f),
        new(24.6f, Tent, Face + new Vector3(.16f, -.04f, 1.02f), Face + new Vector3(.12f, .01f, 0), Face + new Vector3(.12f, -.04f, .92f), Face + new Vector3(.10f, .01f, 0), 17, Dissolves: 1.1f),
        new(KitShown, Turntable, Kit + new Vector3(.42f, .42f, 1.10f), Kit, Kit + new Vector3(-.10f, .32f, .82f), Kit + new Vector3(0, .02f, 0), 34),
        new(50, Tent, Face + new Vector3(.06f, -.04f, .96f), Face + new Vector3(.11f, .01f, 0), Face + new Vector3(.10f, -.05f, .86f), Face + new Vector3(.10f, .01f, 0), 17),
        new(59.2f, Village, Gate + new Vector3(1.0f, 1.6f, 15.5f), Gate + new Vector3(0, 4.4f, 0), Gate + new Vector3(.2f, 1.7f, 11.5f), Gate + new Vector3(0, 4.0f, 0), 48, Dissolves: 1.2f),
        new(66, Tent, Face + new Vector3(.12f, -.05f, .92f), Face + new Vector3(.10f, .01f, 0), Face + new Vector3(.05f, -.05f, .62f), Face + new Vector3(.03f, .01f, 0), 17, Dissolves: 1.2f),
    ];

    // Whoever is told all this is looked at, but now and then her eyes go to the fire while she looks for the words.
    private static readonly (float From, float To)[] LooksAway = [(29.6f, 31.2f), (36.4f, 38.1f), (53.4f, 55.0f), (68.9f, 70.4f)];

    // Heavy in her chair, sunk forward under the hood, one hand on its bone arm. The words push her head forward.
    private static readonly ClassicBearing[] Sunk =
    [
        new("Bip01 Spine", new(0, 0, 2), Wanders: new(.6f, 0, 1)),
        new("Bip01 Spine1", new(-3, 0, 2), Stresses: new(-1.5f, 0, 0), Wanders: new(1, 1, 1)),
        new("Bip01 Spine2", new(-6, 3, 2), Stresses: new(-2.5f, 0, 0), Wanders: new(1.2f, 1.5f, 1)),
        new("Bip01 L Clavicle", new(0, 0, -6)),
        new("Bip01 R Clavicle", new(0, 0, 5)),
        new("Bip01 R UpperArm", new(10, 0, 31), Stresses: new(1.5f, 0, 0)),
        new("Bip01 R Forearm", new(8, 0, -6)),
        new("Bip01 R Hand", new(0, 0, -14), Stresses: new(0, 0, 9), Wanders: new(0, 0, 4)),
        new("Bip01 Neck", new(-4, 3, 0), Stresses: new(-3, 0, 0), Wanders: new(1, 2, 1)),
        new("Bip01 Head", new(16, 2, -5), Stresses: new(-6, 2, 2), Wanders: new(2.2f, 4, 3)),
    ];

    // The sick children: one bent over with the head hanging, one who holds on to an aching arm and looks up.
    private static readonly ClassicBearing[] Bent =
    [
        new("Bip01 Spine1", new(-10, 0, 4), Wanders: new(2, 0, 1.5f)),
        new("Bip01 Spine2", new(-10, -8, 4), Wanders: new(2, 2, 1)),
        new("Bip01 Neck", new(-8, -8, 4), Wanders: new(1, 3, 1)),
        new("Bip01 Head", new(4, -24, 9), Wanders: new(3, 7, 4)),
    ];

    private static readonly ClassicBearing[] Weary =
    [
        new("Bip01 Spine1", new(-6, 0, -3), Wanders: new(2, 0, 1.5f)),
        new("Bip01 Spine2", new(-7, 6, -3), Wanders: new(2, 2, 1)),
        new("Bip01 Neck", new(-5, 4, -3), Wanders: new(1, 2, 1)),
        new("Bip01 Head", new(12, 4, -9), Wanders: new(2, 5, 3)),
    ];

    private readonly ClassicFilmVoice _voice = new();
    private readonly List<(OmniLight3D Light, float Energy)> _fires = [];
    private readonly List<(ClassicPlayerBody Body, ClassicActing Acting)> _children = [];
    private readonly List<Node3D> _flies = [];
    private readonly CameraAttributesPractical _lens = NativeHold.Keep(new CameraAttributesPractical { DofBlurFarTransition = .9f, DofBlurAmount = .07f });
    private Node3D _leftCloth = null!, _rightCloth = null!, _turning = null!;
    private OmniLight3D _spark = null!, _screenGlow = null!;
    private DirectionalLight3D _sun = null!;
    private ShaderMaterial _screen = null!;
    private ClassicPlayerBody _elder = null!;
    private ClassicActing _acting = null!;
    private ClassicCreatureBody _calf = null!;
    private float _shown;

    protected override void Build()
    {
        Furnish(Place(Tent, Indoors(new Color("6b4a35"), .10f)));
        Wither(Place(Garden, Indoors(new Color("39465c"), .10f)));
        People(Place(Village, Evening(), country, Field));
        Instruments(Place(Turntable, Indoors(new Color("3d4654"), .08f)));
        Camera.Attributes = _lens;
    }

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _voice.Hear(sound, format);

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var passed = Math.Max(0, seconds - _shown);
        _shown = seconds;
        Cut(seconds);
        Focus(seconds);
        foreach (var (light, energy) in _fires) light.LightEnergy = energy * Flicker(seconds + light.Position.X * 17);
        // Somebody draws the cloth aside, and it falls back behind them.
        var drawn = Mathf.SmoothStep(.8f, 3.2f, seconds) - Mathf.SmoothStep(5, 8, seconds);
        _leftCloth.Rotation = new(0, -1.25f * drawn, .05f * Mathf.Sin(seconds * 1.7f));
        _rightCloth.Rotation = new(0, 1.25f * drawn, .05f * Mathf.Sin(seconds * 1.5f + 1));
        Speak(at, passed);
        Suffer(seconds, passed);
        Turn(seconds);
        for (var fly = 0; fly < _flies.Count; fly++) _flies[fly].Position = Melon + Buzz(seconds, fly);
    }

    private void Speak(TimeSpan at, float passed)
    {
        var seconds = (float)at.TotalSeconds;
        _acting.Play(seconds, seconds < FallsSilent ? _voice.Loudness(at) : 0);
        var away = LooksAway.Sum(moment => Mathf.SmoothStep(moment.From, moment.From + .5f, seconds) - Mathf.SmoothStep(moment.To, moment.To + .4f, seconds));
        _elder.AttendTo(Camera.Position.Lerp(Hearth, .6f * away), passed);
        _elder.Shape(_voice.At(at));
        _spark.Position = Camera.Position + new Vector3(-.18f, .22f, 0);
    }

    private void Suffer(float seconds, float passed)
    {
        _calf.PublishPhase(null, seconds / 4 % 1);
        _calf.Rotation = new(0, .35f + .02f * Mathf.Sin(seconds * .7f), .025f * Mathf.Sin(seconds * 1.3f));
        foreach (var (body, acting) in _children)
        {
            acting.Play(seconds, loudness: 0);
            // The one who looks up finds whoever is watching.
            var watches = acting == _children[^1].Acting && seconds > 20.8f;
            body.AttendTo(watches ? Camera.Position : body.GlobalPosition + new Vector3(-.5f, .45f, 1), passed);
        }
    }

    private void Turn(float seconds)
    {
        _turning.Rotation = new(0, .75f - .13f * (seconds - KitShown), 0);
        var awake = Mathf.SmoothStep(ScreenWakes, ScreenWakes + .5f, seconds) * (.9f + .1f * Mathf.Sin(seconds * 31));
        _screen.SetShaderParameter("power", 6 * awake);
        _screenGlow.LightEnergy = .55f * awake;
    }

    // What the shot is about is sharp, and what lies behind it is not. Far away everything is.
    private void Focus(float seconds)
    {
        var place = Array.FindLast(Cuts, shot => shot.From <= seconds).Place;
        var subject = place switch { Tent => Face, Garden => Melon, _ => Kit };
        _lens.DofBlurFarEnabled = place != Village;
        _lens.DofBlurFarDistance = Camera.Position.DistanceTo(subject) + .22f;
    }

    private void Furnish(Node3D scene)
    {
        var tent = Stage.Own("film_elder_tent");
        (_leftCloth, _rightCloth) = (tent.GetNode<Node3D>("cloth_left"), tent.GetNode<Node3D>("cloth_right"));
        scene.AddChild(tent);
        // The sun stands behind the tent and glows faintly through single hides. Whatever is inside gets none of it.
        foreach (var surface in new[] { "tent_skins", "tent_hide" }) Thin(tent, surface, new Color(.62f, .36f, .17f));
        foreach (var part in tent.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>()) part.Layers |= Skins;
        scene.AddChild(new DirectionalLight3D { RotationDegrees = new(-32, 164, 0), LightColor = new("ffe6c4"), LightEnergy = .22f, LightCullMask = Skins, ShadowEnabled = false });
        Stand(scene, "film_low_table", new(-.42f, 0, -.52f), .3f);
        Stand(scene, "film_water_pipe", Pipe, -.4f);
        _elder = Person("fallout-2", "ahelder", "art/critters/nfprimaa.frm", idle: Seated);
        _elder.Position = Chair;
        _acting = new(_elder, Sunk);
        // A seat turns with whoever sits on it, and they look along their own forward axis.
        var chair = Stage.Own("film_bone_chair");
        chair.Rotation = new(0, Mathf.Pi, 0);
        var seat = new Node3D();
        seat.AddChild(chair);
        _elder.AttachStation(seat);
        scene.AddChild(_elder);
        _elder.Publish(false, 0, Vector3.Back);
        // One warm light comes through the hides from the front and above, so the hood lays its shadow over her eyes.
        scene.AddChild(Beam(Face + new Vector3(-.85f, 1.25f, 1.55f), Face + Vector3.Down * .06f, Hides, energy: 7, angle: 17, haze: .5f));
        // Day falls through the smoke hole onto the pipe, and a last cold light from behind cuts her out of the dark.
        scene.AddChild(Beam(Pipe + new Vector3(-.35f, 4.2f, .5f), Pipe + Vector3.Up * .5f, Daylight, energy: 6, angle: 9, haze: 2.5f));
        scene.AddChild(Beam(Face + new Vector3(-.95f, 1.05f, -1.1f), Face, Night, energy: 3, angle: 24, haze: .2f));
        Kindle(scene, Hearth, high: .42f, energy: .5f, range: 5);
        scene.AddChild(Smoke(Hearth + Vector3.Up * .4f));
        scene.AddChild(Motes(new(.35f, 1.7f, -.8f), around: new(.9f, 1.3f, .8f)));
        // Too weak to light anything, but wet eyes give it back.
        _spark = new OmniLight3D { LightColor = new("ffe2bd"), LightEnergy = .05f, LightSpecular = 12, OmniRange = 2.5f, ShadowEnabled = false, LightVolumetricFogEnergy = 0 };
        scene.AddChild(_spark);
    }

    // The melon rots at night-fall: one low light from behind runs over the cracked ground and glistens on what is wet.
    private void Wither(Node3D scene)
    {
        Stand(scene, "film_dead_garden", Vector3.Zero, 0);
        scene.AddChild(Beam(new(-1.5f, .95f, -.9f), Melon, new("ffb06a"), energy: 7, angle: 26, haze: .7f));
        scene.AddChild(Beam(new(1.1f, 1.2f, 1.2f), Melon, Night, energy: .8f, angle: 30, haze: .2f));
        scene.AddChild(Motes(Melon + Vector3.Up * .25f, around: new(.6f, .3f, .5f)));
        var black = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("0c0d10"), Roughness = .3f });
        var body = NativeHold.Keep(new SphereMesh { Radius = .0035f, Height = .007f, RadialSegments = 12, Rings = 6, Material = black });
        for (var fly = 0; fly < Flies; fly++) _flies.Add(new MeshInstance3D { Mesh = body });
        foreach (var fly in _flies) scene.AddChild(fly);
    }

    // A fly circles over what rots in loops that never close, each at its own height and pace.
    private static Vector3 Buzz(float seconds, int fly)
    {
        var time = seconds * (3.1f + .7f * fly) + fly * 2.4f;
        return new(.15f * Mathf.Sin(time) + .05f * Mathf.Sin(time * 2.7f), .10f + .02f * fly + .05f * Mathf.Sin(time * 1.6f), .13f * Mathf.Cos(time * .9f) + .04f * Mathf.Sin(time * 3.3f));
    }

    private void People(Node3D scene)
    {
        _sun = ClassicCountrySky.Sun();
        _sun.LookAtFromPosition(new(-.75f, .42f, .60f), Vector3.Zero);
        (_sun.LightColor, _sun.LightEnergy) = (new("ffdcae"), 1.9f);
        scene.AddChild(_sun);
        var gate = Land.Foot(Gate);
        Stand(scene, "film_temple_gate", gate, 0);
        foreach (var side in new[] { -2.38f, 2.38f }) Kindle(scene, gate + new Vector3(side, 3.75f, 2.02f), high: .7f, energy: 1.6f, range: 7);
        _calf = Stage.Assets.Animal("mabrom", Stage.Art) ?? throw new InvalidOperationException("The herd has no body.");
        _calf.Position = Land.Foot(Herd);
        _calf.Scale *= .72f;
        scene.AddChild(_calf);
        Child(scene, face: 1223852, girl: true, beside: .21f, Bent);
        Child(scene, face: 1172743, girl: false, beside: -.21f, Weary);
    }

    private void Child(Node3D scene, uint face, bool girl, float beside, ClassicBearing[] bearing)
    {
        var looks = new ClassicPerson("fallout-2", "", "a sick child of Arroyo", Female: girl, Age: "child", Face: face,
            Features: new() { ["CheeksHollow"] = 5, ["FaceGaunt"] = 4, ["SkinLight"] = 1, ["EyesLarge"] = 3 }, Wears: ["KIDOutfitWastelandChild01"], Paint: "sick_marks");
        var child = Stage.Assets.Humanoid("art/critters/nachldaa.frm", who: new($"film-child-{face}", 0, girl, ClassicKind.Child, false, looks))
            ?? throw new InvalidOperationException("The village has no children.");
        child.Position = Land.Foot(Children + new Vector3(beside, 0, beside * .3f));
        scene.AddChild(child);
        child.Publish(false, 0, Vector3.Back);
        _children.Add((child, new(child, bearing)));
    }

    private void Instruments(Node3D scene)
    {
        _turning = new Node3D();
        scene.AddChild(_turning);
        var dark = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("241c16"), Roughness = .55f });
        _turning.AddChild(new MeshInstance3D { Position = Vector3.Down * .03f, Mesh = NativeHold.Keep(new CylinderMesh { TopRadius = .40f, BottomRadius = .41f, Height = .06f, RadialSegments = 96, Material = dark }) });
        var kit = Stand(_turning, "film_garden_kit", Vector3.Zero, 0);
        _screen = Shine(kit, "Screen");
        _screen.SetShaderParameter("own", new Color("35e0cf"));
        _screenGlow = new OmniLight3D { Position = new(0, .22f, -.08f), LightColor = new("4ff0de"), OmniRange = .8f, ShadowEnabled = false };
        kit.AddChild(_screenGlow);
        // Warm from one side, cold from behind, and nothing at all around it.
        scene.AddChild(Beam(Kit + new Vector3(-1.1f, 1.3f, .7f), Kit, Hides, energy: 7, angle: 20, haze: .5f));
        scene.AddChild(Beam(Kit + new Vector3(1.3f, .9f, -1.2f), Kit, Night, energy: 7, angle: 20, haze: .4f));
        scene.AddChild(Motes(Kit + Vector3.Up * .2f, around: new(.6f, .4f, .5f)));
    }

    private void Kindle(Node3D scene, Vector3 at, float high, float energy, float range)
    {
        var light = new OmniLight3D { Position = at + Vector3.Up * high * .6f, LightColor = Fire, OmniRange = range, OmniAttenuation = 1.2f, ShadowEnabled = true, ShadowBias = .04f, LightVolumetricFogEnergy = .4f };
        scene.AddChild(light);
        scene.AddChild(ClassicFilmFire.Flames(at, high));
        _fires.Add((light, energy));
    }

    // Blue banks of cloud with the last warm light between them, over a land that already lies in shade.
    private static Godot.Environment Evening()
    {
        var air = ClassicCountrySky.Air();
        air.Sky = ClassicFilmSky.Evening(new(High: new("2b4c93"), Low: new("8fb4d4"), Glow: new("ffc27a"), Shaded: new("565a8c"), Lit: new("e2bfa8"), Cover: .55f), sun: new(.45f, .16f, -.85f));
        (air.AmbientLightColor, air.AmbientLightEnergy) = (new("7f8bb0"), .42f);
        (air.FogLightColor, air.AdjustmentSaturation) = (new("8f93ad"), .95f);
        return air;
    }
}
