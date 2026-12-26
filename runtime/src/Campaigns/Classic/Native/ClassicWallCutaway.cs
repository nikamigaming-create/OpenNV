using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicWallCutaway
{
    // All walls use world projection before and during the cutaway. The view
    // opening changes fragments only, never the source collision/hex field.
    private static readonly Shader Surface = new() { Code = """
        shader_type spatial;
        render_mode diffuse_burley, cull_disabled;
        uniform sampler2D albedo_map : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform vec4 tint : source_color = vec4(1.0);
        uniform vec3 texture_scale = vec3(1.0);
        uniform float roughness_value = 0.95;
        uniform float normal_strength = 0.0;
        uniform bool source_uv = false;
        uniform bool finished = false;
        uniform sampler2D finish_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D finish_normal : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform float finish_scale = 1.0;
        uniform float finish_weight = 0.0;
        uniform float finish_relief = 1.0;
        uniform vec4 finish_tone = vec4(0.0);
        uniform bool reveal_player = false;
        uniform vec3 player_world;
        uniform vec3 camera_world;
        uniform float reveal_radius = 1.25;
        varying vec3 world_position;
        varying vec3 world_normal;
        void vertex() {
            world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
            world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
        }
        void fragment() {
            vec3 segment = camera_world - player_world;
            float along = dot(world_position - player_world, segment) / max(dot(segment, segment), 0.0001);
            float distance_to_view = length(world_position - (player_world + clamp(along, 0.0, 1.0) * segment));
            if (reveal_player && along > 0.0 && along < 0.98 && distance_to_view < reveal_radius) discard;
            vec3 n = normalize(world_normal); if (!FRONT_FACING) n = -n;
            vec3 weights = pow(abs(n), vec3(3.5)); weights /= max(dot(weights, vec3(1.0)), 0.0001);
            vec3 p = world_position * texture_scale;
            vec3 color = texture(albedo_map, p.zy).rgb * weights.x + texture(albedo_map, p.xz).rgb * weights.y + texture(albedo_map, p.xy).rgb * weights.z;
            vec4 drawn = vec4(1.0);
            if (source_uv && finished) { drawn = texture(albedo_map, UV); if (drawn.a < 0.5) discard; }
            else if (source_uv) {
                if (UV.x < 0.0 || UV.y < 0.0 || UV.x > 1.0 || UV.y > 1.0) discard;
                vec4 panel = texture(albedo_map, UV);
                if (panel.a < 0.5) discard;
                color = panel.rgb;
            }
            ALBEDO = color * tint.rgb;
            ROUGHNESS = roughness_value; if (roughness_value >= .999) SPECULAR = .05;
            if (finished) {
                // The real material carries the grain, the old picture its colours, joints, dirt and markings.
                vec3 q = world_position * finish_scale;
                vec3 grain = texture(finish_map, q.zy).rgb * weights.x + texture(finish_map, q.xz).rgb * weights.y + texture(finish_map, q.xy).rgb * weights.z;
                vec3 usual = max(textureLod(finish_map, vec2(.5), 11.).rgb, vec3(.004)); vec3 stuff = clamp(grain / usual, vec3(.12), vec3(3.2));
                // The same stuff once more, much larger: no two stretches of it have weathered alike.
                vec3 r = q * .173 + vec3(.31, .17, .43); float broad_ = dot(textureLod(finish_map, r.zx, 3.5).rgb * weights.x + textureLod(finish_map, r.zx, 3.5).rgb * weights.y + textureLod(finish_map, r.xy, 3.5).rgb * weights.z, vec3(.333)) / dot(usual, vec3(.333));
                stuff = mix(stuff, vec3(dot(stuff, vec3(.333))), .3) * clamp(mix(1., broad_, .45), .7, 1.3);
                vec3 look = tint.rgb; vec3 wide = tint.rgb; float rise = 0., run_ = 0.;
                if (source_uv) {
                    look = drawn.rgb; wide = textureLod(albedo_map, UV, 3.2).rgb; vec2 texel = 1. / vec2(textureSize(albedo_map, 0));
                    run_ = dot(texture(albedo_map, UV - vec2(texel.x, 0.)).rgb - texture(albedo_map, UV + vec2(texel.x, 0.)).rgb, vec3(1.)); rise = dot(texture(albedo_map, UV - vec2(0., texel.y)).rgb - texture(albedo_map, UV + vec2(0., texel.y)).rgb, vec3(1.));
                }
                // A palette of few colours paints brick and rust far brighter than either is under a real sun.
                float loud = max(look.r, max(look.g, look.b)); loud = smoothstep(.72, .97, (loud - min(look.r, min(look.g, look.b))) / max(loud, .004)) * .42;
                look = mix(look, vec3(dot(look, vec3(.3, .55, .15))), loud); wide = mix(wide, vec3(dot(wide, vec3(.3, .55, .15))), loud);
                // Painted-on shadow and stain give way to the stuff's own colour; cracks and joints stay.
                float deep = dot(look, vec3(.3, .55, .15)), broad = max(dot(wide, vec3(.3, .55, .15)), .004);
                vec3 own = finish_tone.rgb * clamp(mix(1., deep / broad, .8), .3, 1.5) * clamp(.72 + broad * 1.6, .72, 1.12);
                look = mix(look, own, finish_tone.a); wide = mix(wide, own, finish_tone.a);
                ALBEDO = mix(look * mix(vec3(1.), stuff, .75), wide * mix(vec3(dot(stuff, vec3(.333))), stuff, .6), finish_weight);
                vec3 fx = texture(finish_normal, q.zy).xyz * 2. - 1., fy = texture(finish_normal, q.xz).xyz * 2. - 1., fz = texture(finish_normal, q.xy).xyz * 2. - 1.;
                vec3 slope = vec3(0., fx.y, fx.x) * weights.x + vec3(fy.x, 0., fy.y) * weights.y + vec3(fz.x, fz.y, 0.) * weights.z; slope *= finish_relief;
                vec3 along_ = normalize(cross(vec3(0., 1., 0.), n) + vec3(1e-5)); slope += (vec3(0., 1., 0.) * -rise + along_ * run_) * (1. - finish_weight) * 1.5 * step(.5, 1. - abs(n.y));
                slope -= n * dot(n, slope); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(n + slope), 0.)).xyz);
                float damp = 1. - smoothstep(0., .55, world_position.y + (grain.g - usual.g) * 2.); ALBEDO *= 1. - .3 * damp * step(.5, 1. - abs(n.y)); SPECULAR = .28;
            }
            if (normal_strength > 0.0) {
                vec3 nx = texture(normal_map, p.zy).xyz * 2.0 - 1.0;
                vec3 ny = texture(normal_map, p.xz).xyz * 2.0 - 1.0;
                vec3 nz = texture(normal_map, p.xy).xyz * 2.0 - 1.0;
                // Project tangent slopes onto the actual surface. Blending
                // absolute axis normals flattened diagonal cave faces.
                vec3 slope = vec3(0., nx.y, nx.x) * weights.x +
                    vec3(ny.x, 0., ny.y) * weights.y +
                    vec3(nz.x, nz.y, 0.) * weights.z;
                slope -= n * dot(n,slope);
                vec3 mapped = normalize(n + slope*normal_strength);
                NORMAL = normalize((VIEW_MATRIX * vec4(mapped, 0.0)).xyz);
                float minerals = texture(albedo_map, vec2(p.x+.7*p.z,p.y*.26)*.79).g;
                float damp = (1.-smoothstep(.03,.18,minerals)) * (1.-smoothstep(.02,1.53,world_position.y));
                ROUGHNESS = clamp(roughness_value - .47*damp - .14*smoothstep(.12,.48,color.g),.31,.97);
                ALBEDO *= 1.-.27*damp;
            }
        }
        """ };

    internal static ShaderMaterial From(StandardMaterial3D source, float radius, bool sourceUv = false)
    {
        var result = NativeHold.Keep(new ShaderMaterial { Shader = Surface });
        if (source.AlbedoTexture is not null) result.SetShaderParameter("albedo_map", source.AlbedoTexture);
        if (source.NormalTexture is not null) result.SetShaderParameter("normal_map", source.NormalTexture);
        result.SetShaderParameter("tint", source.AlbedoColor);
        result.SetShaderParameter("texture_scale", source.Uv1Scale);
        result.SetShaderParameter("roughness_value", source.Roughness);
        result.SetShaderParameter("normal_strength", source.NormalEnabled ? source.NormalScale : 0);
        result.SetShaderParameter("reveal_radius", radius);
        result.SetShaderParameter("source_uv", sourceUv);
        return result;
    }
}
