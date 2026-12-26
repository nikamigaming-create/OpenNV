using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// A great mass of smoke, seen from afar: one sheet that turns to whoever looks at it, on which clouds roll and rise. It is
/// the same at the same moment, however the film came there.
/// </summary>
internal static class ClassicSmokeBank
{
    private const string Rolling = """
        shader_type spatial;
        render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
        uniform vec2 size;
        uniform vec3 dark : source_color;
        uniform vec3 lit : source_color;
        uniform float thick;
        uniform float own;
        uniform float rises;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float soft(vec2 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 5; turn++) { sum += grain(p) * share; p = mat2(vec2(1.6, 1.2), vec2(-1.2, 1.6)) * p + 5.3; share *= .5; }
            return sum;
        }
        // One round head in every square: 1 in its middle, 0 where it meets the next.
        float puff(vec2 p) {
            vec2 c = floor(p);
            float best = 1.;
            for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) {
                vec2 square = c + vec2(float(x), float(y));
                vec2 off = square + .15 + .7 * vec2(spot(square + vec2(3.7, 9.1)), spot(square + vec2(21.3, 5.9))) - p;
                best = min(best, dot(off, off));
            }
            return 1. - best;
        }
        // Round heads instead of waves: that is what makes smoke look heavy.
        float heads(vec2 p) { return .55 * puff(p + vec2(7.1, 0.)) + .28 * puff(p * 2.3 + vec2(16.3, 0.)) + .17 * puff(p * 5.1 + vec2(36.2, 0.)); }
        void vertex() {
            MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
        }
        void fragment() {
            vec2 at = vec2(UV.x, 1. - UV.y) * size / min(size.x, size.y) * 2.2 + own * 13.7;
            at.y -= TIME * rises;
            at += (vec2(soft(at * .9 + TIME * .02), soft(at * .9 + vec2(9., 4.))) - .5) * 1.1;
            float mass = heads(at), toLight = heads(at + vec2(-.07, .10)), veil = soft(at * .7 + vec2(3., 0.));
            vec2 rim = UV * 2. - 1.;
            // Its outline is torn by the smoke itself, or every bank would be an oval.
            rim += (vec2(soft(at * .55 + 5.), soft(at * .55 + vec2(1., 8.))) - .5) * 1.5;
            float body = 1. - smoothstep(.1, 1., length(rim));
            vec2 sheet = smoothstep(vec2(0.), vec2(.16), UV) * smoothstep(vec2(1.), vec2(.84), UV);
            float there = smoothstep(.42, .86, mass * .30 + veil * .45 + body * .62 - .12);
            ALBEDO = mix(dark, lit, clamp(.42 + (mass - toLight) * 1.5 + (veil - .5) * 1.1, 0., 1.));
            ALPHA = there * thick * smoothstep(0., .45, body) * sheet.x * sheet.y;
        }
        """;

    private static readonly Lazy<Shader> Smoke = new(() => NativeHold.Keep(new Shader { Code = Rolling }));

    /// <param name="dark">The grey of its folds, and <paramref name="lit"/> that of the sides which the light meets.</param>
    /// <param name="thick">How much it hides, from 0 to 1.</param>
    /// <param name="rises">How fast it rolls upward, in its own heights.</param>
    internal static MeshInstance3D Over(Vector3 at, Vector2 size, float dark, float lit, float thick, float own, float rises = .05f)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = Smoke.Value });
        look.SetShaderParameter("size", size);
        look.SetShaderParameter("dark", ClassicGreyDay.Grey(dark));
        look.SetShaderParameter("lit", ClassicGreyDay.Grey(lit));
        look.SetShaderParameter("thick", thick);
        look.SetShaderParameter("own", own);
        look.SetShaderParameter("rises", rises);
        return new()
        {
            Mesh = NativeHold.Keep(new QuadMesh { Size = size, Material = look }),
            Position = at,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            ExtraCullMargin = size.X,
        };
    }
}
