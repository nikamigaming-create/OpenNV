using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// Vault 13 falls to the mutants. Its door stands open; what goes on behind it is seen on the small screen of the control box
/// outside, through the eyes that hang in the corners of the vault. The guns flash when the film's own sound has them fire.
/// </summary>
internal sealed partial class ClassicOverrunFilm(ClassicFilmSet set) : ClassicCutFilm(set, length: 66, darkens: .3f)
{
    private const float SeesBox = 10, FillsPicture = 18.2f, SignalFails = 61;
    private const float Runs = 16.9f, Shoots = 19.6f, Falls = 20.3f, WalksIn = 23.4f, Stops = 26.2f;
    private const float RunPace = 3.1f, RunStride = 1.75f, MarchPace = 1.05f, MarchStride = 1.9f;
    private const int Minigun = 9, Marches = 1, Fires = 46, Shot = 26;
    private const string Outside = "Outside";
    private static readonly Vector3 Box = new(1.15f, 1.02f, -12.5f), Corner = new(-4.2f, 3.1f, 4.2f), Desk = Vector3.Zero;
    private static readonly Color Tube = new("dfe9ff"), Muzzle = new("ffc46a"), Warm = new("ffd9a0");

    // What a worn-out camera and an old tube make of a scene: no colour, lines, grain, and a picture that slips now and then.
    private const string Monitor = """
        shader_type spatial;
        uniform sampler2D seen : source_color, filter_linear, repeat_disable;
        uniform float lost;
        uniform float jumped;
        float grain(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        void fragment() {
            vec2 at = UV - .5;
            at *= .96 + .14 * dot(at, at);
            float tick = floor(TIME * 24.);
            float row = floor(UV.y * 240.);
            float slip = step(.985, grain(vec2(tick, 7.))) * .5 + jumped;
            at.x += (grain(vec2(floor(UV.y * 60.), tick)) - .5) * (.0016 + .06 * slip);
            vec3 colour = texture(seen, at + .5).rgb;
            float light = pow(dot(colour, vec3(.3, .59, .11)), .85) * 1.35;
            float noise = grain(vec2(floor(UV.x * 320.), row) + tick * 13.7);
            // Bands of snow run through whenever the box changes from one eye to the next.
            float band = step(.55, grain(vec2(floor(UV.y * 22.), tick * .5))) * jumped;
            light = mix(light + (noise - .5) * .10, step(.62, noise) * .75, clamp(lost + band, 0., 1.));
            light *= .80 + .20 * sin(UV.y * 1500.);
            light *= 1. + .12 * smoothstep(.05, 0., abs(fract(UV.y + TIME * .11) - .5));
            vec2 rim = UV - .5;
            ALBEDO = vec3(.012, .016, .014);
            ROUGHNESS = .14;
            SPECULAR = .7;
            EMISSION = vec3(.80, 1., .88) * max(light, 0.) * (1. - 1.3 * dot(rim, rim)) * 1.25;
        }
        """;

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Outside, new(-.55f, 1.22f, -16.2f), new(.22f, 1.55f, -10), new(-.45f, 1.24f, -15.7f), new(.24f, 1.55f, -10), 46),
        new(SeesBox, Outside, Before(-.10f, -.06f, .66f), Before(.03f, .015f, 0), Before(-.13f, -.03f, .54f), Before(.0f, .025f, 0), 40),
        new(FillsPicture, Outside, Before(-.19f, .055f, .40f), Before(-.115f, .088f, 0), Before(-.17f, .075f, .345f), Before(-.118f, .089f, 0), 40),
    ];

    // What the box's screen shows, in turn. Every eye hangs high in a corner and looks down.
    private static readonly ClassicShot[] Eyes =
    [
        new(0, "Hall", Corner, new(4.5f, .6f, 3), Corner, new(2.5f, .4f, -1.5f), 56),
        new(16.2f, "Passage", new(1.15f, 2.55f, 1.9f), new(-.25f, .75f, -4.5f), new(1.15f, 2.55f, 1.9f), new(-.25f, .75f, -4.5f), 62),
        new(28, "Hall", Corner, new(4.5f, .6f, 3), Corner, new(2.5f, .4f, -1.5f), 56),
        new(34.6f, "Hall", Corner, new(2.5f, .4f, -1.5f), Corner, new(-1.2f, .7f, -4.8f), 52),
        new(49, "Hall", Corner, new(-1.2f, .7f, -4.8f), Corner, Desk + Vector3.Up * 1.1f, 46),
    ];

    // Their heads sit low between their shoulders, and what they carry pulls them down.
    private static readonly ClassicBearing[] Brutal =
    [
        new("Bip01 Spine", new(-6, 0, 0), Wanders: new(1.5f, 2, 2.5f)),
        new("Bip01 Spine1", new(-8, 0, 0), Wanders: new(2, 4, 2)),
        new("Bip01 Neck", new(-8, 0, 0), Wanders: new(3, 9, 2)),
        new("Bip01 Head", new(4, 0, 0), Wanders: new(5, 16, 4)),
    ];

    // Two of them lean over the desk and wonder at its lights.
    private static readonly ClassicBearing[] Curious =
    [
        new("Bip01 Spine", new(-16, 0, 0), Wanders: new(3, 2, 2)),
        new("Bip01 Spine1", new(-14, 0, 0), Wanders: new(3, 5, 2)),
        new("Bip01 Neck", new(-10, 0, 0), Wanders: new(4, 8, 2)),
        new("Bip01 Head", new(-4, 0, 0), Wanders: new(7, 14, 6)),
    ];

    // Whoever runs for their life runs bent, and looks back.
    private static readonly ClassicBearing[] Hunted =
    [
        new("Bip01 Spine", new(-10, 0, 0)),
        new("Bip01 Spine1", new(-10, 0, 0), Wanders: new(2, 6, 3)),
        new("Bip01 Head", new(4, 0, 0), Wanders: new(4, 22, 5)),
    ];

    private readonly ClassicFilmVoice _sound = new();
    private readonly List<(OmniLight3D Light, float Burns)> _tubes = [];
    private readonly List<(ClassicCreatureBody Body, ClassicActing Acts)> _guards = [];
    private readonly Dictionary<string, (Node3D Scene, Godot.Environment Air)> _watched = [];
    private readonly WorldEnvironment _air = new();
    private readonly Camera3D _eye = new() { Near = .04f, Far = 60 };
    private SubViewport _inside = null!;
    private ShaderMaterial _monitor = null!, _pilot = null!, _shine = null!;
    private OmniLight3D _glow = null!, _flash = null!;
    private SpotLight3D _lamp = null!;
    private Node3D _broken = null!;
    private ClassicPlayerBody _runner = null!, _farRunner = null!;
    private ClassicActing _flees = null!, _farFlees = null!, _marches = null!;
    private ClassicCreatureBody _gunner = null!;

    /// <summary>A place before the control box, which looks away from the vault: so far to its right, above its middle and before its face.</summary>
    private static Vector3 Before(float right, float up, float away) => Box + new Vector3(-right, up, -away);

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _sound.Hear(sound, format);

    protected override void Build()
    {
        _inside = new() { Size = new(1200, 900), OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa2X };
        AddChild(_inside);
        _inside.AddChild(_air);
        _inside.AddChild(_eye);
        InThePassage(Watch("Passage", Indoors(new Color("8a96a4"), .45f)));
        InTheHall(Watch("Hall", Indoors(new Color("6a7682"), .30f)));
        _eye.MakeCurrent();
        AtTheDoor(Place(Outside, Indoors(new Color("39434e"), .07f)));
    }

    private Node3D Watch(string name, Godot.Environment air)
    {
        var scene = new Node3D { Name = name };
        _inside.AddChild(scene);
        _watched.Add(name, (scene, NativeHold.Keep(air)));
        return scene;
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        var loud = _sound.Loudness(at);
        var since = Look(seconds);
        _monitor.SetShaderParameter("jumped", seconds > SeesBox ? 1 - Mathf.SmoothStep(.15f, .55f, since) : 0);
        _monitor.SetShaderParameter("lost", Mathf.SmoothStep(SignalFails - .4f, SignalFails, seconds));
        // Every blow in there goes through the lamps on this side.
        foreach (var (tube, burns) in _tubes) tube.LightEnergy = burns * Flicker(seconds * 1.3f + tube.Position.Z) * (1 - .85f * loud);
        _shine.SetShaderParameter("power", 5 * (1 - .8f * loud));
        _lamp.LightEnergy = 2.4f * (.95f + .05f * Mathf.Sin(seconds * 23)) * (1 - .35f * loud);
        _pilot.SetShaderParameter("power", Mathf.Sin(seconds * 5) > 0 ? 3 : .2f);
        _glow.LightEnergy = .10f + .12f * loud;
        Hunt(seconds, loud);
        Settle(seconds);
    }

    /// <summary>Turns the watching eye, and tells how long ago the box changed to it.</summary>
    private float Look(float seconds)
    {
        var number = Array.FindLastIndex(Eyes, shot => shot.From <= seconds);
        var shot = Eyes[number];
        var ends = number + 1 < Eyes.Length ? Eyes[number + 1].From : SignalFails;
        foreach (var (name, place) in _watched) place.Scene.Visible = name == shot.Place;
        _air.Environment = _watched[shot.Place].Air;
        _eye.Fov = shot.Fov;
        _eye.Position = shot.Eye;
        // Its motor turns evenly and knows no haste.
        _eye.LookAt(shot.Aim.Lerp(shot.LastAim, Mathf.Clamp((seconds - shot.From) / (ends - shot.From), 0, 1)));
        return seconds - shot.From;
    }

    // Two run for the far door. One of them gets there. What comes down the passage after them has no need to run.
    private void Hunt(float seconds, float loud)
    {
        Flee(_farRunner, _farFlees, start: -6.5f, until: 99);
        var falling = (seconds - Falls) / .9f;
        if (falling > 0) _runner.Act(Shot, falling);
        Flee(_runner, _flees, start: .6f, until: Falls);
        var walked = Math.Clamp(seconds, WalksIn, Stops) - WalksIn;
        _gunner.Position = new(.42f, 0, 2.6f - walked * MarchPace);
        _marches.Play(seconds, 0);
        var stands = seconds > Stops;
        _gunner.PublishPhase(stands ? loud > .25f ? Fires : 0 : Marches, stands ? seconds * 1.4f % 1 : walked * MarchPace / MarchStride % 1);
        // First the shots come from behind the eye, then from his own gun.
        var early = seconds < WalksIn;
        _flash.Position = early ? new(.5f, 1.5f, 2.2f) : _gunner.Position + new Vector3(-.35f, 1.2f, -1.4f);
        var fires = early ? seconds is > Shoots and < Falls + 1 : seconds > Stops - .4f && seconds < 28;
        _flash.LightEnergy = fires ? 12 * loud * (Mathf.Sin(seconds * 130) > 0 ? 1 : .15f) : 0;

        void Flee(ClassicPlayerBody body, ClassicActing acts, float start, float until)
        {
            var ran = (Math.Clamp(seconds, Runs, until) - Runs) * RunPace;
            body.Position = new(body.Position.X, 0, start - ran);
            if (seconds < until) acts.Play(seconds * 2.6f, 0);
            else body.Bearing = null;
            body.Publish(seconds < until, ran / RunStride % 1, Vector3.Forward);
        }
    }

    private void Settle(float seconds)
    {
        _broken.Rotation = new(.05f * Mathf.Sin(seconds * 1.1f), 0, .09f * Mathf.Sin(seconds * .9f + 1));
        // They look about them, each in their own time.
        for (var guard = 0; guard < _guards.Count; guard++)
        {
            _guards[guard].Acts.Play(seconds + guard * 17, 0);
            _guards[guard].Body.PublishPhase(0, (seconds / 7 + guard * .31f) % 1);
        }
    }

    // The cave before the open door. A little light comes out of the vault, and the box has a lamp of its own.
    private void AtTheDoor(Node3D scene)
    {
        const float RollsBy = 4.4f, WheelRadius = 1.98f, PulledBy = .9f;
        var way = Stand(scene, "film_vault_entrance", Vector3.Zero, 0);
        var door = way.GetNode<Node3D>("vault_door");
        door.Transform = new(new Basis(Vector3.Back, -RollsBy / WheelRadius) * door.Transform.Basis, door.Position + new Vector3(RollsBy, 0, PulledBy));
        _shine = Shine(way, "lamp_glow");
        Shine(way, "screen").SetShaderParameter("power", .5f);
        foreach (var lamp in Named(way, "lamp_*").Where(lamp => lamp.Position.Z is > -10 and < 3))
        {
            var tube = new OmniLight3D
            {
                Position = lamp.Position * new Vector3(.86f, 1, 1),
                LightColor = Tube,
                OmniRange = 6.5f,
                ShadowEnabled = true,
                LightVolumetricFogEnergy = 1.6f,
            };
            _tubes.Add((tube, 1.1f));
            scene.AddChild(tube);
        }
        // What falls out through the opening cuts its teeth into the dust before it.
        var falls = Beam(new(-.5f, 3.1f, -6.2f), new(.35f, .1f, -14.5f), Tube, energy: 6, angle: 26, haze: 5);
        scene.AddChild(falls);
        var box = Stand(scene, "film_door_panel", Box, Mathf.Pi);
        _pilot = Shine(box.GetNode<Node3D>("pilot"), "lamp_glow");
        Shine(box.GetNode<Node3D>("bulb"), "lamp_glow").SetShaderParameter("power", 3);
        _monitor = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Monitor }) });
        _monitor.SetShaderParameter("seen", _inside.GetTexture());
        Dress(box, "screen", _monitor);
        // The shade's own shadow would swallow its light, so the lamp hangs just under it.
        scene.AddChild(_lamp = Beam(Before(0, .57f, .17f), Before(0, -.2f, .02f), Warm, energy: 2.4f, angle: 48, haze: .8f));
        scene.AddChild(Beam(Before(-.75f, .5f, .8f), Before(0, 0, 0), new("9fb6cf"), energy: 1.3f, angle: 24, haze: .2f));
        scene.AddChild(_glow = new OmniLight3D { Position = Before(-.13f, .09f, .16f), LightColor = new("c8ffe0"), OmniRange = .8f });
        // A poor light on the rock and along the ground, so that the opening stands before something.
        scene.AddChild(Beam(new(-2.0f, 2.7f, -15.5f), new(-1.3f, 1.2f, -10.6f), new("6f8796"), energy: 1.6f, angle: 38, haze: .4f));
        scene.AddChild(Motes(new(.2f, 1.5f, -13), around: new(1.6f, 1.1f, 1.6f)));
        scene.AddChild(Smoke(new(-.4f, .2f, -9.2f), size: 1.6f));
    }

    private void InThePassage(Node3D scene)
    {
        var passage = Stand(scene, "film_overseer_corridor", Vector3.Zero, 0);
        Shine(passage, "lamp_glow").SetShaderParameter("power", 2.4f);
        foreach (var lamp in Named(passage, "lamp_*"))
            scene.AddChild(new OmniLight3D { Position = lamp.Position * new Vector3(.84f, .97f, 1), LightColor = Tube, LightEnergy = .8f, OmniRange = 5 });
        // Those who run throw long shadows toward the eye.
        scene.AddChild(Beam(new(0, 2.7f, -12), new(0, .4f, -2), Tube, energy: 5, angle: 24, haze: .8f));
        scene.AddChild(_runner = Dweller(seed: 5));
        scene.AddChild(_farRunner = Dweller(seed: 8));
        (_runner.Position, _farRunner.Position) = (new(.25f, 0, 0), new(-.35f, 0, 0));
        (_flees, _farFlees) = (new(_runner, Hunted), new(_farRunner, Hunted));
        scene.AddChild(_gunner = Mutant(0));
        _gunner.Face(Vector3.Forward);
        _marches = new(_gunner, Brutal);
        scene.AddChild(_flash = new OmniLight3D { LightColor = Muzzle, OmniRange = 11, ShadowEnabled = true });
    }

    private void InTheHall(Node3D scene)
    {
        var hall = Stand(scene, "film_command_hall", Vector3.Zero, 0);
        Shine(hall, "lamp_glow").SetShaderParameter("power", 1.3f);
        Shine(hall, "screen").SetShaderParameter("power", .25f);
        _broken = hall.GetNode<Node3D>("hanging_lamp");
        foreach (var lamp in Named(hall, "lamp_*").Where(lamp => !lamp.Name.ToString().Contains("dead")))
            scene.AddChild(new OmniLight3D { Position = lamp.Position + Vector3.Down * .2f, LightColor = Tube, LightEnergy = .7f, OmniRange = 7, ShadowEnabled = true });
        // One lamp over the desk, and all who stand round it throw their shadows outward.
        scene.AddChild(Beam(new(.2f, 3.4f, -.2f), Desk, Tube, energy: 7, angle: 44, haze: .8f));
        Stand(scene, "ring_console", Desk, .4f);
        // Those who did not get away, and one shot down below the panel.
        foreach (var (seed, x, z, turn) in new[] { (11, 3.4f, 1.9f, .4f), (12, 2.2f, -2.6f, 2.3f), (13, -1.3f, -4.1f, -.5f) })
        {
            var dead = Dweller(seed);
            dead.Position = new(x, 0, z);
            scene.AddChild(dead);
            dead.Act(Shot, 1);
            dead.Publish(false, 0, Vector3.Back.Rotated(Vector3.Up, turn));
        }
        for (var guard = 0; guard < 4; guard++)
        {
            var leans = guard % 2 == 0;
            var place = new Vector3(0, 0, leans ? 1.75f : 2.35f).Rotated(Vector3.Up, 1.1f + guard * 1.45f);
            var mutant = Mutant(guard);
            mutant.Position = place;
            scene.AddChild(mutant);
            // Those who do not care for the desk keep an eye on the room.
            mutant.Face((-place.Normalized()).Rotated(Vector3.Up, leans ? .1f : .9f));
            _guards.Add((mutant, new(mutant, leans ? Curious : Brutal)));
        }
    }

    private static IEnumerable<Node3D> Named(Node3D model, string pattern) => model.FindChildren(pattern, nameof(Node3D), true, false).OfType<Node3D>();

    private ClassicPlayerBody Dweller(int seed) =>
        Stage.Assets.Humanoid(
            seed % 2 == 0 ? "art/critters/nfvaltaa.frm" : "art/critters/nmvaltaa.frm",
            who: new("film-dweller", seed, seed % 2 == 0, seed % 2 == 0 ? ClassicKind.Woman : ClassicKind.Man, false, null))
        ?? throw new InvalidOperationException("The vault has no dwellers.");

    /// <summary>One of the mutants with miniguns who keep the Military Base, as they stand there.</summary>
    private ClassicCreatureBody Mutant(int number)
    {
        var placed = Garrison[number % Garrison.Length];
        var (path, _) = Stage.Art.Critter(placed.Fid, placed.Frame);
        return Stage.Assets.Creature(path, Stage.Art, placed, ClassicWorldPreview.ReadPolicy()) ?? throw new InvalidOperationException("The mutants have no bodies.");
    }

    private Fallout1NativeMapObject[] Garrison => field ??=
    [
        .. Stage.Catalog.Load("maps/mbstrg12.map").Objects.TopLevelObjects
            .Where(row => row.Prototype.ObjectType == 1 && ((row.Fid >> 12) & 0xf) == Minigun)
            .Where(row => Stage.Art.Critter(row.Fid, row.Frame).Path.Contains("mamtn", StringComparison.OrdinalIgnoreCase)),
    ];
}
