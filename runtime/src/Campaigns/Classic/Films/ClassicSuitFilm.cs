using Godot;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the Temple of Trials: through roots and under an arch to the altar over which the tribe has hung what its
/// founder once wore. One shot that comes slowly closer.
/// </summary>
internal sealed partial class ClassicSuitFilm(ClassicFilmSet set) : ClassicStagedFilm
{
    private const float ArrivesAt = 13.5f;
    private static readonly Vector3 Altar = new(0, .64f, -7.75f), Shoulders = new(0, 3.05f, 0);
    private static readonly Vector3 Arch = new(0, -.1f, 4.7f);
    private static readonly Vector3 Outside = new(.12f, 1.62f, 7.3f), Before = new(0, 2.5f, -3.35f);
    private static readonly Vector3[] Bowls = [new(-2.2f, 2.3f, -3.3f), new(2.2f, 2.3f, -3.3f)];
    private static readonly Color Fire = new("ffb27a"), Daylight = new("cfe0ff");

    private readonly List<OmniLight3D> _fires = [];
    private Camera3D _camera = null!;
    private Node3D _suit = null!;
    private Transform3D _hangs;

    public override void _Ready()
    {
        AddChild(new WorldEnvironment { Environment = NativeHold.Keep(Air()) });
        AddChild(set.Own("film_temple_hall"));
        // The way in leads under an old arch, which frames the altar until the eye has passed it.
        var arch = set.Own("film_stone_arch");
        arch.Position = Arch;
        AddChild(arch);
        var altar = set.Own("film_hanging_suit");
        altar.Position = Altar;
        AddChild(altar);
        _suit = altar.GetNode<Node3D>("suit");
        _hangs = _suit.Transform;
        // Daylight falls through the shaft over the altar. A torch far behind the camera reaches the arch, and one beside the bowls the altar.
        AddChild(Beam(new(.1f, 9.4f, -7.0f), Altar + new Vector3(0, .5f, .25f), Daylight, energy: 17, angle: 11, haze: 15));
        AddChild(Beam(new(-1.6f, 3.2f, 11), new(.3f, 1.6f, 4), new("d8b88c"), energy: .9f, angle: 30, haze: 0));
        AddChild(Beam(new(-1.8f, 3.4f, -2.9f), Altar + new Vector3(0, .7f, .6f), new("ffd9a0"), energy: 1.6f, angle: 20, haze: 0));
        // The altar's candles, and what the smooth stone gives back.
        AddChild(new OmniLight3D { Position = Altar + new Vector3(0, 1.35f, .95f), LightColor = Fire, LightEnergy = .8f, OmniRange = 3.6f, LightVolumetricFogEnergy = .2f });
        foreach (var bowl in Bowls)
        {
            var light = new OmniLight3D { Position = bowl + Vector3.Up * .42f, LightColor = Fire, OmniRange = 4.6f, OmniAttenuation = 1.4f, ShadowEnabled = true, ShadowBias = .04f, LightVolumetricFogEnergy = .5f };
            AddChild(light);
            _fires.Add(light);
            AddChild(ClassicFilmFire.Flames(bowl, high: .5f));
            AddChild(Smoke(bowl + Vector3.Up * .42f));
        }
        AddChild(Motes(new(0, 3.2f, -6.6f), around: new(1.3f, 2.2f, 1.5f)));
        _camera = new Camera3D { Fov = 44, Near = .05f, Far = 60 };
        AddChild(_camera);
        _camera.MakeCurrent();
        Show(TimeSpan.Zero);
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        var way = Mathf.SmoothStep(0, 1, Mathf.Clamp(seconds / ArrivesAt, 0, 1));
        // It dips a little under the roots and is never quite still, as somebody who walks is not.
        var step = new Vector3(.012f * Mathf.Sin(seconds * 2.1f), .016f * Mathf.Sin(seconds * 4.2f), 0) * (1 - way);
        _camera.Position = Outside.Lerp(Before, way) + step + Vector3.Down * .18f * Mathf.Sin(way * Mathf.Pi);
        _camera.LookAt(Altar + new Vector3(0, Mathf.Lerp(1.7f, 1.82f, way), 0));
        for (var fire = 0; fire < _fires.Count; fire++) _fires[fire].LightEnergy = .5f * Flicker(seconds + fire * 17.3f);
        var sway = Mathf.DegToRad(.7f) * Mathf.Sin(seconds * 1.15f) + Mathf.DegToRad(.25f) * Mathf.Sin(seconds * 2.6f);
        _suit.Transform = new Transform3D(new Basis(Vector3.Right, sway), Shoulders - new Basis(Vector3.Right, sway) * Shoulders) * _hangs;
    }

    private static Godot.Environment Air() => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Colors.Black,
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        AmbientLightColor = new Color("5a6478"),
        AmbientLightEnergy = .06f,
        TonemapMode = Godot.Environment.ToneMapper.Aces,
        TonemapExposure = 1.15f,
        GlowEnabled = true,
        GlowIntensity = .5f,
        SsaoEnabled = true,
        SsaoIntensity = 2.4f,
        VolumetricFogEnabled = true,
        VolumetricFogDensity = .018f,
        VolumetricFogAlbedo = new Color("d8d2c8"),
        VolumetricFogLength = 26,
        AdjustmentEnabled = true,
        AdjustmentSaturation = .68f,
    };
}
