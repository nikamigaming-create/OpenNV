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
    private const float Length = 77;
    private const string Seated = "idleanims/dynamicidle_chairsit.kf";
    // Flat ground south of the village, with the hills of the coast behind it.
    private static readonly Vector2 Field = new(172, 152);
    private static readonly Vector3 Chair = new(0, 0, -1.5f), Kit = new(0, .36f, 0), Garden = Vector3.Zero, Herd = new(16, 0, 3), Children = new(-15, 0, 4), Gate = new(0, 0, -46);
    private static readonly Color Fire = new("ffb27a"), Daylight = new("d9e2f0");

    private const uint Skins = 1 << 11;
    private const string Tent = "Tent", Village = "Village", Table = "Table";

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Tent, new(.25f, 1.55f, 5.6f), new(0, 1.1f, -1.4f), new(.12f, 1.3f, 1.75f), new(.05f, 1.0f, -1.4f), 40),
        new(10, Village, Garden + new Vector3(.75f, .42f, 1.35f), Garden + new Vector3(0, .12f, 0), Garden + new Vector3(.2f, .36f, 1.25f), Garden + new Vector3(-.05f, .12f, 0), 34),
        new(14, Village, Herd + new Vector3(.9f, .8f, 3.3f), Herd + new Vector3(0, .95f, 0), Herd + new Vector3(.65f, .78f, 3.0f), Herd + new Vector3(0, .95f, 0), 40),
        new(19, Village, Children + new Vector3(.25f, .95f, 1.75f), Children + new Vector3(0, .95f, 0), Children + new Vector3(.12f, .97f, 1.45f), Children + new Vector3(0, .97f, 0), 36),
        new(25, Tent, new(.62f, 1.22f, .25f), new(.02f, 1.16f, -1.4f), new(.40f, 1.22f, -.15f), new(.02f, 1.18f, -1.4f), 25),
        new(41.5f, Table, new(.5f, .95f, 1.0f), Kit + new Vector3(0, .16f, 0), new(-.28f, .8f, .72f), Kit + new Vector3(0, .2f, -.05f), 34),
        new(50, Tent, new(-.55f, 1.05f, .1f), new(-.02f, 1.17f, -1.4f), new(-.36f, 1.1f, -.2f), new(-.02f, 1.18f, -1.4f), 25),
        new(59.5f, Village, Gate + new Vector3(1.6f, 1.7f, 18), Gate + new Vector3(0, 4.6f, 0), Gate + new Vector3(.3f, 1.8f, 12.5f), Gate + new Vector3(0, 4.2f, 0), 45),
        new(66.5f, Tent, new(0, 1.2f, -.1f), new(0, 1.18f, -1.4f), new(0, 1.28f, .75f), new(0, 1.1f, -1.4f), 28),
    ];

    private readonly ClassicFilmVoice _voice = new();
    private readonly List<(OmniLight3D Light, float Energy)> _fires = [];
    private readonly List<ClassicPlayerBody> _children = [];
    private Node3D _leftCloth = null!, _rightCloth = null!, _kit = null!;
    private ClassicPlayerBody _elder = null!;
    private ClassicCreatureBody _calf = null!;
    private float _shown;

    protected override void Build()
    {
        Furnish(Place(Tent, Indoors(new Color("5f5148"), .3f)));
        People(Place(Village, ClassicCountrySky.Air(), country, Field));
        Instruments(Place(Table, Indoors(new Color("3d4654"), .22f)));
    }

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _voice.Hear(sound, format);

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var passed = Math.Max(0, seconds - _shown);
        _shown = seconds;
        Cut(seconds);
        foreach (var (light, energy) in _fires) light.LightEnergy = energy * Flicker(seconds + light.Position.X * 17);
        // Somebody draws the cloth aside, and it falls back behind them.
        var drawn = Mathf.SmoothStep(.4f, 2.6f, seconds) - Mathf.SmoothStep(4.5f, 8, seconds);
        _leftCloth.Rotation = new(0, -1.25f * drawn, .05f * Mathf.Sin(seconds * 1.7f));
        _rightCloth.Rotation = new(0, 1.25f * drawn, .05f * Mathf.Sin(seconds * 1.5f + 1));
        _elder.AttendTo(Camera.Position, passed);
        _elder.Say(seconds < Length - 3 ? seconds : null, Length);
        _elder.Shape(_voice.At(at));
        _calf.PublishPhase(null, seconds / 4 % 1);
        _calf.Rotation = new(0, .35f, .02f * Mathf.Sin(seconds * 1.3f));
        // One of them looks up in the middle of the picture.
        for (var child = 0; child < _children.Count; child++)
            _children[child].AttendTo(child == 1 && seconds > 21.5f ? Camera.Position : _children[child].GlobalPosition + new Vector3(.1f, .1f, 1), passed);
        _kit.Rotation = new(0, .5f - .11f * (seconds - 41.5f), 0);
    }

    private void Furnish(Node3D scene)
    {
        var tent = Stage.Own("film_elder_tent");
        (_leftCloth, _rightCloth) = (tent.GetNode<Node3D>("cloth_left"), tent.GetNode<Node3D>("cloth_right"));
        scene.AddChild(tent);
        // The sun stands behind the tent and shines through single hides. Whatever is inside gets none of it.
        foreach (var surface in new[] { "tent_skins", "tent_hide" }) Thin(tent, surface, new Color(.62f, .36f, .17f));
        foreach (var part in tent.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>()) part.Layers |= Skins;
        scene.AddChild(new DirectionalLight3D { RotationDegrees = new(-32, 164, 0), LightColor = new("ffe6c4"), LightEnergy = 1.9f, LightCullMask = Skins, ShadowEnabled = false });
        Stand(scene, "film_low_table", new(0, 0, -.6f), 0);
        Stand(scene, "film_water_pipe", new(.95f, 0, -1.2f), -.4f);
        _elder = Person("fallout-2", "ahelder", "art/critters/nfprimaa.frm", idle: Seated);
        _elder.Position = Chair;
        // A seat turns with whoever sits on it, and they look along their own forward axis.
        var chair = Stage.Own("film_bone_chair");
        chair.Rotation = new(0, Mathf.Pi, 0);
        var seat = new Node3D();
        seat.AddChild(chair);
        _elder.AttachStation(seat);
        scene.AddChild(_elder);
        _elder.Publish(false, 0, Vector3.Back);
        // Day falls through the smoke hole and past the cloth. The fire warms one side of her face.
        scene.AddChild(Beam(new(-.5f, 4.6f, .2f), new(-.1f, .9f, -1.3f), Daylight, energy: 7.5f, angle: 24, haze: 3));
        scene.AddChild(Beam(new(-1.2f, 2.2f, 5), new(.2f, 1, -1.4f), Daylight, energy: 2.6f, angle: 26, haze: .6f));
        Kindle(scene, new(1.5f, .22f, -.4f), energy: 1.9f, range: 6);
        scene.AddChild(Smoke(new(1.5f, .5f, -.4f)));
        scene.AddChild(Motes(new(-.2f, 1.9f, -.7f), around: new(.9f, 1.4f, .9f)));
    }

    private void People(Node3D scene)
    {
        var sun = ClassicCountrySky.Sun();
        sun.RotationDegrees = new(-24, -58, 0);
        sun.LightColor = new Color("f3e2c8");
        scene.AddChild(sun);
        Stand(scene, "film_dead_garden", Land.Foot(Garden), 0);
        var gate = Land.Foot(Gate);
        Stand(scene, "film_temple_gate", gate, 0);
        foreach (var side in new[] { -2.38f, 2.38f }) Kindle(scene, gate + new Vector3(side, 3.9f, 2.02f), energy: 1.6f, range: 7);
        _calf = Stage.Assets.Animal("mabrom", Stage.Art) ?? throw new InvalidOperationException("The herd has no body.");
        _calf.Position = Land.Foot(Herd);
        _calf.Scale *= .72f;
        scene.AddChild(_calf);
        foreach (var (face, girl, beside) in new[] { (1172743u, false, -.2f), (1223852u, true, .2f) })
        {
            var child = Stage.Assets.Humanoid("art/critters/nachldaa.frm", who: new($"film-child-{face}", 0, girl, ClassicKind.Child, false,
                new("fallout-2", "", "a sick child of Arroyo", Female: girl, Age: "child", Face: face, Features: new() { ["CheeksHollow"] = 4, ["FaceGaunt"] = 3, ["SkinLight"] = 3 }, Wears: ["KIDOutfitWastelandChild01"])))
                ?? throw new InvalidOperationException("The village has no children.");
            child.Position = Land.Foot(Children + new Vector3(beside, 0, beside * .3f));
            scene.AddChild(child);
            child.Publish(false, 0, Vector3.Back);
            _children.Add(child);
        }
    }

    private void Instruments(Node3D scene)
    {
        Stand(scene, "film_low_table", Vector3.Zero, .4f);
        _kit = Stand(scene, "film_garden_kit", Kit, 0);
        scene.AddChild(Beam(new(-1.4f, 2.6f, 1.2f), Kit, Daylight, energy: 6, angle: 20, haze: .8f));
        scene.AddChild(Beam(new(1.9f, 1.4f, -1.6f), Kit, new Color("9db4d8"), energy: 5, angle: 22, haze: .4f));
        scene.AddChild(new OmniLight3D { Position = Kit + new Vector3(0, .3f, .25f), LightColor = new Color("7dffb0"), LightEnergy = .12f, OmniRange = .9f });
    }

    private void Kindle(Node3D scene, Vector3 at, float energy, float range)
    {
        var light = new OmniLight3D { Position = at + Vector3.Up * .4f, LightColor = Fire, OmniRange = range, OmniAttenuation = 1.2f, ShadowEnabled = true, ShadowBias = .04f, LightVolumetricFogEnergy = .4f };
        scene.AddChild(light);
        scene.AddChild(Flames(at));
        _fires.Add((light, energy));
    }
}
