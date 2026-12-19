using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The top and underside of a slab share the exact MAP footprint.
/// Sample the roof's alpha at full resolution even when the color mips down.</summary>
internal static class ClassicRoofSurface
{
    internal const float Thickness = .18f;

    private static readonly Shader Finish = new()
    {
        Code = """
            shader_type spatial;
            uniform sampler2D roofing : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
            uniform sampler2D lining : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
            uniform sampler2D normal_detail : filter_linear_mipmap_anisotropic, repeat_enable;
            uniform vec2 extent;
            uniform float period;
            varying vec3 at;
            varying vec2 tile;
            varying vec3 face;
            void vertex() {
                tile = .5 + VERTEX.xz / extent;
                at = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
                face = NORMAL;
            }
            void fragment() {
                // The outer row of an 80x36 isometric diamond is raster
                // padding. Only clamp this narrow band, leaving holes intact.
                vec2 uv = clamp(tile, vec2(.035), vec2(.965));
                if (textureLod(roofing, uv, 0.).a < .5) discard;
                vec3 tile_color = texture(roofing, uv, .9).rgb;
                vec2 stone_uv = abs(face.y) > .5 ? at.xz : vec2(at.x + at.z, at.y);
                vec3 stone = texture(lining, stone_uv / period).rgb;
                vec3 relief = texture(normal_detail, stone_uv / period).rgb;
                vec2 margin = (.5 - abs(tile-.5))*extent;
                float seam = 1. - smoothstep(.002,.014,min(margin.x,margin.y));
                if (face.y > .5) {
                    ALBEDO = tile_color * (.78 + clamp(stone, vec3(0.), vec3(.45)) * 2.4);
                } else {
                    float edge = abs(face.y) > .5 ? seam : 0.;
                    ALBEDO = stone * vec3(.81,.79,.74) * (1. - edge*.57);
                    AO = 1. - edge*.52;
                }
                NORMAL_MAP = relief;
                NORMAL_MAP_DEPTH = .61;
                ROUGHNESS = clamp(.85 - .16 * relief.g,.58,.93);
            }
            """
    };

    internal static BoxMesh Build(Texture2D tile, StandardMaterial3D detail, float repeat)
    {
        if (repeat <= 0 || !float.IsFinite(repeat) || detail.AlbedoTexture is null || detail.NormalTexture is null)
            throw new InvalidDataException("Roof finish requires measured color and relief inputs.");
        var size = new Vector2(Fo1HexMath.ColumnSpacingMeters * 2, 2);
        var material = new ShaderMaterial { Shader = Finish };
        material.SetShaderParameter("roofing", tile);
        material.SetShaderParameter("lining", detail.AlbedoTexture);
        material.SetShaderParameter("normal_detail", detail.NormalTexture);
        material.SetShaderParameter("extent", size);
        material.SetShaderParameter("period", repeat);
        return new BoxMesh { Size = new Vector3(size.X, Thickness, size.Y), Material = material };
    }
}
