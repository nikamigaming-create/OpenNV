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
    private const float DoorPulls = 84.6f, DoorRolls = 88.2f, DoorRests = 93.5f, AlarmBegins = 82, LampsBegin = 69.5f, LampEvery = 1.05f;
    private const float WheelRadius = 1.98f, PullsBy = .9f, RollsBy = 4.4f;
    private const string Corridor = "Corridor", Chip = "Chip", Plant = "Plant", Map = "Map", Entrance = "Entrance";
    private static readonly Vector3 Face = new(0, 1.58f, 0), DoorWay = new(0, 2.1f, -10);
    private static readonly Color Tube = new("dfe9ff"), Warm = new("ffd9a0"), Alarm = new("ff2f1c"), Steel = new("8fa3b8");

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Corridor, Face + new Vector3(.22f, .0f, 1.45f), Face + new Vector3(.05f, -.05f, 0), Face + new Vector3(.12f, .01f, 1.1f), Face + new Vector3(.02f, -.03f, 0), 28),
        new(8.9f, Chip, new(.12f, .16f, .52f), Vector3.Zero, new(-.10f, .10f, .40f), Vector3.Zero, 34),
        new(19.5f, Plant, new(.42f, 1.5f, -3.6f), new(0, 1.55f, -9), new(.1f, 1.5f, .6f), new(.1f, 1.5f, -9), 40),
        new(26.6f, Corridor, Face + new Vector3(-.62f, -.02f, .85f), Face + new Vector3(-.02f, -.03f, 0), Face + new Vector3(-.40f, .0f, .92f), Face + new Vector3(0, -.02f, 0), 27),
        new(41, Map, new(-.34f, 1.42f, .46f), new(-.12f, .88f, -.02f), new(.12f, 1.24f, .34f), new(.08f, .88f, -.06f), 36),
        new(54.5f, Corridor, Face + new Vector3(.10f, .0f, .98f), Face + new Vector3(.0f, -.02f, 0), Face + new Vector3(.16f, .02f, 1.5f), Face + new Vector3(.02f, -.06f, 0), 28),
        new(63, Entrance, new(0, 1.62f, 10), new(0, 1.7f, -10), new(0, 1.62f, 7.6f), new(0, 1.8f, -10), 48),
        new(79, Entrance, new(-.35f, 1.5f, 3.1f), new(-1.5f, 1.25f, 2), new(-.45f, 1.45f, 2.9f), new(-1.5f, 1.25f, 2), 38),
        new(82, Entrance, new(.7f, 1.35f, 5.2f), new(0, 2.0f, -10), new(.62f, 1.38f, 4.7f), new(0, 2.0f, -10), 44),
        new(84, Entrance, new(-1.25f, 1.55f, -5.4f), new(.7f, 2.0f, -10), new(-1.2f, 1.6f, -5.8f), new(1.1f, 2.0f, -10), 58),
        new(94, Entrance, new(0, 1.62f, -2), new(0, 1.8f, -14), new(0, 1.62f, -13.6f), new(0, 1.7f, -26), 54),
    ];

    private readonly ClassicFilmVoice _voice = new();
    private readonly List<(OmniLight3D Light, ShaderMaterial Tube)> _lamps = [], _warnings = [];
    private ClassicPlayerBody _overseer = null!, _engineer = null!;
    private ClassicWaterRoom _plant = null!;
    private Node3D _chip = null!, _door = null!;
    private OmniLight3D _screen = null!, _bulb = null!;
    private Transform3D _shut;
    private float _shown;

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _voice.Hear(sound, format);

    protected override void Build()
    {
        Office(Place(Corridor, Indoors(new Color("4a5560"), .32f)));
        Board(Place(Chip, Indoors(new Color("35404c"), .25f)));
        WaterPlant(Place(Plant, ClassicWaterFilm.Air()));
        MapTable(Place(Map, Indoors(new Color("4a4238"), .22f)));
        WayOut(Place(Entrance, Indoors(new Color("39434e"), .16f)));
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var passed = Math.Max(0, seconds - _shown);
        _shown = seconds;
        Cut(seconds);
        _overseer.AttendTo(Camera.Position + new Vector3(.05f, 0, 0), passed);
        _overseer.Say(seconds is > 1.6f and < 60.7f ? seconds : null, Lasts);
        _overseer.Shape(_voice.At(at));
        _chip.Rotation = new(.35f + .1f * Mathf.Sin(seconds * .7f), -.9f + .16f * (seconds - 8.9f), 0);
        // A tired tube in the corridor and a bulb over the map, neither quite steady.
        _bulb.LightEnergy = 1.5f * (.96f + .04f * Mathf.Sin(seconds * 9));
        _engineer.Publish(false, seconds / 3 % 1, Vector3.Right);
        _plant.Advance(seconds);
        LightTheWay(seconds);
        MoveDoor(seconds);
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
        Shine(corridor, "lamp_glow").SetShaderParameter("power", 2.4f);
        foreach (var lamp in Named(corridor, "lamp_*"))
            scene.AddChild(new OmniLight3D { Position = lamp.Position + Vector3.Down * .15f, LightColor = Tube, LightEnergy = .55f, OmniRange = 6, LightVolumetricFogEnergy = .5f });
        _overseer = Person("fallout-1", "over", "art/critters/nmoveraa.frm");
        scene.AddChild(_overseer);
        _overseer.Publish(false, 0, Vector3.Back);
        // Light from above leaves the eyes in shade. A colder one cuts the shoulders out of the corridor.
        scene.AddChild(Beam(new(-.35f, 3.0f, .7f), Face + new Vector3(0, -.1f, 0), Warm, energy: 4.2f, angle: 26, haze: .5f));
        scene.AddChild(Beam(new(1.1f, 2.5f, -1.6f), Face, Tube, energy: 5, angle: 28, haze: .4f));
        scene.AddChild(new OmniLight3D { Position = Face + new Vector3(.5f, -.35f, 1), LightColor = Steel, LightEnergy = .22f, OmniRange = 2.4f });
    }

    private void Board(Node3D scene)
    {
        _chip = Stand(scene, "film_water_chip", Vector3.Zero, 0);
        Shine(_chip, "valve_glow").SetShaderParameter("power", 3);
        Glaze(_chip, "valve_glass");
        scene.AddChild(Beam(new(-.7f, .9f, .7f), Vector3.Zero, Warm, energy: 5, angle: 22, haze: .5f));
        scene.AddChild(Beam(new(.8f, .5f, -.7f), Vector3.Zero, new("7fb4ff"), energy: 6, angle: 24, haze: .5f));
        scene.AddChild(Motes(new(0, 0, -.2f), around: new(.5f, .3f, .3f)));
    }

    private void WaterPlant(Node3D scene)
    {
        scene.AddChild(_plant = new(Stage, left: 1));
        _engineer = Stage.Assets.Humanoid("art/critters/nmvaltaa.frm", who: new("film-engineer", 3, false, ClassicKind.Man, false, null)) ?? throw new InvalidOperationException("The vault has no engineer.");
        _engineer.Position = new(1.15f, 0, .1f);
        scene.AddChild(_engineer);
    }

    // The country above as somebody once drew it, spread out under a lamp, with a pin where help may be.
    private void MapTable(Node3D scene)
    {
        const float Top = .87f;
        Stand(scene, "metal_desk", Vector3.Zero, 0);
        var (picture, _) = Stage.Art.Frame("art/intrface/worldmap.frm");
        var paper = NativeHold.Keep(new StandardMaterial3D { AlbedoTexture = picture, AlbedoColor = new("d8ccb4"), Roughness = .85f });
        var size = new Vector2(.62f, .62f * picture.GetHeight() / picture.GetWidth());
        scene.AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(new PlaneMesh { Size = size, Material = paper }), Position = new(0, Top + .004f, 0) });
        scene.AddChild(_bulb = new OmniLight3D { Position = new(-.2f, 1.7f, -.25f), LightColor = Warm, OmniRange = 3, ShadowEnabled = true, LightVolumetricFogEnergy = .8f });
    }

    private void WayOut(Node3D scene)
    {
        var way = Stand(scene, "film_vault_entrance", Vector3.Zero, 0);
        _door = way.GetNode<Node3D>("vault_door");
        _shut = _door.Transform;
        Shine(way, "screen").SetShaderParameter("power", 1.4f);
        foreach (var lamp in Named(way, "lamp_*").OrderByDescending(lamp => lamp.Position.Z)) _lamps.Add(Hang(lamp, Tube, reach: 6.5f, haze: .8f));
        foreach (var warning in Named(way, "warn_*")) _warnings.Add(Hang(warning, Alarm, reach: 13, haze: 2.2f));
        scene.AddChild(_screen = new OmniLight3D { Position = new(-1.2f, 1.35f, 2.1f), LightColor = new("6dff9a"), OmniRange = 2.2f });
        // A little of the day finds its way down through the cave.
        scene.AddChild(Beam(new(1.5f, 6, -27), DoorWay + new Vector3(0, -1.9f, -7), new("b9c6d8"), energy: 5, angle: 30, haze: 2));
        scene.AddChild(Motes(DoorWay + new Vector3(0, 0, -5), around: new(2, 1.8f, 5)));

        // The light hangs a little off the wall, clear of the lamp's own housing.
        (OmniLight3D, ShaderMaterial) Hang(Node3D lamp, Color colour, float reach, float haze)
        {
            var light = new OmniLight3D { Position = lamp.Position * new Vector3(.86f, 1, 1), LightColor = colour, OmniRange = reach, ShadowEnabled = true, LightVolumetricFogEnergy = haze };
            scene.AddChild(light);
            return (light, Shine(lamp, "lamp_glow"));
        }
    }

    private static IEnumerable<Node3D> Named(Node3D model, string pattern) => model.FindChildren(pattern, nameof(Node3D), true, false).OfType<Node3D>();
}
