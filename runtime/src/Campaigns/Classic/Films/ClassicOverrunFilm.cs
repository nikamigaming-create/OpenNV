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
    private const float Struggles = 10.6f, Parted = 12.6f, Runs = 16.2f, Shoots = 19.6f, Falls = 20.3f, WalksIn = 23.4f, Stops = 26.2f;
    private const float Patrols = 35.4f, PatrolEnds = 39.2f, Tinkers = 49, TinkerEnds = 57, Peers = 18.8f, PeersNoMore = 20.9f, ReachesDoor = 18.9f;
    private const float RunPace = 2.1f, RunStride = 1.5f, MarchPace = 1.05f, MarchStride = 1.9f;
    private const int Minigun = 9, Marches = 1, Fires = 46, Shot = 26;
    private const string Outside = "Outside", Passage = "Passage", Room = "Room";
    private static readonly Vector3 OverWreck = new(-3.2f, 3.4f, 1.6f), OverBody = new(1.9f, 3.3f, 3.5f), Machine = new(.9f, 0, 1.2f);
    private static readonly Color Tube = new("dfe9ff"), Muzzle = new("ffc46a");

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
            light = mix(light + (noise - .5) * .06, step(.62, noise) * .75, clamp(lost + band, 0., 1.));
            light *= .80 + .20 * sin(UV.y * 1500.);
            light *= 1. + .12 * smoothstep(.05, 0., abs(fract(UV.y + TIME * .11) - .5));
            vec2 rim = UV - .5;
            ALBEDO = vec3(.012, .016, .014);
            ROUGHNESS = .14;
            SPECULAR = .7;
            EMISSION = vec3(.95, 1., .96) * max(light, 0.) * (1. - 1.3 * dot(rim, rim)) * .82;
        }
        """;

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Outside, new(.55f, 1.75f, 7.6f), new(.15f, 2.45f, 0), new(.45f, 1.8f, 7.1f), new(.10f, 2.45f, 0), 48),
        new(SeesBox, Outside, Before(-.10f, -.06f, .66f), Before(.03f, .015f, 0), Before(-.13f, -.03f, .54f), Before(.0f, .025f, 0), 40),
        new(FillsPicture, Outside, Before(-.19f, .055f, .40f), Before(-.115f, .088f, 0), Before(-.17f, .075f, .345f), Before(-.118f, .089f, 0), 40),
    ];

    // What the box's screen shows, in turn. Every eye hangs high in a corner and looks down.
    private static readonly ClassicShot[] Eyes =
    [
        new(0, Passage, new(.95f, 2.3f, 1.9f), new(-.2f, .75f, -1.5f), new(.95f, 2.3f, 1.9f), new(-.2f, .75f, -1.5f), 48),
        new(Parted, Room, OverWreck, new(1.0f, .6f, -3.2f), OverWreck, new(.4f, .6f, -3.2f), 50),
        new(Runs, Passage, new(.85f, 2.4f, 1.9f), new(-.30f, .75f, -4.5f), new(.85f, 2.4f, 1.9f), new(-.30f, .75f, -4.5f), 58),
        new(28, Room, OverWreck, new(1.0f, .5f, -3.2f), OverWreck, new(-1.9f, .7f, -3.3f), 50),
        new(Patrols, Room, OverBody, new(4.6f, .9f, -3.4f), OverBody, new(4.1f, .8f, .3f), 46),
        new(Tinkers, Room, new(-2.9f, 3.2f, -2.4f), new(1.5f, 1.2f, .7f), new(-2.9f, 3.2f, -2.4f), new(1.1f, 1.25f, 1.0f), 34),
        new(TinkerEnds, Room, OverBody, new(4.1f, .8f, .7f), OverBody, new(4.1f, .7f, .1f), 46),
    ];

    // Their heads sit low between their shoulders, and what they carry pulls them down.
    private static readonly ClassicBearing[] Brutal =
    [
        new("Bip01 Spine", new(-6, 0, 0), Wanders: new(1.5f, 2, 2.5f)),
        new("Bip01 Spine1", new(-8, 0, 0), Wanders: new(2, 4, 2)),
        new("Bip01 Neck", new(-8, 0, 0), Wanders: new(3, 9, 2)),
        new("Bip01 Head", new(4, 0, 0), Wanders: new(5, 16, 4)),
    ];

    // He bends over the machine and wonders at its light.
    private static readonly ClassicBearing[] Curious =
    [
        new("Bip01 Spine", new(-16, 0, 0), Wanders: new(3, 2, 2)),
        new("Bip01 Spine1", new(-14, 0, 0), Wanders: new(3, 5, 2)),
        new("Bip01 Neck", new(-10, 0, 0), Wanders: new(4, 8, 2)),
        new("Bip01 Head", new(-4, 0, 0), Wanders: new(7, 14, 6)),
    ];

    // Shot down, and still trying to get away on the elbows.
    private static readonly ClassicBearing[] Creeping =
    [
        new("Bip01 Spine1", new(14, 0, 0), Wanders: new(5, 3, 4)),
        new("Bip01 Neck", new(16, 0, 0), Wanders: new(6, 5, 3)),
        new("Bip01 Head", new(14, 0, 0), Wanders: new(9, 9, 5)),
        new("Bip01 L UpperArm", Vector3.Zero, Wanders: new(12, 0, 14)),
        new("Bip01 R UpperArm", Vector3.Zero, Wanders: new(14, 0, 10)),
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
    private readonly Dictionary<string, (Node3D Scene, Godot.Environment Air)> _watched = [];
    private readonly WorldEnvironment _air = new();
    private readonly Camera3D _eye = new() { Near = .04f, Far = 60 };
    private SubViewport _inside = null!;
    private ShaderMaterial _monitor = null!, _shine = null!;
    private OmniLight3D _glow = null!, _flash = null!;
    private ClassicGearDoor _door = null!;
    private ClassicPlayerBody _runner = null!, _farRunner = null!, _victim = null!, _dying = null!;
    private ClassicActing _flees = null!, _farFlees = null!, _marches = null!, _creeps = null!, _patrols = null!, _wonders = null!;
    private ClassicCreatureBody _gunner = null!, _patrol = null!, _tinkerer = null!;

    /// <summary>A place before the box that moves the door: so far to its right, above its middle and before its face.</summary>
    private static Vector3 Before(float right, float up, float away) => ClassicGearDoor.Panel * new Vector3(right, up, away);

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _sound.Hear(sound, format);

    protected override void Build()
    {
        _inside = new() { Size = new(1200, 900), OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa2X };
        AddChild(_inside);
        _inside.AddChild(_air);
        _inside.AddChild(_eye);
        InThePassage(Watch(Passage, Indoors(new Color("8a96a4"), 1.2f)));
        InTheRoom(Watch(Room, Indoors(new Color("6a7682"), .8f)));
        _eye.MakeCurrent();
        AtTheDoor(Place(Outside, Indoors(new Color("66705f"), .8f)));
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
        _shine.SetShaderParameter("power", 1.6f * (1 - .8f * loud));
        _door.Burn(above: .34f * (1 - .4f * loud), floor: .8f, box: .22f * (.95f + .05f * Mathf.Sin(seconds * 23)) * (1 - .35f * loud));
        _glow.LightEnergy = .03f + .06f * loud;
        Hunt(seconds, loud);
        InTheRoomMove(seconds);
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
        Flee(_farRunner, _farFlees, start: -4, until: ReachesDoor);
        _victim.Visible = seconds < Parted;
        _victim.Act(Shot, Math.Clamp((seconds - Struggles) / 2.2f, 0, 1));
        _victim.Publish(false, 0, Vector3.Forward);
        var falling = (seconds - Falls) / .9f;
        if (falling > 0) _runner.Act(Shot, falling);
        Flee(_runner, _flees, start: 2.6f, until: Falls);
        var walked = Math.Clamp(seconds, WalksIn, Stops) - WalksIn;
        var struggles = seconds < Parted;
        // Before he comes one sees the crown of his head for a moment, right under the eye.
        var peers = seconds is > Peers and < PeersNoMore;
        _gunner.Position = struggles ? new(.25f, 0, -2.1f) : peers ? new(.92f, 0, 1.22f) : new(.70f, 0, 2.6f - walked * MarchPace);
        _gunner.Face(struggles ? new Vector3(-.45f, 0, .6f).Normalized() : Vector3.Forward);
        _marches.Play(seconds, 0);
        var stands = struggles || seconds > Stops;
        _gunner.PublishPhase(stands ? loud > .25f ? Fires : 0 : Marches, stands ? seconds * 1.4f % 1 : walked * MarchPace / MarchStride % 1);
        // First the shots come from behind the eye, then from his own gun.
        var early = !struggles && seconds < WalksIn;
        _flash.Position = early ? new(.5f, 1.5f, 2.2f) : _gunner.Position + new Vector3(-.35f, 1.2f, struggles ? .7f : -1.4f);
        var fires = early ? seconds is > Shoots and < Falls + 1 : struggles ? seconds > Struggles : seconds > Stops - .4f && seconds < 28;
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

    // One walks past in the dark and does not look down. Another has found the machine.
    private void InTheRoomMove(float seconds)
    {
        _creeps.Play(seconds, 0);
        _dying.Publish(false, 0, Vector3.Right);
        var walked = Math.Clamp(seconds, Patrols, PatrolEnds) - Patrols;
        _patrol.Position = new(4.2f - walked * MarchPace, 0, -1.2f);
        _patrol.Visible = seconds < PatrolEnds;
        _patrols.Play(seconds, 0);
        _patrol.PublishPhase(Marches, walked * MarchPace / MarchStride % 1);
        _tinkerer.Visible = seconds is > Tinkers and < TinkerEnds;
        _wonders.Play(seconds, 0);
        _tinkerer.PublishPhase(0, seconds / 7 % 1);
    }

    // The hall before the open door. A little light comes out of the vault, and the box has a lamp of its own.
    private void AtTheDoor(Node3D scene)
    {
        scene.AddChild(_door = new(Stage));
        _door.Move(pulled: 1, rolled: 1);
        // Through the opening one sees the first tubes of the way in, and no farther.
        var way = Stand(scene, "film_overseer_corridor", new(0, .95f, -3.4f), 0);
        _shine = Shine(way, "lamp_glow");
        foreach (var z in new[] { -2.4f, -5 })
        {
            var tube = new OmniLight3D { Position = new(-.9f, 3.0f, z), LightColor = Tube, OmniRange = 4, LightVolumetricFogEnergy = 1.2f };
            _tubes.Add((tube, .22f));
            scene.AddChild(tube);
        }
        // What falls out through the opening cuts its teeth into the dust before it.
        scene.AddChild(Beam(new(-.6f, 3.2f, -2.6f), new(.5f, .3f, 2.6f), Tube, energy: 1.6f, angle: 30, haze: 1.2f));
        _monitor = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Monitor }) });
        _monitor.SetShaderParameter("seen", _inside.GetTexture());
        _door.Watch(_monitor);
        // The lamp over the box is weak, and what comes from the side only draws the edges of its switches.
        scene.AddChild(Beam(Before(.75f, .45f, .7f), Before(0, 0, 0), new("9fb6cf"), energy: .5f, angle: 24, haze: 0));
        scene.AddChild(_glow = new OmniLight3D { Position = Before(-.13f, .09f, .16f), LightColor = new("dfe8e2"), LightSpecular = 0, OmniRange = .9f });
        scene.AddChild(Specks(new(.2f, 1.6f, 1), around: new(2, 1.2f, 1.4f)));
        scene.AddChild(Vapour(new(0, .5f, .8f), new(3, .2f, .5f), size: 1.6f, new Color(.3f, .32f, .33f, .10f)));
    }

    private void InThePassage(Node3D scene)
    {
        var passage = Stand(scene, "film_watched_passage", Vector3.Zero, 0);
        Shine(passage, "lamp_glow").SetShaderParameter("power", 5);
        // One lamp burns, and whoever is in the passage stands dark before what it lights.
        var lamp = passage.GetNode<Node3D>("lamp").Position;
        scene.AddChild(new OmniLight3D { Position = lamp + new Vector3(-.15f, -.05f, 0), LightColor = Tube, LightEnergy = 2.6f, OmniRange = 11, ShadowEnabled = true });
        scene.AddChild(new OmniLight3D { Position = new(0, 2.3f, -9), LightColor = Tube, LightEnergy = 1.4f, OmniRange = 8 });
        scene.AddChild(_victim = Dweller(seed: 7));
        _victim.Position = new(-.35f, 0, -1.3f);
        scene.AddChild(_runner = Dweller(seed: 5));
        scene.AddChild(_farRunner = Dweller(seed: 8));
        (_runner.Position, _farRunner.Position) = (new(.25f, 0, 0), new(-.35f, 0, 0));
        (_flees, _farFlees) = (new(_runner, Hunted), new(_farRunner, Hunted));
        scene.AddChild(_gunner = Mutant(0));
        _gunner.Face(Vector3.Forward);
        _marches = new(_gunner, Brutal);
        scene.AddChild(_flash = new OmniLight3D { LightColor = Muzzle, OmniRange = 11, ShadowEnabled = true });
    }

    private void InTheRoom(Node3D scene)
    {
        var room = Stand(scene, "film_watched_room", Vector3.Zero, 0);
        Shine(room, "lamp_glow").SetShaderParameter("power", 1.6f);
        // Three lamps are left: a wide one over the wreck, a narrow one over the wall, and the ring of the machine.
        scene.AddChild(Beam(new(-1.2f, 3.7f, .4f), new(-.2f, .3f, -2.8f), Tube, energy: 2.2f, angle: 50, haze: .3f));
        scene.AddChild(Beam(new(3.7f, 3.75f, .1f), new(4.0f, 0, .1f), Tube, energy: 4, angle: 33, haze: .6f));
        scene.AddChild(new OmniLight3D { Position = Machine + Vector3.Up * 2.75f, LightColor = Tube, LightEnergy = 1.4f, OmniRange = 5, ShadowEnabled = true });
        // From the side falls just enough on the machine to tell its pipes from the one who bends over them.
        scene.AddChild(new OmniLight3D { Position = new(-.9f, 2.4f, -.5f), LightColor = Tube, LightEnergy = .9f, OmniRange = 4 });
        foreach (var (seed, x, z, turn) in new[] { (11, .2f, -1.7f, .4f), (12, -1.9f, -2.0f, 2.3f) })
            Fallen(seed, new(x, 0, z)).Publish(false, 0, Vector3.Back.Rotated(Vector3.Up, turn));
        _dying = Fallen(13, new(3.6f, 0, .5f));
        _creeps = new(_dying, Creeping);
        scene.AddChild(_patrol = Mutant(1));
        _patrol.Face(Vector3.Left);
        _patrols = new(_patrol, Brutal);
        scene.AddChild(_tinkerer = Mutant(2));
        _tinkerer.Position = Machine + new Vector3(.82f, 0, -.86f);
        _tinkerer.Face(new Vector3(-.82f, 0, .86f).Normalized());
        _wonders = new(_tinkerer, Curious);

        ClassicPlayerBody Fallen(int seed, Vector3 at)
        {
            var body = Dweller(seed);
            body.Position = at;
            scene.AddChild(body);
            body.Act(Shot, 1);
            return body;
        }
    }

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
