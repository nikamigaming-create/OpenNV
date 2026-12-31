using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// How Fallout begins. A television plays to nobody; the camera draws back from it without a halt until the room, its missing
/// wall and the dead city stand round it. Then old photographs tell of war, and at the end there is the door of the vault.
/// </summary>
internal sealed partial class ClassicIntroFilm(ClassicFilmSet set) : ClassicCutFilm(set, Length, darkens: 2)
{
    private const string Room = "room", Parliament = "parliament", Arch = "arch", Dome = "dome", Ship = "ship", Poster = "poster", Gadget = "gadget", Cloud = "cloud", Road = "road", Vault = "vault";
    private const float Length = 199.2f;
    /// <summary>When the television comes on, when it goes out, and when the room has gone dark.</summary>
    private const float SetWakes = 12.8f, SetDies = 85.3f, RoomFades = 93.4f, Pause = 76.5f;
    private const float Photographs = 97, DoorSeen = 169.5f;
    private static readonly Vector3 Glass = new(0, .86f, 0), Evening = new(3.5f, 1.35f, -5);

    // The television's long shot follows DrawsBack and the last one LeavesDoor. Here stands only where they begin.
    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Room, Glass + new Vector3(0, 0, .46f), Glass, Glass + new Vector3(0, 0, .46f), Glass, 37),
        new(Photographs, Parliament, new(-45, 2.6f, 37), new(-3, 12, -2), new(-42, 2.7f, 34), new(0, 12, -2), 46),
        new(108.9f, Arch, new(-.9f, 1.7f, 13.6f), new(.9f, 2.3f, 0), new(-.6f, 1.72f, 12.6f), new(1.0f, 2.35f, 0), 50),
        new(117.4f, Dome, new(-34, 8, 130), new(-24, 22, 0), new(-28, 8.4f, 127), new(-20, 23, 0), 46),
        new(125.9f, Ship, new(-37, 3, 126), new(-26, 17, 70), new(-34, 3, 121), new(-23, 18, 70), 46),
        new(134.8f, Poster, new(-.03f, -.02f, 1.32f), new(-.03f, -.02f, 0), new(.03f, .03f, 1.20f), new(.03f, .03f, 0), 40),
        new(143, Gadget, new(.10f, 1.5f, 3.3f), new(.30f, 1.45f, 0), new(.50f, 1.6f, 3.0f), new(.32f, 1.5f, 0), 46),
        new(151.8f, Cloud, new(0, 14, 0), new(0, 190, -2200), new(0, 14, 0), new(0, 205, -2200), 24),
        new(161, Road, new(4.2f, 12, 17), new(-1.2f, 0, -13), new(3.2f, 11.4f, 14.5f), new(-1.0f, 0, -15), 42),
        new(DoorSeen, Vault, new(.1f, 2.4f, 2.3f), ClassicGearDoor.Middle, new(.1f, 2.4f, 2.3f), ClassicGearDoor.Middle, 50),
    ];

    // At first there is nothing but the glass. In the end the set stands at the left, and the dead city has the rest of the picture.
    private static readonly ClassicFilmTrack DrawsBack = new(
        new(SetWakes, new(0, .86f, .46f), new(0, .86f, 0)),
        new(33, new(0, .86f, .47f), new(0, .86f, 0)),
        new(38, new(0, .86f, .53f), new(0, .86f, 0)),
        new(42, new(0, .865f, .64f), new(0, .86f, 0)),
        new(46, new(.01f, .875f, .85f), new(.01f, .855f, 0)),
        new(50, new(.03f, .90f, 1.15f), new(.05f, .85f, 0)),
        new(56, new(.11f, .97f, 1.60f), new(.20f, .85f, 0)),
        new(64, new(.26f, 1.08f, 2.15f), new(.45f, .88f, 0)),
        new(72, new(.40f, 1.18f, 2.62f), new(.68f, .92f, 0)),
        new(80, new(.46f, 1.23f, 2.84f), new(.78f, .94f, 0)),
        new(Photographs, new(.47f, 1.24f, 2.90f), new(.79f, .945f, 0)));

    private static readonly ClassicFilmTrack LeavesDoor = new(
        new(DoorSeen, new(.12f, 2.42f, 2.25f), new(.05f, 2.35f, 0)),
        new(174, new(.13f, 2.40f, 2.7f), new(.05f, 2.35f, 0)),
        new(179, new(.18f, 2.25f, 5.2f), new(.02f, 2.32f, 0)),
        new(184, new(.10f, 2.10f, 7.0f), new(-.25f, 2.55f, 0)),
        new(Length, new(.05f, 2.08f, 7.4f), new(-.30f, 2.58f, 0)));

    /// <summary>When each photograph is laid on and taken away again.</summary>
    private static readonly (float From, float Until)[] Seen =
        [(99.6f, 108.4f), (109.4f, 116.9f), (117.9f, 125.4f), (126.4f, 134.3f), (135.3f, 142.5f), (143.5f, 151.3f), (152.4f, 160.5f), (161.5f, 168.9f), (170, Length)];

    private static readonly ClassicShowing[] Programme =
    [
        new(0, ClassicPictureStrip.Machine),
        new(17.2f, ClassicPictureStrip.Door, Once: true),
        new(20.5f, ClassicPictureStrip.VaultAdvertisement),
        new(25.2f, ClassicPictureStrip.Globe),
        new(30.2f, ClassicPictureStrip.NewsCard),
        new(NewsBegins, null),
        new(48, ClassicPictureStrip.WarBonds),
        new(51.2f, ClassicPictureStrip.Car),
        new(Pause, ClassicPictureStrip.NewsCard),
        new(80, ClassicPictureStrip.Robot),
    ];

    private readonly ClassicOldFilm _print = new(grey: .3f, soft: 1);
    private readonly ClassicFilmNames _names = new(Makers);
    private readonly OmniLight3D _shines = new()
    {
        Position = Glass + new Vector3(0, .02f, .42f),
        OmniRange = 4.2f,
        OmniAttenuation = 1.3f,
        ShadowEnabled = true,
        LightSpecular = 0,
    };
    private ClassicPictureShow _programme = null!;

    protected override void Build()
    {
        Newsreel();
        LivingRoom();
        OldPhotographs();
        AddChild(_print);
        AddChild(_names);
    }

    // Whoever sat here saw the end of the programme. A dull evening looks in where the wall was, and nothing in the room is bright.
    private void LivingRoom()
    {
        var sun = new DirectionalLight3D { LightColor = new("e8c88a"), LightEnergy = .55f, ShadowEnabled = true, DirectionalShadowMaxDistance = 90 };
        sun.LookAtFromPosition(Evening, Vector3.Zero);
        var sky = ClassicFilmSky.Evening(
            new(High: new("504e66"), Low: new("94834c"), Glow: new("9c874c"), Shaded: new("423f54"), Lit: new("6c6460"), Cover: .40f),
            Evening);
        var scene = Place(Room, new()
        {
            BackgroundMode = Godot.Environment.BGMode.Sky,
            Sky = sky,
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color("a5a48e"),
            AmbientLightEnergy = .55f,
            ReflectedLightSource = Godot.Environment.ReflectionSource.Sky,
            TonemapMode = Godot.Environment.ToneMapper.Aces,
            GlowEnabled = true,
            GlowIntensity = .45f,
            FogEnabled = true,
            FogDensity = .0011f,
            FogLightColor = new Color("77728a"),
            FogSkyAffect = 0,
            SsaoEnabled = true,
            SsaoIntensity = 2.6f,
            AdjustmentEnabled = true,
            AdjustmentSaturation = .62f,
        });
        scene.AddChild(sun);
        var room = Stand(scene, "film_ruined_room", Vector3.Zero, 0);
        _programme = new(Programme, tube: true, colour: 0, _news.GetTexture());
        Dress(room, "screen", _programme.Look);
        var set = room.GetNode<Node3D>("television");
        Dress(set, "wood_red", Painted("5a5c48", roughness: .55f));
        Dress(set, "ad_cream", Painted("45473a", roughness: .7f));
        var dayInRoom = Beam(new(-1.6f, 3.2f, 5.2f), new(.3f, .5f, 0), new("c9c6aa"), energy: 2.6f, angle: 42, haze: 0);
        // The curved glass must not show it as a spot.
        dayInRoom.LightSpecular = 0;
        scene.AddChild(dayInRoom);
        scene.AddChild(_shines);
        scene.AddChild(Specks(new(1.2f, 1.2f, 1.6f), around: new(1.8f, .9f, 1.8f)));
        scene.AddChild(Smoke(new(38, -8, -120), size: 14));
        scene.AddChild(Smoke(new(-20, -6, -210), size: 20));
    }

    // The news are made in a world of their own, which no shot of this film looks into.
    internal override IEnumerable<float> CutTimes =>
        base.CutTimes.Concat(Programme.Skip(1).Select(showing => showing.From)).Concat([SetWakes, Fires, Portrait]).Order();

    internal override IEnumerable<TimeSpan> Rehearsal => [.. base.Rehearsal, TimeSpan.FromSeconds(NewsBegins), TimeSpan.FromSeconds(Portrait)];

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        if (seconds is >= SetWakes and < Photographs) DrawsBack.Lead(Camera, seconds);
        if (seconds > DoorSeen) LeavesDoor.Lead(Camera, seconds);
        Televise(seconds);
        Report(seconds);
        Remember(seconds);
        var photograph = Seen.Max(row => Mathf.Clamp(Math.Min(seconds - row.From, row.Until - seconds) / .8f, 0, 1));
        var room = seconds < SetWakes ? 0 : 1 - Mathf.SmoothStep(RoomFades, RoomFades + 2.4f, seconds);
        _print.Show(seconds, seconds < Photographs ? 0 : 1, seconds < Photographs ? room : photograph);
        _names.Show(seconds);
    }

    /// <summary>The tube warms up, plays, and at the end its picture falls into a line and is gone.</summary>
    private void Televise(float seconds)
    {
        var warm = Mathf.SmoothStep(SetWakes, SetWakes + .9f, seconds);
        var dying = Mathf.Clamp((SetDies + .5f - seconds) / .5f, 0, 1);
        // Between two advertisements the station sends nothing for a while.
        var sends = seconds is > Pause and < 80 ? 0 : 1;
        var light = _programme.Show(seconds, 1.05f * warm * dying * sends);
        var strength = Math.Max(light.R, Math.Max(light.G, light.B));
        (_shines.LightColor, _shines.LightEnergy) = (strength > 0 ? light / strength : Colors.White, .45f * strength);
    }

    private static StandardMaterial3D Painted(string colour, float roughness) =>
        NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new(colour), Roughness = roughness, MetallicSpecular = .35f });
}
