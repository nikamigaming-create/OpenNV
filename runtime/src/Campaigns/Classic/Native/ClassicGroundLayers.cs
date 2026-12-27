using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicGroundBinding(string ArtPattern, ClassicSurfaceProfile Surface,
    float SourceMipBias = 1.7f, float GrainStrength = 0.65f, float DustStrength = 0.12f, float GravelDensity = 0, bool Enclosed = false,
    float CeilingHeight = 0, float FinishWeight = .28f, float Metallic = 0, ClassicSurfaceProfile? CeilingSurface = null,
    bool Corbelled = false, float Dampness = 0, bool Woven = false, bool Paved = false, bool Wild = false);

/// <summary>Original tile colour and boundaries under meter-scaled soil, relief and dust.</summary>
internal static class ClassicGroundLayers
{
    private static readonly Shader Shader = new() { Code = """
        shader_type spatial;
        render_mode cull_back;
        """ + "\n" + ClassicCountryLand.LandLook + "\n" + """
        // How much of the ground somebody made, and where the world map begins.
        uniform bool in_country = false;
        uniform sampler2D made_ground : hint_default_white, filter_linear, repeat_disable;
        uniform vec3 land_from = vec3(0.);
        uniform vec3 town_origin = vec3(0.);
        uniform sampler2D contact_map : hint_default_black, filter_linear_mipmap, repeat_disable;
        uniform float contact_width = 1.;
        uniform vec2 contact_origin = vec2(0.);
        uniform sampler2D source_tiles : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
        uniform sampler2D soil_color : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D soil_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform float repeat_meters;
        uniform vec4 material_tint : source_color = vec4(1.0);
        uniform float roughness;
        uniform float source_mip_bias;
        uniform float grain_strength;
        uniform float dust_strength;
        uniform float relief_strength;
        uniform float finish_weight;
        uniform float metal;
        uniform float dampness;
        uniform bool woven;
        uniform bool paved;
        // Soil nobody laid. Its squares only say how light or dark the ground is thereabouts.
        uniform bool loose = false;
        // Where the ground is gone.
        uniform sampler2D gorge : hint_default_black, filter_linear, repeat_disable;
        uniform vec2 gorge_origin = vec2(0.);
        uniform float gorge_width = 1.;
        varying vec3 ground_position;
        varying vec2 palette_uv;
        void vertex() {
            ground_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
            palette_uv = INSTANCE_CUSTOM.xy + UV * INSTANCE_CUSTOM.zw;
        }
        void fragment() {
            // The two masks follow this MAP even before the player has crossed
            // its boundary. The country and town have different origins.
            vec2 local_xz = ground_position.xz - town_origin.xz;
            if (texture(gorge, (local_xz - gorge_origin) / gorge_width).r > .5) discard;
            vec2 ground_uv = ground_position.xz / repeat_meters;
            // A bias alone still magnifies the original pixels at eye level.
            // Choose a minimum footprint for the colour layer while retaining
            // ordinary minification at a distance.
            vec2 footprint = fwidth(palette_uv)*vec2(textureSize(source_tiles, 0));
            float lod = max(source_mip_bias, log2(max(1.,max(footprint.x,footprint.y))));
            vec2 painted_at = palette_uv;
            if (loose) {
                // Wider than a square, and drawn aside unevenly, so that no square can be told from its neighbours.
                vec2 aside = vec2(field(ground_position.xz * .19), field(ground_position.xz * .19 + 31.7)) - .5;
                painted_at += aside * 3.4 / 100.;
                lod = max(lod, 5.6);
            }
            vec3 original = textureLod(source_tiles, painted_at, lod).rgb;
            // Mix two orientations at different scales. The same slowly changing
            // weights and rotation apply to the diffuse and normal samples.
            mat2 turn = mat2(vec2(0.6, 0.8), vec2(-0.8, 0.6));
            vec2 second = turn * ground_uv * 0.63 + vec2(0.35, 0.67);
            float patch = (metal > .01 || woven || paved) ? 0. : smoothstep(0.07, 0.31, texture(soil_color, ground_uv * 0.119).r);
            vec3 soil = mix(texture(soil_color, ground_uv).rgb, texture(soil_color, second).rgb, patch);
            vec3 grit = texture(soil_color, ground_uv * 3.67 + vec2(0.27, 0.49)).rgb;
            vec3 detail = max(vec3(0.14), soil * 3.9 + grit * 1.2);
            vec3 dressed = original * mix(vec3(1.0), detail, grain_strength);
            // Preserve the dark and light bands of the assembled floor art.
            vec3 weathered = (soil * 0.84 + grit * 0.16) * material_tint.rgb;
            float lightness = dot(original, vec3(0.213, 0.715, 0.072));
            ALBEDO = mix(dressed, weathered, min(.92, finish_weight + dust_strength * patch))
                * (0.76 + 0.65 * smoothstep(0.0, 0.15, lightness));

            vec2 a = texture(soil_normal, ground_uv).xy * 2.0 - 1.0;
            vec2 b = transpose(turn) * (texture(soil_normal, second).xy * 2.0 - 1.0);
            vec2 slope = mix(a, b, patch) * relief_strength;
            // The original paved joints supply large-scale relief. A tiny
            // offset in the atlas keeps the derivative continuous over seams.
            vec2 texel = 1.0 / vec2(textureSize(source_tiles, 0));
            vec2 slope_source = vec2(
                textureLod(source_tiles, palette_uv + vec2(texel.x,0), lod).g -
                textureLod(source_tiles, palette_uv - vec2(texel.x,0), lod).g,
                textureLod(source_tiles, palette_uv + vec2(0,texel.y), lod).g -
                textureLod(source_tiles, palette_uv - vec2(0,texel.y), lod).g);
            if (!loose) slope += slope_source * (1.-finish_weight) * 2.9;
            float contact = texture(contact_map, (local_xz - contact_origin) / contact_width).r;
            // Dust gathers in joints and sheltered corners. Worn high points
            // of steel grating return sharper highlights than painted recesses.
            float dust = clamp(1.8*contact + (1.-smoothstep(.035,.18,soil.g))*.52, 0., 1.);
            float wear = smoothstep(.04,.31,soil.g) * (1.-dust);
            float smooth_metal = step(.01,metal)*wear;
            float wet = 0.;
            if (dampness > 0.) {
                vec3 deposit = texture(soil_color, second*.281 + vec2(.07,.31)).rgb;
                float basin = .92*deposit.r + .35*soil.g + .15*grit.g - .12*contact;
                // Damp rock gathers run-off. Exposed stretches stay rough.
                float seepage = .32 + .68*smoothstep(.007,.18,contact);
                wet = dampness * seepage * (1.-smoothstep(.048,.14,basin));
                slope *= 1.-.72*wet;
                CLEARCOAT = .84*wet;
                CLEARCOAT_ROUGHNESS = .2+.36*(1.-wet);
            }
            NORMAL = normalize((VIEW_MATRIX * vec4(slope.x, 1.0, -slope.y, 0.0)).xyz);
            ROUGHNESS = clamp(roughness + (grit.g-.15)*.34 + dust*.09 - .24*smooth_metal - .51*wet,.18,.98);
            METALLIC = clamp(metal*(.59 + 1.45*wear),0.,.98);
            SPECULAR = .4;
            if (woven) {
                float pile = smoothstep(.016,.28,soil.g)*.61 + .39*smoothstep(.02,.33,grit.g);
                ALBEDO = mix(original*(.63+.62*pile), material_tint.rgb*(.18+.31*pile),finish_weight);
                ROUGHNESS = .96;
                SPECULAR = .16;
            }
            float shade = .74 + .26*smoothstep(0.,.11,lightness);
            if (in_country) {
                vec2 off = ground_position.xz - land_from.xz; vec2 spot_at = vec2(dot(off, vec2(.8660254, .5)), dot(off, vec2(-.5, .8660254))) / 3.;
                vec2 told = texture(made_ground, palette_uv).rg; float made = told.r;
                // The outermost squares of a street are half street and half sand, and that sand is already the land.
                float drawn_sand = smoothstep(.36, .56, (original.r - original.b) / max(original.r, .004)); made *= 1. - drawn_sand * told.g * .75;
                made = smoothstep(.62, .95, made + (field(ground_position.xz * .45) - .5) * .8 * (1. - made));
                if (made < .999) {
                    float away = clamp(length(VERTEX) / 260., 0., 1.); vec3 land, relief; land_look(spot_at, ground_position.y - land_from.y, vec3(0, 1, 0), away, land, relief);
                    vec2 tilt = (relief.xy * 2. - 1.) * mix(.65, .3, away);
                    vec3 lies = normalize(vec3(.8660254, 0, .5) * tilt.x + vec3(.5, 0, -.8660254) * tilt.y + vec3(0, 1, 0));
                    ALBEDO = mix(land, ALBEDO, made); NORMAL = normalize(mix((VIEW_MATRIX * vec4(lies, 0)).xyz, NORMAL, made));
                    ROUGHNESS = mix(.95, ROUGHNESS, made); METALLIC *= made; SPECULAR = mix(.18, SPECULAR, made); shade = mix(1., shade, made);
                }
            }
            ALBEDO *= (1.-.48*contact) * (1.-wet*.35);
            AO = shade*(1.-.82*contact);
            AO_LIGHT_AFFECT = .36;
        }
        """ };

    internal static Material Build(Texture2D original, StandardMaterial3D surface, ClassicGroundBinding binding)
    {
        if (!float.IsFinite(binding.Dampness) || binding.Dampness is < 0 or > 1)
            throw new InvalidDataException("Ground dampness is outside [0, 1].");
        var material = NativeHold.Keep(new ShaderMaterial { Shader = Shader });
        material.SetShaderParameter("source_tiles", original);
        material.SetShaderParameter("soil_color", surface.AlbedoTexture);
        material.SetShaderParameter("woven", binding.Woven);
        material.SetShaderParameter("paved", binding.Paved);
        material.SetShaderParameter("loose", binding.Wild);
        material.SetShaderParameter("soil_normal", surface.NormalTexture);
        material.SetShaderParameter("material_tint", surface.AlbedoColor);
        material.SetShaderParameter("roughness", surface.Roughness);
        material.SetShaderParameter("finish_weight", binding.FinishWeight);
        material.SetShaderParameter("metal", binding.Metallic);
        material.SetShaderParameter("dampness", binding.Dampness);
        material.SetShaderParameter("repeat_meters", binding.Surface.RepeatMeters);
        material.SetShaderParameter("source_mip_bias", binding.SourceMipBias);
        material.SetShaderParameter("grain_strength", binding.GrainStrength);
        material.SetShaderParameter("dust_strength", binding.DustStrength);
        material.SetShaderParameter("relief_strength", binding.Surface.NormalScale);
        return material;
    }

    internal static ImageTexture Palette(ClassicArtCache art, IReadOnlyList<string> names, int[] tiles, int tilePixels)
    {
        var side = (int)Math.Sqrt(tiles.Length);
        if (side * side != tiles.Length) throw new InvalidDataException("Classic floor palette requires the original square tile table.");
        using var atlas = Image.CreateEmpty(side * tilePixels, side * tilePixels, false, Image.Format.Rgba8);
        // Join adjacent source tiles before minification. Blurring each tile
        // separately clamps its edge and exposes a checkerboard in close views.
        foreach (var group in Enumerable.Range(0, tiles.Length).Where(index => tiles[index] != 1).GroupBy(index => tiles[index]))
        {
            if (group.Key >= names.Count) throw new InvalidDataException("Ground palette tile exceeds the original tile list.");
            using var image = art.FloorImage("art/tiles/" + names[group.Key], tilePixels);
            foreach (var index in group)
                atlas.BlitRect(image, new Rect2I(0, 0, tilePixels, tilePixels), new Vector2I(index % side * tilePixels, index / side * tilePixels));
        }
        atlas.GenerateMipmaps();
        return NativeHold.Keep(ImageTexture.CreateFromImage(atlas));
    }
}
