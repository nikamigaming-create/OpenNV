using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the Temple of Trials: under an arch and past roots to the altar over which the tribe has hung what its
/// founder once wore. One shot that comes slowly closer. Around the one shaft of daylight there is only the dark.
/// </summary>
internal sealed partial class ClassicSuitFilm(ClassicFilmSet set) : ClassicStagedFilm
{
    private const float ArrivesAt = 16;
    // The jacket hangs above the middle of the place. What it hangs from is out of sight, far above.
    private static readonly Vector3 Jacket = new(0, 2.15f, -.16f), HeldAt = new(0, 8, -.16f);
    private static readonly Vector3 Arch = new(0, -.5f, 7.1f);
    private static readonly Vector3 Outside = new(.10f, 1.35f, 10.9f), Before = new(0, 2.0f, 3.75f);
    private static readonly Vector3[] Bowls = [new(-1.2f, 2.08f, -.1f), new(1.2f, 2.08f, -.1f)];
    private static readonly Color Daylight = new("cfdcf2"), Torch = new("ffcf92"), Embers = new("ff9a5a");

    private Camera3D _camera = null!;
    private readonly List<(Node3D Thing, Transform3D Hangs)> _hanging = [];

    public override void _Ready()
    {
        AddChild(new WorldEnvironment { Environment = NativeHold.Keep(Air()) });
        var arch = set.Own("film_stone_arch");
        arch.Position = Arch;
        AddChild(arch);
        var altar = set.Own("film_suit_altar");
        AddChild(altar);
        foreach (var name in new[] { "suit", "bow" })
        {
            var thing = altar.GetNode<Node3D>(name);
            _hanging.Add((thing, thing.Transform));
        }
        // Daylight comes slanting down a shaft behind the jacket, from the upper left to the lower right.
        AddChild(Beam(new(-2.45f, 15, -.75f), new(.22f, 0, -.75f), Daylight, energy: 9, angle: 3.1f, haze: 26));
        // Whoever comes in carries a torch: it lights the arch, then the roots, and the altar from below.
        AddChild(Beam(new(-1.2f, 2.4f, 11.6f), new(0, 1.2f, 7), Torch, energy: 1.5f, angle: 44, haze: 0));
        AddChild(Beam(new(.6f, 2.8f, 6.2f), new(-2.7f, 1.7f, 2), Torch, energy: 2.2f, angle: 24, haze: 0));
        AddChild(Beam(new(1.1f, 1.3f, 6.2f), new(0, 1.0f, 0), Torch, energy: 1.6f, angle: 21, haze: 0));
        // The jacket has a clear light of its own, so that nothing here is as bright and as blue.
        AddChild(Beam(new(-1.3f, 3.7f, 4.4f), Jacket, new("fff8ea"), energy: 3.4f, angle: 11, haze: 0));
        foreach (var bowl in Bowls)
        {
            AddChild(new OmniLight3D { Position = bowl + Vector3.Up * .12f, LightColor = Embers, LightEnergy = .25f, OmniRange = .9f, ShadowEnabled = false });
            AddChild(Smoke(bowl, size: .45f));
        }
        AddChild(Motes(new(-.1f, 2.4f, -.7f), around: new(.7f, 2, .5f)));
        _camera = new Camera3D { Fov = 36, Near = .05f, Far = 60 };
        AddChild(_camera);
        _camera.MakeCurrent();
        Show(TimeSpan.Zero);
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var way = Mathf.Pow(Mathf.Sin(Mathf.Clamp(seconds / ArrivesAt, 0, 1) * Mathf.Pi / 2), 1.25f);
        // Somebody who walks is never quite still.
        var step = new Vector3(.012f * Mathf.Sin(seconds * 2.1f), .014f * Mathf.Sin(seconds * 4.2f), 0) * (1 - way);
        _camera.Position = Outside.Lerp(Before, way) + step;
        _camera.LookAt(new Vector3(0, _camera.Position.Y, 0));
        // The jacket and its bow swing together, as one long pendulum.
        var sway = new Basis(Vector3.Right, Mathf.DegToRad(.45f) * Mathf.Sin(seconds * 1.15f)) * new Basis(Vector3.Back, Mathf.DegToRad(.25f) * Mathf.Sin(seconds * .9f + 1));
        foreach (var (thing, hangs) in _hanging) thing.Transform = new Transform3D(sway, HeldAt - sway * HeldAt) * hangs;
    }

    private static Godot.Environment Air() => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Colors.Black,
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        AmbientLightColor = new Color("6a6a60"),
        AmbientLightEnergy = .07f,
        TonemapMode = Godot.Environment.ToneMapper.Aces,
        TonemapExposure = 1.15f,
        GlowEnabled = true,
        GlowIntensity = .35f,
        SsaoEnabled = true,
        SsaoIntensity = 2.4f,
        VolumetricFogEnabled = true,
        VolumetricFogDensity = .010f,
        VolumetricFogAlbedo = new Color("d8d8d4"),
        VolumetricFogLength = 18,
    };
}
