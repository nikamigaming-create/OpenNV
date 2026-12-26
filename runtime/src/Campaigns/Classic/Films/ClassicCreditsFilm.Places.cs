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
        // The sun stands to the side, so that every street is a dark line between lit walls.
        var sun = ClassicGreyDay.Sun(new(-.9f, .34f, .26f), energy: 1.9f, reach: 420);
        var scene = Place(City, ClassicGreyDay.Air(sun, cover: .7f, bright: .62f, haze: .0022f));
        scene.AddChild(sun);
        var houses = Stand(scene, "film_photo_city", Vector3.Zero, 0);
        ClassicGreyDay.Burn(houses, burnt: .3f);
        // Some panes give the bright sky back.
        Dress(houses, "lamp_glow", NativeHold.Keep(new StandardMaterial3D { AlbedoColor = ClassicGreyDay.Grey(.5f), Metallic = 1, Roughness = .16f }));
        // The smoke of a hundred thousand stoves lies between the rows, thicker the farther one looks.
        foreach (var (z, thick) in new[] { (-60f, .05f), (-130, .10f), (-210, .18f) })
            scene.AddChild(Vapour(new(0, 26, z), new(120, 7, 18), size: 44, new Color(.62f, .62f, .62f, thick)));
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
        var scene = Place(Cloud, ClassicGreyDay.Air(sun, cover: .5f, bright: .55f, haze: .00012f));
        scene.AddChild(sun);
        scene.AddChild(ClassicGreyDay.Ground(9000, .16f));
        scene.AddChild(_cloud);
        scene.AddChild(ClassicSmokeBank.Over(new(0, 80, -2140), new(1900, 230), dark: .34f, lit: .72f, thick: .85f, own: 51, rises: .02f));
        scene.AddChild(ClassicSmokeBank.Over(new(620, 260, -2500), new(1100, 760), dark: .28f, lit: .66f, thick: .8f, own: 52, rises: .01f));
        scene.AddChild(ClassicSmokeBank.Over(new(-760, 300, -2600), new(1000, 700), dark: .22f, lit: .5f, thick: .6f, own: 53, rises: .01f));
        scene.AddChild(new OmniLight3D { Position = new(0, 240, -2050), LightColor = Colors.White, LightEnergy = 30, OmniRange = 1500 });
    }

    private void TiredGirl()
    {
        var scene = Place(Girl, Indoors(ClassicGreyDay.Grey(.6f), .7f));
        var looks = new ClassicPerson("fallout-2", "", "a girl who has walked far", Female: true, Age: "child", Face: 1223852,
            Features: new() { ["CheeksHollow"] = 4, ["SkinLight"] = 2, ["EyesLarge"] = 3 }, Wears: ["KIDOutfitWastelandChild01"]);
        var girl = Stage.Assets.Humanoid(
            "art/critters/nachldaa.frm",
            who: new("film-girl", 0, true, ClassicKind.Child, false, looks)) ?? throw new InvalidOperationException("The film has no children.");
        Employ(scene, girl, Vector3.Zero, new Vector3(.25f, 0, 1).Normalized(), Tired);
        girl.Wear(Stage.Own("film_head_cloth"), "Bip01 Head", Basis.FromScale(Vector3.One * 1.16f), new(0, .09f, -.035f));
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
                Material = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = ClassicGreyDay.Grey(.17f), Roughness = .8f }),
            }),
            Position = new(0, 1.5f, -1.6f),
        });
        scene.AddChild(Beam(new(-1.5f, 2.6f, 1.7f), new(0, 1.15f, 0), Colors.White, energy: 3, angle: 30, haze: .3f));
        scene.AddChild(Beam(new(1.6f, 2.2f, -1.2f), new(0, 1.2f, 0), Colors.White, energy: 2.2f, angle: 28, haze: .3f));
        // A soft one from the front opens the face under the cloth, and the hand before it.
        scene.AddChild(Beam(new(-.2f, 1.25f, 2.2f), new(-.05f, 1.2f, 0), Colors.White, energy: 1.1f, angle: 34, haze: 0));
    }

    private void BoundBeforeTheVats()
    {
        var scene = Place(Vats, ClassicVatHall.Air(Indoors(new("6a6c5c"), 1.1f)));
        var hall = new ClassicVatHall(Stage) { Power = 1 };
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
        var sun = ClassicGreyDay.Sun(new(-3.2f, 1.9f, -1.2f), energy: 2.6f, reach: 420);
        var scene = Place(Ruins, ClassicGreyDay.Air(sun, cover: .3f, bright: .85f, haze: .0010f));
        scene.AddChild(sun);
        ClassicGreyDay.Burn(Stand(scene, "film_flattened_city", Vector3.Zero, 0));
        // Between the walls that still stand lies what was in them.
        scene.AddChild(ClassicGreyDay.Rubble(new(0, 0, -110), around: new(110, 130), count: 9000, largest: 2.4f, seed: 61));
        scene.AddChild(Vapour(new(-40, 10, -120), new(60, 5, 40), size: 34, new Color(.75f, .75f, .75f, .12f)));
    }

    private void MutantFace()
    {
        var scene = Place(Mutant, Indoors(ClassicGreyDay.Grey(.6f), .32f));
        var model = NativeHold.Keep(GD.Load<PackedScene>(Lieutenant)).Instantiate<Node3D>();
        scene.AddChild(model);
        _mutant = model.FindChildren("*", nameof(Skeleton3D), true, false).OfType<Skeleton3D>().First();
        _glowers = new(_mutant, Glowering);
        Shine(model, "lt_lens_glow").SetShaderParameter("power", .3f);
        scene.AddChild(Beam(new(1.3f, 2.9f, -2.2f), new(0, 2.25f, -.2f), Colors.White, energy: 1.7f, angle: 24, haze: .3f));
        scene.AddChild(Beam(new(-1.9f, 2.6f, .6f), new(0, 2.2f, 0), Colors.White, energy: 3, angle: 28, haze: .3f));
    }

    // Mountains worn by water behind the dry bed of a river, and before them a spur that lies in its own shadow.
    private void Mountains()
    {
        var sun = ClassicGreyDay.Sun(new(.86f, .50f, -.04f), energy: 2.0f, reach: 900);
        var air = ClassicGreyDay.Air(sun, cover: .2f, bright: .5f, haze: .0004f);
        air.AmbientLightEnergy = .10f;
        var scene = Place(Canyon, air);
        scene.AddChild(sun);
        Stand(scene, "film_canyon", Vector3.Zero, 0);
    }

    // The tribe's bridge hangs from a high bank down to a low one, before the wall of the gorge.
    private void BridgeToTheTemple()
    {
        const float HighBank = 3, LowBank = -5.4f, Slope = -.56f;
        var sun = ClassicGreyDay.Sun(new(-.55f, .8f, .45f), energy: .8f, reach: 90);
        var scene = Place(Bridge, ClassicGreyDay.Air(sun, cover: .3f, bright: .6f, haze: .008f));
        scene.AddChild(sun);
        Stand(scene, "film_cliff", new(10, -1, -8), 0);
        // The high bank: its own face of rock, and grass on top as far as one sees.
        Stand(scene, "film_cliff", new(-29.6f, HighBank - 13, .2f), 0);
        Bank(scene, new(-26, HighBank, -29), new(19.6f, 29), seed: 71);
        Bank(scene, new(17, LowBank, 6), new(11.5f, 10), seed: 72);
        Bank(scene, new(12, -.6f, -5.4f), new(9, .8f), seed: 73);
        scene.AddChild(ClassicGreyDay.Rubble(new(5.6f, LowBank, 3), around: new(2, 4), count: 160, largest: 1.1f, seed: 74));
        var gorge = ClassicGreyDay.Ground(90, .10f);
        gorge.Position = new(0, -9.5f, 0);
        scene.AddChild(gorge);
        var bridge = NativeHold.Keep(GD.Load<PackedScene>("res://assets/classic/arroyo/rope_bridge.glb")).Instantiate<Node3D>();
        var hangs = new Basis(Vector3.Back, Slope) * new Basis(Vector3.Up, Mathf.Pi / 2);
        bridge.Transform = new(hangs.Scaled(Vector3.One * .56f), new(-.4f, (HighBank + LowBank) / 2 + .2f, 2.6f));
        scene.AddChild(bridge);
        var wood = ClassicGreyDay.Stone(.14f);
        foreach (var (x, z) in new[] { (-6.6f, 1.7f), (-6.2f, 3.6f) })
            scene.AddChild(new MeshInstance3D
            {
                Mesh = NativeHold.Keep(new CylinderMesh { TopRadius = .22f, BottomRadius = .34f, Height = 14, Material = wood }),
                Position = new(x, HighBank - 5.9f, z),
            });
    }

    private static void Bank(Node3D scene, Vector3 middle, Vector2 around, ulong seed)
    {
        scene.AddChild(new MeshInstance3D
        {
            Mesh = NativeHold.Keep(new PlaneMesh { Size = around * 2, Material = ClassicGreyDay.Stone(.30f, burnt: .3f) }),
            Position = middle,
        });
        scene.AddChild(ClassicGreyDay.Grass(middle, around, count: 14000, tall: .7f, seed));
    }
}
