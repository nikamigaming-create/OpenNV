using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The cloud of an atomic bomb as old photographs show it: solid and white, a heap of balls of many sizes that swell out of each
/// other on a thick stem. Its parts are measured in the radius of the cap. It always faces the camera.
/// </summary>
internal sealed partial class ClassicBlastCloud : MeshInstance3D
{
    private const int Large = 34, Small = 40, Trunk = 22, Balls = Large + Small + Trunk;
    private const float HalfWide = 1.25f, Below = .2f, High = 2.5f;

    private const string Heap = """
        shader_type spatial;
        render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
        uniform vec4 balls[96];
        uniform float age;
        uniform float bright;
        uniform float folds;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float soft(vec2 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 5; turn++) { sum += grain(p) * share; p = mat2(vec2(1.6, 1.2), vec2(-1.2, 1.6)) * p + 5.3; share *= .5; }
            return sum - .47;
        }
        void vertex() {
            MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
        }
        void fragment() {
            vec2 flat_ = vec2((UV.x * 2. - 1.) * 1.25, 2.3 - UV.y * 2.5);
            // No ball is round: a slow noise bends them all, and a fine one frays their edges.
            vec2 slow = flat_ * 2.6 + vec2(age * .25, -age), fine = flat_ * 11. - vec2(0., age);
            float skin = soft(fine);
            vec2 at = flat_ + vec2(soft(slow), soft(slow + vec2(7., 3.))) * .24 + vec2(skin, soft(fine + vec2(9., 4.))) * .10;
            float inside = -9., weight = .0001;
            vec3 faces = vec3(0., 0., .0001);
            for (int number = 0; number < 96; number++) {
                vec4 ball = balls[number];
                vec2 off = (at - ball.xy) / ball.w;
                float out_ = dot(off, off);
                inside = max(inside, 1. - out_);
                if (out_ < 1.) {
                    float bulge = sqrt(1. - out_);
                    // Steam has no seams: near balls count for more than far ones, but none ends at a line.
                    float counts = (1. - out_) * exp((ball.z + ball.w * bulge) * folds);
                    faces += vec3(off, bulge) * counts;
                    weight += counts;
                }
            }
            faces = normalize(faces / weight + vec3(soft(fine * .6 + 3.), soft(fine * .6 + 11.), 0.) * .9);
            float lit = clamp(dot(faces, vec3(-.45, .72, .53)) * .5 + .5, 0., 1.);
            float whole = clamp(.62 + .5 * (-.4 * flat_.x + .7 * (flat_.y - 1.1)), 0., 1.);
            float crease = .80 + .20 * smoothstep(0., .6, faces.z);
            ALBEDO = vec3(bright * max((.12 + .88 * pow(lit, 1.3)) * (.35 + .8 * whole) * crease + skin * .55, 0.));
            ALPHA = smoothstep(0., .42, inside + skin * .8);
        }
        """;

    private readonly ShaderMaterial _look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Heap }) });

    /// <param name="cap">The radius of the cap.</param>
    /// <param name="stem">How high above the ground the cap begins, in radii of the cap.</param>
    /// <param name="bright">How bright the side is that the light meets.</param>
    /// <param name="trunk">How thick the stem is in its middle.</param>
    /// <param name="folds">How sharply one ball stands out from the next.</param>
    internal ClassicBlastCloud(float cap, float stem, float bright, ulong seed, float trunk = .15f, float folds = 14)
    {
        Mesh = NativeHold.Keep(new QuadMesh
        {
            Size = new Vector2(HalfWide * 2, High) * cap,
            CenterOffset = new(0, (High / 2 - Below) * cap, 0),
            Material = _look,
        });
        CastShadow = ShadowCastingSetting.Off;
        ExtraCullMargin = cap;
        _look.SetShaderParameter("balls", Heaped(stem, trunk, seed));
        _look.SetShaderParameter("folds", folds);
        _look.SetShaderParameter("bright", bright);
    }

    internal void Show(float age) => _look.SetShaderParameter("age", age);

    // Each ball is its middle and its radius. The large ones make the cap, the small ones sit in its skin.
    private static Vector4[] Heaped(float stem, float trunk, ulong seed)
    {
        using var chance = new RandomNumberGenerator { Seed = seed };
        var balls = new Vector4[Balls];
        for (var number = 0; number < Large + Small; number++)
        {
            var large = number < Large;
            var radius = large ? Mathf.Lerp(.32f, .16f, number / (float)Large) : Mathf.Lerp(.155f, .08f, (number - Large) / (float)Small);
            var up = MathF.Pow(chance.Randf(), .9f);
            var around = Mathf.Sqrt(1 - up * up);
            // Three of four lie on the side one sees.
            var turn = chance.Randf() * Mathf.Pi * (number % 4 == 0 ? -1 : 1);
            var sits = 1 - radius * (large ? .75f : .35f);
            balls[number] = new(Mathf.Cos(turn) * around * sits, stem + up * .86f * sits, Mathf.Sin(turn) * around * .8f * sits, radius);
        }
        for (var number = 0; number < Trunk; number++)
        {
            var up = number / (Trunk - 1f);
            balls[Large + Small + number] = new(chance.RandfRange(-.5f, .5f) * trunk, up * (stem + .05f), chance.Randf() * .12f, trunk + .24f * Math.Abs(up - .5f));
        }
        return balls;
    }
}
