using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Thirteen years are over and nobody came: the last light goes down behind the ruins, and two golden words say so.</summary>
internal sealed partial class ClassicTimeFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, Length, darkens: .9f)
{
    private const float Length = 10, WordsCome = 3.8f, WordsStand = 5.8f;
    private const string Evening = "Evening";
    // A wide plain in the middle of the land.
    private static readonly Vector2 Spot = new(1089, 765);
    private static readonly ClassicEvening Dusk = new(High: new("080c48"), Low: new("5c4468"), Glow: new("ffa63e"), Shaded: new("3c3f7c"), Lit: new("c9a49a"), Cover: .78f, Blaze: .8f);

    protected override ClassicShot[] Shots { get; } =
        [new(0, Evening, new(-2, 9, 16), new(0, 28, -60), new(2, 10, 12), new(0, 29, -60), 52)];

    private MeshInstance3D _words = null!;

    protected override void Build()
    {
        var sun = ClassicCountrySky.Sun();
        (sun.RotationDegrees, sun.LightColor, sun.LightEnergy) = (new(-4, 177, 0), new("ff9a4c"), 1.3f);
        var scene = Place(Evening, Air(sun), country, Spot);
        scene.AddChild(sun);
        foreach (var (model, at, turn) in new[]
        {
            ("ruin_low_block", new Vector3(-40, 0, -48), .1f), ("ruin_bank", new(44, 0, -56), -.5f), ("ruin_tower_frame", new(-112, 0, -165), .3f), ("ruin_tower_art_deco", new(118, 0, -190), -.25f),
            ("ruin_tower_glass", new(-110, 0, -210), .9f), ("ruin_tower_pyramid", new(140, 0, -250), .5f), ("ruin_low_block", new(-18, 0, -150), 1.4f), ("ruin_bank", new(34, 0, -190), .8f),
        })
            Stand(scene, model, Land.Foot(at), turn);
        Letter();
        // The eye rests on the words, and everything behind them is soft.
        Camera.Attributes = NativeHold.Keep(new CameraAttributesPractical { DofBlurFarEnabled = true, DofBlurFarDistance = 6, DofBlurFarTransition = 24, DofBlurAmount = .16f });
    }

    // The words hang before the camera and are made of gold, so they shine in what light there is.
    private void Letter()
    {
        var font = NativeHold.Keep(new SystemFont { FontNames = ["Georgia", "Times New Roman"], FontWeight = 700 });
        var gold = NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoColor = new("e2a63c"),
            Metallic = .85f,
            Roughness = .34f,
            EmissionEnabled = true,
            Emission = new("8a5412"),
            EmissionEnergyMultiplier = .55f,
        });
        _words = new MeshInstance3D
        {
            Position = new(-1.05f, .92f, -3.4f),
            Mesh = NativeHold.Keep(new TextMesh
            {
                Text = "THE END",
                Font = NativeHold.Keep(new FontVariation { BaseFont = font, SpacingGlyph = 7 }),
                FontSize = 96,
                PixelSize = .0042f,
                Depth = .07f,
                CurveStep = 1,
                Material = gold,
            }),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        Camera.AddChild(_words);
        Camera.AddChild(new OmniLight3D { Position = new(.2f, .1f, -2.6f), LightColor = new("ffcf8a"), LightEnergy = 1.1f, OmniRange = 2.2f, ShadowEnabled = false });
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        var shown = Mathf.SmoothStep(WordsCome, WordsStand, seconds);
        _words.Visible = shown > 0;
        _words.Transparency = 1 - shown;
        // They turn a little, and the light runs over them.
        _words.Rotation = new(0, .10f - .012f * seconds, 0);
    }

    private static Godot.Environment Air(DirectionalLight3D sun)
    {
        var air = ClassicCountrySky.Air();
        air.Sky = ClassicFilmSky.Evening(Dusk, sun.Basis.Z);
        (air.AmbientLightColor, air.AmbientLightEnergy) = (new("3d3a5c"), .42f);
        (air.FogLightColor, air.FogDepthBegin, air.FogDepthEnd, air.FogDensity) = (new("4a4468"), 60, 1600, .8f);
        (air.GlowIntensity, air.GlowBloom, air.GlowHdrThreshold, air.AdjustmentSaturation) = (.6f, .10f, .9f, 1);
        return air;
    }
}
