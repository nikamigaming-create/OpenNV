using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Interplay;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// Vault 13 falls to the mutants. It is heard at the door first and then watched on the door's small screen, through the eyes
/// that hang in the corners of the vault. The guns flash when the film's own sound has them fire.
/// </summary>
internal sealed partial class ClassicOverrunFilm(ClassicFilmSet set) : ClassicCutFilm(set, length: 66, darkens: .3f)
{
    private const float Watched = 18.2f, Runs = 18.6f, Falls = 21.6f, WalksIn = 21, SignalFails = 61;
    private const float RunPace = 2.9f, RunStride = 1.75f, MarchPace = 1.05f, MarchStride = 1.9f;
    private const int Minigun = 9, Marches = 1, Fires = 46, Shot = 26;
    private const string Door = "Door", Passage = "Passage", Hall = "Hall";
    private static readonly Vector3 Panel = new(-1.258f, 1.255f, 2.072f), Corner = new(-4.2f, 3.1f, 4.2f), Desk = Vector3.Zero;
    private static readonly Color Tube = new("dfe9ff"), Muzzle = new("ffc46a");

    // What a worn-out camera makes of a scene: one colour, lines, grain, and a picture that slips now and then.
    private const string Monitor = """
        shader_type spatial;
        render_mode unshaded, depth_test_disabled, shadows_disabled, fog_disabled;
        uniform sampler2D seen : hint_screen_texture, filter_linear, repeat_disable;
        uniform float lost;
        float grain(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        void fragment() {
            vec2 at = SCREEN_UV - .5;
            at *= 1. + .16 * dot(at, at);
            float tick = floor(TIME * 24.);
            float slip = step(.985, grain(vec2(tick, 7.))) + lost;
            at.x += (grain(vec2(floor(at.y * 90.), tick)) - .5) * (.0022 + .05 * slip);
            vec2 from = at + .5;
            float inside = step(0., from.x) * step(from.x, 1.) * step(0., from.y) * step(from.y, 1.);
            vec3 colour = textureLod(seen, clamp(from, 0., 1.), 1.).rgb;
            float light = pow(dot(colour, vec3(.3, .59, .11)), .82) * 1.25;
            float noise = grain(FRAGCOORD.xy * .5 + tick * 13.7);
            light = mix(light + (noise - .5) * .16, noise * .55, lost);
            light *= .84 + .16 * sin(SCREEN_UV.y * 1500.);
            light *= 1. + .10 * smoothstep(.06, 0., abs(fract(SCREEN_UV.y + TIME * .11) - .5));
            ALBEDO = vec3(.62, 1., .72) * light * inside * (1. - 1.5 * dot(at, at));
        }
        """;

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Door, new(-.55f, 1.5f, 3.35f), new(-.35f, 1.62f, -10), new(-.5f, 1.5f, 3.2f), new(-.35f, 1.62f, -10), 46),
        new(10, Door, Panel + new Vector3(.52f, .10f, .62f), Panel, Panel + new Vector3(.36f, .07f, .44f), Panel, 34),
        new(Watched, Passage, new(1.2f, 2.62f, 1.6f), new(-.25f, .9f, -6), new(1.2f, 2.62f, 1.6f), new(-.25f, .9f, -6), 58),
        new(28, Hall, Corner, new(4.5f, .6f, 3), Corner, new(2.5f, .4f, -1.5f), 56),
        new(34.6f, Hall, Corner, new(2.5f, .4f, -1.5f), Corner, new(-1.2f, .7f, -4.8f), 52),
        new(49, Hall, Corner, new(-1.2f, .7f, -4.8f), Corner, Desk + Vector3.Up * 1.1f, 48),
    ];

    private readonly ClassicFilmVoice _sound = new();
    private readonly List<OmniLight3D> _tubes = [];
    private readonly List<ClassicCreatureBody> _guards = [];
    private ShaderMaterial _monitor = null!, _little = null!;
    private MeshInstance3D _look = null!;
    private OmniLight3D _screen = null!, _flash = null!;
    private Node3D _broken = null!;
    private ClassicPlayerBody _runner = null!;
    private ClassicCreatureBody _gunner = null!;

    internal override void Hear(ReadOnlySpan<short> sound, InterplaySoundFormat format) => _sound.Hear(sound, format);

    protected override void Build()
    {
        AtTheDoor(Place(Door, Indoors(new Color("39434e"), .12f)));
        InThePassage(Place(Passage, Indoors(new Color("4a5560"), .4f)));
        InTheHall(Place(Hall, Indoors(new Color("4a5560"), .34f)));
        _monitor = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Monitor }), RenderPriority = 100 });
        _look = new() { Mesh = NativeHold.Keep(new QuadMesh { Size = new(1, 1), Material = _monitor }), Position = new(0, 0, -.2f), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
        Camera.AddChild(_look);
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        var loud = _sound.Loudness(at);
        _look.Visible = seconds >= Watched;
        _monitor.SetShaderParameter("lost", Mathf.SmoothStep(SignalFails - .4f, SignalFails, seconds));
        // Every blow on the door goes through the lamps on this side of it.
        foreach (var tube in _tubes) tube.LightEnergy = .55f * Flicker(seconds * 1.3f + tube.Position.Z) * (1 - .8f * loud);
        _screen.LightEnergy = .35f + .9f * loud;
        _little.SetShaderParameter("power", .8f + 2.2f * loud);
        Hunt(seconds, loud);
        Settle(seconds);
    }

    // One of the vault runs for the stairs. What comes down the passage after them has no need to run.
    private void Hunt(float seconds, float loud)
    {
        var ran = Math.Clamp(seconds, Runs, Falls) - Runs;
        _runner.Position = new(.35f, 0, -11 + ran * RunPace);
        var falling = (seconds - Falls) / 1.1f;
        if (falling > 0) _runner.Act(Shot, falling);
        _runner.Publish(falling <= 0, ran * RunPace / RunStride, Vector3.Back);
        var walked = Math.Max(0, seconds - WalksIn);
        var stops = Math.Min(walked, 5.4f);
        _gunner.Position = new(-.3f, 0, -17 + stops * MarchPace);
        _gunner.PublishPhase(walked > stops ? Fires : Marches, walked > stops ? (seconds * 1.4f) % 1 : (stops * MarchPace / MarchStride) % 1);
        _flash.Position = _gunner.Position + new Vector3(.1f, 1.5f, 1.5f);
        _flash.LightEnergy = seconds is > Watched and < 28 ? 14 * loud * (Mathf.Sin(seconds * 130) > 0 ? 1 : .15f) : 0;
    }

    private void Settle(float seconds)
    {
        _broken.Rotation = new(.05f * Mathf.Sin(seconds * 1.1f), 0, .09f * Mathf.Sin(seconds * .9f + 1));
        // They look about them, each in their own time.
        for (var guard = 0; guard < _guards.Count; guard++) _guards[guard].PublishPhase(0, (seconds / 7 + guard * .31f) % 1);
    }

    private void AtTheDoor(Node3D scene)
    {
        var way = Stand(scene, "film_vault_entrance", Vector3.Zero, 0);
        _little = Shine(way, "screen");
        foreach (var lamp in way.FindChildren("lamp_*", nameof(Node3D), true, false).OfType<Node3D>().Where(lamp => lamp.Position.Z is > -4 and < 5))
        {
            var tube = new OmniLight3D { Position = lamp.Position * new Vector3(.86f, 1, 1), LightColor = Tube, OmniRange = 5.5f, ShadowEnabled = true, LightVolumetricFogEnergy = .8f };
            _tubes.Add(tube);
            scene.AddChild(tube);
        }
        scene.AddChild(_screen = new OmniLight3D { Position = Panel + new Vector3(.12f, .08f, .22f), LightColor = new("9dffb8"), OmniRange = 1.8f });
    }

    private void InThePassage(Node3D scene)
    {
        var passage = Stand(scene, "film_overseer_corridor", Vector3.Zero, 0);
        Shine(passage, "lamp_glow").SetShaderParameter("power", 1.6f);
        foreach (var lamp in passage.FindChildren("lamp_*", nameof(Node3D), true, false).OfType<Node3D>())
            scene.AddChild(new OmniLight3D { Position = lamp.Position + Vector3.Down * .15f, LightColor = Tube, LightEnergy = .5f, OmniRange = 6 });
        scene.AddChild(_runner = Dweller(seed: 5));
        scene.AddChild(_gunner = Mutant(0));
        _gunner.Face(Vector3.Back);
        scene.AddChild(_flash = new OmniLight3D { LightColor = Muzzle, OmniRange = 11, ShadowEnabled = true });
    }

    private void InTheHall(Node3D scene)
    {
        var hall = Stand(scene, "film_command_hall", Vector3.Zero, 0);
        Shine(hall, "lamp_glow").SetShaderParameter("power", 1.3f);
        Shine(hall, "screen").SetShaderParameter("power", .25f);
        _broken = hall.GetNode<Node3D>("hanging_lamp");
        foreach (var lamp in hall.FindChildren("lamp_*", nameof(Node3D), true, false).OfType<Node3D>().Where(lamp => !lamp.Name.ToString().Contains("dead")))
            scene.AddChild(new OmniLight3D { Position = lamp.Position + Vector3.Down * .2f, LightColor = Tube, LightEnergy = .7f, OmniRange = 7, ShadowEnabled = true });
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
            var place = new Vector3(0, 0, 2.05f).Rotated(Vector3.Up, 1.1f + guard * 1.45f);
            var mutant = Mutant(guard);
            mutant.Position = place;
            scene.AddChild(mutant);
            mutant.Face(-place.Normalized());
            _guards.Add(mutant);
        }
    }

    private ClassicPlayerBody Dweller(int seed) =>
        Stage.Assets.Humanoid(seed % 2 == 0 ? "art/critters/nfvaltaa.frm" : "art/critters/nmvaltaa.frm", who: new("film-dweller", seed, seed % 2 == 0, seed % 2 == 0 ? ClassicKind.Woman : ClassicKind.Man, false, null))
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
