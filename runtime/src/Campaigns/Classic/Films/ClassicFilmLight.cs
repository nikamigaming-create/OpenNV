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

    /// <summary>Gives one surface of a model another look altogether.</summary>
    internal static void Dress(Node3D model, string surface, Material look)
    {
        foreach (var (mesh, index) in Surfaces(model, surface)) mesh.SetSurfaceOverrideMaterial(index, look);
    }

    /// <summary>Gives a painted surface of a model another tone and leaves its wear as it is.</summary>
    internal static void Tone(Node3D model, string surface, Color tone)
    {
        foreach (var (mesh, index) in Surfaces(model, surface))
        {
            var paint = (ShaderMaterial)mesh.GetActiveMaterial(index).Duplicate();
            paint.SetShaderParameter("base_factor", new Vector4(tone.R, tone.G, tone.B, 1));
            mesh.SetSurfaceOverrideMaterial(index, NativeHold.Keep(paint));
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

    // How a bright lamp breaks in the glass of a wide lens: a burning core, a long level streak and a faint ring.
    private const string Broken = """
        shader_type spatial;
        render_mode unshaded, blend_add, depth_draw_never, depth_test_disabled, shadows_disabled, fog_disabled;
        uniform vec3 own : source_color;
        uniform float power = 0.;
        uniform float slender;
        void vertex() {
            MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
        }
        void fragment() {
            vec2 at = UV * 2. - 1.;
            float along = 1. - abs(at.x);
            float streak = pow(along, 2.5) * (exp(-abs(at.y) * 70.) + .45 * exp(-abs(at.y - .07) * 110.) + .3 * exp(-abs(at.y + .05) * 130.));
            vec2 from = at * vec2(slender, 1.);
            float away = length(from);
            // Thin rays of unlike length stand round the bulb.
            float round_it = atan(from.y, from.x) + MODEL_MATRIX[3].x;
            float rays = pow(abs(cos(round_it * 4.)), 40.) * exp(-away * 9.) + pow(abs(cos(round_it * 7. + 1.)), 60.) * exp(-away * 14.);
            float core = exp(-away * 34.) * 3. + rays * .5;
            // The glass throws back two faint rings, rust red outside and yellow inside, never evenly all the way round.
            float uneven = .55 + .45 * sin(round_it * 3.);
            vec3 rings = vec3(.30, .22, .06) * smoothstep(.16, 0., abs(away - .46)) + vec3(.30, .07, .03) * smoothstep(.10, 0., abs(away - .84));
            ALBEDO = (own * streak + vec3(core) + rings * uneven * .035) * power;
        }
        """;

    /// <summary>What the lens makes of a lamp that shines straight into it. The <c>power</c> of its material says how strongly.</summary>
    internal static MeshInstance3D Flare(Vector3 at, float wide, float tall, Color colour)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Broken }) });
        look.SetShaderParameter("own", colour);
        look.SetShaderParameter("slender", wide / tall);
        return new() { Position = at, Mesh = NativeHold.Keep(new QuadMesh { Size = new(wide, tall), Material = look }), MaterialOverride = look };
    }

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

    private static GpuParticles3D Drift(Vector3 at, int amount, float lifetime, Vector2 size, Material look, ParticleProcessMaterial moves, float reach = 12) => new()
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
    internal static GpuParticles3D Smoke(Vector3 at, float size = 1, Color? colour = null) => Drift(at, 26, 5 * MathF.Sqrt(size), new Vector2(.7f, .7f) * size, Glimmer(colour ?? new Color(.17f, .15f, .14f, .16f), BaseMaterial3D.BlendModeEnum.Mix), new()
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

    // A speck is about a dot and a half wide however near it is. Only what is right before the lens swims out of focus and pales.
    private const string Speck = """
        shader_type spatial;
        render_mode blend_add, depth_draw_never, shadows_disabled, cull_disabled, ambient_light_disabled, specular_disabled;
        const float DOTS = 1.6;
        varying float dims;
        void vertex() {
            vec4 middle = VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.);
            float dot_ = -middle.z * 2. * INV_PROJECTION_MATRIX[1][1] / VIEWPORT_SIZE.y;
            float swims = DOTS + 9. * smoothstep(.45, .1, -middle.z);
            dims = DOTS / swims;
            POSITION = PROJECTION_MATRIX * (middle + vec4(VERTEX.xy * dot_ * swims, 0., 0.));
        }
        void fragment() {
            ALBEDO = vec3(1.);
            ALPHA = .12 * dims * COLOR.a * smoothstep(1., .3, length(UV * 2. - 1.));
        }
        void light() { DIFFUSE_LIGHT += min(LIGHT_COLOR * ATTENUATION, vec3(1.)); }
        """;

    /// <summary>Dust so fine that one sees it only where it drifts through a beam.</summary>
    internal static GpuParticles3D Specks(Vector3 at, Vector3 around) =>
        Drift(at, 150, 12, Vector2.One, new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Speck }) }, new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
            EmissionBoxExtents = around,
            Direction = Vector3.Down,
            Spread = 60,
            InitialVelocityMin = .01f,
            InitialVelocityMax = .04f,
            Gravity = Vector3.Zero,
            AlphaCurve = Swells((0, 0), (.3f, 1), (.7f, 1), (1, 0)),
        });

    /// <summary>Points of light that flare up in the air and are gone again.</summary>
    internal static GpuParticles3D Sparkles(Vector3 at, Vector3 around, Color colour) => Drift(at, 26, 2.4f, new(.055f, .055f), Glint(colour), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
        EmissionBoxExtents = around,
        Direction = Vector3.Up,
        Spread = 40,
        InitialVelocityMin = .01f,
        InitialVelocityMax = .05f,
        Gravity = Vector3.Zero,
        ScaleMin = .15f,
        ScaleCurve = Swells((0, 0), (.4f, .35f), (.5f, 1), (.6f, .35f), (1, 0)),
    });

    // A star as the eye sees it: a hard point with four fine rays.
    private static ShaderMaterial Glint(Color colour)
    {
        var look = new ShaderMaterial
        {
            Shader = NativeHold.Keep(new Shader
            {
                Code = """
                    shader_type spatial;
                    render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;
                    uniform vec3 colour : source_color;
                    void vertex() {
                        float size = length(MODEL_MATRIX[0].xyz);
                        MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * size, INV_VIEW_MATRIX[1] * size, INV_VIEW_MATRIX[2] * size, MODEL_MATRIX[3]);
                    }
                    void fragment() {
                        vec2 from = abs(UV - .5) * 2.;
                        float point = exp(-dot(from, from) * 90.) * 3. + exp(-dot(from, from) * 9.) * .16;
                        float rays = exp(-from.x * 60.) * exp(-from.y * 5.) + exp(-from.y * 60.) * exp(-from.x * 5.);
                        ALBEDO = colour * (point + rays) * (1. - smoothstep(.7, 1., max(from.x, from.y)));
                    }
                    """,
            }),
        };
        look.SetShaderParameter("colour", colour);
        return look;
    }

    /// <summary>A soft shine that hangs about something, breathing slowly.</summary>
    internal static GpuParticles3D Halo(Vector3 at, float size, Color colour) => Drift(at, 5, 5, new(size, size), Glimmer(colour, BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = size * .12f,
        Gravity = Vector3.Zero,
        ScaleCurve = Swells((0, .6f), (1, 1.2f)),
        AlphaCurve = Swells((0, 0), (.5f, 1), (1, 0)),
    });

    /// <summary>Vapour that hangs over something warm and climbs slowly.</summary>
    /// <param name="around">Half the size of the place it rises from.</param>
    internal static GpuParticles3D Vapour(Vector3 at, Vector3 around, float size, Color colour) => Drift(at, 22, 9, new(size, size), Glimmer(colour, BaseMaterial3D.BlendModeEnum.Mix), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
        EmissionBoxExtents = around,
        Direction = Vector3.Up,
        Spread = 35,
        InitialVelocityMin = .06f,
        InitialVelocityMax = .22f,
        Gravity = Vector3.Zero,
        ScaleMin = .6f,
        ScaleMax = 1.3f,
        ScaleCurve = Swells((0, .5f), (1, 1.5f)),
        AlphaCurve = Swells((0, 0), (.3f, 1), (1, 0)),
    });

    /// <summary>Thick drops that let go one after another and fall.</summary>
    /// <param name="falls">For how many seconds a drop is seen.</param>
    internal static GpuParticles3D Drops(Vector3 at, float around, float falls, Material look) => Beads(at, 5, falls, .016f, look, new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
        EmissionSphereRadius = around,
        Gravity = Vector3.Down * 9.8f,
        ScaleMin = .5f,
    });

    /// <summary>What is thrown up when something heavy falls into a fluid. It starts with <c>Restart</c>.</summary>
    internal static GpuParticles3D Splash(Vector3 at, float around, float throws, Material look)
    {
        var drops = Beads(at, 700, 1.5f, .03f, look, new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Ring,
            EmissionRingAxis = Vector3.Up,
            EmissionRingRadius = around,
            EmissionRingInnerRadius = around * .3f,
            EmissionRingHeight = .05f,
            Direction = Vector3.Up,
            Spread = 26,
            InitialVelocityMin = throws * .25f,
            InitialVelocityMax = throws,
            Gravity = Vector3.Down * 9.8f,
            ScaleMin = .07f,
            ScaleMax = .75f,
        });
        (drops.OneShot, drops.Emitting, drops.Preprocess, drops.Explosiveness) = (true, false, 0, .9f);
        return drops;
    }

    /// <summary>Glowing splinters that a blast throws about. They start with <c>Restart</c>.</summary>
    internal static GpuParticles3D Sparks(Vector3 at, float throws)
    {
        var look = Glimmer(new Color(6, 2.6f, .7f), BaseMaterial3D.BlendModeEnum.Add);
        look.BillboardMode = BaseMaterial3D.BillboardModeEnum.Disabled;
        var sparks = Drift(at, 170, 2.2f, new(.035f, .30f), look, new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Sphere,
            EmissionSphereRadius = .5f,
            Direction = Vector3.Up,
            Spread = 95,
            InitialVelocityMin = throws * .2f,
            InitialVelocityMax = throws,
            DampingMin = .4f,
            DampingMax = 1.6f,
            Gravity = Vector3.Down * 7,
            ScaleMin = .4f,
            AlphaCurve = Swells((0, 1), (.6f, .8f), (1, 0)),
        }, reach: 30);
        sparks.TransformAlign = GpuParticles3D.TransformAlignEnum.ZBillboardYToVelocity;
        (sparks.OneShot, sparks.Emitting, sparks.Preprocess, sparks.Explosiveness) = (true, false, 0, .95f);
        return sparks;
    }

    /// <summary>Broken laths and bars that a blast throws about, black before its light. They start with <c>Restart</c>.</summary>
    /// <param name="around">Half the size of what they were part of.</param>
    internal static GpuParticles3D Splinters(Vector3 at, Vector3 around, float throws, float size)
    {
        var look = new StandardMaterial3D { AlbedoColor = new Color("17130f"), Roughness = 1 };
        var bits = Drift(at, 420, 4, Vector2.One, look, new()
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
            EmissionBoxExtents = around,
            Direction = Vector3.Up,
            Spread = 80,
            InitialVelocityMin = throws * .25f,
            InitialVelocityMax = throws,
            Gravity = Vector3.Down * 9.8f,
            ScaleMin = .3f,
            ScaleMax = 1.6f,
        }, reach: throws * 6);
        bits.DrawPass1 = NativeHold.Keep(new BoxMesh { Size = new Vector3(.07f, .8f, .11f) * size, Material = look });
        bits.TransformAlign = GpuParticles3D.TransformAlignEnum.YToVelocity;
        (bits.OneShot, bits.Emitting, bits.Preprocess, bits.Explosiveness) = (true, false, 0, .9f);
        return bits;
    }

    /// <summary>Glowing specks that a great fire sends up and that the wind carries about.</summary>
    /// <param name="around">Half the size of the place they rise from.</param>
    internal static GpuParticles3D Embers(Vector3 at, Vector3 around, float size) => Drift(at, 170, 5, new(size, size), Glimmer(new Color(6, 2, .4f), BaseMaterial3D.BlendModeEnum.Add), new()
    {
        EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
        EmissionBoxExtents = around,
        Direction = new(.5f, 1, .3f),
        Spread = 50,
        InitialVelocityMin = .5f,
        InitialVelocityMax = 2.4f,
        Gravity = Vector3.Up * .3f,
        TurbulenceEnabled = true,
        TurbulenceNoiseStrength = 1.2f,
        TurbulenceNoiseScale = 3,
        ScaleMin = .3f,
        ScaleMax = 1.4f,
        AlphaCurve = Swells((0, 0), (.1f, 1), (.6f, .8f), (1, 0)),
    }, reach: 40);

    // Drops are longer than they are wide while they fall.
    private static GpuParticles3D Beads(Vector3 at, int amount, float lifetime, float size, Material look, ParticleProcessMaterial moves)
    {
        var beads = Drift(at, amount, lifetime, Vector2.One, look, moves);
        beads.DrawPass1 = NativeHold.Keep(new SphereMesh { Radius = size, Height = size * 3.2f, RadialSegments = 10, Rings = 6, Material = NativeHold.Keep(look) });
        beads.TransformAlign = GpuParticles3D.TransformAlignEnum.YToVelocity;
        return beads;
    }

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
