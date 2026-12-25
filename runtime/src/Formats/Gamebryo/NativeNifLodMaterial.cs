using System.Collections.Concurrent;
using System.Text;
using System.Runtime.CompilerServices;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Formats.Gamebryo;

internal static class NativeNifLodMaterial
{
    internal const string ResourceIdentity = "Owned distant terrain and object lighting";
    private static readonly Lazy<Shader> Things = new(() => BuildShader(landscapePass: false)), Land = new(() => BuildShader(landscapePass: true)),
        Ground = new(() => BuildShader(landscapePass: true, painted: true));
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, ConcurrentDictionary<string, Lazy<Texture2D>>> Textures = new();

    /// <summary>The look of distant land that is painted with the textures of the full land.</summary>
    internal static Shader GroundShader => Ground.Value;

    /// <param name="ground">Paints the land itself, given a way to put the shipped pictures in for whatever it does not know.</param>
    internal static Material? TryBuild(FalloutNifFile nif, FalloutNifGeometry geometry, Func<Action<ShaderMaterial>, ShaderMaterial?>? ground = null)
    {
        var properties = geometry.Properties.Where(index => index != -1).Select(nif.ReadObject).ToArray();
        var declaration = properties.OfType<FalloutNifShaderProperty>().SingleOrDefault();
        if (declaration is null || (declaration.ShaderFlags2 & 6) == 0) return null;
        var landscape = (declaration.ShaderFlags2 & 6) == 2;
        if (declaration.ShaderType != 1 ||
            declaration.Controller != -1 ||
            declaration.ExtraData.Any(index => index != -1) || declaration.RefractionStrength != 0 ||
            declaration.RefractionFirePeriod != 0 || geometry.SkinInstance != -1)
            throw new NotSupportedException($"Distant NIF shader {declaration.Block.Index} has an unbound pass declaration.");
        if (nif.ReadObject(declaration.TextureSet) is not FalloutNifShaderTextureSet textures ||
            textures.Textures.Length != 6 ||
            textures.Textures[0].Length == 0)
            throw new NotSupportedException("Distant NIF requires its source diffuse/normal texture pair.");
        // LOD_Landscape/LOD_Building select a separate depth-writing source
        // pass. Their serialized flags do not carry the ordinary material's
        // ZBuffer_Test/Write bits; treating them as ordinary SLS disables depth.
        if (landscape && ground?.Invoke(PutPictures) is { } painted) return painted;
        var material = NativeHold.Keep(new ShaderMaterial { Shader = (landscape ? Land : Things).Value, ResourceName = ResourceIdentity });
        PutPictures(material);
        material.SetMeta("opennv_nif_shader_flags", declaration.ShaderFlags);
        material.SetMeta("opennv_nif_shader_flags2", declaration.ShaderFlags2);
        material.SetMeta("opennv_source_lod_pass", landscape ? "landscape" : "building");
        material.SetMeta("opennv_source_lighting_parity", "unverified-distance-blend-shadows-and-pixels");
        return material;

        void PutPictures(ShaderMaterial material)
        {
            var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("LOD textures require owned data.");
            // Tiles are built on several threads, and all the buildings of a world share one picture.
            var kept = Textures.GetOrCreateValue(source);
            Texture2D Texture(string path) => kept.GetOrAdd(FalloutNifSurfaceInputs.TexturePath(path), name => new(() =>
                source.TryRead(name, null, out var bytes, out var identity) ? NativeDdsTexture.Load(bytes, identity) : throw new FileNotFoundException(name))).Value;
            material.SetShaderParameter("base_map", Texture(textures.Textures[0]));
            if (textures.Textures[1].Length != 0)
                material.SetShaderParameter("normal_map", Texture(textures.Textures[1]));
            material.SetShaderParameter("use_normal_map", textures.Textures[1].Length != 0);
            material.SetShaderParameter("landscape", landscape);
        }
    }

    internal static Shader BuildShader(bool landscapePass, bool painted = false)
    {
        var code = new StringBuilder($$"""
            shader_type spatial;
            render_mode cull_back, depth_draw_opaque, ambient_light_disabled, specular_disabled;
            uniform sampler2D base_map : filter_linear_mipmap_anisotropic, repeat_disable;
            uniform sampler2D normal_map : filter_linear_mipmap_anisotropic, repeat_disable;
            uniform bool use_normal_map;
            uniform bool landscape;
            // Which grains of the picture this tile may draw while it takes over from another, or gives way to one.
            uniform vec2 shown = vec2(0.0, 1.0);
            {{NativeNifMaterialEnvironment.ShaderSource}}
            varying vec2 source_world_xz;
            varying float source_fog_factor;
            {{NativeNifPointLighting.ShaderSource}}
            {{RetailVertexFog.ShaderSource}}
            {{NativeExteriorDetailBlend.FarDeclarations}}
            {{(painted ? NativeFarGround.Declarations : "")}}
            void vertex() {
                vec4 world = MODEL_MATRIX * vec4(VERTEX, 1.0);
                source_world_xz = world.xz;
                {{(painted ? "ground_at = ground_from(world.xz);" : "")}}
                source_fog_factor = owned_vertex_fog(MODELVIEW_MATRIX * vec4(VERTEX, 1.0),
                    PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units());
            }
            void fragment() {
                float grain = opennv_detail_threshold(FRAGCOORD.xy);
                if (grain < shown.x || grain >= shown.y) discard;
                if (landscape ? opennv_far_land_hidden(source_world_xz, grain) : opennv_far_things_hidden(source_world_xz, grain)) discard;
                {{(painted ? "vec3 ground_color, ground_facing_there; bool known = ground_look(ground_color, ground_facing_there);" : "")}}
                vec4 atlas = texture(base_map, UV);
                // Distant object alpha is a runtime pass state, absent from
                // these NIF properties. Use the FNV LOD Fixes cutout contract
                // (greater than byte 128).
                if (!landscape && atlas.a <= (128.0 / 255.0)) discard;
                vec3 base = atlas.rgb * COLOR.rgb;
                if (use_normal_map) {
                    vec3 decoded = normalize(texture(normal_map, UV).rgb * 2.0 - 1.0);
                    {{(landscapePass ? "NORMAL = normalize((VIEW_MATRIX * vec4(decoded.x, decoded.z, -decoded.y, 0.0)).xyz);" :
                        "NORMAL = normalize(TANGENT * decoded.x + BINORMAL * decoded.y + NORMAL * decoded.z);")}}
                }
                {{(painted ? "if (known) { base = ground_color; NORMAL = normalize((VIEW_MATRIX * vec4(ground_facing_there, 0.0)).xyz); }" : "")}}
                ALBEDO = base;
                EMISSION = base * owned_environment_ambient() * owned_sky_open(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz);
                FOG = vec4(owned_environment_fog_color(), source_fog_factor);
            }
            """);
        RetailLighting.AppendDiffuseLightFunction(code);
        return NativeHold.Keep(new Shader { Code = code.ToString() });
    }
}
