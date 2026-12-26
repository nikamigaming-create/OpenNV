using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The cloud of an atomic bomb, seen from far away. It is walked through step by step for every dot: a cap that rolls over
/// itself on a torn stem, a skirt of spray round its foot, dark outside and burning within.
/// </summary>
/// <param name="tall">How high it stands when it has grown.</param>
internal sealed partial class ClassicBombCloud(float tall) : MeshInstance3D
{
    private const string Smoke = """
        shader_type spatial;
        render_mode unshaded, cull_front, depth_draw_never, shadows_disabled, fog_disabled;
        uniform float grown;
        uniform float heat;
        uniform float age;
        uniform vec3 fire : source_color;
        uniform vec3 ash : source_color;
        uniform vec3 sky : source_color;
        varying vec3 place;
        varying vec3 eye;
        float spot(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
        float grain(vec3 p) {
            vec3 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(mix(spot(c), spot(c + vec3(1, 0, 0)), f.x), mix(spot(c + vec3(0, 1, 0)), spot(c + vec3(1, 1, 0)), f.x), f.y),
                       mix(mix(spot(c + vec3(0, 0, 1)), spot(c + vec3(1, 0, 1)), f.x), mix(spot(c + vec3(0, 1, 1)), spot(c + vec3(1, 1, 1)), f.x), f.y), f.z);
        }
        float billows(vec3 p, int fine) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < fine; turn++) { sum += abs(grain(p) * 2. - 1.) * share; p = p * 2.07 + 3.1; share *= .5; }
            return sum;
        }
        // The box runs from -1 to 1 sideways and from 0 to 2 upward. Below 0 the cloud is inside, above 0 outside.
        float shape(vec3 p, int fine, out float inner) {
            float top = mix(.28, 1.42, grown), wide = mix(.16, .56, grown), thick = mix(.15, .30, grown);
            float out_ = length(p.xz);
            vec2 ring = vec2(out_ - wide * .52, p.y - top);
            float cap = min(length(ring * vec2(1., 1.12)) - thick, length(vec3(p.x, (p.y - top - thick * .25) * 1.5, p.z)) - wide * .72);
            float waist = mix(.09, .13, grown) * (1. + 1.1 * pow(abs(p.y / max(top, .01) - .45) * 1.5, 2.));
            float stem = max(out_ - waist, p.y - top);
            float skirt = length(vec2(max(out_ - mix(.12, .42, grown), 0.), p.y * 2.6)) - .10;
            float joined = clamp(.5 + (stem - cap) * 4., 0., 1.);
            float body = min(mix(stem, cap, joined) - .12 * joined * (1. - joined), skirt);
            inner = max(waist * .9 - out_, 0.) / waist;
            // The cap rolls: what is outside sinks, what is inside rises. The rolling dies down, and toward the stem it turns into plain rising.
            float roll = 2.1 * (1. - exp(-age / 13.)) * smoothstep(top - thick * 2.2, top - thick * .4, p.y);
            vec2 rolled = mat2(vec2(cos(roll), sin(roll)), vec2(-sin(roll), cos(roll))) * ring - ring;
            vec2 outward = p.xz / max(out_, .001);
            vec3 lumps = vec3(p.x + outward.x * rolled.x, p.y * .9 + rolled.y - age * .03, p.z + outward.y * rolled.x) * mix(7.5, 4.2, grown);
            return body - (billows(lumps, fine) - .36) * mix(.13, .25, grown);
        }
        void vertex() {
            place = VERTEX + vec3(0., 1., 0.);
            eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.)).xyz + vec3(0., 1., 0.);
        }
        void fragment() {
            vec3 way = normalize(place - eye);
            vec3 low = (vec3(-1., 0., -1.) - eye) / way, high = (vec3(1., 2., 1.) - eye) / way;
            vec3 first = min(low, high), last = max(low, high);
            float from = max(max(first.x, first.y), max(first.z, 0.)), to = min(last.x, min(last.y, last.z));
            const int STEPS = 72;
            float stride = max(to - from, 0.) / float(STEPS);
            float at = from + stride * fract(sin(dot(FRAGCOORD.xy, vec2(12.99, 78.23))) * 43758.5);
            vec3 colour = vec3(0.);
            float clear = 1.;
            for (int step_ = 0; step_ < STEPS && clear > .02; step_++) {
                vec3 p = eye + way * at;
                float inner, unused;
                float body = shape(p, 6, inner);
                if (body < 0.) {
                    float dense = min(-body * 60., 6.) * stride * 9.;
                    float kept = exp(-dense);
                    // The fire burns in the stem. What is turned toward it is lit, and so is what lies open to the sky.
                    vec3 burns = vec3(0., clamp(p.y, 0., mix(.2, .95, grown)), 0.);
                    vec3 toward = burns - p;
                    float far_ = length(toward);
                    float open = clamp(.5 + (shape(p + toward / max(far_, .01) * .05, 3, unused) - body) * 9., 0., 1.);
                    float above = clamp(.5 + (shape(p + vec3(-.02, .045, 0.), 3, unused) - body) * 9., 0., 1.);
                    float reach = exp(-far_ * 5.5);
                    vec3 burning = mix(fire * fire, fire, reach) * heat;
                    colour += clear * (1. - kept) * (ash * .12 + sky * above * above * .30 + burning * (open * open * reach * .8 + inner * inner * 1.2));
                    clear *= kept;
                }
                at += stride;
            }
            ALBEDO = clear < .999 ? colour / (1. - clear) : vec3(0.);
            ALPHA = 1. - clear;
        }
        """;

    private readonly ShaderMaterial _smoke = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Smoke }) });

    public override void _Ready()
    {
        Mesh = NativeHold.Keep(new BoxMesh { Size = new(2, 2, 2) });
        MaterialOverride = _smoke;
        CastShadow = ShadowCastingSetting.Off;
        Scale = Vector3.One * tall / 2;
        Position += Vector3.Up * tall / 2;
        _smoke.SetShaderParameter("fire", new Color("ffc489"));
        _smoke.SetShaderParameter("ash", new Color("1a1c26"));
        _smoke.SetShaderParameter("sky", new Color("3a4c86"));
    }

    /// <summary>The cloud so many seconds after the flash. It shoots up, slows down and goes on swelling for a long time.</summary>
    internal void Show(float since)
    {
        Visible = since > 0;
        _smoke.SetShaderParameter("age", since);
        _smoke.SetShaderParameter("grown", 1 - MathF.Exp(-Math.Max(since, 0) / 19));
        _smoke.SetShaderParameter("heat", 1.6f + 6 * MathF.Exp(-Math.Max(since, 0) / 3));
    }
}
