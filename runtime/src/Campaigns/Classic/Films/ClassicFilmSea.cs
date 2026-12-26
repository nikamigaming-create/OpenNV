using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The open sea round a camera, out to the horizon. Its rings lie close together near the camera and far apart far away, so
/// a wave is as round at the lens as it needs to be and the horizon costs little.
/// </summary>
/// <param name="swell">How high the sea goes: 1 is a fresh breeze.</param>
internal sealed partial class ClassicFilmSea(float swell, Color deep) : MeshInstance3D
{
    private const int Rings = 260, Sectors = 288;
    private const float Nearest = .4f, Horizon = 14000;

    /// <summary>The swells that make up the sea: which way each runs, how long it is and how steep.</summary>
    private static readonly (Vector2 Way, float Length, float Steep)[] Swells =
    [
        (new(1, .22f), 61, .11f), (new(.86f, -.5f), 34, .10f), (new(.95f, .62f), 19, .10f),
        (new(.4f, 1), 11.3f, .09f), (new(1, -.9f), 6.1f, .08f), (new(-.3f, 1), 3.4f, .07f),
    ];

    private const string Water = """
        shader_type spatial;
        render_mode cull_disabled;
        uniform vec3 deep : source_color;
        uniform float swell;
        uniform float clock;
        uniform vec4 swells[6];
        uniform vec3 blaze_foot;
        uniform vec2 blaze_size = vec2(1.);
        uniform vec3 blaze_light = vec3(0.);
        varying vec3 place;
        varying float crest;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float ripples(vec2 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 4; turn++) { sum += grain(p + clock * .55) * share; p = mat2(vec2(.8, .6), vec2(-.6, .8)) * p * 2.1; share *= .55; }
            return sum;
        }
        // How much of a pillar of fire on the horizon the water throws back, where it leans this way.
        float mirrored(vec3 from, vec3 up, vec3 eye) {
            vec3 look = normalize(from - eye), back = reflect(look, up), to = blaze_foot - from;
            float away = length(to.xz);
            float aside = dot(normalize(back.xz), vec2(-to.z, to.x) / away) * away / blaze_size.x;
            float ahead = step(0., dot(back.xz, to.xz));
            float height = back.y / max(length(back.xz), .001) * away / blaze_size.y;
            float share = .02 + .98 * pow(1. - clamp(dot(-look, up), 0., 1.), 5.);
            return ahead * exp(-aside * aside) * smoothstep(-.05, .02, height) * (1. - smoothstep(.75, 1.15, height)) * share;
        }
        void vertex() {
            vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
            float away = distance(at.xz, CAMERA_POSITION_WORLD.xz);
            vec3 moved = at, slope = vec3(0., 1., 0.);
            crest = 0.;
            for (int number = 0; number < 6; number++) {
                vec2 way = normalize(swells[number].xy);
                float turn = 6.28318 / swells[number].z;
                // Waves that the rings can no longer show are left to the light.
                float height = swells[number].w / turn * swell * (1. - smoothstep(swells[number].z * 12., swells[number].z * 30., away));
                float phase = dot(way, at.xz) * turn - sqrt(9.81 * turn) * clock;
                moved += vec3(way.x * cos(phase), sin(phase), way.y * cos(phase)) * height;
                slope -= vec3(way.x * cos(phase), sin(phase), way.y * cos(phase)) * height * turn;
                crest += sin(phase) * height * turn;
            }
            place = moved;
            VERTEX = (inverse(MODEL_MATRIX) * vec4(moved, 1.)).xyz;
            NORMAL = normalize(slope);
        }
        void fragment() {
            float away = length(VERTEX);
            float fine = 1. / (1. + away * .02), reach = mix(.12, .9, fine);
            const float STEP = .09;
            vec2 at = place.xz * mix(.35, 1.5, fine);
            float here = ripples(at);
            vec2 lean = vec2(ripples(at + vec2(STEP, 0.)) - here, ripples(at + vec2(0., STEP)) - here) / STEP;
            vec3 up = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz + vec3(-lean.x, 0., -lean.y) * .22 * swell * reach);
            NORMAL = normalize((VIEW_MATRIX * vec4(up, 0.)).xyz);
            // Bubbles finer than a dot of the picture are only a tone.
            float bubbles = mix(ripples(place.xz * 5.3), .5, clamp(length(fwidth(place.xz)) * 5.3 * 1.6, 0., 1.));
            float foam = smoothstep(.24, .62, crest * swell + (ripples(place.xz * .9) - .5) * .36) * smoothstep(.34, .80, bubbles) * .7;
            foam *= 1. - smoothstep(150., 900., away);
            ALBEDO = mix(deep * .25, vec3(.62, .68, .7), foam);
            // Light finds its way through the thin top of a wave.
            EMISSION = (deep * (.09 + .34 * max(crest, 0.)) + blaze_light * mirrored(place, up, CAMERA_POSITION_WORLD)) * (1. - foam);
            ROUGHNESS = mix(mix(.22, .07, fine), .8, foam);
            SPECULAR = .7;
        }
        """;

    private ShaderMaterial _water = null!;

    public override void _Ready()
    {
        _water = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Water }) });
        _water.SetShaderParameter("deep", deep);
        _water.SetShaderParameter("swell", swell);
        _water.SetShaderParameter("swells", Swells.Select(row => new Vector4(row.Way.X, row.Way.Y, row.Length, row.Steep)).ToArray());
        Mesh = NativeHold.Keep(Disc());
        MaterialOverride = _water;
        CastShadow = ShadowCastingSetting.Off;
        CustomAabb = new(new(-Horizon, -40, -Horizon), new(2 * Horizon, 80, 2 * Horizon));
    }

    /// <summary>The sea of this moment, laid out round whoever looks at it.</summary>
    internal void Show(float seconds, Vector3 eye)
    {
        Position = new(eye.X, 0, eye.Z);
        _water.SetShaderParameter("clock", seconds);
    }

    /// <summary>A pillar of fire that stands on the water far away and is thrown back by it.</summary>
    internal void Mirror(Vector3 foot, float wide, float tall, Color fire, float power)
    {
        var light = fire.SrgbToLinear();
        _water.SetShaderParameter("blaze_foot", foot);
        _water.SetShaderParameter("blaze_size", new Vector2(wide, tall));
        _water.SetShaderParameter("blaze_light", new Vector3(light.R, light.G, light.B) * power);
    }

    /// <summary>How high the water stands at a place, for what floats on it.</summary>
    internal float Height(Vector2 at, float seconds)
    {
        var height = 0f;
        foreach (var (way, length, steep) in Swells)
        {
            var turn = MathF.Tau / length;
            height += MathF.Sin(way.Normalized().Dot(at) * turn - MathF.Sqrt(9.81f * turn) * seconds) * steep / turn * swell;
        }
        return height;
    }

    private static ArrayMesh Disc()
    {
        var points = new Vector3[Rings * Sectors];
        var corners = new int[(Rings - 1) * Sectors * 6];
        var growth = MathF.Pow(Horizon / Nearest, 1f / (Rings - 1));
        for (var ring = 0; ring < Rings; ring++)
            for (var sector = 0; sector < Sectors; sector++)
            {
                // The innermost ring is drawn together, so that no hole stays under the camera.
                var radius = ring == 0 ? 0 : Nearest * MathF.Pow(growth, ring);
                var (sin, cos) = MathF.SinCos(MathF.Tau * sector / Sectors);
                points[ring * Sectors + sector] = new(cos * radius, 0, sin * radius);
            }
        var next = 0;
        for (var ring = 0; ring < Rings - 1; ring++)
            for (var sector = 0; sector < Sectors; sector++)
            {
                var (near, beside) = (ring * Sectors + sector, ring * Sectors + (sector + 1) % Sectors);
                foreach (var corner in new[] { near, beside, near + Sectors, beside, beside + Sectors, near + Sectors }) corners[next++] = corner;
            }
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points;
        arrays[(int)Mesh.ArrayType.Normal] = Enumerable.Repeat(Vector3.Up, points.Length).ToArray();
        arrays[(int)Mesh.ArrayType.Index] = corners;
        var disc = new ArrayMesh();
        disc.AddTriangles(arrays);
        return disc;
    }
}
