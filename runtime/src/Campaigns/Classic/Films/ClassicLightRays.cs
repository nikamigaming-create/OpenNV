using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// Rays of light that stream away from a spot, past everything that stands before it. Whatever is brighter than a certain
/// light in the picture is drawn out along the way from that spot. It belongs under the camera.
/// </summary>
internal sealed partial class ClassicLightRays : MeshInstance3D
{
    private const string Streaming = """
        shader_type spatial;
        render_mode unshaded, blend_add, cull_disabled, depth_test_disabled, depth_draw_never, shadows_disabled, fog_disabled;
        uniform sampler2D picture : hint_screen_texture, filter_linear, repeat_disable;
        uniform vec2 source;
        uniform float strength;
        uniform float above;
        uniform float reach;
        const int STEPS = 48;

        float spot(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

        void vertex() { POSITION = vec4(VERTEX.xy * 2., 1., 1.); }

        void fragment() {
            vec2 step_on = (source - SCREEN_UV) * reach / float(STEPS);
            vec2 at = SCREEN_UV + step_on * spot(FRAGCOORD.xy);
            vec3 light = vec3(0.);
            float share = 1.;
            for (int turn = 0; turn < STEPS; turn++) {
                vec3 here = min(textureLod(picture, at, 0.).rgb, vec3(12.));
                float bright = max(here.r, max(here.g, here.b));
                light += here * max(0., 1. - above / max(bright, .001)) * share;
                share *= .965;
                at += step_on;
            }
            ALBEDO = light / float(STEPS) * strength;
        }
        """;

    private readonly ShaderMaterial _look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Streaming }), RenderPriority = 127 });

    /// <param name="above">How bright something must be before it sends out rays.</param>
    /// <param name="reach">How long the rays are: 1 lets them begin at the very spot.</param>
    internal ClassicLightRays(float above, float reach)
    {
        Mesh = NativeHold.Keep(new QuadMesh { Size = Vector2.One, Material = _look });
        CastShadow = ShadowCastingSetting.Off;
        // It covers the picture wherever the camera looks.
        ExtraCullMargin = 16384;
        CustomAabb = new(Vector3.One * -9000, Vector3.One * 18000);
        _look.SetShaderParameter("above", above);
        _look.SetShaderParameter("reach", reach);
    }

    /// <param name="source">The spot that the light comes from.</param>
    internal void Stream(Camera3D camera, Vector3 source, float strength)
    {
        Visible = strength > 0 && !camera.IsPositionBehind(source);
        if (!Visible) return;
        _look.SetShaderParameter("source", camera.UnprojectPosition(source) / camera.GetViewport().GetVisibleRect().Size);
        _look.SetShaderParameter("strength", strength);
    }
}
