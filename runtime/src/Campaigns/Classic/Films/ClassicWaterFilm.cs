using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// How much water the vault has left: the passage before its tank, seen once with the tank full, once half empty and once dry.
/// The camera backs away from the tank's window all the while.
/// </summary>
internal sealed partial class ClassicWaterFilm(ClassicFilmSet set, float left) : ClassicCutFilm(set, length: 10, darkens: .4f)
{
    private const string Plant = "Plant";
    private static readonly Vector3 Window = new(0, 1.65f, -9);

    protected override ClassicShot[] Shots { get; } =
        [new(0, Plant, new(-.12f, 1.55f, -5.2f), Window, new(.1f, 1.5f, 4.1f), Window + new Vector3(.25f, -.22f, 0), 42)];

    private ClassicWaterRoom _room = null!;

    protected override void Build() => Place(Plant, Air()).AddChild(_room = new(Stage, left));

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        _room.Advance(seconds);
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
