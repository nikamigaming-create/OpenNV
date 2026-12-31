using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Thin depth contours in view space. Reads one eye's depth, never the color or UI.</summary>
internal static class Illustration
{
    private static readonly Shader Contour = new() { Code = """
        shader_type spatial;
        render_mode unshaded, fog_disabled, cull_disabled, depth_test_disabled, depth_draw_never, shadows_disabled;
        uniform sampler2D depth_map : hint_depth_texture, filter_nearest, repeat_disable;
        uniform float density = .38;
        void vertex() { POSITION = vec4(VERTEX.xy,1.,1.); }

        float range_at(vec2 uv, mat4 recover) {
            float d = textureLod(depth_map,uv,0.).r;
            #if CURRENT_RENDERER == RENDERER_COMPATIBILITY
                d = d * 2. - 1.;
            #endif
            vec4 view = recover * vec4(uv*2.-1., d, 1.);
            return -view.z / max(view.w,.00001);
        }
        void fragment() {
            float center = range_at(SCREEN_UV,INV_PROJECTION_MATRIX);
            vec2 texel = 1./VIEWPORT_SIZE;
            // Second differences reject the steady depth gradient on floors
            // and smooth walls. Draw on the nearer side of each silhouette.
            vec2 l = vec2(range_at(SCREEN_UV-vec2(texel.x,0.),INV_PROJECTION_MATRIX),
                range_at(SCREEN_UV-vec2(0.,texel.y),INV_PROJECTION_MATRIX));
            vec2 r = vec2(range_at(SCREEN_UV+vec2(texel.x,0.),INV_PROJECTION_MATRIX),
                range_at(SCREEN_UV+vec2(0.,texel.y),INV_PROJECTION_MATRIX));
            vec2 curvature = ((r-center)+(l-center)) / max(center,.08);
            float edge = max(curvature.x,curvature.y) * VIEWPORT_SIZE.y;
            float sharp = smoothstep(6.,32.,edge);
            float crease = smoothstep(1.7,8.,max(abs(curvature.x),abs(curvature.y))*VIEWPORT_SIZE.y)
                * (1.-smoothstep(8.,25.,-min(curvature.x,curvature.y)*VIEWPORT_SIZE.y));
            float fade = 1.-smoothstep(11.,47.,center);
            float line = max(sharp,crease*.24) * fade;
            ALBEDO = vec3(.014,.008,.005);
            ALPHA = line * density;
        }
        """ };

    internal static MeshInstance3D AddTo(Node parent, uint layer)
    {
        var contours = new MeshInstance3D
        {
            Name = "SurfaceContours",
            Mesh = NativeHold.Keep(new QuadMesh
            {
                Size = Vector2.One * 2,
                Material = NativeHold.Keep(new ShaderMaterial { Shader = Contour, RenderPriority = 100 }),
            }),
            Layers = layer,
            Visible = OS.GetEnvironment("OPENNV_CONTOURS") != "off",
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            IgnoreOcclusionCulling = true,
            ExtraCullMargin = 2048,
        };
        parent.AddChild(contours);
        return contours;
    }
}
