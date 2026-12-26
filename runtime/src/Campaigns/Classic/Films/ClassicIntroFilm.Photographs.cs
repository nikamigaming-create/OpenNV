using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The photographs that go with the words about war. Each is a scene of its own in which little moves, as the smoke of a held breath.</summary>
internal sealed partial class ClassicIntroFilm
{
    private const float CloudSeen = 151.8f, RoadSeen = 161, WalkPace = 1.0f, WalkStride = 1.5f;

    private static readonly ClassicFilmName[] Makers =
    [
        new(.4f, 5, .36f, false, "", "BRIAN FARGO", "PRESENTS"),
        new(5.2f, 12.6f, .70f, true, "", "FALLOUT"),
        new(98, 106.4f, .04f, false, "Producer", "TIM CAIN"),
        new(106.6f, 113, .68f, false, "Art Director", "LEONARD BOYARSKY"),
        new(108.8f, 114.8f, .04f, true, "Technical Art Director", "JASON ANDERSON"),
        new(115, 120.6f, .04f, false, "Lead Programmers", "TIM CAIN", "CHRIS JONES"),
        new(117.4f, 123.4f, .64f, true, "Programmers", "JESSE REYNOLDS", "TIM HUME", "KEVIN WEATHERMAN", "NICK KESTING", "ROBERT HERTENSTEIN II", "JESS HEINIG"),
        new(123.8f, 129.4f, .04f, false, "Lead Artists", "LEONARD BOYARSKY", "JASON ANDERSON", "GARY PLATNER"),
        new(126, 131.6f, .64f, true, "Artists", "TRAMELL RAY ISAAC", "ROBERT COLLIER", "EDDIE RAINWATER", "SCOTT RODENHIZER", "SHARON SHELLMAN", "MICHAEL DEAN"),
        new(132.6f, 137.6f, .04f, false, "Lead Designer", "CHRIS TAYLOR"),
        new(134.6f, 140.4f, .70f, true, "Designers", "DAVID HENDEE", "SCOTT BENNIE"),
        new(140.8f, 146.4f, .04f, false, "Audio Director", "CHARLES DEENEN"),
        new(143.4f, 149, .64f, true, "Audio", "LARRY PEACOCK", "GREG ALLEN", "CRAIG DUMAN", "CHRIS BORDERS", "SERGIO BUSTAMANTE", "DOUG RAPPAPORT"),
        new(149.6f, 155, .72f, false, "Assistant Producer", "FRED HATCH"),
        new(152, 157.6f, .04f, true, "Technical Designer", "SCOTT EVERTS"),
        new(157.8f, 163.4f, .04f, false, "Division Director", "FEARGUS URQUHART"),
        new(160.8f, 166.6f, .70f, true, "Music", "MARK MORGAN"),
    ];

    // People who have lost what they had stand with sunken heads and shift their weight.
    private static readonly ClassicBearing[] Bereft =
    [
        new("Bip01 Spine", new(-5, 0, 0), Wanders: new(1.5f, 3, 3)),
        new("Bip01 Spine1", new(-7, 0, 0), Wanders: new(1.5f, 4, 2)),
        new("Bip01 Neck", new(-12, 0, 0), Wanders: new(4, 10, 3)),
        new("Bip01 Head", new(-8, 0, 0), Wanders: new(5, 14, 4)),
    ];

    // Ground that the flash has lit, brightest in its middle.
    private const string Plain = """
        shader_type spatial;
        render_mode unshaded, blend_add, cull_disabled;
        void fragment() {
            float across = abs(UV.x * 2. - 1.), up = UV.y;
            ALBEDO = vec3(1.5 * pow(1. - across, 1.3) * smoothstep(0., .35, up) * smoothstep(1., .45, up));
        }
        """;

    private readonly List<(Node3D Plane, Vector3 From)> _bombers = [];
    private readonly List<(ClassicPlayerBody Body, ClassicActing Acts, Vector3 Looks)> _bystanders = [];
    private readonly List<(ClassicPlayerBody Body, ClassicActing Acts, Vector3 From)> _walkers = [];
    private readonly ClassicFilmSea _sea = new(swell: .6f, ClassicGreyDay.Grey(.10f));
    private readonly ClassicBlastCloud _cloud = new(cap: 235, stem: .34f, bright: 1.7f, seed: 3) { Position = new(0, 0, -2200) };
    private Node3D _wreck = null!;
    private OmniLight3D _burns = null!, _streets = null!;
    private ClassicGearDoor _door = null!;

    private void OldPhotographs()
    {
        BurntParliament();
        UnderTheArch();
        DomeInSmoke();
        BurningShip();
        TorchPoster();
        FirstBomb();
        ItsCloud();
        RoadHome();
        var hall = Place(Vault, Indoors(new Color("76787a"), .34f));
        hall.AddChild(_door = new(Stage));
        // A low light from the side draws the edges of the number and leaves its face dark.
        hall.AddChild(Beam(new(2.6f, .5f, 1.1f), new(-.4f, 2.4f, .3f), Colors.White, energy: 4, angle: 40, haze: .2f));
    }

    private void BurntParliament()
    {
        var sun = ClassicGreyDay.Sun(new(.75f, .5f, .45f), energy: 2.5f, reach: 160);
        var air = ClassicGreyDay.Air(sun, cover: .35f, bright: .80f, haze: .0014f);
        air.AmbientLightEnergy = .24f;
        var scene = Place(Parliament, air);
        scene.AddChild(sun);
        scene.AddChild(ClassicGreyDay.Ground(600, .20f));
        ClassicGreyDay.Burn(Stand(scene, "film_photo_parliament", Vector3.Zero, 0));
        scene.AddChild(ClassicGreyDay.Rubble(new(-14, 0, 20), around: new(34, 15), count: 9000, largest: .9f, seed: 5));
        scene.AddChild(ClassicGreyDay.Rubble(new(-8, 0, 9), around: new(28, 4), count: 2600, largest: 1.7f, seed: 6));
        Stand(scene, "howitzer", new(-14, .2f, 25), 2.2f).Scale = Vector3.One * 1.7f;
        ClassicGreyDay.Burn(Stand(scene, "ruin_low_block", new(82, 0, -40), -.4f));
        scene.AddChild(ClassicSmokeBank.Over(new(34, 24, -44), new(120, 70), dark: .03f, lit: .24f, thick: .85f, own: 1));
        scene.AddChild(ClassicSmokeBank.Over(new(-30, 34, -60), new(120, 80), dark: .06f, lit: .34f, thick: .55f, own: 2));
        for (var number = 0; number < 9; number++)
        {
            // Three flights of three come from the left, each plane a little behind the other.
            var place = new Vector3(-24 + number / 3 * 34 + number % 3 * 12, 78 + number / 3 * 6 - Math.Abs(number % 3 - 1) * 5, -96 - number % 3 * 9);
            _bombers.Add((Stand(scene, "film_bomber", place, .95f), place));
        }
    }

    // Whoever took this stood in the dark of the tunnel. Of the people one sees only what they are not lit by.
    private void UnderTheArch()
    {
        var sun = ClassicGreyDay.Sun(new(.35f, .5f, -.8f), energy: 1.1f, reach: 60);
        var air = ClassicGreyDay.Air(sun, cover: .5f, bright: .95f, haze: .011f);
        (air.AmbientLightEnergy, air.FogLightEnergy) = (.012f, .62f);
        var scene = Place(Arch, air);
        scene.AddChild(sun);
        ClassicGreyDay.Burn(Stand(scene, "film_photo_arch", Vector3.Zero, 0));
        scene.AddChild(ClassicGreyDay.Ground(500, .16f));
        foreach (var (model, at, turn) in new[]
        {
            ("ruin_tower_frame", new Vector3(-32, 0, -96), .3f),
            ("ruin_tower_glass", new Vector3(40, 0, -128), -.2f),
            ("ruin_low_block", new Vector3(8, 0, -74), .1f),
        })
            ClassicGreyDay.Burn(Stand(scene, model, at, turn));
        scene.AddChild(ClassicGreyDay.Rubble(new(0, 0, -5), around: new(8, 9), count: 700, largest: .9f, seed: 9));
        (string Art, int Number, float X, float Z, float Turn)[] crowd =
        [
            ("nmpeas", 3, -1.5f, 2.2f, .3f), ("nmbrsr", 4, 1.1f, 2.6f, -.2f), ("nfpeas", 5, 1.75f, 3.0f, .5f), ("nmbsnp", 6, 2.3f, 3.6f, .1f), ("nftrmp", 8, 2.75f, 2.4f, -.5f),
            ("nmbrsr", 14, 3.2f, 4.4f, .3f), ("nmpeas", 15, .45f, 1.2f, 0), ("nfpeas", 16, 3.65f, 3.2f, .6f),
        ];
        foreach (var (art, number, x, z, turn) in crowd)
        {
            var body = Extra(art, number, female: art[1] == 'f');
            body.Position = new(x, .05f, z);
            scene.AddChild(body);
            _bystanders.Add((body, new(body, Bereft), Vector3.Forward.Rotated(Vector3.Up, turn)));
        }
        scene.AddChild(ClassicSmokeBank.Over(new(-6, 5, -42), new(60, 26), dark: .25f, lit: .55f, thick: .5f, own: 3));
    }

    // The church stands far behind black roofs, and all that is between belongs to the smoke.
    private void DomeInSmoke()
    {
        var sun = ClassicGreyDay.Sun(new(.7f, .6f, .35f), energy: 1.0f, reach: 260);
        var air = ClassicGreyDay.Air(sun, cover: .12f, bright: .80f, haze: .0040f);
        air.AmbientLightEnergy = .06f;
        var scene = Place(Dome, air);
        scene.AddChild(sun);
        var town = Stand(scene, "film_photo_dome", Vector3.Zero, 0);
        ClassicGreyDay.Burn(town.GetNode<Node3D>("church"));
        foreach (var surface in new[] { "brick", "stone", "stone_dark", "stone_pale", "char" })
            Dress(town.GetNode<Node3D>("roofs"), surface, ClassicGreyDay.Stone(.045f));
        // A few windows still hold a little light.
        Dress(town.GetNode<Node3D>("roofs"), "lamp_glow", ClassicGreyDay.Stone(.5f));
        (Vector3 At, Vector2 Size, float Dark, float Lit, float Thick)[] banks =
        [
            (new(-66, 60, -60), new(190, 130), .22f, .75f, .92f), (new(54, 60, -60), new(150, 110), .35f, .92f, .80f), (new(-62, 22, 24), new(110, 60), .03f, .30f, .95f),
            (new(4, 9, 36), new(100, 30), .10f, .58f, .85f), (new(-26, 13, 62), new(56, 22), .03f, .22f, .75f),
        ];
        for (var number = 0; number < banks.Length; number++)
            scene.AddChild(ClassicSmokeBank.Over(banks[number].At, banks[number].Size, banks[number].Dark, banks[number].Lit, banks[number].Thick, own: number + 4));
        var streets = ClassicGreyDay.Ground(700, .02f);
        streets.Position = Vector3.Down * .1f;
        scene.AddChild(streets);
        scene.AddChild(_streets = new OmniLight3D { Position = new(-8, 5, 74), LightColor = Colors.White, OmniRange = 40 });
    }

    // Seen from a boat right under her: the bow stands up out of the smoke of her own oil.
    private void BurningShip()
    {
        var sun = ClassicGreyDay.Sun(new(.6f, .5f, -.5f), energy: 1.0f, reach: 400);
        var air = ClassicGreyDay.Air(sun, cover: .25f, bright: .62f, haze: .0022f);
        air.AmbientLightEnergy = .05f;
        var scene = Place(Ship, air);
        scene.AddChild(sun);
        scene.AddChild(_sea);
        _wreck = Stand(scene, "film_tanker", Vector3.Zero, 0);
        (Vector3 At, Vector2 Size, float Dark, float Lit, float Thick)[] banks =
        [
            (new(-40, 50, -20), new(230, 150), .16f, .62f, .97f), (new(20, 70, 0), new(170, 120), .22f, .80f, .85f), (new(-52, 14, 50), new(66, 44), .015f, .22f, .93f), (new(-14, 4, 84), new(50, 13), .12f, .55f, .8f),
        ];
        for (var number = 0; number < banks.Length; number++)
            scene.AddChild(ClassicSmokeBank.Over(
                banks[number].At,
                banks[number].Size,
                banks[number].Dark,
                banks[number].Lit,
                banks[number].Thick,
                own: number + 11,
                rises: .09f));
        scene.AddChild(_burns = new OmniLight3D { Position = new(-28, 6, 66), LightColor = Colors.White, OmniRange = 46 });
    }

    private void TorchPoster()
    {
        var picture = GD.Load<Texture2D>("res://assets/classic/films/poster_torch.jpg") ?? throw new FileNotFoundException("The film has no poster.");
        var paper = NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoTexture = picture,
            AlbedoColor = ClassicGreyDay.Grey(.62f),
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
        });
        var size = new Vector2((float)picture.GetWidth() / picture.GetHeight(), 1);
        Place(Poster, Indoors(Colors.White, 0)).AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(new QuadMesh { Size = size, Material = paper }) });
    }

    private void FirstBomb()
    {
        var scene = Place(Gadget, Indoors(ClassicGreyDay.Grey(.6f), .12f));
        Stand(scene, "film_photo_gadget", Vector3.Zero, 0);
        // Day falls in where the roof is open.
        scene.AddChild(Beam(new(2.6f, 6.2f, -2.0f), new(.1f, 1.3f, .1f), Colors.White, energy: 16, angle: 24, haze: 2.4f));
        scene.AddChild(Beam(new(-2.4f, 2.6f, 2.8f), new(0, 1.4f, 0), Colors.White, energy: 3.2f, angle: 36, haze: .3f));
        var guard = Extra("nmcopp", number: 9);
        guard.Position = new(1.75f, 0, .55f);
        scene.AddChild(guard);
        _bystanders.Add((guard, new(guard, Bereft), new Vector3(-1, 0, -.35f)));
        scene.AddChild(Specks(new(.6f, 2, .2f), around: new(1.2f, 1.2f, 1)));
    }

    private void ItsCloud()
    {
        var scene = Place(Cloud, new()
        {
            BackgroundMode = Godot.Environment.BGMode.Color,
            BackgroundColor = ClassicGreyDay.Grey(.004f),
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightEnergy = 0,
            TonemapMode = Godot.Environment.ToneMapper.Aces,
            GlowEnabled = true,
            GlowIntensity = .8f,
        });
        scene.AddChild(_cloud);
        // The plain under it is a line of light, and black where the camera stands.
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh
            {
                Size = new(1900, 15),
                Material = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Plain }) }),
            }),
            Position = new(0, 6, -2150),
        });
        scene.AddChild(ClassicSmokeBank.Over(new(0, 46, -2140), new(620, 70), dark: .10f, lit: .80f, thick: .8f, own: 21, rises: .02f));
    }

    private void RoadHome()
    {
        var sun = ClassicGreyDay.Sun(new(-3.2f, 1.9f, -1.2f), energy: 2.6f, reach: 160);
        var air = ClassicGreyDay.Air(sun, cover: .3f, bright: .60f, haze: .014f);
        air.AmbientLightEnergy = .22f;
        var scene = Place(Road, air);
        scene.AddChild(sun);
        ClassicGreyDay.Burn(Stand(scene, "film_flattened_city", Vector3.Zero, 0));
        // Of the street a path is left between two banks of what the houses were.
        foreach (var side in new[] { -1, 1 })
        {
            scene.AddChild(ClassicGreyDay.Rubble(new(side * 7.2f, 0, -18), around: new(4.6f, 34), count: 8000, largest: .7f, seed: (ulong)(31 + side)));
            scene.AddChild(ClassicGreyDay.Rubble(new(side * 3.2f, 0, -18), around: new(2.2f, 34), count: 3600, largest: .28f, seed: (ulong)(41 + side)));
            foreach (var z in new[] { 6f, -9, -24, -41 })
                ClassicGreyDay.Burn(Stand(scene, z > -10 ? "wall_blown_hole" : "ruin_low_block", new(side * (z > -10 ? 9 : 34), 0, z), side * 1.4f));
        }
        foreach (var (art, number, from) in new[] { ("nmbsnp", 11, new Vector3(-1.1f, 0, 6)), ("nftrmp", 12, new Vector3(.9f, 0, -3)) })
        {
            var body = Extra(art, number, female: art[1] == 'f');
            scene.AddChild(body);
            _walkers.Add((body, new(body, Bereft), from));
        }
        (Vector3 At, Vector2 Size, float Thick)[] banks = [
            (new(13, 5, -22), new(30, 17), .55f),
            (new(-14, 6, -36), new(40, 22), .6f),
            (new(8, 7, -58), new(60, 22), .85f),
            (new(-11, 3, -8), new(14, 8), .45f)];
        for (var number = 0; number < banks.Length; number++)
            scene.AddChild(ClassicSmokeBank.Over(banks[number].At, banks[number].Size, dark: .22f, lit: .58f, banks[number].Thick, own: number + 25));
    }

    private void Remember(float seconds)
    {
        foreach (var (plane, from) in _bombers) plane.Position = from + new Vector3(8.1f, 0, 5.8f) * (seconds - Photographs) * .55f;
        for (var number = 0; number < _bystanders.Count; number++)
        {
            var (body, acts, looks) = _bystanders[number];
            acts.Play(seconds + number * 11, 0);
            body.Publish(false, 0, looks);
        }
        _streets.LightEnergy = .5f * Flicker(seconds);
        _sea.Show(seconds, Camera.Position);
        // She has broken her back: the bow lies deep and she leans over to where the water comes in.
        _wreck.Transform = new(Basis.FromEuler(new(-.13f + .006f * Mathf.Sin(seconds * .5f), 0, .24f + .012f * Mathf.Sin(seconds * .37f))), new(-4, -9, 0));
        _burns.LightEnergy = 3.5f * Flicker(seconds);
        _cloud.Show((seconds - CloudSeen) * .05f);
        _cloud.Scale = Vector3.One * Mathf.Lerp(.85f, 1.12f, Math.Clamp((seconds - CloudSeen) / 9, 0, 1));
        foreach (var (body, acts, from) in _walkers)
        {
            var walked = Math.Max(0, seconds - RoadSeen) * WalkPace;
            body.Position = from + Vector3.Forward * walked;
            acts.Play(seconds + from.X * 9, 0);
            body.Publish(true, (walked / WalkStride + from.X) % 1 + 1, Vector3.Forward);
        }
        // At first only the edges of the number are there. The hall comes out of the dark as one steps back.
        var lit = Mathf.Lerp(.12f, .55f, Mathf.SmoothStep(173, 184, seconds));
        _door.Burn(above: lit * (.96f + .04f * Mathf.Sin(seconds * 19)), floor: 1, box: .9f + .1f * Flicker(seconds));
    }
}
