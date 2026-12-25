using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Thirteen years are over and nobody came: the last light goes down behind the ruins, and two golden words say so.</summary>
internal sealed partial class ClassicTimeFilm(ClassicFilmSet set, ClassicCountry country) : ClassicCutFilm(set, Length, darkens: 1.2f)
{
    private const float Length = 10, WordsCome = 3.4f, WordsStand = 5.6f;
    private const string Evening = "Evening";
    // A wide plain in the middle of the land.
    private static readonly Vector2 Spot = new(1089, 765);
    private static readonly (Vector3 At, float High)[] Fires = [(new(-10, 0, -23), 3.2f), (new(13, 0, -36), 4.5f), (new(-27, 0, -52), 6)];
    private static readonly ClassicEvening Dusk = new(High: new("161a44"), Low: new("b8643c"), Glow: new("ffb35c"), Shaded: new("453f60"), Lit: new("e6b48c"), Cover: .55f);

    protected override ClassicShot[] Shots { get; } =
        [new(0, Evening, new(-3, 1.3f, 16), new(1, 13, -40), new(-1, 1.6f, 12), new(1, 15, -40), 50)];

    private readonly List<OmniLight3D> _fires = [];
    private MeshInstance3D _words = null!;

    protected override void Build()
    {
        var sun = ClassicCountrySky.Sun();
        (sun.RotationDegrees, sun.LightColor, sun.LightEnergy) = (new(-4, 177, 0), new("ff9a4c"), 1.3f);
        var scene = Place(Evening, Air(sun), country, Spot);
        scene.AddChild(sun);
        foreach (var (model, at, turn) in new[]
        {
            ("ruin_street", new Vector3(0, 0, -6), .12f), ("ruin_tower_frame", new(-22, 0, -40), .3f), ("ruin_tower_art_deco", new(24, 0, -52), -.25f), ("ruin_tower_pyramid", new(62, 0, -98), .5f),
            ("ruin_tower_glass", new(-64, 0, -90), .9f), ("ruin_low_block", new(-15, 0, -20), .1f), ("ruin_bank", new(33, 0, -30), -.5f), ("ruin_tower_art_deco", new(-30, 0, -170), 1.2f),
        })
            Stand(scene, model, Land.Foot(at), turn);
        foreach (var (at, high) in Fires) Burn(scene, Land.Foot(at), high);
        scene.AddChild(Motes(new(0, 3, 6), around: new(5, 3, 5)));
        Letter();
    }

    private void Burn(Node3D scene, Vector3 at, float high)
    {
        scene.AddChild(ClassicFilmFire.Flames(at, high));
        scene.AddChild(Smoke(at + Vector3.Up * high * .8f, high));
        var glow = new OmniLight3D { Position = at + Vector3.Up * high * .5f, LightColor = new("ff7a2c"), OmniRange = high * 5, ShadowEnabled = true };
        _fires.Add(glow);
        scene.AddChild(glow);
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
            Position = new(-.55f, .92f, -3.4f),
            Mesh = NativeHold.Keep(new TextMesh
            {
                Text = "THE END",
                Font = NativeHold.Keep(new FontVariation { BaseFont = font, SpacingGlyph = 7 }),
                FontSize = 96,
                PixelSize = .0034f,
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
        for (var fire = 0; fire < _fires.Count; fire++) _fires[fire].LightEnergy = 4 * Flicker(seconds + fire * 3.7f);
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
        (air.FogLightColor, air.FogDepthBegin, air.FogDepthEnd, air.FogDensity) = (new("8a5548"), 18, 700, .85f);
        (air.GlowIntensity, air.GlowBloom, air.GlowHdrThreshold, air.AdjustmentSaturation) = (.6f, .10f, .9f, 1);
        return air;
    }
}
