using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

// Four source shader variants share this dynamic implementation.
internal static class RuntimeNativeGrassShader
{
    internal const string Code = $$"""
        shader_type spatial;
        render_mode depth_draw_opaque, cull_disabled, ambient_light_disabled, specular_disabled, skip_vertex_transform;
        // Native grass diffuse stage clamps both axes. Authored cards extend
        // outside the atlas; wrapping samples unrelated opaque atlas fragments.
        uniform sampler2D source_diffuse : filter_linear_mipmap, repeat_disable;
        uniform float source_alpha_cutoff;
        uniform float source_units;
        uniform bool source_fit_slope;
        uniform bool source_uniform_scale;
        uniform bool source_vertex_lighting;
        uniform vec4 source_wind; // direction.xy, magnitude, authoritative GameHour phase
        uniform vec3 source_ambient;
        uniform vec3 source_diffuse_direction;
        uniform vec3 source_diffuse_color;
        uniform float source_directional_scale;
        uniform vec3 source_fog_color;
        uniform vec3 source_fog; // far, far-near, power
        uniform vec2 source_clip; // native near/far, source game units
        uniform vec2 opennv_grass_reach; // in metres: up to where all of it stands, and where the last of it ends
        instance uniform float opennv_grass_grown = 0.0;
        instance uniform float opennv_grass_count = 1.0;
        varying vec3 grass_sky;
        varying vec3 grass_sun;
        {{NativeRayProgram.Reading}}
        varying float grass_fog;
        varying vec3 grass_spot;
        {{NativeLeafGaps.ShaderSource}}

        vec3 to_scene(vec3 source) { return vec3(source.x, source.z, -source.y) * source_units; }
        // Fewer and fewer tufts stand farther away. Each sinks slowly when its turn comes, and those that stay grow to make up for some of them.
        float grass_height(float away, float turn) {
            float share = away <= opennv_grass_reach.x ? 1.0 : pow(opennv_grass_reach.x / away, 1.5);
            float stands = away <= opennv_grass_reach.x ? 1.0 : smoothstep(0.0, 0.25, 1.0 - turn / share);
            return stands * sqrt(max(1.0, away / opennv_grass_reach.x)) * (1.0 - smoothstep(0.8, 1.0, away / opennv_grass_reach.y));
        }
        vec4 source_clip_position(vec3 source, mat4 view_matrix, mat4 projection_matrix) {
            vec4 view = view_matrix * vec4(to_scene(source), 1.0);
            vec4 projected = projection_matrix * view;
            float depth = projected.w / source_units;
            float z = source_clip.y / (source_clip.y - source_clip.x) * depth
                - source_clip.y * source_clip.x / (source_clip.y - source_clip.x);
            return vec4(projected.xy / source_units, z, depth);
        }
        void vertex() {
            vec4 packed = INSTANCE_CUSTOM;
            vec3 normal = fract(packed.xyz) * 2.0 - 1.0;
            vec3 point = VERTEX;
            vec3 lighting_normal = source_vertex_lighting ? NORMAL : normal;
            vec3 scale_mask = source_uniform_scale ? vec3(1.0) : vec3(0.0, 0.0, 1.0);
            point *= vec3(1.0) + 0.01 * packed.w * scale_mask;
            point *= opennv_grass_grown * grass_height(distance(to_scene(packed.xyz), INV_VIEW_MATRIX[3].xyz), (float(INSTANCE_ID) + 0.5) / opennv_grass_count);
            if (source_fit_slope) {
                vec3 tangent = abs(normal.y) >= abs(normal.x) && abs(normal.z) >= abs(normal.x)
                    ? vec3(0.0, -normal.z, normal.y) : vec3(-normal.z, 0.0, normal.x);
                tangent = normalize(tangent);
                vec3 across = cross(tangent, normal);
                point = across * point.x + tangent * point.y + normal * point.z;
                if (source_vertex_lighting)
                    lighting_normal = across * NORMAL.x + tangent * NORMAL.y + normal * NORMAL.z;
            }
            grass_spot = to_scene(point + packed.xyz);
            float angle = fract(((packed.x + packed.y) * 0.0078125 + source_wind.w)
                * 0.159154937 + 0.5) * 6.28318548 - 3.14159274;
            point.xy += sin(angle) * source_wind.z * COLOR.a * COLOR.a * source_wind.xy;
            point += packed.xyz;
            float shade = fract(packed.w) * 0.75 + 0.25;
            // The foot of a tuft stands on the ground, and the ground knows whether the sun is seen from there.
            vec4 foot = VIEW_MATRIX * vec4(to_scene(packed.xyz), 1.0); vec4 foot_clip = PROJECTION_MATRIX * foot;
            float sun = foot_clip.w <= 0.0 || !owned_ray_known(INV_VIEW_MATRIX[3].xyz) ? 1.0 : mix(1.0 - opennv_ray_steps.z, 1.0, owned_sun_and_sky(
                (foot_clip.xy / foot_clip.w * 0.5 + 0.5) * VIEWPORT_SIZE, -foot.z, 0.3 - foot.z * 0.02, vec2(0.6), PROJECTION_MATRIX).x);
            grass_sky = shade * source_ambient;
            grass_sun = shade * COLOR.rgb * source_diffuse_color
                * clamp(dot(source_diffuse_direction, lighting_normal), 0.0, 1.0) * source_directional_scale * sun;
            grass_fog = pow(1.0 - clamp((source_fog.x - length(source_clip_position(point, VIEW_MATRIX, PROJECTION_MATRIX).xyz))
                / source_fog.y, 0.0, 1.0), source_fog.z);
            VERTEX = (VIEW_MATRIX * vec4(to_scene(point), 1.0)).xyz;
            NORMAL = normalize(mat3(VIEW_MATRIX) * to_scene(normal));
        }
        void fragment() {
            vec4 texel = texture(source_diffuse, UV);
            if (texel.a <= leaf_least(source_alpha_cutoff, textureQueryLod(source_diffuse, UV).x, textureSize(source_diffuse, 0), grass_spot, false)) discard;
            ALBEDO = texel.rgb;
            EMISSION = texel.rgb * grass_sky;
            FOG = vec4(source_fog_color, grass_fog);
        }
        void light() {
            // How much sun a tuft gets was worked out for all of it. Only what moves, or a card without rays, asks the shadow maps as well.
            if (LIGHT_IS_DIRECTIONAL) DIFFUSE_LIGHT += grass_sun * ATTENUATION;
        }
        """;
}
