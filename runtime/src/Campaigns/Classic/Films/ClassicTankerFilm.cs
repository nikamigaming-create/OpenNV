using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The tanker wakes after eighty years, steers herself out of San Francisco into the evening, sails through the night and is
/// taken in by the rig. Nobody is aboard but a doll.
/// </summary>
internal sealed partial class ClassicTankerFilm(ClassicFilmSet set) : ClassicCutFilm(set, Length, darkens: 1.2f)
{
    private const string Bridge = "bridge", Quay = "quay", Evening = "evening", Night = "night", Deep = "deep", Rig = "rig", Side = "side";
    private const float Length = 144.1f;
    private const float Desk = 14.2f, Helm = 19.6f, Doll = 28.1f, Leaves = 37.2f, Along = 41.2f, Above = 47, Sunset = 57.5f, Bow = 79, Screw = 87, Masts = 94.6f, Dock = 110, Port = 118, Welcome = 131.5f;
    /// <summary>When the cabin light fails, and when the evening sun comes in instead.</summary>
    private const float Fails = 23.2f, Sun = 24.3f;
    /// <summary>When the first line of the ship is drawn on her screen, and when the doll loses its hold.</summary>
    private const float Draws = 7.5f, Slips = 32.4f;

    private static readonly Vector3 Glass = new(-4.57f, 1.49f, 1.35f), Sits = new(-.7f, 1.86f, 2.3f);
    /// <summary>How wide she is at the height of the rig's fenders, from her middle, and the gap that is left.</summary>
    private const float HalfBreadth = 12.7f, Gap = 1.6f;
    private static readonly Color Amber = new("ffb060"), Moon = new("8f8cff"), Phosphor = new("35ff6e");
    private static readonly Basis Outbound = new(Vector3.Up, Mathf.Pi);
    private static readonly string[] Words = ["VESSEL KNOWN. COME IN.", "", "LINES FAST.", "ENGINES STOPPED.", "HELM RELEASED.", "", "WELCOME HOME."];

    private readonly ClassicFilmSea _evening = new(swell: .75f, new Color("0a1218")), _night = new(swell: .4f, new Color("10145a"));
    private readonly Label3D _message = new() { FontSize = 40, OutlineSize = 0, PixelSize = .00042f, HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top, Shaded = false };
    private readonly SpotLight3D _low = Beam(new(-2.4f, 3.4f, 12), new(.2f, 1.1f, 0), Amber, energy: 0, angle: 30, haze: 3);
    private readonly OmniLight3D _cabin = new() { Position = new(-1, 2.1f, -.35f), OmniRange = 7, LightColor = new("e8e2b4"), ShadowEnabled = true };
    private readonly OmniLight3D _waking = new() { Position = Glass + new Vector3(.5f, .25f, .2f), OmniRange = 2.4f, LightColor = new("ff3a2a") };
    private readonly OmniLight3D _desk = new() { Position = new(4.3f, 1.95f, .75f), OmniRange = 2.2f, LightColor = new("dfe8ff"), ShadowEnabled = true };
    private readonly OmniLight3D _face = new() { Position = Sits + new Vector3(-.5f, .25f, -.75f), OmniRange = 1.6f, LightColor = new("ffd9ae") };
    private readonly Node3D _doll = new() { Position = Sits };
    private readonly ShaderMaterial[] _warnings = new ShaderMaterial[6];
    private ClassicShipScreen _screen = null!;
    private Node3D _hatch = null!, _lever = null!, _wheel = null!;
    private Node3D _ship = null!, _sailing = null!, _coming = null!, _screw = null!, _arm = null!, _moored = null!;
    private readonly (SpotLight3D Light, OmniLight3D Glare, ShaderMaterial Glass, MeshInstance3D Flare)[] _searchlights = new (SpotLight3D, OmniLight3D, ShaderMaterial, MeshInstance3D)[7];
    private readonly ClassicFilmSea _still = new(swell: .22f, new Color("0c1430"));

    protected override ClassicShot[] Shots { get; } =
    [
        new(0, Bridge, Glass + new Vector3(.95f, .10f, -.42f), Glass + new Vector3(0, .01f, .06f), Glass + new Vector3(.72f, .05f, -.26f), Glass + new Vector3(0, 0, .02f), 38),
        new(Desk, Bridge, new(3.72f, 1.62f, .02f), new(4.86f, 1.18f, .92f), new(3.86f, 1.52f, .12f), new(4.86f, 1.16f, .98f), 40),
        new(Helm, Bridge, new(1.52f, 1.36f, -.55f), new(.52f, 1.26f, 1.4f), new(1.44f, 1.36f, -.42f), new(.44f, 1.28f, 1.4f), 42),
        new(Doll, Bridge, Sits + new Vector3(-.42f, .06f, -.62f), Sits + new Vector3(0, .03f, 0), Sits + new Vector3(-.34f, -.02f, -.56f), Sits + new Vector3(0, .0f, 0), 34),
        new(Leaves, Quay, new(13, 5.25f, -26), new(-1, 7.7f, -27), new(12.7f, 5.25f, -26.4f), new(-1, 7.7f, -27.8f), 46),
        new(Along, Quay, new(3.1f, 5.6f, -27), new(3.7f, 10.2f, -58), new(3.0f, 5.6f, -28), new(3.7f, 10.6f, -59), 46),
        new(Above, Quay, new(-5, 47, -20), new(-5, 0, -20.6f), new(-5, 45, -26), new(-5, 0, -26.6f), 44),
        new(Sunset, Evening, new(0, 5.2f, 0), new(0, 5.9f, -100), new(.25f, 5.25f, -.3f), new(.6f, 5.9f, -100), 34, Dissolves: 1.6f),
        new(Bow, Night, new(0, 1.8f, 0), new(0, 17.3f, 60), new(0, 1.8f, 0), new(0, 19.5f, 60), 34),
        new(Screw, Deep, new(0, -9.4f, 0), new(0, -7.4f, 30), new(0, -9.4f, 0), new(0, -6.2f, 30), 50),
        new(Masts, Night, new(0, 21, 1000 + 3.6f), new(0, 47, 1000 + 12.5f), new(0, 21, 1000 + 3.6f), new(0, 48.5f, 1000 + 12.5f), 64),
        new(Dock, Rig, new(31, 9, 52), new(-4, 17, 4), new(27, 9, 49), new(-6, 17.5f, 4), 46),
        new(Port, Side, new(2.3f, .28f, 3.9f), new(.05f, -.02f, .3f), new(2.1f, .2f, 3.6f), new(-.1f, 0, .3f), 40),
        new(Welcome, Bridge, Glass + new Vector3(.62f, .04f, -.10f), Glass + new Vector3(0, .01f, .02f), Glass + new Vector3(.50f, .02f, -.03f), Glass, 40),
    ];

    protected override void Build()
    {
        Cabin(Place(Bridge, Indoors(new Color("5a6488"), .10f)));
        Alongshore();
        Harbour();
        Stars();
        Below();
        Alongside();
        Porthole();
        _ship.Free();
    }

    private Node3D Ship(Node3D scene, Vector3 at, float turn)
    {
        var ship = (Node3D)_ship.Duplicate();
        (ship.Position, ship.Rotation) = (at, new(0, turn, 0));
        scene.AddChild(ship);
        return ship;
    }

    private void Cabin(Node3D scene)
    {
        var room = Stand(scene, "film_ship_bridge", Vector3.Zero, turn: 0);
        _screen = new(room.GetNode<MeshInstance3D>("screen"));
        (_hatch, _lever, _wheel) = (room.GetNode<Node3D>("hatch"), room.GetNode<Node3D>("lever"), room.GetNode<Node3D>("wheel"));
        for (var lamp = 0; lamp < _warnings.Length; lamp++) _warnings[lamp] = Shine(room.GetNode<Node3D>($"lamp_red_{lamp + 1}"), "lamp_glow.red");
        scene.AddChild(_doll);
        room.GetNode<Node3D>("doll").Reparent(_doll);
        foreach (var light in new Light3D[] { _low, _cabin, _waking, _desk, _face }) scene.AddChild(light);
        scene.AddChild(Motes(new(0, 1.5f, .8f), new(2.4f, .8f, 1.6f)));
        (_message.Modulate, _message.Position, _message.Rotation) = (Phosphor * 1.6f, Glass + new Vector3(.025f, .15f, .22f), new(0, Mathf.Pi / 2, 0));
        scene.AddChild(_message);
    }

    private void Stars()
    {
        var scene = Place(Night, Starlit());
        scene.AddChild(MoonLight());
        scene.AddChild(_night);
        _coming = Ship(scene, Vector3.Zero, Mathf.Pi);
        Shine(_coming, "lamp_glow").SetShaderParameter("power", 4);
        // She lies still for the look up at her masts, far from where she passed before: the arm comes to her.
        Ship(scene, new(0, 0, 1000), 0);
        var rig = Stage.Own("film_rig");
        _arm = rig.GetNode<Node3D>("arm");
        _arm.GetParent().RemoveChild(_arm);
        rig.Free();
        _arm.Position = new(34, 44, 1000 + 40);
        scene.AddChild(_arm);
        Shine(_arm, "lamp_glow.red").SetShaderParameter("power", 14);
    }

    /// <summary>Under water, where only the glow of the surface and her dark hull are seen.</summary>
    private void Below()
    {
        var scene = Place(Deep, new()
        {
            BackgroundMode = Godot.Environment.BGMode.Color,
            BackgroundColor = new Color("080a4c"),
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color("2030a8"),
            AmbientLightEnergy = .35f,
            TonemapMode = Godot.Environment.ToneMapper.Aces,
            FogEnabled = true,
            FogDensity = .012f,
            FogLightColor = new Color("080c50"),
            VolumetricFogEnabled = true,
            VolumetricFogDensity = .018f,
            VolumetricFogAlbedo = new Color("2c36a8"),
            VolumetricFogLength = 60,
        });
        scene.AddChild(Beam(new(9, 2, -4), new(-2, -9, 34), new Color("7f92ff"), energy: 26, angle: 40, haze: 2.4f));
        var ship = Ship(scene, Vector3.Zero, Mathf.Pi);
        _screw = ship.GetNode<Node3D>("screw");
        // The blades are bare bronze, which only shows where a light is thrown back. These two stand before them, beside the eye.
        ship.AddChild(new OmniLight3D { Position = new(-7, -4, -60), OmniRange = 26, LightColor = new("9fa8ff"), LightEnergy = 42, LightVolumetricFogEnergy = 0, ShadowEnabled = true });
        ship.AddChild(new OmniLight3D { Position = new(6, -11, -62), OmniRange = 18, LightColor = new("5a66ff"), LightEnergy = 16, LightVolumetricFogEnergy = 0 });
        ship.AddChild(Vapour(new(0, -6, -82), new(2.4f, 2.4f, 6), size: 2.2f, new Color(.5f, .62f, 1, .10f)));
        scene.AddChild(Motes(new(0, -7, 6), new(7, 4, 9)));
        scene.AddChild(Motes(new(0, -8, 3), new(3, 2, 2)));
    }

    /// <summary>The wall of steel where the rig takes ships in. The wall lies at the origin and she comes along it.</summary>
    private void Alongside()
    {
        var air = Starlit();
        (air.VolumetricFogEnabled, air.VolumetricFogDensity, air.VolumetricFogLength, air.AmbientLightEnergy) = (true, .011f, 130, .16f);
        // Sea fog lies round the rig and leaves little of the stars.
        (air.FogDensity, air.FogLightColor, air.FogSkyAffect, air.BackgroundEnergyMultiplier) = (.007f, new Color("2c2226"), 1, .08f);
        air.VolumetricFogAlbedo = new Color("c3b8cc");
        var scene = Place(Rig, air);
        var moon = MoonLight();
        // Her outline shows before the lamps do, but the fog belongs to them.
        (moon.LightEnergy, moon.LightVolumetricFogEnergy) = (.4f, 0);
        scene.AddChild(moon);
        // The sky over the open sea lights the side of her that the lamps do not reach.
        var sea = new SpotLight3D { LightColor = new Color("8f8bb4"), LightEnergy = 14, SpotRange = 190, SpotAngle = 40, SpotAttenuation = .4f, LightVolumetricFogEnergy = 0, LightSpecular = .3f };
        sea.LookAtFromPosition(new(70, 34, 110), new(-25, 12, 18));
        scene.AddChild(sea);
        // One dull lamp far off, so that the wall is not lost altogether.
        scene.AddChild(WorkLamp(new(60, 34, 70), new(6, 12, 0), 1.2f));
        scene.AddChild(_still);
        var dock = Stand(scene, "film_rig_dock", Vector3.Zero, turn: 0);
        _moored = Ship(scene, Vector3.Zero, Mathf.Pi / 2);
        Shine(_moored, "lamp_glow").SetShaderParameter("power", 4);
        // What takes hold of her is seen from close by, in a scene of its own.
        dock.GetNode<Node3D>("clamp").Free();
        for (var number = 0; number < _searchlights.Length; number++)
        {
            var lamp = dock.GetNode<Node3D>($"lamp_{number + 1}");
            var light = new SpotLight3D { Position = new(0, 0, .5f), Rotation = new(0, Mathf.Pi, 0), LightColor = new Color("cfe0ff"), SpotRange = 90, SpotAngle = 24, SpotAngleAttenuation = .6f, ShadowEnabled = number % 2 == 0, LightVolumetricFogEnergy = .22f };
            // What stands round a lamp is seen in its glare.
            var glare = new OmniLight3D { Position = new(0, 1, 4), LightColor = new Color("ffe4be"), OmniRange = 24, OmniAttenuation = 1.1f, LightVolumetricFogEnergy = .5f };
            var flare = Flare(new(0, 0, .9f), wide: 95, tall: 17, new Color("4a7dff"));
            lamp.AddChild(light);
            lamp.AddChild(flare);
            lamp.AddChild(glare);
            _searchlights[number] = (light, glare, Shine(lamp, "lamp_glow"), flare);
        }
    }

    private static SpotLight3D WorkLamp(Vector3 from, Vector3 to, float energy)
    {
        var lamp = new SpotLight3D { LightColor = new Color("ffb469"), LightEnergy = energy, SpotRange = 120, SpotAngle = 38, SpotAttenuation = .5f, ShadowEnabled = true };
        lamp.LookAtFromPosition(from, to);
        return lamp;
    }

    private static Godot.Environment Open(Sky sky, float haze, Color far) => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Sky,
        Sky = sky,
        AmbientLightSource = Godot.Environment.AmbientSource.Sky,
        AmbientLightEnergy = .5f,
        ReflectedLightSource = Godot.Environment.ReflectionSource.Sky,
        TonemapMode = Godot.Environment.ToneMapper.Aces,
        GlowEnabled = true,
        GlowIntensity = .8f,
        FogEnabled = true,
        FogDensity = haze,
        FogLightColor = far,
        FogSkyAffect = 0,
        SsaoEnabled = true,
    };

    private static Godot.Environment Starlit() =>
        Open(ClassicStarSky.Over(zenith: new("0b0a34"), horizon: new("1c1a66"), dust: new("6a5cc8")), haze: .0012f, new Color("15155a"));

    private static DirectionalLight3D MoonLight()
    {
        var moon = new DirectionalLight3D { LightColor = Moon, LightEnergy = .16f, ShadowEnabled = true, DirectionalShadowMaxDistance = 300 };
        moon.LookAtFromPosition(new Vector3(-.7f, .6f, -.4f), Vector3.Zero);
        return moon;
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        Wake(seconds);
        Tumble(seconds - Slips);
        CastOff(seconds - Leaves);
        Sail(seconds);
        Swing(seconds - Masts);
        Moor(seconds);
        Join(seconds - Port);
        Greet(seconds - Welcome);
    }

    /// <summary>Lamp after lamp comes on by itself, the ship finds her own shape, and her helm begins to move.</summary>
    private void Wake(float seconds)
    {
        for (var lamp = 0; lamp < _warnings.Length; lamp++) _warnings[lamp].SetShaderParameter("power", seconds > 2.2f + .55f * lamp ? 5 : .05f);
        var woken = Mathf.Clamp((seconds - 2.2f) / 3.3f, 0, 1);
        _waking.LightEnergy = seconds is < Desk or > Welcome ? .10f + .55f * woken : 0;
        _screen.Show(seconds, alight: seconds > Draws - 1.2f ? 1 : .15f, drawn: seconds < Welcome ? (seconds - Draws) / 4.5f : 0);
        // A tube flickers before it burns.
        var since = seconds - Desk - .7f;
        _desk.LightEnergy = since is < 0 or > Helm - Desk ? 0 : since < .5f && Mathf.PosMod(since * 9, 1) < .55f ? .2f : 1.7f;
        _hatch.Rotation = new(0, 0, -1.75f * Mathf.SmoothStep(0, 1, (seconds - Desk - 2.6f) / 1.3f));
        _cabin.LightEnergy = seconds is > Helm and < Fails ? 1.5f * (seconds > Fails - .3f ? .4f : 1) : 0;
        _low.LightEnergy = seconds < Helm ? 0 : seconds < Doll ? 80 * Mathf.SmoothStep(0, 1, (seconds - Sun) / 2.6f) : seconds < Sunset ? 60 : 0;
        _face.LightEnergy = seconds is > Doll and < Leaves ? .32f : 0;
        _lever.Rotation = new(-.75f * Mathf.SmoothStep(0, 1, (seconds - Helm - .8f) / 1.1f) + 1.35f * Mathf.SmoothStep(0, 1, (seconds - Sun - 1) / 1.6f), 0, 0);
        _wheel.Rotation = new(0, 0, .9f * Mathf.SmoothStep(0, 1, (seconds - Helm - 1.4f) / 6));
    }

    /// <summary>The engines shake the doll until it falls over its own knees and hangs there, swinging.</summary>
    private void Tumble(float since)
    {
        var trembles = since < -2.6f ? 0 : .035f * Mathf.Sin(since * 34) * Mathf.Min(1, since + 2.6f);
        if (since < 0)
        {
            _doll.Rotation = new(-.12f * Mathf.SmoothStep(0, 1, (since + 1.6f) / 1.6f), 0, trembles * 1.5f);
            return;
        }
        const float fall = .75f, hangs = 2.65f;
        var over = since < fall ? hangs * since * since / (fall * fall) : hangs + .55f * MathF.Exp(-(since - fall) * .9f) * Mathf.Sin((since - fall) * 6.5f);
        _doll.Rotation = new(-.12f - over, 0, trembles * .4f + .22f * Mathf.SmoothStep(0, 1, since / fall));
    }

    private void Sail(float seconds)
    {
        _evening.Show(seconds, Camera.Position);
        _night.Show(seconds, Camera.Position);
        Steam(seconds - Sunset);
        // She comes straight at the camera until her stem stands over it.
        const float stem = 91.5f, nearest = 26, pace = 4.4f;
        var coming = seconds - Bow;
        _coming.Position = new(0, .35f * Mathf.Sin(coming * .7f), stem + nearest + pace * (Screw - Bow - coming));
        var passing = seconds - Screw;
        _screw.GetParent<Node3D>().Position = new(0, 0, -71 + 27 - 2.6f * passing);
        _screw.Rotation = new(0, 0, passing * 3.4f);
    }

    private void Swing(float since)
    {
        // The long arm of the rig turns in over her from starboard.
        var turned = Mathf.SmoothStep(0, 1, (since - 9.5f) / 6.5f);
        _arm.Rotation = new(0, 1.9f - 1.9f * turned, 0);
    }

    /// <summary>One searchlight after the other finds her while she comes along the wall.</summary>
    private void Moor(float seconds)
    {
        _still.Show(seconds, Camera.Position);
        for (var number = 0; number < _searchlights.Length; number++)
        {
            // From the far end to the near one, and the upper row last.
            var since = seconds - Dock - 1.4f - .55f * number;
            var burns = since < 0 ? 0 : since < .35f && Mathf.PosMod(since * 11, 1) < .5f ? .15f : 1;
            var (light, glare, glass, flare) = _searchlights[number];
            (light.LightEnergy, glare.LightEnergy) = (60 * burns, 26 * burns);
            glass.SetShaderParameter("power", .05f + 40 * burns);
            ((ShaderMaterial)flare.MaterialOverride).SetShaderParameter("power", 4.5f * burns);
        }
        var comes = 1 - Mathf.SmoothStep(0, 1, (seconds - Dock) / (Port + 2 - Dock));
        _moored.Position = new(-84 - 30 * comes, 0, HalfBreadth + Gap + 4 + 3 * comes);
    }

    /// <summary>What the rig writes on her screen, letter by letter.</summary>
    private void Greet(float since)
    {
        _message.Visible = since > 0;
        if (since <= 0) return;
        const float eachLetter = .055f, eachLine = .55f;
        var left = since - .8f;
        var written = new System.Text.StringBuilder();
        foreach (var line in Words)
        {
            if (left <= 0) break;
            written.AppendLine(line[..Math.Min(line.Length, (int)(left / eachLetter))]);
            left -= line.Length * eachLetter + eachLine;
        }
        if (Mathf.PosMod(since, .8f) < .5f) written.Append('_');
        _message.Text = written.ToString();
    }
}
