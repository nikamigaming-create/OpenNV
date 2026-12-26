using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// Before the Temple of Trials: the Elder of Arroyo tells in her tent what the village suffers from, what could help it
/// and who has to go and find it. Everything is dim and nearly without colour, but for the sky over the herd and the children.
/// </summary>
internal sealed partial class ClassicElderFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, Length, darkens: 1.6f)
{
    private const float Length = 77, FallsSilent = Length - 3.5f;
    private const float KitShown = 41.5f, ScreenWakes = 47;
    private const float FirstShown = 10, ClosesIn = 66;
    private const int Flies = 3;
    private const string Seated = "idleanims/dynamicidle_chairsit.kf";
    private const string Tent = "Tent", Garden = "Garden", Village = "Village", Turntable = "Turntable", Temple = "Temple";

    // Flat ground south of the village, with the hills of the coast behind it.
    private static readonly Vector2 Field = new(172, 152);
    private static readonly Vector3 Chair = new(0, 0, -1.63f), Face = new(.05f, 1.12f, -1.28f), Hearth = new(1.5f, .12f, -.4f), Pipe = new(.94f, 0, -1.55f);
    private static readonly Vector3 Melon = new(0, .08f, 0), Kit = new(0, .21f, -.05f), Herd = new(16, 0, 3), Children = new(-15, 0, 4);
    private static readonly Color Lamp = new("ffe9cf"), Dusk = new("c6d0de"), Night = new("a3b4d2");

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Tent, new(.62f, 1.20f, 1.95f), new(.56f, .84f, -1.3f), new(.46f, 1.14f, .95f), new(.42f, .88f, -1.3f), 31),
        new(10, Garden, Melon + new Vector3(.12f, .32f, .80f), Melon + new Vector3(.03f, .02f, 0), Melon + new Vector3(.02f, .29f, .72f), Melon + new Vector3(.01f, .02f, 0), 34, Dissolves: 1.2f),
        new(14, Village, Herd + new Vector3(.30f, .22f, 1.72f), Herd + new Vector3(.10f, .80f, 0), Herd + new Vector3(.16f, .20f, 1.45f), Herd + new Vector3(.02f, .80f, 0), 42),
        new(18.7f, Village, Children + new Vector3(.055f, 1.16f, .62f), Children + new Vector3(.045f, 1.150f, 0), Children + new Vector3(.045f, 1.15f, .70f), Children + new Vector3(.040f, 1.145f, 0), 25, Dissolves: 1.1f),
        new(24.6f, Tent, Face + new Vector3(.14f, .03f, .98f), Face + new Vector3(.075f, .015f, 0), Face + new Vector3(.11f, .02f, .90f), Face + new Vector3(.070f, .015f, 0), 15, Dissolves: 1.1f),
        new(KitShown, Turntable, Kit + new Vector3(.38f, .27f, .60f), Kit + new Vector3(0, .02f, 0), Kit + new Vector3(.16f, .24f, .56f), Kit + new Vector3(0, .035f, 0), 36),
        new(50, Tent, Face + new Vector3(.05f, .03f, .92f), Face + new Vector3(.070f, .015f, 0), Face + new Vector3(.09f, .02f, .82f), Face + new Vector3(.065f, .015f, 0), 15),
        new(59.2f, Temple, new(.5f, 2.3f, 9.6f), new(.1f, 3.9f, 0), new(.2f, 2.5f, 7.8f), new(0, 3.8f, 0), 44, Dissolves: 1.2f),
        new(66, Tent, Face + new Vector3(.11f, .02f, .86f), Face + new Vector3(.070f, .015f, 0), Face + new Vector3(.05f, .03f, .62f), Face + new Vector3(.045f, .040f, 0), 15, Dissolves: 1.2f),
    ];

    // Whoever is told all this is looked at, but now and then her eyes go aside while she looks for the words.
    private static readonly (float From, float To)[] LooksAway = [(29.6f, 31.2f), (36.4f, 38.1f), (53.4f, 55.0f), (68.9f, 70.4f)];

    // Heavy in her chair, sunk forward under the hood, with both hands on its bone arms. The words push her head forward.
    private static readonly ClassicBearing[] Sunk =
    [
        new("Bip01 Spine", new(-3, 0, 2), Wanders: new(.6f, 0, .8f)),
        new("Bip01 Spine1", new(-7, 0, 2), Stresses: new(-1.2f, 0, 0), Wanders: new(.8f, .8f, .8f)),
        new("Bip01 Spine2", new(-9, 3, 2), Stresses: new(-2, 0, 0), Wanders: new(1, 1.2f, .8f)),
        new("Bip01 L Clavicle", new(0, 0, 4)),
        new("Bip01 R Clavicle", new(0, 0, 5)),
        new("Bip01 L UpperArm", new(26, 13, -68)),
        new("Bip01 L Forearm", new(35, -2, 33)),
        new("Bip01 L Hand", new(4, 11, -31), Stresses: new(-9, 0, 0), Wanders: new(3, 0, 0)),
        new("Bip01 R UpperArm", new(8, -35, 56)),
        new("Bip01 R Forearm", new(38, 9, -39)),
        new("Bip01 R Hand", new(21, -23, 31)),
        new("Bip01 Neck", new(-8, 3, 0), Stresses: new(-3, 0, 0), Wanders: new(1, 2, 1)),
        new("Bip01 Head", new(13, 2, -5), Stresses: new(-6, 2, 2), Wanders: new(2, 3.5f, 3)),
    ];

    // The sick children: too tired to hold up their heads. One lets it hang, the other looks at whoever has come.
    private static readonly ClassicBearing[] Bent =
    [
        new("Bip01 Spine1", new(-10, 0, 4), Wanders: new(2, 0, 1.5f)),
        new("Bip01 Spine2", new(-10, -8, 4), Wanders: new(2, 2, 1)),
        new("Bip01 Neck", new(-6, -3, 2), Wanders: new(.8f, 1, .6f)),
        new("Bip01 Head", new(-12, -4, 4), Wanders: new(1.5f, 2, 1.5f)),
    ];

    private static readonly ClassicBearing[] Weary =
    [
        new("Bip01 Spine1", new(-6, 0, -3), Wanders: new(2, 0, 1.5f)),
        new("Bip01 Spine2", new(-7, 6, -3), Wanders: new(2, 2, 1)),
        new("Bip01 Neck", new(-4, 2, -1), Wanders: new(.8f, 1, .6f)),
        new("Bip01 Head", new(-7, 2, -4), Wanders: new(1.5f, 2, 1.5f)),
    ];

    private readonly ClassicFilmVoice _voice = new();
    private readonly List<(OmniLight3D Light, float Energy)> _fires = [];
    private readonly List<(ClassicPlayerBody Body, ClassicActing Acting, Vector3 Face)> _children = [];
    private readonly List<Node3D> _flies = [];
    private readonly CameraAttributesPractical _lens = NativeHold.Keep(new CameraAttributesPractical { DofBlurFarTransition = .8f, DofBlurAmount = .06f });
    private Node3D _cloth = null!, _turning = null!;
    private SpotLight3D _mouthLight = null!, _wholeFace = null!;
    private OmniLight3D _spark = null!, _screenGlow = null!;
    private ShaderMaterial _screen = null!;
    private ClassicPlayerBody _elder = null!;
    private ClassicActing _acting = null!;
    private ClassicCreatureBody _calf = null!;
    private bool _gathered;
    private float _shown;

    protected override void Build()
    {
        Furnish(Place(Tent, Dim(new Color("767b80"), .13f)));
        Wither(Place(Garden, Dim(new Color("5b6470"), .08f)));
        People(Place(Village, Evening(), country, Field));
        var instruments = Dim(new Color("4a525c"), .05f);
        instruments.AdjustmentSaturation = .9f;
        Instruments(Place(Turntable, instruments));
        Guard(Place(Temple, Dim(new Color("7d8794"), .09f)));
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
        // Somebody draws the cloth aside, and it swings after the hand that does it.
        var drawn = Mathf.SmoothStep(.6f, 4.8f, seconds);
        _cloth.Position = new(Mathf.Lerp(-.05f, 1.75f, drawn), 2.12f, 1.25f);
        _cloth.Rotation = new(0, .25f * Mathf.Sin(drawn * Mathf.Pi) + .02f * Mathf.Sin(seconds * 1.7f), .08f * Mathf.Sin(drawn * Mathf.Pi));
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
        _elder.Watch(Camera.Position.Lerp(Hearth, .2f * away), passed);
        _elder.Shape(_voice.At(at));
        // The low light goes with her face, however she sways.
        var face = _elder.FacePosition;
        // At the end, when she is nearest, it has climbed to her nose and her cheek.
        var climbs = .007f * Mathf.SmoothStep(ClosesIn, ClosesIn + 6, seconds);
        _mouthLight.LookAtFromPosition(face + new Vector3(-.50f, -.04f, .74f), face + new Vector3(-.014f, .014f + climbs, .10f));
        // From afar the whole face has to come out of the dark. Close by it stays in it.
        _wholeFace.LookAtFromPosition(face + new Vector3(-.75f, .30f, 1.30f), face);
        _wholeFace.LightEnergy = seconds < FirstShown ? 1.5f : 0;
        _spark.Position = Camera.Position + new Vector3(-.18f, .22f, 0);
    }

    private void Suffer(float seconds, float passed)
    {
        _calf.PublishPhase(null, seconds / 4 % 1);
        _calf.Rotation = new(0, -1.15f + .03f * Mathf.Sin(seconds * .7f), .025f * Mathf.Sin(seconds * 1.3f));
        foreach (var (body, acting, _) in _children)
        {
            acting.Play(seconds, loudness: 0);
            // Both look past whoever is watching, and a little down.
            body.Watch(Camera.Position + new Vector3(.42f, -.10f, 0), passed);
        }
        Gather();
    }

    // Only the faces are seen, so the children are put where their faces should be, however they hold themselves.
    private void Gather()
    {
        if (_gathered) return;
        foreach (var (body, _, face) in _children) body.Position += face - body.FacePosition;
        _gathered = true;
    }

    private void Turn(float seconds)
    {
        _turning.Rotation = new(0, .75f - .13f * (seconds - KitShown), 0);
        var awake = Mathf.SmoothStep(ScreenWakes, ScreenWakes + .5f, seconds) * (.9f + .1f * Mathf.Sin(seconds * 31));
        _screen.SetShaderParameter("power", .5f * awake);
        _screenGlow.LightEnergy = .12f * awake;
    }

    // What the shot is about is sharp, and what lies behind it is not. Far away everything is.
    private void Focus(float seconds)
    {
        var place = Array.FindLast(Cuts, shot => shot.From <= seconds).Place;
        var subject = place switch { Tent => Face, Garden => Melon, _ => Kit };
        _lens.DofBlurFarEnabled = place is not (Village or Temple);
        _lens.DofBlurFarDistance = Camera.Position.DistanceTo(subject) + .55f;
    }

    private void Furnish(Node3D scene)
    {
        var tent = Stage.Own("film_elder_tent");
        scene.AddChild(tent);
        // One of the two door cloths hangs close before whoever comes in.
        _cloth = tent.GetNode<Node3D>("cloth_left");
        // Two more of them are hung up behind her chair.
        foreach (var (at, turn) in new[] { (new Vector3(-.95f, 2.12f, -2.42f), .10f), (new(.22f, 2.12f, -2.46f), -.12f) })
        {
            var curtain = (Node3D)_cloth.Duplicate();
            (curtain.Position, curtain.Rotation, curtain.Scale) = (at, new(0, turn, 0), new(1.15f, 1, 1.6f));
            scene.AddChild(curtain);
        }
        Stand(scene, "film_low_table", new(-.42f, 0, -.32f), .12f).Scale = Vector3.One * 1.5f;
        Stand(scene, "film_water_pipe", Pipe, -.4f);
        _elder = Person("fallout-2", "ahelder", "art/critters/nfprimaa.frm", idle: Seated);
        _elder.Position = Chair;
        _acting = new(_elder, Sunk);
        // A seat turns with whoever sits on it, and they look along their own forward axis.
        var chair = Stage.Own("film_bone_chair");
        var blanket = Stage.Own("film_lap_blanket");
        chair.Rotation = blanket.Rotation = new(0, Mathf.Pi, 0);
        var seat = new Node3D();
        seat.AddChild(chair);
        seat.AddChild(blanket);
        _elder.AttachStation(seat);
        scene.AddChild(_elder);
        _elder.Publish(false, 0, Vector3.Back);
        // One light stands high at her side and touches only the outside of the hood. Another, low and narrow, finds the mouth and the chin.
        scene.AddChild(Beam(Face + new Vector3(-1.1f, 1.5f, .30f), Face + new Vector3(0, .16f, -.05f), new("ffd6a0"), energy: 1.1f, angle: 12, haze: .05f));
        _mouthLight = Beam(Face + new Vector3(-.60f, -.20f, .66f), Face, new("ffdcb0"), energy: 1.6f, angle: 3.5f, haze: 0);
        _mouthLight.SpotRange = 1.4f;
        scene.AddChild(_mouthLight);
        _wholeFace = Beam(Face + new Vector3(-.75f, .30f, 1.30f), Face, Lamp, energy: 0, angle: 4.2f, haze: 0);
        scene.AddChild(_wholeFace);
        // A third falls on her lap and the table before it, and a fourth along the door cloth.
        scene.AddChild(Beam(new(-1.2f, 2.4f, .7f), new(-.05f, .60f, -1.0f), Lamp, energy: 1.2f, angle: 19, haze: .03f));
        scene.AddChild(Beam(new(2.3f, 1.9f, 2.4f), new(.1f, 1.3f, 1.25f), Dusk, energy: 1.6f, angle: 34, haze: 0));
        // A last one, dull and small, falls on the staff of her chair, which stands beside her face.
        scene.AddChild(Beam(new(1.1f, 1.9f, -.7f), new(.34f, 1.17f, -2.1f), Lamp, energy: .45f, angle: 7, haze: 0));
        // The rest of the tent has only what comes through the hides: a grey wall behind her, and the pipe a little brighter.
        scene.AddChild(Beam(new(-1.5f, 2.7f, 2.4f), new(.5f, .9f, -2.4f), Dusk, energy: 1.6f, angle: 42, haze: .03f));
        scene.AddChild(Beam(Pipe + new Vector3(-.45f, 2.6f, .75f), Pipe + Vector3.Up * .35f, Dusk, energy: 1.8f, angle: 11, haze: .03f));
        scene.AddChild(Beam(Face + new Vector3(-.95f, 1.05f, -1.1f), Face, Night, energy: .8f, angle: 24, haze: .03f));
        // Just enough to find her eyes in the dark of the hood, where they are wet and give it back.
        _spark = new OmniLight3D { LightColor = Lamp, LightEnergy = .10f, LightSpecular = 6, OmniRange = 2.5f, ShadowEnabled = false, LightVolumetricFogEnergy = 0 };
        scene.AddChild(_spark);
    }

    // The melon rots at night-fall, in one low light that glistens on whatever is wet.
    private void Wither(Node3D scene)
    {
        var garden = Stand(scene, "film_rotten_melon", Vector3.Zero, 0);
        scene.AddChild(Beam(new(-.75f, 1.20f, .80f), Melon, new("ffdfae"), energy: 1.3f, angle: 24, haze: .05f));
        scene.AddChild(Beam(new(.9f, .7f, -1.1f), Melon, Night, energy: .5f, angle: 26, haze: .05f));
        // One fly sits on the rind, and others like it are about.
        var fly = garden.GetNode<Node3D>("fly");
        for (var one = 0; one < Flies; one++) _flies.Add((Node3D)fly.Duplicate());
        foreach (var one in _flies) scene.AddChild(one);
    }

    // A fly circles over what rots in loops that never close, each at its own height and pace.
    private static Vector3 Buzz(float seconds, int fly)
    {
        var time = seconds * (3.1f + .7f * fly) + fly * 2.4f;
        return new(.15f * Mathf.Sin(time) + .05f * Mathf.Sin(time * 2.7f), .10f + .02f * fly + .05f * Mathf.Sin(time * 1.6f), .13f * Mathf.Cos(time * .9f) + .04f * Mathf.Sin(time * 3.3f));
    }

    private void People(Node3D scene)
    {
        var sun = ClassicCountrySky.Sun();
        sun.LookAtFromPosition(new(-.70f, .45f, .62f), Vector3.Zero);
        (sun.LightColor, sun.LightEnergy) = (new("eee6b0"), 2);
        scene.AddChild(sun);
        _calf = Stage.Assets.Animal("mabrom", Stage.Art) ?? throw new InvalidOperationException("The herd has no body.");
        _calf.Position = Land.Foot(Herd);
        _calf.Scale *= .72f;
        scene.AddChild(_calf);
        Child(scene, face: 1223852, girl: true, seen: Children + new Vector3(.135f, 1.115f, -.01f), Bent);
        Child(scene, face: 1172743, girl: false, seen: Children + new Vector3(-.105f, 1.145f, -.10f), Weary);
    }

    private void Child(Node3D scene, uint face, bool girl, Vector3 seen, ClassicBearing[] bearing)
    {
        var looks = new ClassicPerson("fallout-2", "", "a sick child of Arroyo", Female: girl, Age: "child", Face: face,
            Features: new() { ["CheeksHollow"] = 5, ["FaceGaunt"] = 4, ["SkinLight"] = 1, ["EyesLarge"] = 3 }, Wears: ["KIDOutfitWastelandChild01"], Paint: "sick_marks");
        var child = Stage.Assets.Humanoid("art/critters/nachldaa.frm", who: new($"film-child-{face}", 0, girl, ClassicKind.Child, false, looks))
            ?? throw new InvalidOperationException("The village has no children.");
        child.Position = Land.Foot(Children);
        scene.AddChild(child);
        child.Publish(false, 0, new(.55f, 0, .83f));
        _children.Add((child, new(child, bearing), seen with { Y = child.Position.Y + seen.Y }));
    }

    private void Instruments(Node3D scene)
    {
        _turning = new Node3D();
        scene.AddChild(_turning);
        var dark = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("241c16"), Roughness = .55f });
        _turning.AddChild(new MeshInstance3D { Position = Vector3.Down * .03f, Mesh = NativeHold.Keep(new CylinderMesh { TopRadius = .40f, BottomRadius = .41f, Height = .06f, RadialSegments = 96, Material = dark }) });
        var kit = Stand(_turning, "film_garden_kit", Vector3.Zero, 0);
        _screen = Shine(kit, "Screen");
        _screen.SetShaderParameter("own", new Color("00b09c"));
        _screenGlow = new OmniLight3D { Position = new(0, .24f, .02f), LightColor = new("20e0cc"), LightSpecular = 0, OmniRange = .6f, ShadowEnabled = false };
        kit.AddChild(_screenGlow);
        scene.AddChild(Beam(Kit + new Vector3(-.9f, .9f, .7f), Kit, new("ffcf94"), energy: 2.4f, angle: 20, haze: .03f));
        scene.AddChild(Beam(Kit + new Vector3(1.0f, .9f, -1.0f), Kit, Night, energy: .8f, angle: 20, haze: .03f));
    }

    // The gate lies in the dark of its gorge. The last grey light touches one tower, and two bowls smoulder beside the door.
    private void Guard(Node3D scene)
    {
        Stand(scene, "film_temple_gate", Vector3.Zero, 0);
        scene.AddChild(Beam(new(8, 9, 12), new(.5f, 3, 0), new("dccfb4"), energy: 5, angle: 30, haze: .02f));
        foreach (var side in new[] { -2.38f, 2.38f })
        {
            var at = new Vector3(side, 3.75f, 2.02f);
            var light = new OmniLight3D { Position = at + Vector3.Up * .4f, LightColor = new("ff9a54"), OmniRange = 4, OmniAttenuation = 1.2f, ShadowEnabled = true, ShadowBias = .04f };
            scene.AddChild(light);
            scene.AddChild(ClassicFilmFire.Flames(at, high: .3f, power: .5f));
            _fires.Add((light, .18f));
        }
    }

    // A place with next to no light and next to no colour.
    private static Godot.Environment Dim(Color ambient, float energy)
    {
        var air = Indoors(ambient, energy);
        (air.AdjustmentSaturation, air.VolumetricFogDensity) = (.5f, .008f);
        return air;
    }

    // Blue banks of cloud with the last warm light between them, over a land that already lies in shade.
    private static Godot.Environment Evening()
    {
        var air = ClassicCountrySky.Air();
        air.Sky = ClassicFilmSky.Evening(new(High: new("0b2f96"), Low: new("4a8ccc"), Glow: new("6e5530"), Shaded: new("343c80"), Lit: new("8d84a4"), Cover: .66f), sun: new(.45f, .16f, -.85f));
        (air.AmbientLightColor, air.AmbientLightEnergy) = (new("7f8bb0"), .22f);
        (air.FogLightColor, air.AdjustmentSaturation) = (new("7f8fb8"), .58f);
        return air;
    }
}
