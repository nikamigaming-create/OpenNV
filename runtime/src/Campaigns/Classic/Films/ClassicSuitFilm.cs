using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The end of the Temple of Trials: through roots and under an arch to the altar over which the tribe has hung what its
/// founder once wore. One shot that comes slowly closer.
/// </summary>
internal sealed partial class ClassicSuitFilm(ClassicFilmSet set) : ClassicStagedFilm
{
    private const float ArrivesAt = 13.5f;
    private static readonly Vector3 Altar = new(0, .64f, -7.75f), Shoulders = new(0, 3.05f, 0);
    private static readonly Vector3 Outside = new(.35f, 1.72f, 10.2f), Before = new(0, 2.5f, -3.35f);
    private static readonly Vector3[] Bowls = [new(-2.2f, 2.3f, -3.3f), new(2.2f, 2.3f, -3.3f)];
    private static readonly Color Fire = new("ffb27a"), Daylight = new("cfe0ff");

    private readonly List<OmniLight3D> _fires = [];
    private Camera3D _camera = null!;
    private Node3D _suit = null!;
    private Transform3D _hangs;

    public override void _Ready()
    {
        AddChild(new WorldEnvironment { Environment = NativeHold.Keep(Air()) });
        AddChild(Own("film_temple_hall"));
        var altar = Own("film_hanging_suit");
        altar.Position = Altar;
        AddChild(altar);
        _suit = altar.GetNode<Node3D>("suit");
        _hangs = _suit.Transform;
        // Daylight falls through the shaft over the altar, and what is left of the evening comes in behind the camera.
        AddChild(Beam(new(.1f, 9.4f, -7.0f), Altar + new Vector3(0, .5f, .25f), Daylight, energy: 17, angle: 13, haze: 7));
        AddChild(Beam(new(-2.2f, 4.6f, 13), new(.6f, 1.2f, 2), new("a9bad4"), energy: 6.5f, angle: 34, haze: .15f));
        // The altar's candles, and what the smooth stone gives back.
        AddChild(new OmniLight3D { Position = Altar + new Vector3(0, 1.35f, .95f), LightColor = Fire, LightEnergy = .55f, OmniRange = 3.2f, LightVolumetricFogEnergy = .2f });
        foreach (var bowl in Bowls)
        {
            var light = new OmniLight3D { Position = bowl + Vector3.Up * .42f, LightColor = Fire, OmniRange = 9, OmniAttenuation = 1.25f, ShadowEnabled = true, ShadowBias = .04f, LightVolumetricFogEnergy = .5f };
            AddChild(light);
            _fires.Add(light);
            AddChild(Flames(bowl));
            AddChild(Smoke(bowl + Vector3.Up * .5f));
        }
        AddChild(Motes());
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
        for (var fire = 0; fire < _fires.Count; fire++) _fires[fire].LightEnergy = 1.7f * Flicker(seconds + fire * 17.3f);
        var sway = Mathf.DegToRad(.7f) * Mathf.Sin(seconds * 1.15f) + Mathf.DegToRad(.25f) * Mathf.Sin(seconds * 2.6f);
        _suit.Transform = new Transform3D(new Basis(Vector3.Right, sway), Shoulders - new Basis(Vector3.Right, sway) * Shoulders) * _hangs;
    }

    // Several waves that never fall in with each other.
    private static float Flicker(float seconds) =>
        1 + .10f * Mathf.Sin(seconds * 7.3f) + .07f * Mathf.Sin(seconds * 13.1f + 1) + .05f * Mathf.Sin(seconds * 23.7f + 2);

    private Node3D Own(string name) => set.Assets.OwnStation("own:" + name) ?? throw new InvalidOperationException($"The film has no {name}.");

    private static SpotLight3D Beam(Vector3 from, Vector3 to, Color colour, float energy, float angle, float haze)
    {
        var light = new SpotLight3D
        {
            LightColor = colour,
            LightEnergy = energy,
            SpotRange = from.DistanceTo(to) + 6,
            SpotAngle = angle,
            SpotAngleAttenuation = .7f,
            ShadowEnabled = true,
            LightVolumetricFogEnergy = haze,
        };
        light.LookAtFromPosition(from, to, Math.Abs((to - from).Normalized().Y) > .95f ? Vector3.Forward : Vector3.Up);
        return light;
    }

    private static Godot.Environment Air() => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Colors.Black,
        AmbientLightSource = Godot.Environment.AmbientSource.Color,
        AmbientLightColor = new Color("5a6478"),
        AmbientLightEnergy = .16f,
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
    };

    // A round patch of light, bright in the middle.
    private static StandardMaterial3D Glimmer(Color colour, BaseMaterial3D.BlendModeEnum blend)
    {
        var fade = NativeHold.Keep(new Gradient { Offsets = [0, .35f, 1], Colors = [Colors.White, new(1, 1, 1, .45f), new(1, 1, 1, 0)] });
        return new()
        {
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles,
            BlendMode = blend,
            VertexColorUseAsAlbedo = true,
            AlbedoColor = colour,
            AlbedoTexture = NativeHold.Keep(new GradientTexture2D { Gradient = fade, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new(.5f, .5f), FillTo = new(1, .5f), Width = 64, Height = 64 }),
        };
    }

    private static GpuParticles3D Drift(Vector3 at, int amount, float lifetime, Vector2 size, StandardMaterial3D look, ParticleProcessMaterial moves) => new()
    {
        Position = at,
        Amount = amount,
        Lifetime = lifetime,
        Preprocess = lifetime,
        VisibilityAabb = new(new(-12, -6, -12), new(24, 16, 24)),
        DrawPass1 = NativeHold.Keep(new QuadMesh { Size = size, Material = NativeHold.Keep(look) }),
        ProcessMaterial = NativeHold.Keep(moves),
    };

    private static CurveTexture Swells(params (float At, float Value)[] points)
    {
        var curve = NativeHold.Keep(new Curve());
        foreach (var (at, value) in points) curve.AddPoint(new(at, value));
        return NativeHold.Keep(new CurveTexture { Curve = curve });
    }

    private static GpuParticles3D Flames(Vector3 at) => Drift(at, 46, .75f, new(.26f, .34f), Glimmer(new Color(2.6f, 1.05f, .26f, .5f), BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = .15f,
        Direction = Vector3.Up,
        Spread = 9,
        InitialVelocityMin = .45f,
        InitialVelocityMax = 1.05f,
        Gravity = Vector3.Up * .5f,
        ScaleCurve = Swells((0, .7f), (.25f, 1), (1, .1f)),
        AlphaCurve = Swells((0, 0), (.15f, 1), (1, 0)),
    });

    private static GpuParticles3D Smoke(Vector3 at) => Drift(at, 26, 5, new(.7f, .7f), Glimmer(new Color(.17f, .15f, .14f, .16f), BaseMaterial3D.BlendModeEnum.Mix), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = .1f,
        Direction = Vector3.Up,
        Spread = 8,
        InitialVelocityMin = .45f,
        InitialVelocityMax = .7f,
        Gravity = Vector3.Zero,
        ScaleCurve = Swells((0, .35f), (1, 1.6f)),
        AlphaCurve = Swells((0, 0), (.2f, 1), (1, 0)),
    });

    // Dust turning in the light over the altar.
    private static GpuParticles3D Motes() => Drift(new(0, 3.2f, -6.6f), 150, 9, new(.012f, .012f), Glimmer(new Color(1, .95f, .85f, .55f), BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
        EmissionBoxExtents = new(1.3f, 2.2f, 1.5f),
        Direction = Vector3.Down,
        Spread = 60,
        InitialVelocityMin = .02f,
        InitialVelocityMax = .08f,
        Gravity = Vector3.Zero,
        AlphaCurve = Swells((0, 0), (.3f, 1), (.7f, 1), (1, 0)),
    });
}
