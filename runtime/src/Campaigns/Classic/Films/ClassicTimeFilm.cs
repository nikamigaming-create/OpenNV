using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Thirteen years are over and nobody came: the last light goes down behind the ruins, and two golden words say so.</summary>
internal sealed partial class ClassicTimeFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, Length, darkens: .9f)
{
    private const float Length = 10, WordsCome = 1.4f, WordsStand = 3.6f;
    private const string Evening = "Evening";
    // A wide plain in the middle of the land.
    private static readonly Vector2 Spot = new(1089, 765);
    private static readonly ClassicEvening Dusk = new(High: new("050c3a"), Low: new("3b4160"), Glow: new("c08a34"), Shaded: new("2c3760"), Lit: new("6c7592"), Cover: .62f, Blaze: 5.5f);

    protected override ClassicShot[] Shots { get; } =
        [new(0, Evening, new(-2, 9, 16), new(0, 28, -60), new(2, 10, 12), new(0, 29, -60), 52)];

    private MeshInstance3D _words = null!, _shadow = null!;

    protected override void Build()
    {
        var sun = ClassicCountrySky.Sun();
        (sun.RotationDegrees, sun.LightColor, sun.LightEnergy) = (new(-4, 177, 0), new("ffb866"), 1.0f);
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
        var spaced = NativeHold.Keep(new FontVariation { BaseFont = font, SpacingGlyph = 7 });
        // Old gold: bright along the middle of the letters and brown where they end. The front takes the upper two fifths of the picture.
        var shine = NativeHold.Keep(new Gradient { Offsets = [0, .08f, .20f, .34f, .40f], Colors = [new("7a4c14"), new("d9a23c"), new("ffe08a"), new("a8701e"), new("5c360c")] });
        var gold = NativeHold.Keep(new StandardMaterial3D
        {
            AlbedoTexture = NativeHold.Keep(new GradientTexture2D { Gradient = shine, FillFrom = Vector2.Zero, FillTo = Vector2.Down, Width = 4, Height = 256 }),
            Metallic = .35f,
            Roughness = .38f,
        });
        var shade = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new("0c0806"), ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded });
        _words = Words(spaced, gold, thick: .07f);
        _words.Position = new(-.62f, .92f, -3.4f);
        Camera.AddChild(_words);
        // Their own shadow lies behind them, so they stand out from a bright sky as well.
        _shadow = Words(spaced, shade, thick: 0);
        _shadow.Position = new(.022f, -.026f, -.06f);
        _words.AddChild(_shadow);
        Camera.AddChild(new OmniLight3D { Position = new(.2f, .1f, -2.6f), LightColor = new("ffe2b4"), LightEnergy = 2.4f, OmniRange = 3.4f, ShadowEnabled = false });
    }

    private static MeshInstance3D Words(Font font, Material look, float thick)
    {
        var letters = new TextMesh { Text = "THE END", Font = font, FontSize = 96, PixelSize = .0056f, Depth = thick, CurveStep = 1, Material = look };
        return new MeshInstance3D { Mesh = NativeHold.Keep(letters), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        var shown = Mathf.SmoothStep(WordsCome, WordsStand, seconds);
        _words.Visible = shown > 0;
        _words.Transparency = _shadow.Transparency = 1 - shown;
        // They turn a little, and the light runs over them.
        _words.Rotation = new(0, .10f - .012f * seconds, 0);
    }

    private static Godot.Environment Air(DirectionalLight3D sun)
    {
        var air = ClassicCountrySky.Air();
        air.Sky = ClassicFilmSky.Evening(Dusk, sun.Basis.Z);
        (air.AmbientLightColor, air.AmbientLightEnergy) = (new("343c52"), .30f);
        (air.FogLightColor, air.FogDepthBegin, air.FogDepthEnd, air.FogDensity) = (new("4c4a50"), 60, 1100, .75f);
        (air.GlowIntensity, air.GlowBloom, air.GlowHdrThreshold, air.AdjustmentSaturation) = (.9f, .14f, .8f, .85f);
        return air;
    }
}
