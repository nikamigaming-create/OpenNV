using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A material variant for an animated face. Measure stretch along both principal
/// directions, so a turn of the head leaves roughness alone. Folds and scars
/// remain in the moving mesh. Only small-scale detail changes with strain.
/// </summary>
internal sealed class ClassicSkin
{
    private const int Width = 256;
    private sealed record Surface(MeshInstance3D Part, int Slot, Material? Before, ShaderMaterial After);
    private readonly List<Surface> _surfaces = [];
    private static readonly Lazy<Shader> Program = new(() => NativeHold.Keep(new Shader { Code = Source }));

    internal static ClassicSkin? For(Node3D model)
    {
        var layer = new ClassicSkin();
        foreach (var part in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (part.Mesh is not ArrayMesh mesh || mesh.GetBlendShapeCount() == 0) continue;
            for (var slot = 0; slot < mesh.GetSurfaceCount(); slot++)
            {
                if (part.GetActiveMaterial(slot) is not BaseMaterial3D material) continue;
                var name = material.ResourceName;
                if (name.Length > 4 && name[^4] == '.' && name.AsSpan()[^3..].IndexOfAnyExceptInRange('0', '9') < 0)
                    name = name[..^4];
                if (!name.EndsWith("_head", StringComparison.Ordinal) || !material.NormalEnabled ||
                    material.NormalTexture is null || material.AlbedoTexture is null) continue;
                var shader = NativeHold.Keep(new ShaderMaterial { Shader = Program.Value, ResourceName = name + " / animated skin" });
                shader.SetShaderParameter("pigment", material.AlbedoTexture);
                shader.SetShaderParameter("tint", material.AlbedoColor);
                shader.SetShaderParameter("use_vertices", material.VertexColorUseAsAlbedo);
                shader.SetShaderParameter("relief", material.NormalTexture);
                shader.SetShaderParameter("depth", material.NormalScale);
                shader.SetShaderParameter("spread", material.Roughness);
                shader.SetShaderParameter("strength", material.MetallicSpecular);
                shader.SetShaderParameter("spread_channel", (int)material.RoughnessTextureChannel);
                if (material.RoughnessTexture is { } texture) shader.SetShaderParameter("pores", texture);
                shader.SetShaderParameter("neutral", Rest(mesh, slot));
                layer._surfaces.Add(new(part, slot, part.GetSurfaceOverrideMaterial(slot), shader));
            }
        }
        return layer._surfaces.Count > 0 ? layer : null;
    }

    internal void Enable(bool enabled)
    {
        foreach (var face in _surfaces)
            face.Part.SetSurfaceOverrideMaterial(face.Slot, enabled ? face.After : face.Before);
    }

    // The original vertex ID is unchanged by the morphs and the NIF skeleton.
    // Build this once per surface. No dynamic mesh download or readback.
    private static ImageTexture Rest(ArrayMesh mesh, int slot)
    {
        using var arrays = mesh.SurfaceGetArrays(slot);
        var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        if (vertices.Length == 0) throw new InvalidDataException("Skin has no neutral surface.");
        var rows = (vertices.Length + Width - 1) / Width;
        var texels = new Vector4[Width * rows];
        for (var i = 0; i < vertices.Length; i++)
        {
            var p = vertices[i];
            if (!p.IsFinite()) throw new InvalidDataException("Nonfinite neutral skin vertex.");
            texels[i] = new(p.X, p.Y, p.Z, 1);
        }
        using var image = Image.CreateFromData(Width, rows, false, Image.Format.Rgbaf, MemoryMarshal.AsBytes(texels.AsSpan()).ToArray());
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }

    private const string Source = """
        shader_type spatial;
        render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
        uniform sampler2D neutral : filter_nearest, repeat_disable;
        uniform sampler2D pigment : source_color, filter_linear_mipmap_anisotropic;
        uniform sampler2D relief : hint_normal, filter_linear_mipmap_anisotropic;
        uniform sampler2D pores : hint_default_white, filter_linear_mipmap_anisotropic;
        uniform vec4 tint : source_color = vec4(1.);
        uniform bool use_vertices = false;
        uniform float depth = 1.;
        uniform float spread = .55;
        uniform float strength = .25;
        uniform int spread_channel = 1;
        varying vec3 rested;
        varying vec3 moving;

        void vertex() {
            rested = texelFetch(neutral, ivec2(VERTEX_ID & 255, VERTEX_ID >> 8), 0).xyz;
            moving = VERTEX;
        }

        vec2 strain(vec3 ux, vec3 uy, vec3 dx, vec3 dy) {
            // Express the live derivatives in an orthonormal rest basis.
            float x2 = max(1e-16, dot(ux, ux));
            float projection = dot(ux, uy) / x2;
            vec3 orthogonal = uy - projection * ux;
            float y2 = max(1e-16, dot(orthogonal, orthogonal));
            vec3 a = dx * inversesqrt(x2);
            vec3 b = (dy - projection * dx) * inversesqrt(y2);
            float aa = dot(a,a), bb = dot(b,b), ab = dot(a,b);
            float gap = length(vec2(aa-bb, 2.*ab));
            vec2 scales = sqrt(clamp(.5*(vec2(aa+bb)+vec2(-gap,gap)),vec2(.16),vec2(4.)));
            // Degenerate derivatives should never mark a stationary silhouette.
            float reliable = smoothstep(1e-6,.003, min(x2,y2) / max(x2,y2));
            return reliable * smoothstep(vec2(.012),vec2(.35),vec2(1.-scales.x,scales.y-1.));
        }

        void fragment() {
            vec3 x = dFdx(rested);
            vec3 y = dFdy(rested);
            vec2 change = strain(x,y,dFdx(moving),dFdy(moving));
            float squeeze = change.x;
            float stretch = change.y;
            vec3 base = texture(pigment,UV).rgb*tint.rgb;
            if (use_vertices) base *= COLOR.rgb;
            vec4 rough = texture(pores,UV);
            float surface = dot(rough.rgb,vec3(1./3.));
            if (spread_channel < 4) surface = rough[spread_channel];

            // Isolate details smaller than a millimetre. Softer in tension,
            // sharper where skin bunches, stable as the eye moves further away.
            vec2 u = dFdx(UV)*clamp(.00054/max(length(x),1e-7),.6,3.);
            vec2 v = dFdy(UV)*clamp(.00054/max(length(y),1e-7),.6,3.);
            vec2 micro = texture(relief,UV).xy;
            vec2 low = .25*(texture(relief,UV+u).xy+texture(relief,UV-u).xy+
                            texture(relief,UV+v).xy+texture(relief,UV-v).xy);
            vec2 grain = micro-low;
            vec2 normal = micro+grain*(.23+.64*squeeze-.69*stretch);
            NORMAL_MAP = vec3(clamp(normal,vec2(.025),vec2(.975)),1.);
            NORMAL_MAP_DEPTH = depth;
            float coloration = dot(base,vec3(.2126,.7152,.0722));
            ALBEDO = mix(base,vec3(coloration),.045) * vec3(1.+.024*squeeze,1.,1.);
            SPECULAR = strength * (1.-.14*squeeze+.09*stretch);
            ROUGHNESS = clamp(surface*spread+.037*squeeze-.023*stretch+min(.05,dot(grain,grain)),.31,.93);
            // Transparent conversation viewports cannot use screen-space scattering.
            // A small red-biased response handles light arriving from behind the ear.
            BACKLIGHT = ALBEDO*vec3(.052,.021,.014)*(1.-.38*squeeze);
        }
        """;
}
