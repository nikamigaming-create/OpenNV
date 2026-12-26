using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What the television reports: soldiers in a town that they hold. It is played in a small world of its own.</summary>
internal sealed partial class ClassicIntroFilm
{
    private const float NewsBegins = 33.2f, Fires = 37.6f, Waves = 40.2f, Portrait = 44.4f, NewsEnds = 48;
    private const int ShotDead = 26;
    private static readonly Vector3 Studio = new(0, 0, 300);

    // Heavy plates want to be carried with bent knees and a low head.
    private static readonly ClassicBearing[] Guarding =
    [
        new("Bip01 Spine", new(-4, 0, 0), Wanders: new(1, 3, 1.5f)),
        new("Bip01 Spine1", new(-4, 6, 0), Wanders: new(1, 3, 1)),
        new("Bip01 Head", new(-6, 0, 2), Wanders: new(4, 14, 3)),
        new("Bip01 R UpperArm", new(28, 0, 0), Stresses: new(18, 0, 0)),
        new("Bip01 R Forearm", new(52, 0, 0), Stresses: new(-14, 0, 0)),
        new("Bip01 L UpperArm", new(34, 0, 0), Stresses: new(14, 0, 0)),
        new("Bip01 L Forearm", new(46, 0, 0)),
    ];

    // The one who has seen the camera lifts an arm to those at home.
    private static readonly ClassicBearing[] Greeting =
    [
        new("Bip01 Spine1", new(-2, 0, 0), Stresses: new(3, 0, 5), Wanders: new(1, 3, 1)),
        new("Bip01 Head", new(-4, 0, 0), Stresses: new(6, 0, 8), Wanders: new(3, 8, 3)),
        new("Bip01 R UpperArm", new(10, 0, 0), Stresses: new(128, 0, 0)),
        new("Bip01 R Forearm", new(20, 0, 0), Stresses: new(12, 0, 0), Wanders: new(0, 0, 26)),
    ];

    private static readonly ClassicBearing[] Kneeling =
    [
        new("Bip01 Spine", new(-10, 0, 0), Wanders: new(3, 1, 1)),
        new("Bip01 Spine1", new(-12, 0, 0), Wanders: new(3, 1, 1)),
        new("Bip01 Neck", new(-22, 0, 0), Wanders: new(4, 3, 2)),
        new("Bip01 L Calf", new(-94, 0, 0)),
        new("Bip01 R Calf", new(-94, 0, 0)),
        new("Bip01 L UpperArm", new(-32, 0, 0)),
        new("Bip01 R UpperArm", new(-32, 0, 0)),
    ];

    private static readonly ClassicBearing[] Posing =
    [
        new("Bip01 Spine2", new(-3, 10, 0), Wanders: new(1, 2, 1)),
        new("Bip01 Neck", new(3, -4, 0), Wanders: new(1, 3, 1)),
        new("Bip01 Head", new(4, -4, 0), Wanders: new(3, 9, 2)),
    ];

    private const string Banner = """
        shader_type spatial;
        render_mode cull_disabled;
        void vertex() { VERTEX.z += .10 * sin(UV.x * 9. - TIME * 2.6) * UV.x + .04 * sin(UV.y * 7. + TIME * 1.7); }
        void fragment() {
            vec2 at = UV + vec2(0., .03 * sin(UV.x * 9. - TIME * 2.6));
            float field = step(at.x, .42) * step(at.y, .54);
            vec2 cell = fract(at * vec2(11.9, 9.25)) - .5;
            // A fifth of the star is enough: the straight edge from its point to the notch beside it.
            float fifth = 6.2832 / 5., turn = abs(mod(atan(cell.x, -cell.y) + fifth * .5, fifth) - fifth * .5);
            vec2 on = length(cell) * vec2(cos(turn), sin(turn));
            float star = step(.264 * (on.y - .094) + .094 * (on.x - .129), 0.);
            float stripe = step(.5, fract(at.y * 6.5));
            ALBEDO = mix(mix(vec3(.78), vec3(.22, .05, .05), stripe), mix(vec3(.05, .07, .16), vec3(.85), star), field) * (.12 + .07 * cos(UV.x * 9. - TIME * 2.6));
            ROUGHNESS = .9;
        }
        """;

    private readonly SubViewport _news = new()
    {
        Size = new(1024, 768),
        OwnWorld3D = true,
        RenderTargetUpdateMode = SubViewport.UpdateMode.Disabled,
        Msaa3D = Viewport.Msaa.Msaa2X,
    };
    private readonly Camera3D _reporter = new() { Near = .05f, Far = 400 };
    private readonly OmniLight3D _shot = new() { LightColor = Colors.White, OmniRange = 9 };
    private readonly List<(ClassicPlayerBody Body, ClassicActing Acts, Vector3 Looks)> _soldiers = [];
    private ClassicPlayerBody _prisoner = null!;
    private ClassicActing _kneels = null!;

    private void Newsreel()
    {
        AddChild(_news);
        // A dull day in a side street: the house front is grey, the road before it nearly black.
        var sun = ClassicGreyDay.Sun(new(-.7f, .75f, .75f), energy: .95f, reach: 40);
        var air = ClassicGreyDay.Air(sun, cover: .9f, bright: .72f, haze: .012f);
        air.AmbientLightEnergy = .40f;
        foreach (var part in new Node[] { sun, new WorldEnvironment { Environment = NativeHold.Keep(air) }, _reporter, _shot }) _news.AddChild(part);
        var town = new Node3D();
        _news.AddChild(town);
        Dress(Stand(town, "film_news_street", Vector3.Zero, 0).GetNode<Node3D>("torn"), "stone_pale", ClassicGreyDay.Stone(.30f));
        Stand(town, "ruin_bank", new(-34, 0, -30), .4f);
        town.AddChild(Vapour(new(-6, 2.4f, -1), new(2, 1, .5f), size: 3, new Color(.10f, .10f, .10f, .22f)));
        Soldier(town, 1, new(-2.75f, 0, .95f), new Vector3(1, 0, .05f), Guarding);
        Soldier(town, 2, new(-1.75f, .14f, -.55f), new Vector3(.35f, 0, 1), Greeting);
        Soldier(town, 3, new(-3.55f, 0, 1.75f), new Vector3(1, 0, -.25f), Guarding);
        Soldier(town, 4, Studio, Vector3.Back, Posing);
        _prisoner = Extra("nmpeas", number: 7);
        town.AddChild(_prisoner);
        _kneels = new(_prisoner, Kneeling);
        var cloth = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Banner }) });
        town.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new PlaneMesh
            {
                Size = new(3.4f, 2.1f),
                SubdivideWidth = 40,
                SubdivideDepth = 24,
                Orientation = PlaneMesh.OrientationEnum.Z,
                Material = cloth,
            }),
            Position = Studio + new Vector3(.1f, 1.95f, -1.3f),
        });
        town.AddChild(Beam(Studio + new Vector3(-1.1f, 2.9f, 1.4f), Studio + new Vector3(0, 1.8f, 0), Colors.White, energy: 2.2f, angle: 34, haze: 0));
        _shot.Position = new(-1.7f, 1.4f, 1.0f);
    }

    private void Soldier(Node3D town, int number, Vector3 at, Vector3 looks, ClassicBearing[] part)
    {
        var body = Extra("napowr", number);
        body.Position = at;
        town.AddChild(body);
        body.Publish(false, 0, looks);
        if (part == Guarding)
        {
            // The rifle lies in the hand as the arm holds it: level, once the arm is raised.
            var level = new Basis(Vector3.Right, Mathf.DegToRad(-80)) * new Basis(Vector3.Up, Mathf.Pi / 2);
            body.Wear(Stage.Own("assault_rifle"), "Bip01 R Hand", level, new(0, 0, 0));
        }
        _soldiers.Add((body, new(body, part), looks));
    }

    private void Report(float seconds)
    {
        var runs = seconds is >= NewsBegins - 3 and < NewsEnds + .5f;
        _news.RenderTargetUpdateMode = runs ? SubViewport.UpdateMode.Always : SubViewport.UpdateMode.Disabled;
        if (!runs) return;
        var portrait = seconds >= Portrait;
        var shakes = new Vector3(.012f * Mathf.Sin(seconds * 2.7f), .010f * Mathf.Sin(seconds * 3.9f), 0);
        _reporter.Fov = portrait ? 34 : 38;
        _reporter.Position = shakes + (portrait ? Studio + new Vector3(-.12f, 1.74f, .92f) : new Vector3(-.35f, 2.7f, 9.6f));
        _reporter.LookAt((portrait ? Studio + new Vector3(0, 1.77f, 0) : new Vector3(-.35f, 1.55f, 0)) + shakes * 2);
        var fires = seconds is >= Fires and < Fires + .5f && Mathf.PosMod(seconds * 11, 1) < .5f;
        _shot.LightEnergy = fires ? 9 : 0;
        for (var number = 0; number < _soldiers.Count; number++)
        {
            var (body, acts, looks) = _soldiers[number];
            var stress = number == 1 ? Mathf.SmoothStep(Waves, Waves + .7f, seconds) : fires ? 1 : 0;
            acts.Play(seconds + number * 13, stress);
            body.Publish(false, 0, looks);
        }
        var falls = Math.Clamp((seconds - Fires) / 1.1f, 0, 1);
        if (seconds >= Fires) _prisoner.Act(ShotDead, falls); else _prisoner.Act(null, 0);
        _kneels.Play(seconds, 0);
        _prisoner.Position = new(-.75f, -.44f * (1 - Mathf.SmoothStep(0, .4f, falls)), .95f);
        _prisoner.Publish(false, 0, Vector3.Right);
    }
}
