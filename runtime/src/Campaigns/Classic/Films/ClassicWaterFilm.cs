using Godot;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// How much water the vault has left: the dark passage before its tank, seen once with the tank full, once half empty and
/// once dry. The camera backs away from the tank's window all the while, and from whoever watches the water there.
/// </summary>
internal sealed partial class ClassicWaterFilm(ClassicFilmSet set, float left) : ClassicCutFilm(set, length: 10, darkens: .4f)
{
    private const string Plant = "Plant";
    // The passage is all but black. Only the screens and the lamp over them stand against that.
    private const float Night = .2f, Dark = .74f;
    private static readonly Vector3 Window = new(0, 1.65f, -9);
    private static readonly Color Lamp = new("e9e4d2"), Brass = new("ffae52");

    protected override ClassicShot[] Shots { get; } =
        [new(0, Plant, new(-.42f, 1.42f, -1.9f), Window + new Vector3(.28f, -.28f, 0), new(-.12f, 1.5f, 4.1f), Window + new Vector3(.30f, -.20f, 0), 40)];

    private ClassicWaterRoom _room = null!;
    private ClassicWaterWatch _watch = null!;

    protected override void Build()
    {
        var air = Air();
        (air.AmbientLightEnergy, air.VolumetricFogDensity, air.GlowIntensity) = (.04f, .02f, .7f);
        (air.TonemapExposure, air.AdjustmentEnabled, air.AdjustmentSaturation, air.AdjustmentContrast) = (Dark, true, .86f, 1.08f);
        var scene = Place(Plant, air);
        scene.AddChild(_room = new(Stage, left, Night));
        scene.AddChild(_watch = new(Stage, left));
        // A lamp over the watch throws a cone into the haze; another one behind the eye finds the tanks.
        scene.AddChild(Beam(new(-.15f, 2.85f, -6.5f), new(-.1f, 0, -6.3f), Lamp, energy: 2.1f, angle: 30, haze: 4));
        scene.AddChild(Beam(new(-.7f, 2.62f, -.9f), new(1.55f, 1.2f, -3.0f), Brass, energy: 1.9f, angle: 24, haze: .15f));
        scene.AddChild(Beam(new(1.2f, 2.5f, 1.4f), new(-1.8f, 1.1f, -1.2f), Brass, energy: .8f, angle: 26, haze: .1f));
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        _room.Advance(seconds);
        _watch.Advance(seconds);
    }

    internal static Godot.Environment Air() => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Colors.Black,
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        AmbientLightColor = new Color("54606a"),
        AmbientLightEnergy = .2f,
        TonemapMode = Godot.Environment.ToneMapper.Aces,
        TonemapExposure = 1.15f,
        GlowEnabled = true,
        GlowIntensity = .5f,
        SsaoEnabled = true,
        SsaoIntensity = 2.4f,
        // What is wet shows the lamps and the window again.
        SsrEnabled = true,
        VolumetricFogEnabled = true,
        VolumetricFogDensity = .022f,
        VolumetricFogAlbedo = new Color("cfd6da"),
        VolumetricFogLength = 24,
    };
}
