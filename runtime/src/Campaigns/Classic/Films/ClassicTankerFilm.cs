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
    private const string Bridge = "bridge", Quay = "quay", Evening = "evening", Night = "night", Deep = "deep", Rig = "rig";
    private const float Length = 144.1f;
    private const float Desk = 14.2f, Helm = 19.6f, Doll = 28.1f, Leaves = 37.2f, Along = 41.2f, Above = 47, Sunset = 57.5f, Bow = 79, Screw = 87, Masts = 94.6f, Dock = 110, Clamps = 118, Welcome = 131.5f;
    /// <summary>When the cabin light fails, and when the evening sun comes in instead.</summary>
    private const float Fails = 23.2f, Sun = 24.3f;
    /// <summary>When the first line of the ship is drawn on her screen, and when the doll loses its hold.</summary>
    private const float Draws = 7.5f, Slips = 32.4f;

    private static readonly Vector3 Glass = new(-4.57f, 1.49f, 1.35f), Sits = new(-.7f, 1.86f, 2.3f);
    /// <summary>What the rig's clamp takes hold of on the ship's side.</summary>
    private static readonly Vector3 Catch = new(0, 4.2f, 2.4f);
    private static readonly Color Amber = new("ffb060"), Moon = new("8f8cff"), Phosphor = new("35ff6e");
    private static readonly Basis Outbound = new(Vector3.Up, Mathf.Pi);
    private static readonly string[] Words = ["VESSEL KNOWN. COME IN.", "", "LINES FAST.", "ENGINES STOPPED.", "HELM RELEASED.", "", "WELCOME HOME."];

    private readonly ClassicFilmSea _evening = new(swell: .45f, new Color("1c2a2c")), _night = new(swell: .4f, new Color("10145a"));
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
    private Node3D _ship = null!, _sailing = null!, _coming = null!, _screw = null!, _arm = null!, _moored = null!, _clamp = null!;
    private readonly (SpotLight3D Light, ShaderMaterial Glass, GpuParticles3D Halo)[] _searchlights = new (SpotLight3D, ShaderMaterial, GpuParticles3D)[7];
    private readonly (Node3D Tooth, Basis Shut)[] _teeth = new (Node3D, Basis)[3];
    private readonly SpotLight3D _work = Beam(Catch + new Vector3(-4, 5, .4f), Catch + new Vector3(0, -.3f, -.3f), new Color("e6fff2"), energy: 0, angle: 26, haze: .5f);
    private readonly ClassicFilmSea _still = new(swell: .22f, new Color("0c1430"));

    protected override ClassicShot[] Shots { get; } =
    [
        new(0, Bridge, Glass + new Vector3(.95f, .10f, -.42f), Glass + new Vector3(0, .01f, .06f), Glass + new Vector3(.72f, .05f, -.26f), Glass + new Vector3(0, 0, .02f), 38),
        new(Desk, Bridge, new(3.72f, 1.62f, .02f), new(4.86f, 1.18f, .92f), new(3.86f, 1.52f, .12f), new(4.86f, 1.16f, .98f), 40),
        new(Helm, Bridge, new(1.52f, 1.36f, -.55f), new(.52f, 1.26f, 1.4f), new(1.44f, 1.36f, -.42f), new(.44f, 1.28f, 1.4f), 42),
        new(Doll, Bridge, Sits + new Vector3(-.42f, .06f, -.62f), Sits + new Vector3(0, .03f, 0), Sits + new Vector3(-.34f, -.02f, -.56f), Sits + new Vector3(0, .0f, 0), 34),
        new(Leaves, Quay, new(3.7f, 5.7f, -30.2f), new(1.0f, 5.5f, -37.5f), new(3.5f, 5.6f, -30.9f), new(.7f, 5.6f, -37.5f), 42),
        new(Along, Quay, new(6.6f, 6.3f, -20), new(3.4f, 7.2f, -52), new(6.2f, 6.2f, -23), new(2.2f, 7.4f, -54), 40),
        new(Above, Quay, new(-4, 50, -6), new(-4, 0, -6.6f), new(-4, 47, -13), new(-4, 0, -13.6f), 46),
        new(Sunset, Evening, new(0, 5.2f, 0), new(-14, 13, -100), new(0, 5.6f, 0), new(-6, 13, -100), 34, Dissolves: 1.6f),
        new(Bow, Night, new(1.5f, 1.8f, 0), new(0, 12, 60), new(1.5f, 1.8f, 0), new(0, 22, 40), 44),
        new(Screw, Deep, new(4.2f, -9.4f, 0), new(-.6f, -4.4f, 30), new(4.2f, -9.4f, 0), new(-.4f, -3.4f, 20), 50),
        new(Masts, Night, new(0, 14.5f, 1000 + 42), new(0, 25, 1000 + 73), new(0, 14.5f, 1000 + 42), new(0, 25.6f, 1000 + 73), 46),
        new(Dock, Rig, new(72, 6.5f, 9), new(-20, 13, 10), new(64, 6, 10), new(-20, 14, 9), 52),
        new(Clamps, Rig, Catch + new Vector3(-6.2f, .9f, -.7f), Catch + new Vector3(0, 0, -.35f), Catch + new Vector3(-5.4f, .5f, -.5f), Catch + new Vector3(0, 0, -.1f), 40),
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

    /// <summary>The harbour's mouth, with the sun going down straight ahead of her.</summary>
    private void Harbour()
    {
        var scene = AtSundown(Evening);
        scene.AddChild(_evening);
        _sailing = Ship(scene, Vector3.Zero, Mathf.Pi);
    }

    private Node3D AtSundown(string place)
    {
        var sun = new DirectionalLight3D { LightColor = Amber, LightEnergy = 2.2f, ShadowEnabled = true, DirectionalShadowMaxDistance = 700 };
        sun.LookAtFromPosition(new Vector3(.02f, .075f, -1), Vector3.Zero);
        var air = Open(ClassicFilmSky.Evening(new(High: new("22386a"), Low: new("c25a1c"), Glow: new("ffb04a"), Shaded: new("4a2a24"), Lit: new("e07a34"), Cover: .72f), sun.Basis.Z), haze: .0005f, new Color("d0702c"));
        (air.AmbientLightEnergy, air.TonemapExposure, air.GlowIntensity) = (.22f, .85f, 1.1f);
        var scene = Place(place, air);
        scene.AddChild(sun);
        return scene;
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
        _arm.Position = new(34, 23, 1000 + 88);
        scene.AddChild(_arm);
        Shine(_arm, "lamp_glow.red").SetShaderParameter("power", 14);
    }

    /// <summary>Under water, where only the glow of the surface and her dark hull are seen.</summary>
    private void Below()
    {
        var scene = Place(Deep, new()
        {
            BackgroundMode = Godot.Environment.BGMode.Color,
            BackgroundColor = new Color("020518"),
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color("2030a8"),
            AmbientLightEnergy = .35f,
            TonemapMode = Godot.Environment.ToneMapper.Aces,
            FogEnabled = true,
            FogDensity = .022f,
            FogLightColor = new Color("040a34"),
            VolumetricFogEnabled = true,
            VolumetricFogDensity = .03f,
            VolumetricFogAlbedo = new Color("3a50ff"),
            VolumetricFogLength = 60,
        });
        scene.AddChild(Beam(new(9, 2, -4), new(-2, -9, 34), new Color("7f92ff"), energy: 26, angle: 40, haze: 2.4f));
        var ship = Ship(scene, Vector3.Zero, Mathf.Pi);
        _screw = ship.GetNode<Node3D>("screw");
        // What is left of the moon down here falls on her stern from both sides.
        ship.AddChild(new OmniLight3D { Position = new(-7, -2.5f, -88), OmniRange = 26, LightColor = new("8fb0ff"), LightEnergy = 2.6f, ShadowEnabled = true });
        ship.AddChild(new OmniLight3D { Position = new(8, -9, -84), OmniRange = 18, LightColor = new("4a5cff"), LightEnergy = 1.2f });
        ship.AddChild(Vapour(new(0, -5, -90), new(2.4f, 2.4f, 6), size: 2.2f, new Color(.5f, .62f, 1, .10f)));
        scene.AddChild(Motes(new(0, -7, 6), new(7, 4, 9)));
    }

    /// <summary>The wall of steel where the rig takes ships in. The wall lies at the origin and she comes along it.</summary>
    private void Alongside()
    {
        var air = Starlit();
        (air.VolumetricFogEnabled, air.VolumetricFogDensity, air.VolumetricFogLength, air.AmbientLightEnergy) = (true, .006f, 130, .25f);
        var scene = Place(Rig, air);
        scene.AddChild(MoonLight());
        // The rig's own lamps light her side, warm against the night.
        scene.AddChild(WorkLamp(new(92, 24, 46), new(40, 8, 6), 14));
        scene.AddChild(WorkLamp(new(38, 30, 34), new(4, 12, 4), 9));
        scene.AddChild(_still);
        scene.AddChild(_work);
        var dock = Stand(scene, "film_rig_dock", Vector3.Zero, turn: 0);
        _moored = Ship(scene, Vector3.Zero, Mathf.Pi / 2);
        Shine(_moored, "lamp_glow").SetShaderParameter("power", 4);
        _clamp = dock.GetNode<Node3D>("clamp");
        for (var number = 0; number < _teeth.Length; number++)
        {
            var tooth = _clamp.GetNode<Node3D>($"tooth_{number + 1}");
            _teeth[number] = (tooth, tooth.Basis);
        }
        for (var number = 0; number < _searchlights.Length; number++)
        {
            var lamp = dock.GetNode<Node3D>($"lamp_{number + 1}");
            var light = new SpotLight3D { Position = new(0, 0, .5f), Rotation = new(0, Mathf.Pi, 0), LightColor = new Color("cfe0ff"), SpotRange = 90, SpotAngle = 24, SpotAngleAttenuation = .6f, ShadowEnabled = number % 2 == 0, LightVolumetricFogEnergy = 2.2f };
            var halo = Halo(new(0, 0, .8f), size: 5, new Color(.45f, .6f, 1.6f, .5f));
            lamp.AddChild(light);
            lamp.AddChild(halo);
            _searchlights[number] = (light, Shine(lamp, "lamp_glow"), halo);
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
        var out_ = seconds - Sunset;
        _sailing.Position = new(-34 + .25f * out_, .3f * Mathf.Sin(out_ * .5f), -150 - 3.2f * out_);
        // Her stem reaches the camera at the end of the shot, and goes over it.
        var coming = seconds - Bow;
        _coming.Position = new(0, .5f * Mathf.Sin(coming * .7f), 96 + 9.5f * (Screw - Bow - coming));
        var passing = seconds - Screw;
        _screw.GetParent<Node3D>().Position = new(0, 0, -79 + 34 - 5.2f * passing);
        _screw.Rotation = new(0, 0, passing * 3.4f);
    }

    private void Swing(float since)
    {
        // The long arm of the rig turns in over her from starboard.
        var turned = Mathf.SmoothStep(0, 1, (since - 9.5f) / 6.5f);
        _arm.Rotation = new(0, 1.9f - 1.9f * turned, 0);
    }

    /// <summary>One searchlight after the other finds her. Then the clamp comes out of the wall, takes hold and gives a jolt.</summary>
    private void Moor(float seconds)
    {
        const float reaches = 122.6f, bites = 126.2f;
        _still.Show(seconds, Camera.Position);
        for (var number = 0; number < _searchlights.Length; number++)
        {
            // From the far end to the near one, and the upper row last.
            var since = seconds - Dock - 1.4f - .55f * number;
            var burns = since < 0 ? 0 : since < .35f && Mathf.PosMod(since * 11, 1) < .5f ? .15f : 1;
            var (light, glass, halo) = _searchlights[number];
            light.LightEnergy = 110 * burns;
            glass.SetShaderParameter("power", .05f + 40 * burns);
            halo.Visible = burns > .5f;
        }
        var jolt = seconds < bites + .9f ? 0 : .05f * MathF.Exp(-(seconds - bites - .9f) * 3) * Mathf.Sin((seconds - bites) * 38);
        var comes = 1 - Mathf.SmoothStep(0, 1, (seconds - Dock) / (Clamps + 2 - Dock));
        _moored.Position = new(-24 - 44 * comes, jolt, Catch.Z + 14.6f + 3 * comes);
        _work.LightEnergy = seconds > Clamps + 1.6f ? 34 : 0;
        _clamp.Position = Catch + new Vector3(0, 0, -1.1f - 3.4f * (1 - Mathf.SmoothStep(0, 1, (seconds - reaches) / 3.2f)));
        var open = 1.05f * (1 - Mathf.SmoothStep(0, 1, (seconds - bites) / .9f));
        foreach (var (tooth, shut) in _teeth) tooth.Basis = shut * new Basis(Vector3.Right, -open);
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
