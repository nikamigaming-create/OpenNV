using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The way out of the vault: a door that slides apart, and the great wheel behind which it is day.</summary>
internal sealed partial class ClassicLeavingFilm
{
    // Against the light, and with the camera low, the family has to fill the round opening.
    private const float LeafSlides = .95f, SeemsTaller = 1.28f;
    private static readonly Color Alarm = new("ff2a14"), Tube = new("dfeef2");

    // They have never been outside. They stand close, hold on to one another and look up.
    private static readonly ClassicBearing[] Hopeful =
    [
        new("Bip01 Spine1", new(2, 0, 0), Wanders: new(1.5f, 3, 2)),
        new("Bip01 Neck", new(3, 0, 0), Wanders: new(3, 8, 3)),
        new("Bip01 Head", new(4, 0, 0), Wanders: new(4, 12, 4)),
        new("Bip01 R UpperArm", new(4, 0, 6), Stresses: new(132, 0, 0)),
        new("Bip01 R Forearm", new(14, 0, 0), Stresses: new(20, 0, 0), Wanders: new(0, 0, 12)),
        new("Bip01 L UpperArm", new(4, 0, -6)),
        new("Bip01 L Forearm", new(12, 0, 0)),
    ];

    private readonly List<(ClassicPlayerBody Body, ClassicActing Acts)> _family = [];
    private readonly List<(OmniLight3D Light, float Wakes)> _tubes = [];
    private readonly ClassicLightRays _rays = new(above: .8f, reach: .9f);
    private Node3D _left = null!, _right = null!, _dayDisc = null!;
    private SpotLight3D[] _turning = [];
    private ShaderMaterial _warnings = null!, _day = null!;
    private SpotLight3D _dayBeam = null!;
    private OmniLight3D _red = null!;
    private ClassicGearDoor _door = null!;

    private void SlideDoor(Node3D scene)
    {
        var door = Stand(scene, "film_slide_door", Vector3.Zero, 0);
        (_left, _right, _warnings) = (door.GetNode<Node3D>("leaf_left"), door.GetNode<Node3D>("leaf_right"), Shine(door, "lamp_glow"));
        // Behind it the corridor runs on, and at its end one sees the wheel.
        Stand(scene, "film_overseer_corridor", new(0, 0, -1.2f), 0);
        _turning = [.. new[] { -.235f, .235f }.Select(x => new SpotLight3D
        {
            Position = new(x, 3.0f, .75f), LightColor = Alarm, SpotRange = 9, SpotAngle = 40, SpotAngleAttenuation = .8f, ShadowEnabled = true, LightVolumetricFogEnergy = 1.8f,
        })];
        foreach (var lamp in _turning) scene.AddChild(lamp);
        scene.AddChild(Beam(new(1.9f, 3.3f, 3.4f), new(.1f, 1.5f, 0), new("9fb4b0"), energy: 7, angle: 40, haze: .1f));
        scene.AddChild(_red = new OmniLight3D { Position = new(0, 3.0f, 1.1f), LightColor = Alarm, OmniRange = 5 });
        // The end of the way: the back of the great wheel.
        var wheel = Stage.Own("film_gear_hall");
        wheel.Position = new(0, -.55f, -13.5f);
        scene.AddChild(wheel);
        for (var number = 0; number < 4; number++)
        {
            var tube = new OmniLight3D
            {
                Position = new(0, 2.5f, -2.4f - number * 2.4f),
                LightColor = Tube,
                OmniRange = 4.2f,
                ShadowEnabled = number < 2,
                LightVolumetricFogEnergy = 1.2f,
            };
            scene.AddChild(tube);
            _tubes.Add((tube, TubesWake + number * .42f));
        }
    }

    private void OpenPassage(float seconds)
    {
        var slid = .025f * Mathf.SmoothStep(Parts - .5f, Parts - .42f, seconds) + LeafSlides * Mathf.SmoothStep(Parts, Apart, seconds);
        var shakes = seconds is > Parts and < Apart ? .0016f * Mathf.Sin(seconds * 71) : 0;
        (_left.Position, _right.Position) = (new(-slid, shakes, 0), new(slid, -shakes, 0));
        var warns = Mathf.SmoothStep(PassageSeen + 1, PassageSeen + 1.2f, seconds) * (1 - Mathf.SmoothStep(Apart, Apart + .3f, seconds));
        for (var lamp = 0; lamp < _turning.Length; lamp++)
            (_turning[lamp].Rotation, _turning[lamp].LightEnergy) = (new(-.55f, seconds * 3.4f + lamp * Mathf.Pi, 0), 17 * warns);
        _red.LightEnergy = 1.6f * warns * (.55f + .45f * Mathf.Sin(seconds * 6.8f));
        _warnings.SetShaderParameter("power", 5 * warns * (.6f + .4f * Mathf.Sin(seconds * 6.8f)));
        // A tube stutters before it burns.
        foreach (var (tube, wakes) in _tubes)
            tube.LightEnergy = seconds < wakes ? 0 : seconds < wakes + .35f && Mathf.PosMod(seconds * 13, 1) < .5f ? .15f : 1.3f;
    }

    private void DoorHall()
    {
        var scene = Place(Hall, Indoors(new("6a6258"), .16f));
        scene.AddChild(_door = new(Stage));
        _day = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = "shader_type spatial; render_mode unshaded, cull_disabled, fog_disabled; uniform float power; void fragment() { ALBEDO = vec3(1., .985, .95) * power; }" }) });
        scene.AddChild(_dayDisc = new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh { Size = new(16, 12), Material = _day }),
            Position = ClassicGearDoor.Middle + new Vector3(0, 0, -5),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        scene.AddChild(_dayBeam = Beam(
            ClassicGearDoor.Middle + new Vector3(0, 1.4f, -4.6f),
            ClassicGearDoor.Middle + new Vector3(0, -1.9f, 5),
            Colors.White,
            energy: 1,
            angle: 40,
            haze: 1.6f));
        Camera.AddChild(_rays);
        foreach (var (art, number, x, z, tall) in new[]
        {
            ("nmvalt", 21, -1.02f, -.1f, 1.02f),
            ("nfvalt", 22, -.46f, .1f, .93f),
            ("nmvalt", 23, .50f, -.1f, 1.12f),
            ("nfvalt", 24, 1.12f, -.3f, .90f),
        })
            Relative(scene, Extra(art, number, female: art[1] == 'f'), new(x, 0, z), tall);
        var child = Stage.Assets.Humanoid(
            "art/critters/nachldaa.frm",
            who: new("film-extra", 25, false, ClassicKind.Child, false, null)) ?? throw new InvalidOperationException("The vault has no children.");
        Relative(scene, child, new(-.02f, 0, .32f), .86f);
    }

    private void Relative(Node3D scene, ClassicPlayerBody body, Vector3 beside, float tall)
    {
        body.Position = new Vector3(0, ClassicGearDoor.Middle.Y - ClassicGearDoor.Opening + .02f, -.9f) + beside;
        body.Scale *= tall * SeemsTaller;
        scene.AddChild(body);
        body.Publish(false, 0, Vector3.Forward);
        _family.Add((body, new(body, Hopeful)));
    }

    private void OpenHall(float seconds)
    {
        var family = seconds > FamilySeen;
        var pulled = family ? 1 : Mathf.SmoothStep(Pulls, Pulls + 2.4f, seconds);
        var rolled = family ? 1 : Mathf.SmoothStep(Rolls, Rolled, seconds);
        _door.Move(pulled, rolled);
        var wakes = family ? 1 : Mathf.SmoothStep(131.6f, 132.4f, seconds);
        // Whoever stands in the light has no face. The lamps in the hall must not give them one.
        _door.Burn(
            above: (family ? .05f : .5f) * wakes * (.96f + .04f * Mathf.Sin(seconds * 19)),
            floor: (family ? .25f : 1) * Mathf.SmoothStep(130, 130.4f, seconds),
            box: Mathf.SmoothStep(129.2f, 129.6f, seconds));
        // Outside it is still night when the wheel begins to roll. Then somebody turns a lamp on them that is as bright as day.
        var day = family ? 1 : Mathf.SmoothStep(DayBreaksIn, SoldierSeen, seconds) * .5f;
        _day.SetShaderParameter("power", 1.25f * day);
        _dayDisc.Visible = day > 0;
        _dayBeam.LightEnergy = 5 * day;
        _rays.Stream(Camera, ClassicGearDoor.Middle + Vector3.Up * .2f, Shown(seconds) == Hall ? 2.6f * day : 0);
        for (var number = 0; number < _family.Count; number++)
        {
            var (body, acts) = _family[number];
            body.Visible = family;
            acts.Play(seconds * 1.4f + number * 9, number == 2 ? Mathf.SmoothStep(Waves, Waves + .9f, seconds) : 0);
            body.Publish(false, 0, Vector3.Forward);
        }
    }

    private static string Shown(float seconds) => Array.FindLast(Cuts, shot => shot.From <= seconds).Place;
}
