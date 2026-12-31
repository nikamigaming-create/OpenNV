using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// A ball of burning fuel, walked through step by step for every dot: white within, orange where it rolls over itself, and
/// black smoke once it has burnt out. It stands behind and in front of things as a real one would.
/// </summary>
/// <param name="reach">How far it comes from its middle, in metres.</param>
/// <param name="burns">After how many seconds only smoke is left.</param>
internal sealed partial class ClassicBlastFire(float reach, float burns, float own) : MeshInstance3D
{
    private const string Burning = """
        shader_type spatial;
        render_mode unshaded, cull_front, depth_draw_never, depth_test_disabled, shadows_disabled, fog_disabled;
        uniform sampler2D before : hint_depth_texture, filter_nearest;
        uniform float age;
        uniform float burnt;
        uniform float own;
        uniform float reach;
        varying vec3 place;
        varying vec3 eye;
        float spot(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
        float grain(vec3 p) {
            vec3 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(mix(spot(c), spot(c + vec3(1, 0, 0)), f.x), mix(spot(c + vec3(0, 1, 0)), spot(c + vec3(1, 1, 0)), f.x), f.y),
                       mix(mix(spot(c + vec3(0, 0, 1)), spot(c + vec3(1, 0, 1)), f.x), mix(spot(c + vec3(0, 1, 1)), spot(c + vec3(1, 1, 1)), f.x), f.y), f.z);
        }
        float billows(vec3 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 4; turn++) { sum += abs(grain(p) * 2. - 1.) * share; p = p * 2.07 + 3.1; share *= .5; }
            return sum;
        }
        // Several balls burst out of one another. Below 0 is inside.
        float shape(vec3 p) {
            float grown = 1. - exp(-age * 5.5);
            float body = 9.;
            for (int ball = 0; ball < 5; ball++) {
                vec3 way = vec3(spot(vec3(float(ball), own, 1.)), spot(vec3(float(ball), own, 2.)), spot(vec3(float(ball), own, 3.))) - .5;
                float size = mix(.22, .42, spot(vec3(float(ball), own, 4.)));
                body = min(body, length(p - way * vec3(.95, .8, .95) * grown) - size * grown);
            }
            vec3 rolled = p * 3.3 + vec3(own, own - age * .55, 0.);
            // Burnt out, it is torn open from its edges inward.
            float torn = smoothstep(.75, 2.8, burnt);
            return body + (billows(rolled) - .27) * (.46 + .75 * torn) * grown + .12 * torn;
        }
        vec3 flame(float heat) {
            vec3 colour = mix(vec3(.10, .008, .0), vec3(.95, .17, .012), smoothstep(.08, .45, heat));
            colour = mix(colour, vec3(1.9, .92, .08), smoothstep(.42, .80, heat));
            return mix(colour, vec3(3.4, 2.5, .75), smoothstep(.80, 1.10, heat));
        }
        void vertex() {
            place = VERTEX;
            eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.)).xyz;
        }
        void fragment() {
            vec3 way = normalize(place - eye);
            vec3 low = (vec3(-1.) - eye) / way, high = (vec3(1.) - eye) / way;
            vec3 first = min(low, high), last = max(low, high);
            float from = max(max(first.x, first.y), max(first.z, 0.)), to = min(last.x, min(last.y, last.z));
            // It ends where something solid stands.
            vec4 solid = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2. - 1., texture(before, SCREEN_UV).r, 1.);
            to = min(to, length(solid.xyz / solid.w) / reach);
            const int STEPS = 56;
            float stride = max(to - from, 0.) / float(STEPS);
            float at = from + stride * fract(sin(dot(FRAGCOORD.xy, vec2(12.99, 78.23)) + TIME) * 43758.5);
            vec3 colour = vec3(0.);
            float clear = 1.;
            for (int step_ = 0; step_ < STEPS && clear > .02; step_++) {
                vec3 p = eye + way * at;
                float body = shape(p);
                if (body < 0.) {
                    float thin = mix(1., .30, min(burnt, 1.)) * smoothstep(3., 1.2, burnt);
                    float kept = exp(-min(-body * 30., 3.) * stride * 11. * thin);
                    float inner = clamp(-body * 4.2, 0., 1.);
                    float heat = (inner * .95 + .42) * (1.12 - burnt) - .46 * grain(p * 4. + own + age);
                    vec3 smoke = vec3(.030, .024, .017) + vec3(.10, .03, .006) * max(0., 1. - burnt) * inner;
                    // Something still burns where it came from, and lights it from below.
                    smoke += vec3(.20, .070, .014) * clamp(.35 - p.y * 1.3, 0., 1.) * smoothstep(2.2, .8, burnt) * grain(p * 4. + own);
                    colour += clear * (1. - kept) * (flame(max(heat, 0.)) * smoothstep(.05, .22, heat) + smoke);
                    clear *= kept;
                }
                at += stride;
            }
            ALBEDO = clear < .999 ? colour / (1. - clear) : vec3(0.);
            ALPHA = 1. - clear;
        }
        """;

    private static readonly Lazy<Shader> Shared = new(() => NativeHold.Keep(new Shader { Code = Burning }));
    // Its smoke hangs in the air for so many times as long as it burned.
    private const float Drifts = 3;
    private Vector3 _from;
    private readonly ShaderMaterial _look = NativeHold.Keep(new ShaderMaterial { Shader = Shared.Value });

    public override void _Ready()
    {
        Mesh = NativeHold.Keep(new BoxMesh { Size = new(2, 2, 2) });
        MaterialOverride = _look;
        CastShadow = ShadowCastingSetting.Off;
        (_from, Scale) = (Position, Vector3.One * reach);
        _look.SetShaderParameter("reach", reach);
        _look.SetShaderParameter("own", own);
        Show(0);
    }

    /// <summary>The ball so many seconds after it was lit.</summary>
    internal void Show(float since)
    {
        Visible = since > 0 && since < burns * Drifts;
        Position = _from + new Vector3(.05f, .15f, 0) * (reach * since / burns);
        _look.SetShaderParameter("age", since);
        _look.SetShaderParameter("burnt", since / burns);
    }
}
