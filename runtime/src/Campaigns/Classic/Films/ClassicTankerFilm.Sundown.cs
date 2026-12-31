using Godot;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>She steams out into a burning sun, seen past the timber of an old pier.</summary>
internal sealed partial class ClassicTankerFilm
{
    /// <summary>The way to the sun, which stands a hand above the water, and the way she steams, a little to the left of it.</summary>
    private static readonly Vector3 Sinking = new Vector3(.072f, .027f, -1).Normalized(), Outward = new Vector3(.318f, 0, -.948f).Normalized();
    private static readonly Vector3 CastsOff = new(-24, 0, -186);
    private const float Steams = 2.2f;

    private const string Docks = "meshes/architecture/wasteland/docks/";
    private const float Planks = 3.5f, Legs = 3.21f, Edge = -10.7f, Module = 3.66f;

    private void Harbour()
    {
        var (scene, _, _) = AtSundown(Evening, Sinking);
        scene.AddChild(_evening);
        _evening.Mirror(Sinking with { Y = 0 } * 9000, wide: 520, tall: 900, new Color("ffc65a"), power: 9);
        _sailing = Ship(scene, CastsOff, Mathf.Atan2(Outward.X, Outward.Z));
        Pier(scene);
    }

    /// <summary>A place under the evening sky, with the sun burning low in it.</summary>
    private (Node3D Scene, Godot.Environment Air, DirectionalLight3D Sun) AtSundown(string place, Vector3 towardSun)
    {
        var sky = ClassicFilmSky.Evening(
            new(High: new("2a62c0"), Low: new("d8821f"), Glow: new("ffcf52"), Shaded: new("4c4650"), Lit: new("e8902c"), Cover: .64f, Blaze: 1.2f), towardSun);
        var air = Open(sky, haze: .00028f, new Color("c07a34"));
        (air.AmbientLightEnergy, air.TonemapExposure, air.GlowIntensity, air.FogSunScatter) = (.10f, .62f, 1, .12f);
        // The water shows what stands on it.
        (air.SsrEnabled, air.SsrMaxSteps, air.SsrDepthTolerance) = (true, 160, 3);
        var scene = Place(place, air);
        var sun = new DirectionalLight3D { LightColor = new("ffb458"), LightEnergy = 3.2f, ShadowEnabled = true, DirectionalShadowMaxDistance = 700 };
        sun.LookAtFromPosition(towardSun, Vector3.Zero);
        scene.AddChild(sun);
        return (scene, air, sun);
    }

    /// <summary>The end of the pier: planks on piles, a railing with a broken end, and cargo nobody came back for.</summary>
    private void Pier(Node3D scene)
    {
        for (var across = 0; across < 5; across++)
            for (var along = 0; along < 3; along++)
                Timber(scene, "potdockbg1way02", new(-.8f + Module * (across + .5f), Planks - Legs, Edge + Module * (along + .5f)), turn: 0);
        foreach (var (at, turn) in new[] { (new Vector3(-24, 1.1f, -50), .3f), (new Vector3(-22.6f, .4f, -53), 1.1f), (new Vector3(-31, .8f, -44), 2) })
            Timber(scene, "potdockpylon01", at, turn);
        foreach (var x in new[] { 2.45f, 4.35f, 6.2f, 8.1f }) Stand(scene, "mine_beam01", new(x, Planks, Edge + .2f), turn: .04f * x).Scale = new(.8f, .73f, .8f);
        var leaning = Stand(scene, "mine_beam01", new(-.55f, Planks - .1f, Edge + .3f), turn: 0);
        (leaning.Rotation, leaning.Scale) = (new(.05f, .8f, .22f), new(.8f, .45f, .8f));
        // Two lengths of rail. The near end of the first is torn off and hangs over the water.
        foreach (var (x, height, slope) in new[] { (1.75f, 1.44f, .018f), (5.25f, 1.42f, -.012f), (8.7f, 1.45f, .008f) })
        {
            var rail = Stand(scene, "plank", new(x, Planks + height, Edge + .2f), turn: 0);
            (rail.Rotation, rail.Scale) = (new(0, 0, slope), new(2.05f, 1.5f, 1.3f));
        }
        Stand(scene, "crates_stacked", new(7.4f, Planks, Edge + 2.4f), turn: .35f);
        Stand(scene, "crate_slats", new(5.7f, Planks, Edge + 3.1f), turn: -.5f);
    }

    private void Timber(Node3D scene, string piece, Vector3 at, float turn)
    {
        var made = Stage.Assets.Placed($"{Docks}{piece}.nif");
        (made.Position, made.Rotation) = (at, new(0, turn, 0));
        scene.AddChild(made);
    }

    /// <summary>She draws away along her course and rolls a little in the swell.</summary>
    private void Steam(float since)
    {
        _sailing.Position = CastsOff + Outward * Steams * since + Vector3.Up * .3f * Mathf.Sin(since * .5f);
        _sailing.Rotation = new(0, Mathf.Atan2(Outward.X, Outward.Z), .006f * Mathf.Sin(since * .6f));
    }
}
