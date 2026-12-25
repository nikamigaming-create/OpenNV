using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Fire, smoke, dust and beams of light for scenes that are lit by hand.</summary>
internal static class ClassicFilmLight
{
    /// <summary>How bright a fire is from moment to moment: several waves that never fall in with each other.</summary>
    internal static float Flicker(float seconds) =>
        1 + .10f * Mathf.Sin(seconds * 7.3f) + .07f * Mathf.Sin(seconds * 13.1f + 1) + .05f * Mathf.Sin(seconds * 23.7f + 2);

    internal static SpotLight3D Beam(Vector3 from, Vector3 to, Color colour, float energy, float angle, float haze)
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

    private const string Coloured = """
        shader_type spatial;
        uniform float power = 1.;
        uniform vec3 own : source_color = vec3(1.);
        void fragment() { ALBEDO = own * COLOR.rgb * .12; EMISSION = own * COLOR.rgb * power; ROUGHNESS = .25; }
        """;

    /// <summary>Lets one surface of a model shine in the colours it is painted with, as brightly as <c>power</c> of the material says.</summary>
    internal static ShaderMaterial Shine(Node3D model, string surface)
    {
        var shine = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Coloured }) });
        foreach (var (mesh, index) in Surfaces(model, surface))
        {
            if (mesh.Mesh.SurfaceGetMaterial(index) is StandardMaterial3D painted) shine.SetShaderParameter("own", painted.AlbedoColor);
            mesh.SetSurfaceOverrideMaterial(index, shine);
        }
        return shine;
    }

    /// <summary>Makes one surface clear glass that only its shine gives away.</summary>
    internal static void Glaze(Node3D model, string surface)
    {
        foreach (var (mesh, index) in Surfaces(model, surface))
        {
            var glass = (StandardMaterial3D)mesh.Mesh.SurfaceGetMaterial(index).Duplicate();
            (glass.Transparency, glass.Roughness) = (BaseMaterial3D.TransparencyEnum.Alpha, .04f);
            glass.AlbedoColor = new(glass.AlbedoColor, .13f);
            mesh.SetSurfaceOverrideMaterial(index, NativeHold.Keep(glass));
        }
    }

    /// <summary>Lets the light that falls on the back of a surface come through it.</summary>
    internal static void Thin(Node3D model, string surface, Color through)
    {
        foreach (var (mesh, index) in Surfaces(model, surface))
        {
            var skin = (StandardMaterial3D)mesh.GetActiveMaterial(index).Duplicate();
            (skin.BacklightEnabled, skin.Backlight) = (true, through);
            mesh.SetSurfaceOverrideMaterial(index, NativeHold.Keep(skin));
        }
    }

    private static IEnumerable<(MeshInstance3D Mesh, int Index)> Surfaces(Node3D model, string surface) =>
        from mesh in model.FindChildren("*", nameof(MeshInstance3D), true, false).Prepend(model).OfType<MeshInstance3D>().ToArray()
        from index in Enumerable.Range(0, mesh.Mesh.GetSurfaceCount())
        where mesh.Mesh.SurfaceGetMaterial(index)?.ResourceName.Split('.')[0] == surface
        select (mesh, index);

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

    private static GpuParticles3D Drift(Vector3 at, int amount, float lifetime, Vector2 size, StandardMaterial3D look, ParticleProcessMaterial moves, float reach = 12) => new()
    {
        Position = at,
        Amount = amount,
        Lifetime = lifetime,
        Preprocess = lifetime,
        VisibilityAabb = new(new(-reach, -reach / 2, -reach), new(reach * 2, reach * 1.4f, reach * 2)),
        DrawPass1 = NativeHold.Keep(new QuadMesh { Size = size, Material = NativeHold.Keep(look) }),
        ProcessMaterial = NativeHold.Keep(moves),
    };

    private static CurveTexture Swells(params (float At, float Value)[] points)
    {
        var curve = NativeHold.Keep(new Curve());
        foreach (var (at, value) in points) curve.AddPoint(new(at, value));
        return NativeHold.Keep(new CurveTexture { Curve = curve });
    }

    /// <param name="size">1 for a bowl of fire, more for something large that burns.</param>
    internal static GpuParticles3D Flames(Vector3 at, float size = 1) => Drift(at, 46, .75f * MathF.Sqrt(size), new Vector2(.26f, .34f) * size, Glimmer(new Color(2.6f, 1.05f, .26f, .5f), BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = .15f * size,
        Direction = Vector3.Up,
        Spread = 9,
        InitialVelocityMin = .45f * MathF.Sqrt(size),
        InitialVelocityMax = 1.05f * MathF.Sqrt(size),
        Gravity = Vector3.Up * .5f,
        ScaleCurve = Swells((0, .7f), (.25f, 1), (1, .1f)),
        AlphaCurve = Swells((0, 0), (.15f, 1), (1, 0)),
    }, reach: 12 * MathF.Sqrt(size));

    /// <param name="size">1 for a bowl of fire, more for something large that burns.</param>
    internal static GpuParticles3D Smoke(Vector3 at, float size = 1) => Drift(at, 26, 5 * MathF.Sqrt(size), new Vector2(.7f, .7f) * size, Glimmer(new Color(.17f, .15f, .14f, .16f), BaseMaterial3D.BlendModeEnum.Mix), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = .1f * size,
        Direction = Vector3.Up,
        Spread = 8,
        InitialVelocityMin = .45f * MathF.Sqrt(size),
        InitialVelocityMax = .7f * MathF.Sqrt(size),
        Gravity = Vector3.Zero,
        ScaleCurve = Swells((0, .35f), (1, 1.6f)),
        AlphaCurve = Swells((0, 0), (.2f, 1), (1, 0)),
    }, reach: 12 * size);

    /// <summary>Dust turning in a beam of light.</summary>
    internal static GpuParticles3D Motes(Vector3 at, Vector3 around) => Drift(at, 150, 9, new(.012f, .012f), Glimmer(new Color(1, .95f, .85f, .55f), BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
        EmissionBoxExtents = around,
        Direction = Vector3.Down,
        Spread = 60,
        InitialVelocityMin = .02f,
        InitialVelocityMax = .08f,
        Gravity = Vector3.Zero,
        AlphaCurve = Swells((0, 0), (.3f, 1), (.7f, 1), (1, 0)),
    });

    /// <summary>Points of light that flare up in the air and are gone again.</summary>
    internal static GpuParticles3D Sparkles(Vector3 at, Vector3 around, Color colour) => Drift(at, 60, 2.4f, new(.017f, .017f), Glimmer(colour, BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
        EmissionBoxExtents = around,
        Direction = Vector3.Up,
        Spread = 40,
        InitialVelocityMin = .01f,
        InitialVelocityMax = .05f,
        Gravity = Vector3.Zero,
        ScaleMin = .3f,
        ScaleCurve = Swells((0, 0), (.4f, .5f), (.5f, 1), (.6f, .5f), (1, 0)),
    });

    /// <summary>A soft shine that hangs about something, breathing slowly.</summary>
    internal static GpuParticles3D Halo(Vector3 at, float size, Color colour) => Drift(at, 5, 5, new(size, size), Glimmer(colour, BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = size * .12f,
        Gravity = Vector3.Zero,
        ScaleCurve = Swells((0, .6f), (1, 1.2f)),
        AlphaCurve = Swells((0, 0), (.5f, 1), (1, 0)),
    });

    /// <summary>One ball of fire, so many metres wide. It starts with <c>Restart</c>.</summary>
    internal static GpuParticles3D Burst(Vector3 at, float size, Color colour) => Once(at, 90, 1.6f, size,
        Glimmer(new Color(colour.R * 3, colour.G * 2.2f, colour.B * 1.6f, .55f), BaseMaterial3D.BlendModeEnum.Add), least: size * .5f, most: size * 1.5f, rises: size * .12f, damped: 1.8f);

    /// <summary>Dust and smoke that a blast throws up and leaves hanging. It starts with <c>Restart</c>.</summary>
    internal static GpuParticles3D Dust(Vector3 at, float size) => Once(at, 170, 9, size * 1.3f,
        Glimmer(new Color(.36f, .30f, .25f, .34f), BaseMaterial3D.BlendModeEnum.Mix), least: size * .15f, most: size * 1.1f, rises: size * .03f, damped: .9f);

    private static GpuParticles3D Once(Vector3 at, int amount, float lifetime, float size, StandardMaterial3D look, float least, float most, float rises, float damped)
    {
        var cloud = Drift(at, amount, lifetime, Vector2.One * size, look, new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
            EmissionSphereRadius = size * .25f,
            Direction = Vector3.Up,
            Spread = 100,
            InitialVelocityMin = least,
            InitialVelocityMax = most,
            DampingMin = most * damped * .4f,
            DampingMax = most * damped * .7f,
            Gravity = Vector3.Up * rises,
            ScaleMin = .5f,
            ScaleMax = 1.2f,
            AngleMin = -180,
            AngleMax = 180,
            ScaleCurve = Swells((0, .3f), (.3f, 1), (1, 1.5f)),
            AlphaCurve = Swells((0, 0), (.06f, 1), (.4f, .7f), (1, 0)),
        });
        (cloud.OneShot, cloud.Emitting, cloud.Preprocess, cloud.Explosiveness) = (true, false, 0, .92f);
        cloud.VisibilityAabb = new(Vector3.One * -size * 6, Vector3.One * size * 12);
        return cloud;
    }
}
