using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Thirteen years are over and nobody came: the last towers burn against a red evening.</summary>
internal sealed partial class ClassicTimeFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, length: 10, darkens: 1.2f)
{
    private const string Evening = "Evening";
    // A wide plain in the middle of the land.
    private static readonly Vector2 Spot = new(1089, 765);
    private static readonly (Vector3 At, float Size)[] Fires =
        [(new(-9, 1.5f, -24), 9), (new(12, 11, -46), 13), (new(27, 1, -30), 7), (new(-36, 16, -62), 15), (new(3, .6f, -12), 4)];

    protected override ClassicShot[] Shots { get; } =
        [new(0, Evening, new(-3, 1.3f, 16), new(1, 15, -40), new(3, 1.7f, 11), new(2, 17, -40), 50)];

    private readonly List<OmniLight3D> _fires = [];

    protected override void Build()
    {
        var scene = Place(Evening, Dusk(), country, Spot);
        var sun = ClassicCountrySky.Sun();
        (sun.RotationDegrees, sun.LightColor, sun.LightEnergy) = (new(-3.5f, 176, 0), new("ff7a35"), 1.5f);
        scene.AddChild(sun);
        foreach (var (model, at, turn) in new[]
        {
            ("ruin_street", new Vector3(0, 0, -6), .12f), ("ruin_tower_art_deco", new(-26, 0, -48), .3f), ("ruin_tower_frame", new(16, 0, -44), -.25f), ("ruin_tower_pyramid", new(58, 0, -92), .5f),
            ("ruin_tower_glass", new(-68, 0, -86), .9f), ("ruin_low_block", new(-15, 0, -20), .1f), ("ruin_bank", new(33, 0, -30), -.5f), ("ruin_tower_art_deco", new(4, 0, -150), 1.2f),
        })
            Stand(scene, model, Land.Foot(at), turn);
        foreach (var (at, size) in Fires)
        {
            var place = Land.Foot(at) + Vector3.Up * at.Y;
            scene.AddChild(Flames(place, size));
            scene.AddChild(Smoke(place + Vector3.Up * size * .5f, size));
            var glow = new OmniLight3D { Position = place + Vector3.Up * size * .2f, LightColor = new("ff7a2c"), OmniRange = size * 3.2f, ShadowEnabled = true };
            _fires.Add(glow);
            scene.AddChild(glow);
        }
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        for (var fire = 0; fire < _fires.Count; fire++) _fires[fire].LightEnergy = 9 * Flicker(seconds + fire * 3.7f);
    }

    // The sun has just gone behind the towers, and dust and smoke glow in front of it.
    private static Godot.Environment Dusk()
    {
        var sky = NativeHold.Keep(new ProceduralSkyMaterial
        {
            SkyTopColor = new("1c1420"),
            SkyHorizonColor = new("f0742c"),
            SkyCurve = .22f,
            GroundBottomColor = new("120b08"),
            GroundHorizonColor = new("c85a24"),
            SunAngleMax = 24,
            SunCurve = .12f,
        });
        var air = ClassicCountrySky.Air();
        air.Sky = NativeHold.Keep(new Sky { SkyMaterial = sky });
        (air.AmbientLightColor, air.AmbientLightEnergy) = (new("5a3a34"), .35f);
        (air.FogLightColor, air.FogDepthBegin, air.FogDepthEnd, air.FogDensity) = (new("b4552a"), 30, 900, .9f);
        (air.GlowIntensity, air.AdjustmentSaturation) = (.5f, 1);
        return air;
    }
}
