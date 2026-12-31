using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Daylight for scenes that are shown as black and white photographs: only bright and dark count.</summary>
internal static class ClassicGreyDay
{
    /// <param name="cover">How much of the sky is clouded, from 0 to 1.</param>
    /// <param name="bright">How bright the sky is.</param>
    /// <param name="haze">How fast things pale with distance.</param>
    internal static Godot.Environment Air(DirectionalLight3D sun, float cover, float bright, float haze)
    {
        var shades = new ClassicEvening(
            High: Grey(.30f * bright),
            Low: Grey(.78f * bright),
            Glow: Grey(.35f * bright),
            Shaded: Grey(.20f * bright),
            Lit: Grey(.85f * bright),
            cover);
        return new()
        {
            BackgroundMode = Godot.Environment.BGMode.Sky,
            Sky = ClassicFilmSky.Evening(shades, sun.Basis.Z),
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = Grey(.7f),
            AmbientLightEnergy = .30f * bright,
            TonemapMode = Godot.Environment.ToneMapper.Aces,
            GlowEnabled = true,
            GlowIntensity = .5f,
            FogEnabled = true,
            FogDensity = haze,
            FogLightColor = Grey(.72f * bright),
            FogSkyAffect = 0,
            SsaoEnabled = true,
            SsaoIntensity = 2.4f,
        };
    }

    /// <param name="from">The way to the sun.</param>
    internal static DirectionalLight3D Sun(Vector3 from, float energy, float reach)
    {
        var sun = new DirectionalLight3D { LightColor = Colors.White, LightEnergy = energy, ShadowEnabled = true, DirectionalShadowMaxDistance = reach };
        sun.LookAtFromPosition(from, Vector3.Zero);
        return sun;
    }

    // Stone that has stood in fire and rain: blotches, streaks below every ledge, and a crumbled skin.
    private const string Burnt = """
        shader_type spatial;
        uniform float pale;
        uniform float burnt = 1.;
        uniform vec3 tint : source_color = vec3(1.);
        varying vec3 place;
        varying vec3 faces;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float layers(vec2 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 5; turn++) { sum += grain(p) * share; p = p * 2.07 + 3.1; share *= .5; }
            return sum;
        }
        void vertex() {
            place = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
            faces = normalize(MODEL_NORMAL_MATRIX * NORMAL);
        }
        void fragment() {
            vec3 most = abs(faces);
            vec2 at = most.y > .62 ? place.xz : (most.x > most.z ? place.zy : place.xy);
            float blotches = layers(at * .33 + 4.), streaks = layers(vec2(at.x * 1.7, at.y * .13)), skin = layers(at * 3.1);
            float soot = smoothstep(.40, .66, blotches * .6 + streaks * .5);
            ALBEDO = tint * (pale * mix(.95, .16, soot * burnt) * (.45 + 1.1 * skin));
            ROUGHNESS = 1.;
            SPECULAR = .1;
            vec3 across = dFdx(VERTEX), up = dFdy(VERTEX);
            float high = skin * .10 + blotches * .16;
            vec3 r1 = cross(up, NORMAL), r2 = cross(NORMAL, across);
            float det = dot(across, r1);
            vec3 slope = sign(det) * (dFdx(high) * r1 + dFdy(high) * r2);
            NORMAL = normalize(abs(det) * NORMAL - slope);
        }
        """;

    private static readonly Lazy<Shader> BurntShader = new(() => NativeHold.Keep(new Shader { Code = Burnt }));

    /// <summary>Old plaster of one colour, blotched and streaked by damp.</summary>
    internal static ShaderMaterial Plaster(Color colour)
    {
        var look = Stone(1);
        look.SetShaderParameter("tint", colour);
        return look;
    }

    /// <param name="pale">How bright the clean stone is.</param>
    /// <param name="burnt">How much soot and rain have left on it, from 0 to 1.</param>
    internal static ShaderMaterial Stone(float pale, float burnt = 1)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = BurntShader.Value });
        look.SetShaderParameter("pale", pale);
        look.SetShaderParameter("burnt", burnt);
        return look;
    }

    /// <summary>Gives the walls of a model the look of old stone.</summary>
    /// <param name="burnt">How much soot and rain have left on it, from 0 to 1.</param>
    internal static void Burn(Node3D model, float burnt = 1)
    {
        foreach (var (surface, pale) in new[] { ("stone_pale", .55f), ("stone", .36f), ("stone_dark", .22f), ("brick", .20f) })
            ClassicFilmLight.Dress(model, surface, Stone(pale, burnt));
        // By day no window shines.
        ClassicFilmLight.Dress(model, "lamp_glow", Stone(.06f));
    }

    /// <summary>Broken stone strewn over a stretch of ground, more small pieces than large.</summary>
    /// <param name="around">Half the size of the stretch.</param>
    internal static MultiMeshInstance3D Rubble(Vector3 at, Vector2 around, int count, float largest, ulong seed)
    {
        using var chance = new RandomNumberGenerator { Seed = seed };
        var stones = NativeHold.Keep(new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            Mesh = BrokenStone(chance, Stone(.5f)),
            InstanceCount = count,
        });
        for (var number = 0; number < count; number++)
        {
            var size = largest * Mathf.Lerp(.06f, 1, MathF.Pow(chance.Randf(), 4.5f));
            var turned = Basis.FromEuler(new(chance.RandfRange(-.8f, .8f), chance.RandfRange(-3, 3), chance.RandfRange(-.8f, .8f)));
            var shape = Basis.FromScale(size * new Vector3(chance.RandfRange(.6f, 1.3f), chance.RandfRange(.3f, .7f), chance.RandfRange(.5f, 1.1f)));
            stones.SetInstanceTransform(number, new(turned * shape, new(chance.RandfRange(-around.X, around.X), size * .12f, chance.RandfRange(-around.Y, around.Y))));
        }
        return new() { Multimesh = stones, Position = at };
    }

    // A lump with flat broken faces, about as large as a box with sides of 1.
    private static ArrayMesh BrokenStone(RandomNumberGenerator chance, Material look)
    {
        using var ball = new SphereMesh { Radius = .55f, Height = 1.1f, RadialSegments = 6, Rings = 2 };
        using var round = ball.GetMeshArrays();
        var corners = round[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        // Corners that lie on each other have to stay together.
        var moved = new Dictionary<Vector3I, Vector3>();
        Vector3 Broken(Vector3 corner)
        {
            var spot = (Vector3I)(corner * 1000).Round();
            if (!moved.TryGetValue(spot, out var place))
                moved[spot] = place = corner * chance.RandfRange(.72f, 1.25f) + new Vector3(chance.RandfRange(-.1f, .1f), 0, chance.RandfRange(-.1f, .1f));
            return place;
        }
        using var faces = new SurfaceTool();
        faces.Begin(Mesh.PrimitiveType.Triangles);
        // Without smoothing every face stays flat.
        faces.SetSmoothGroup(uint.MaxValue);
        foreach (var index in round[(int)Mesh.ArrayType.Index].AsInt32Array()) faces.AddVertex(Broken(corners[index]));
        faces.GenerateNormals();
        faces.SetMaterial(look);
        return NativeHold.Keep(faces.Commit());
    }

    /// <summary>Dry grass on a stretch of ground.</summary>
    /// <param name="around">Half the size of the stretch.</param>
    internal static MultiMeshInstance3D Grass(Vector3 at, Vector2 around, int count, float tall, ulong seed)
    {
        using var chance = new RandomNumberGenerator { Seed = seed };
        var look = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = Grey(.42f), Roughness = 1, CullMode = BaseMaterial3D.CullModeEnum.Disabled });
        var blades = NativeHold.Keep(new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
            Mesh = NativeHold.Keep(new PrismMesh { Size = new(.05f, 1, .01f), Material = look }),
            InstanceCount = count,
        });
        for (var number = 0; number < count; number++)
        {
            var high = tall * chance.RandfRange(.4f, 1);
            var leans = Basis.FromEuler(new(chance.RandfRange(-.5f, .5f), chance.RandfRange(-3, 3), chance.RandfRange(-.5f, .5f)));
            var foot = new Vector3(chance.RandfRange(-around.X, around.X), high * .4f, chance.RandfRange(-around.Y, around.Y));
            blades.SetInstanceTransform(number, new(leans * Basis.FromScale(new(1, high, 1)), foot));
        }
        return new() { Multimesh = blades, Position = at };
    }

    /// <summary>Bare trodden ground.</summary>
    internal static MeshInstance3D Ground(float wide, float shade) => new()
    {
        Mesh = NativeHold.Keep(new PlaneMesh { Size = new(wide, wide), Material = Stone(shade) }),
    };

    internal static Color Grey(float shade) => new(shade, shade, shade);
}
