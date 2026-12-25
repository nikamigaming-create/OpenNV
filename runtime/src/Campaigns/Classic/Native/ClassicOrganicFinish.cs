using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Finish for untextured sculpted materials. Keep hand-authored pigments in local coordinates.</summary>
internal static class ClassicOrganicFinish
{
    private static readonly Shader Weathering = new() { Code = """
        shader_type spatial;
        render_mode diffuse_burley, specular_schlick_ggx;
        uniform sampler2D field : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform vec4 pigment : source_color;
        uniform float rough;
        uniform float metal;
        uniform vec3 scale;
        uniform float relief;
        uniform float stain;
        varying vec3 local;
        varying vec3 face;
        varying mat3 normals;
        void vertex() {
            local = VERTEX;
            face = NORMAL;
            normals = mat3(MODELVIEW_MATRIX);
        }

        void fragment() {
            vec3 n = normalize(face);
            vec3 w = pow(abs(n), vec3(4.));
            w /= max(.00001, dot(w,vec3(1.)));
            vec3 p = local * scale;
            // A second, much broader rock stain gathers across the whole
            // assembly. Fine paint and bump follow the material's grain.
            vec4 x = texture(field, p.zy);
            vec4 y = texture(field, p.xz);
            vec4 z = texture(field, p.xy);
            vec4 dirt = x*w.x + y*w.y + z*w.z;
            float broad = texture(field, local.xy*.96 + local.z*vec2(.73,.51)).r;
            float weather = clamp(dirt.r*.53 + broad*.47 + (dirt.a-.5)*.49, 0., 1.);
            float pore = smoothstep(.59,.83, dirt.a)*smoothstep(.21,.7, dirt.r);
            float crust = smoothstep(.24,.85, weather);
            vec3 albedo = pigment.rgb * mix(.57,1.31,crust) * (1.-.48*pore);
            vec3 earth = albedo * vec3(.68,.51,.39);
            ALBEDO = mix(albedo, earth, stain*(1.-crust));
            AO = clamp(.79+.28*crust-.18*pore,.55,1.);
            ROUGHNESS = clamp(rough+.24*(.57-dirt.r)+pore*.15,.25,.98);
            METALLIC = metal;
            SPECULAR = mix(.24,.48,metal);
            vec3 bump = vec3(y.g*w.y + z.g*w.z, x.b*w.x + z.b*w.z, x.g*w.x + y.b*w.y) - (1.-w)*.5;
            NORMAL = normalize(normals*(n+relief*(bump-n*dot(n,bump))));
        }
        """ };

    internal static ShaderMaterial? Bind(StandardMaterial3D source)
    {
        if (source.AlbedoTexture is not null || source.NormalEnabled || source.EmissionEnabled ||
            source.VertexColorUseAsAlbedo || source.Transparency != BaseMaterial3D.TransparencyEnum.Disabled) return null;
        var kind = source.ResourceName switch
        {
            "Sun cracked bone" or "Worn ivory" or "Deep bone" or "Fossil brown" or "Weathered bone" or "Aged porous bone" => 1,
            "Split heartwood" or "Ash grain" or "Dry dark timber" => 2,
            "Dry hemp" or "Oxhide" or "Raven flight" or "Burnt ochre" or "Frayed hide binding" => 3,
            "River stone" => 4,
            _ => 0,
        };
        if (kind == 0) return null;
        var finish = NativeHold.Keep(new ShaderMaterial { Shader = Weathering, ResourceName = source.ResourceName });
        finish.SetShaderParameter("pigment", source.AlbedoColor);
        finish.SetShaderParameter("rough", source.Roughness);
        finish.SetShaderParameter("metal", source.Metallic);
        finish.SetShaderParameter("scale", kind switch
        {
            2 => new Vector3(13f, 1.43f, 12.3f),
            3 => new Vector3(12.6f, 10.4f, 11.2f),
            _ => new Vector3(4.3f, 4.1f, 3.7f)
        });
        finish.SetShaderParameter("stain", kind == 4 ? .14f : .65f);
        finish.SetShaderParameter("relief", kind switch { 2 => 1.35f, 3 => .97f, _ => .66f });
        finish.SetShaderParameter("field", ClassicSurfaceField.Field);
        return finish;
    }
}
