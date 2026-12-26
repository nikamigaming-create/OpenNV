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
        // Round heads instead of soft waves: that is what makes smoke look heavy.
        float heads(vec2 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 5; turn++) { sum += (1. - abs(grain(p) * 2. - 1.)) * share; p = mat2(vec2(1.6, 1.2), vec2(-1.2, 1.6)) * p + 5.3; share *= .5; }
            return sum;
        }
        void vertex() {
            MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
        }
        void fragment() {
            vec2 at = vec2(UV.x, 1. - UV.y) * size / min(size.x, size.y) * 3.4 + own * 13.7;
            at.y -= TIME * rises;
            vec2 bent = vec2(grain(at * .8 + TIME * .02), grain(at * .8 + 9.)) * .45;
            float mass = heads(at * .75 + bent);
            float toLight = heads(at * .75 + bent + vec2(-.10, .13));
            vec2 rim = UV * 2. - 1.;
            float body = 1. - smoothstep(.25, 1., length(rim * vec2(1., .95)));
            float there = smoothstep(.34, .72, mass * .7 + body * .62 - .16);
            ALBEDO = mix(dark, lit, clamp(.32 + (mass - toLight) * 2.6 + (mass - .5) * .7, 0., 1.));
            ALPHA = there * thick * smoothstep(0., .25, body);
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
