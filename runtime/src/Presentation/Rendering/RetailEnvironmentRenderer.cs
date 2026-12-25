using Godot;

using OpenNV.Runtime.SceneGraph;


using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.Rendering;

internal static class RetailEnvironmentRenderer
{
    private const string WeatherCloudLayerGeometrySemantic = "weather-cloud-layer-geometry";
    internal const string AtmosphereShaderSource = """
        shader_type spatial;
        render_mode unshaded, blend_mix, cull_back, depth_draw_never, fog_disabled;

        uniform vec3 sky_upper_encoded;
        uniform vec3 sky_lower_encoded;
        uniform vec3 horizon_encoded;
        uniform float rgb_multiplier;

        varying vec4 source_vertex_color;

        void vertex() {
            source_vertex_color = COLOR;
            vec3 world_direction = normalize(mat3(MODEL_MATRIX) * VERTEX);
            // A sky direction is at infinity. w=1 admits the XR eye-translation
            // term and makes a normalized dome appear one metre from the eyes.
            POSITION = PROJECTION_MATRIX * vec4(mat3(VIEW_MATRIX) * world_direction, 0.0);
            POSITION.z = 0.0;
        }

        void fragment() {
            // SKY.vso weights the three live WTHR constants by the authored
            // D3DCOLOR channels in atmosphere.nif. SKY.pso then multiplies RGB
            // by Params.y and preserves the authored alpha fade.
            vec3 encoded_color =
                horizon_encoded * source_vertex_color.r +
                sky_lower_encoded * source_vertex_color.g +
                sky_upper_encoded * source_vertex_color.b;
            ALBEDO = encoded_color * rgb_multiplier;
            ALPHA = source_vertex_color.a;
        }
        """;

    internal const string CloudShaderSource = """
        shader_type spatial;
        render_mode unshaded, blend_mix, cull_back, depth_draw_never, fog_disabled;

        uniform sampler2D cloud_map : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D next_cloud_map : filter_linear_mipmap_anisotropic, repeat_enable;
        // How much there is of the old clouds and of those that take their place.
        uniform vec2 cloud_shares = vec2(1.0, 0.0);
        uniform vec3 cloud_color_encoded;
        uniform vec3 sky_lower_encoded;
        uniform vec3 sky_upper_encoded;
        uniform float rgb_multiplier;
        uniform float uv_offset_y;
        uniform float encoded_cutoff;
        uniform float transfer_linear_scale;
        uniform float transfer_offset;
        uniform float transfer_normalization;
        uniform float transfer_exponent;

        varying vec4 source_vertex_color;

        // With the captured Params.x == 0 and identical TexMap/TexMapBlend
        // bindings, SKYTEX.pso reduces to this source sample and forces
        // alpha to zero only when the sampled red channel is exactly zero.
        vec4 clouds(sampler2D map, vec2 at) {
            vec4 sampled = texture(map, at);
            if (sampled.r * sampled.r == 0.0) sampled.a = 0.0;
            return sampled;
        }

        vec3 encoded_to_linear(vec3 encoded_color) {
            vec3 linear_segment = encoded_color / transfer_linear_scale;
            vec3 power_segment = pow(
                (encoded_color + vec3(transfer_offset)) / transfer_normalization,
                vec3(transfer_exponent));
            return mix(
                power_segment,
                linear_segment,
                lessThanEqual(encoded_color, vec3(encoded_cutoff)));
        }

        void vertex() {
            source_vertex_color = COLOR;
            vec3 world_direction = normalize(mat3(MODEL_MATRIX) * VERTEX);
            POSITION = PROJECTION_MATRIX * vec4(mat3(VIEW_MATRIX) * world_direction, 0.0);
            POSITION.z = 0.0;
        }

        void fragment() {
            vec2 at = UV + vec2(0.0, uv_offset_y);
            vec4 source = clouds(cloud_map, at) * cloud_shares.x + clouds(next_cloud_map, at) * cloud_shares.y;
            source.rgb /= max(cloud_shares.x + cloud_shares.y, 0.0001);
            vec3 encoded_tint =
                cloud_color_encoded * source_vertex_color.r +
                sky_lower_encoded * source_vertex_color.g +
                sky_upper_encoded * source_vertex_color.b;
            // The captured cloud sampler has sRGB sampling disabled.  Both
            // the sampled bytes and WTHR tint constants therefore remain in
            // the retail encoded domain until the image-space chain.
            ALBEDO = source.rgb * encoded_tint * rgb_multiplier;
            ALPHA = source.a * source_vertex_color.a;
        }
        """;

    internal const string NightSkyShaderSource = """
        shader_type spatial;
        render_mode unshaded, blend_mix, cull_back, depth_draw_never, fog_disabled;

        uniform sampler2D star_map : filter_linear_mipmap_anisotropic;
        uniform vec4 stars_encoded;

        void vertex() {
            vec3 world_direction = normalize(mat3(MODEL_MATRIX) * VERTEX);
            POSITION = PROJECTION_MATRIX * vec4(mat3(VIEW_MATRIX) * world_direction, 0.0);
            POSITION.z = 0.0;
        }

        void fragment() {
            vec4 source = texture(star_map, UV);
            ALBEDO = source.rgb * stars_encoded.rgb;
            ALPHA = source.a * stars_encoded.a;
        }
        """;

    private static float SourceGeometryCullMargin(Mesh mesh)
    {
        var bounds = mesh.GetAabb();
        var margin = bounds.Size.Length();
        if (!bounds.Position.IsFinite() || !bounds.Size.IsFinite() ||
            !float.IsFinite(margin) || margin <= 0.0f)
            throw new InvalidOperationException(
                "Owned sky geometry has no finite culling extent.");
        return margin;
    }

    private static ShaderMaterial InvisibleMaterial() => NativeHold.Keep(new ShaderMaterial()
    {
        Shader = NativeHold.Keep(new Shader
        {
            Code = "shader_type spatial; render_mode unshaded; void fragment() { discard; }",
        }),
    });

    private static void ApplyTransfer(
        ShaderMaterial material,
        ColorTransferConfiguration transfer)
    {
        material.SetShaderParameter("encoded_cutoff", transfer.EncodedCutoff);
        material.SetShaderParameter("transfer_linear_scale", transfer.LinearScale);
        material.SetShaderParameter("transfer_offset", transfer.Offset);
        material.SetShaderParameter("transfer_normalization", transfer.Normalization);
        material.SetShaderParameter("transfer_exponent", transfer.Exponent);
    }

    private static Color EncodedToLinear(Color encoded, ColorTransferConfiguration transfer)
    {
        float Channel(float value) => value <= transfer.EncodedCutoff
            ? value / transfer.LinearScale
            : MathF.Pow(
                (value + transfer.Offset) / transfer.Normalization,
                transfer.Exponent);
        return new Color(Channel(encoded.R), Channel(encoded.G), Channel(encoded.B), encoded.A);
    }

    private static Vector3 Rgb(Color color) => new(color.R, color.G, color.B);

    internal readonly record struct CloudApplication(
        string SourceSha256,
        IReadOnlyList<CloudLayerApplication> Layers);

    internal readonly record struct SkyApplication(
        string AtmosphereSourceSha256,
        string CloudsSourceSha256,
        string NightSkySourceSha256,
        IReadOnlyList<CloudLayerApplication> CloudLayers);

    internal readonly record struct CloudLayerApplication(
        int WeatherLayerIndex,
        string SurfaceName,
        string? TexturePath,
        bool Visible);
}
