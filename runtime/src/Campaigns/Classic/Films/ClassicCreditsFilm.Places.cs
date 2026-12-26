using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What the old strip shows.</summary>
internal sealed partial class ClassicCreditsFilm
{
    private void ThinkingMachines()
    {
        var scene = Place(Machines, Indoors(ClassicGreyDay.Grey(.7f), .5f));
        scene.AddChild(ClassicGreyDay.Ground(30, .16f));
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh
            {
                Size = new(14, 5),
                Material = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = ClassicGreyDay.Grey(.2f), Roughness = .9f }),
            }),
            Position = new(0, 2.5f, -1.9f),
        });
        for (var number = 0; number < 8; number++)
            Stand(scene, number % 3 == 1 ? "tube_bank" : "server", new(-4.4f + number * 1.28f, 0, -1.3f), 0).Scale = new(.97f, number % 3 == 1 ? 1.75f : 1.55f, 1);
        Stand(scene, "main_computer", new(-3.9f, 0, .6f), 1.2f);
        Stand(scene, "row_console", new(-.9f, 0, -.35f), Mathf.Pi);
        Stand(scene, "row_console", new(1.1f, 0, -.35f), Mathf.Pi);
        Stand(scene, "desk_console", new(1.9f, 0, 1.5f), -1.2f);
        Employ(scene, Extra("nmlabb", 41), new(-1.0f, 0, .35f), new(.1f, 0, -1), Working);
        Employ(scene, Extra("nfnice", 42, female: true), new(1.0f, 0, .30f), new(-.25f, 0, -1), Working);
        Employ(scene, Extra("nmbsnp", 43), new(.75f, 0, 1.75f), new(1, 0, -.35f), Working);
        scene.AddChild(Beam(new(-2.6f, 4.2f, 4.2f), new(.3f, .9f, -.2f), Colors.White, energy: 22, angle: 46, haze: .2f));
        scene.AddChild(Beam(new(3.8f, 3.6f, -.6f), new(.2f, 1.2f, .6f), Colors.White, energy: 6, angle: 36, haze: .4f));
    }

    private void OldCity()
    {
        var sun = ClassicGreyDay.Sun(new(-.8f, .55f, .5f), energy: 1.5f, reach: 420);
        var scene = Place(City, ClassicGreyDay.Air(sun, cover: .4f, bright: .62f, haze: .0013f));
        scene.AddChild(sun);
        ClassicGreyDay.Burn(Stand(scene, "film_photo_city", Vector3.Zero, 0));
        scene.AddChild(Vapour(new(-40, 34, -90), new(60, 8, 30), size: 38, new Color(.8f, .8f, .8f, .10f)));
    }

    private void StreetPoster()
    {
        var picture = GD.Load<Texture2D>("res://assets/classic/films/poster_street.jpg") ?? throw new FileNotFoundException("The film has no poster.");
        var paper = NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoTexture = picture,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
        });
        var size = new Vector2((float)picture.GetWidth() / picture.GetHeight(), 1);
        Place(Poster, Indoors(Colors.White, 0)).AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(new QuadMesh { Size = size, Material = paper }) });
    }

    private void DaylightCloud()
    {
        var sun = ClassicGreyDay.Sun(new(-.7f, .6f, .5f), energy: 1.2f, reach: 200);
        var scene = Place(Cloud, ClassicGreyDay.Air(sun, cover: .5f, bright: .62f, haze: .00012f));
        scene.AddChild(sun);
        scene.AddChild(ClassicGreyDay.Ground(9000, .16f));
        scene.AddChild(_cloud);
        scene.AddChild(ClassicSmokeBank.Over(new(0, 50, -2140), new(1500, 110), dark: .30f, lit: .95f, thick: .9f, own: 51, rises: .02f));
        scene.AddChild(ClassicSmokeBank.Over(new(620, 260, -2500), new(1100, 560), dark: .25f, lit: .62f, thick: .6f, own: 52, rises: .01f));
        scene.AddChild(new OmniLight3D { Position = new(0, 240, -2050), LightColor = Colors.White, LightEnergy = 30, OmniRange = 1500 });
    }

    private void TiredGirl()
    {
        var scene = Place(Girl, Indoors(ClassicGreyDay.Grey(.6f), .22f));
        var looks = new ClassicPerson("fallout-2", "", "a girl who has walked far", Female: true, Age: "child", Face: 1223852,
            Features: new() { ["CheeksHollow"] = 4, ["SkinLight"] = 2, ["EyesLarge"] = 3 }, Wears: ["KIDOutfitWastelandChild01"]);
        var girl = Stage.Assets.Humanoid(
            "art/critters/nachldaa.frm",
            who: new("film-girl", 0, true, ClassicKind.Child, false, looks)) ?? throw new InvalidOperationException("The film has no children.");
        Employ(scene, girl, Vector3.Zero, new Vector3(.25f, 0, 1).Normalized(), Tired);
        girl.Wear(Scarf(), "Bip01 Head", Basis.Identity, new(0, .07f, -.005f));
        var steel = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = ClassicGreyDay.Grey(.35f), Metallic = .7f, Roughness = .35f });
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new CylinderMesh { TopRadius = .035f, BottomRadius = .035f, Height = 3, Material = steel }),
            Position = new(.34f, 1.2f, .12f),
            Rotation = new(0, 0, .08f),
        });
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new QuadMesh
            {
                Size = new(8, 5),
                Material = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = ClassicGreyDay.Grey(.10f), Roughness = .8f }),
            }),
            Position = new(0, 1.5f, -1.6f),
        });
        scene.AddChild(Beam(new(-1.5f, 2.6f, 1.7f), new(0, 1.15f, 0), Colors.White, energy: 4.5f, angle: 30, haze: .3f));
        scene.AddChild(Beam(new(1.6f, 2.2f, -1.2f), new(0, 1.2f, 0), Colors.White, energy: 4, angle: 28, haze: .3f));
    }

    // A cloth laid over the hair. Its ends hang down on both sides.
    private static Node3D Scarf()
    {
        var cloth = ClassicGreyDay.Stone(.75f);
        var scarf = new Node3D();
        scarf.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new SphereMesh { Radius = .118f, Height = .118f, IsHemisphere = true, Material = cloth }),
            Scale = new(1, 1, 1.14f),
            Rotation = new(-.35f, 0, 0),
        });
        foreach (var side in new[] { -1, 1 })
            scarf.AddChild(new MeshInstance3D
            {
                Mesh = NativeHold.Keep(new PrismMesh { Size = new(.17f, .30f, .012f), Material = cloth }),
                Position = new(side * .112f, -.10f, -.045f),
                Rotation = new(0, side * 1.25f, side * .12f),
            });
        return scarf;
    }

    private void BoundBeforeTheVats()
    {
        var scene = Place(Vats, ClassicVatHall.Air(Indoors(new("6a6c5c"), .13f)));
        var hall = new ClassicVatHall(Stage) { Power = .5f };
        scene.AddChild(hall);
        var stand = hall.Loose("stand");
        (stand.Position, stand.Rotation) = (ClassicVatHall.Platform + Vector3.Up * .01f, new(0, Mathf.Pi, 0));
        scene.AddChild(stand);
        var bound = Stage.Own("film_vat_bound");
        (bound.Position, bound.Rotation) = (ClassicVatHall.Platform + Vector3.Up * .12f, new(0, Mathf.Pi, 0));
        scene.AddChild(bound);
        _hangs = new(bound.FindChildren("*", nameof(Skeleton3D), true, false).OfType<Skeleton3D>().First(), Given);
        scene.AddChild(Beam(new(4.6f, 12.2f, 8.6f), ClassicVatHall.Platform + Vector3.Up * .5f, ClassicVatHall.Lamp, energy: 9, angle: 15, haze: 1.3f));
        scene.AddChild(Beam(new(1.0f, 9.4f, 16.6f), ClassicVatHall.Platform + Vector3.Up, Colors.White, energy: 5, angle: 20, haze: .3f));
    }

    private void FlattenedCity()
    {
        var sun = ClassicGreyDay.Sun(new(-3.2f, 1.9f, -1.2f), energy: 2.2f, reach: 420);
        var scene = Place(Ruins, ClassicGreyDay.Air(sun, cover: .3f, bright: .62f, haze: .0009f));
        scene.AddChild(sun);
        ClassicGreyDay.Burn(Stand(scene, "film_flattened_city", Vector3.Zero, 0));
        // Between the walls that still stand lies what was in them.
        scene.AddChild(ClassicGreyDay.Rubble(new(0, 0, -110), around: new(110, 130), count: 9000, largest: 2.4f, seed: 61));
        scene.AddChild(Vapour(new(-40, 10, -120), new(60, 5, 40), size: 34, new Color(.75f, .75f, .75f, .12f)));
    }

    private void MutantFace()
    {
        var scene = Place(Mutant, Indoors(ClassicGreyDay.Grey(.6f), .06f));
        var model = NativeHold.Keep(GD.Load<PackedScene>(Lieutenant)).Instantiate<Node3D>();
        scene.AddChild(model);
        _mutant = model.FindChildren("*", nameof(Skeleton3D), true, false).OfType<Skeleton3D>().First();
        _glowers = new(_mutant, Glowering);
        Shine(model, "lt_lens_glow").SetShaderParameter("power", 2.2f);
        scene.AddChild(Beam(new(-1.5f, 3.6f, 2.0f), new(0, 2.15f, .2f), Colors.White, energy: 8, angle: 24, haze: .3f));
        scene.AddChild(Beam(new(1.9f, 2.8f, -1.0f), new(0, 2.2f, 0), Colors.White, energy: 7, angle: 28, haze: .3f));
    }

    // Two walls of rock, and the dry bed of a river that comes toward whoever looks.
    private void Mountains()
    {
        var sun = ClassicGreyDay.Sun(new(-.85f, .5f, -.15f), energy: 2.3f, reach: 900);
        var scene = Place(Canyon, ClassicGreyDay.Air(sun, cover: .2f, bright: 1, haze: .0006f));
        scene.AddChild(sun);
        scene.AddChild(ClassicCanyon.Rock(wide: 900, seed: 77, ridges: 5.5f, (at, ridge) =>
        {
            var bed = .16f * MathF.Sin(at.Y * 5) + .10f;
            var climbs = Mathf.SmoothStep(.05f, .62f, Math.Abs(at.X - bed) + .55f * Math.Max(0, -at.Y - .1f));
            return climbs * (70 + 330 * ridge * ridge) + 5 * ridge - 3;
        }));
    }

    // The tribe's bridge before the cliff into which its temple is cut.
    private void BridgeToTheTemple()
    {
        var sun = ClassicGreyDay.Sun(new(-.75f, .7f, .38f), energy: 2.1f, reach: 120);
        var scene = Place(Bridge, ClassicGreyDay.Air(sun, cover: .3f, bright: .9f, haze: .002f));
        scene.AddChild(sun);
        var wall = ClassicCanyon.Rock(wide: 90, seed: 13, ridges: 4.5f, (_, ridge) => 9 * ridge * ridge - 4);
        (wall.Position, wall.Rotation) = (new(0, 6, -13), new(Mathf.Pi / 2, 0, 0));
        scene.AddChild(wall);
        foreach (var (x, y, size, turn) in new[] { (-9.5f, -1f, 2.4f, .30f), (.6f, .5f, 2.9f, -.05f), (11.5f, -1.5f, 2.5f, -.35f) })
            Stand(scene, "giant_head", new(x, y, -8.6f), turn).Scale = Vector3.One * size;
        var bridge = NativeHold.Keep(GD.Load<PackedScene>("res://assets/classic/arroyo/rope_bridge.glb")).Instantiate<Node3D>();
        (bridge.Position, bridge.Rotation) = (new(1.5f, 6.6f, 3), new(0, Mathf.Pi / 2 + .12f, .34f));
        scene.AddChild(bridge);
        scene.AddChild(Vapour(new(0, -3, -2), new(16, 2, 4), size: 9, new Color(.8f, .8f, .8f, .14f)));
        scene.AddChild(Motes(new(0, 8, 22), around: new(8, 4, 5)));
    }
}
