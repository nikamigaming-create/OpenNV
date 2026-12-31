using System.Runtime.CompilerServices;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Water as one see-through sheet: what lies under it, fogged by depth, and what it mirrors, broken up by the moving noise of its record.</summary>
internal static class NativeWaterMaterial
{
    internal const string ResourceIdentity = "Owned water";
    private static readonly Dictionary<bool, Shader> Shaders = [];
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, Dictionary<(FalloutFormKey, bool), Filled>> Made = new();
    private static Texture2D? _still;

    // Water without waves.
    private static ImageTexture Still()
    {
        using var level = new PassingPicture(Image.CreateFromData(1, 1, false, Image.Format.L8, [128]));
        return NativeShare.Share(ImageTexture.CreateFromImage(level.Image));
    }

    /// <summary>A look, and the water that it shows now.</summary>
    private sealed class Filled(ShaderMaterial look, float units)
    {
        internal readonly ShaderMaterial Look = look;
        internal readonly float Units = units;
        internal FalloutFormKey? Of;
    }

    /// <summary>Gives every water that has become another its new look, wherever it is drawn.</summary>
    internal static void Refresh(FalloutPluginStack records, RuntimeLiveContentSource content)
    {
        lock (Shaders)
            if (Made.TryGetValue(content, out var made))
                foreach (var ((water, _), filled) in made) Fill(records, content, water, filled);
    }

    /// <summary>The game's own default water, for water that is part of a model and names none.</summary>
    internal static ShaderMaterial Default(RuntimeLiveContentSource content, float units)
    {
        lock (Shaders)
        {
            if (Made.TryGetValue(content, out var made) && made.FirstOrDefault(row => row.Key.Item1.ObjectId == FalloutWaterLook.DefaultWater && !row.Key.Item2).Value is { } ready &&
                GodotObject.IsInstanceValid(ready.Look)) return ready.Look;
            using var records = FalloutPluginStack.Load(content.PluginSources);
            return For(records, content, records.RuntimeFormKey(FalloutWaterLook.DefaultWater), units, false);
        }
    }

    internal static ShaderMaterial For(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutFormKey water, float units, bool far)
    {
        // Models are made on more than one thread.
        lock (Shaders) return Make(records, content, water, units, far);
    }

    private static ShaderMaterial Make(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutFormKey water, float units, bool far)
    {
        var made = Made.GetOrCreateValue(content);
        if (!made.TryGetValue((water, far), out var filled) || !GodotObject.IsInstanceValid(filled.Look))
        {
            if (!Shaders.TryGetValue(far, out var shader)) Shaders.Add(far, shader = NativeShare.Share(new Shader { Code = Code(far) }));
            made[(water, far)] = filled = new(NativeHold.Keep(new ShaderMaterial { Shader = shader, ResourceName = ResourceIdentity }), units);
        }
        Fill(records, content, water, filled);
        return filled.Look;
    }

    private static void Fill(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutFormKey water, Filled filled)
    {
        var now = records.WaterNow(water);
        if (filled.Of == now) return;
        var (look, units) = (FalloutWaterLook.Read(records, now), filled.Units);
        void Set(string name, Variant value) => filled.Look.SetShaderParameter(name, value);
        static Vector3 Three(float[] value) => new(value[0], value[1], value[2]);
        Texture2D? noise = null;
        if (look.Noise is { } path)
        {
            path = FalloutNifSurfaceInputs.TexturePath(path);
            if (!path.StartsWith("textures\\", StringComparison.OrdinalIgnoreCase)) path = "textures\\" + path;
            if (content.TryRead(path, null, out var bytes, out var identity)) noise = NativeDdsTexture.LoadCached(content, bytes, identity, logicalPath: path);
        }
        Set("noise", noise ?? (_still ??= Still()));
        Set("tile", look.Tile * units);
        Set("wind", new Vector3(Mathf.DegToRad(look.WindDegrees[0]), Mathf.DegToRad(look.WindDegrees[1]), Mathf.DegToRad(look.WindDegrees[2])));
        Set("speed", Three(look.WindSpeed));
        Set("amplitude", Three(look.LayerAmplitude));
        Set("shallow", Three(look.Shallow));
        Set("deep", Three(look.Deep));
        Set("mirror", Three(look.Reflection));
        Set("murk", new Vector3(look.FogNear * units, look.FogFar * units, look.FogAmount));
        Set("under", new Vector3(look.UnderNear * units, look.UnderFar * units, look.UnderAmount));
        Set("sun_power", look.SunPower);
        Set("reflectivity", look.Reflectivity);
        Set("fresnel", look.Fresnel);
        Set("distortion", Math.Min(look.Distortion, 1000) * .00004f);
        filled.Of = now;
    }

    private static string Code(bool far) => $$"""
        shader_type spatial;
        render_mode cull_disabled, depth_draw_always, ambient_light_disabled;
        uniform sampler2D noise : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D beneath : hint_screen_texture, filter_linear_mipmap, repeat_disable;
        uniform sampler2D depths : hint_depth_texture, filter_nearest, repeat_disable;
        uniform float tile = 14.0; uniform vec3 wind; uniform vec3 speed; uniform vec3 amplitude;
        uniform vec3 shallow; uniform vec3 deep; uniform vec3 mirror; uniform vec3 murk; uniform vec3 under;
        uniform float sun_power = 200.0; uniform float reflectivity = 0.6; uniform float fresnel = 0.5; uniform float distortion = 0.02;
        global uniform vec3 opennv_sky_above;
        {{NativeNifMaterialEnvironment.ShaderSource}}
        {{RetailVertexFog.ShaderSource}}
        {{(far ? NativeExteriorDetailBlend.FarDeclarations : NativeExteriorDetailBlend.NearDeclarations)}}
        varying vec3 place;
        void vertex() {
            place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
            {{(far ? "" : NativeExteriorDetailBlend.NearVertex)}}
        }
        float swell(vec2 at) {
            float sum = 0.0; float size = 1.0;
            for (int i = 0; i < 3; i++) {
                vec2 way = vec2(cos(wind[i]), sin(wind[i]));
                sum += texture(noise, at / (tile * size) + way * TIME * (speed[i] + 0.004)).r * amplitude[i]; size *= 0.43;
            }
            return sum;
        }
        vec3 seen(vec2 uv, float depth, mat4 inverse_projection) { vec4 at = inverse_projection * vec4(uv * 2.0 - 1.0, depth, 1.0); return at.xyz / at.w; }
        // Follows the mirrored ray over the picture; what it meets on the way is what the water shows.
        vec4 mirrored(vec3 from, vec3 way, mat4 projection, mat4 inverse_projection) {
            float reach = 0.6; vec3 at = from;
            for (int i = 0; i < 22; i++) {
                at += way * reach; reach *= 1.32;
                vec4 clip = projection * vec4(at, 1.0); if (clip.w <= 0.0) break;
                vec2 uv = clip.xy / clip.w * 0.5 + 0.5; if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) break;
                float depth = textureLod(depths, uv, 0.0).r; if (depth <= 0.0000001) continue;
                float gap = seen(uv, depth, inverse_projection).z - at.z;
                if (gap > 0.0 && gap < reach * 1.6 + 1.0) { vec2 rim = smoothstep(vec2(0.0), vec2(0.08), uv) * smoothstep(vec2(0.0), vec2(0.08), 1.0 - uv); return vec4(textureLod(beneath, uv, 1.0).rgb, rim.x * rim.y); }
            }
            return vec4(0.0);
        }
        void fragment() {
            {{(far ? """
            if (opennv_far_land_hidden(place.xz, opennv_detail_threshold(FRAGCOORD.xy))) discard;
            """ : NativeExteriorDetailBlend.NearFragment)}}
            float away = length(VERTEX); bool above = FRONT_FACING;
            float step_size = tile / 256.0 + away * 0.0016; vec2 at = place.xz;
            float here = swell(at); vec2 slope = vec2(swell(at + vec2(step_size, 0.0)) - here, swell(at + vec2(0.0, step_size)) - here) / step_size;
            slope *= tile * 0.012 / (1.0 + away * 0.004); slope = clamp(slope, vec2(-0.45), vec2(0.45));
            vec3 up = normalize(vec3(-slope.x, 1.0, -slope.y)) * (above ? 1.0 : -1.0);
            vec3 normal = normalize((VIEW_MATRIX * vec4(up, 0.0)).xyz); vec3 view = normalize(-VERTEX); NORMAL = normal;
            // The bottom, bent by the waves; anything standing in front of the water is not bent into it.
            float straight = textureLod(depths, SCREEN_UV, 0.0).r; vec3 bed = seen(SCREEN_UV, straight, INV_PROJECTION_MATRIX);
            float thick = straight <= 0.0000001 ? 10000.0 : max(0.0, VERTEX.z - bed.z) * away / max(0.001, -VERTEX.z);
            vec2 bent = SCREEN_UV + slope * distortion * clamp(thick, 0.0, 1.0) * 8.0 / (1.0 + away * 0.15);
            float moved = textureLod(depths, bent, 0.0).r; vec3 moved_bed = seen(bent, moved, INV_PROJECTION_MATRIX);
            if (moved_bed.z > VERTEX.z) bent = SCREEN_UV; else if (moved > 0.0000001) thick = max(0.0, VERTEX.z - moved_bed.z) * away / max(0.001, -VERTEX.z);
            vec3 bottom = textureLod(beneath, bent, 0.0).rgb;
            float shore = smoothstep(0.0, 0.12, thick);
            float depth_part = clamp((thick - max(murk.x, -murk.y)) / max(0.01, murk.y - max(murk.x, -murk.y)), 0.0, 1.0);
            float cloud = above ? shore * clamp(max((thick - murk.x) / max(0.01, murk.y - murk.x), 0.0), 0.0, 1.0) * murk.z : 0.0;
            vec3 water = mix(shallow, deep, smoothstep(0.0, 1.0, depth_part));
            float facing = clamp(dot(normal, view), 0.0, 1.0); float glance = pow(1.0 - facing, 5.0);
            float shine = shore * reflectivity * clamp(mix(0.05 + fresnel * 0.12, 1.0, glance), 0.0, 1.0);
            vec3 back = reflect(-view, normal); vec3 back_world = (INV_VIEW_MATRIX * vec4(back, 0.0)).xyz;
            vec3 sky = source_exterior_environment ? mix(owned_environment_fog_color(), opennv_sky_above, smoothstep(0.0, 0.55, abs(back_world.y))) : owned_environment_ambient() * 0.6 + owned_environment_fog_color() * 0.4;
            sky = mix(sky, mirror * owned_environment_ambient() * 1.6, 0.18);
            {{(far ? "" : "if (above && away < 220.0) { vec4 found = mirrored(VERTEX, back, PROJECTION_MATRIX, INV_PROJECTION_MATRIX); sky = mix(sky, found.rgb, found.a * (1.0 - smoothstep(150.0, 220.0, away))); }")}}
            if (!above) { shine = smoothstep(0.35, 0.75, glance * 2.0) * 0.8; sky = deep * owned_environment_ambient(); }
            ALBEDO = water * cloud * (1.0 - shine); SPECULAR = 0.0;
            EMISSION = (bottom * (1.0 - cloud) + water * cloud * owned_environment_ambient()) * (1.0 - shine) + sky * shine;
            FOG = vec4(owned_environment_fog_color(), owned_vertex_fog(vec4(VERTEX, 1.0), PROJECTION_MATRIX, owned_environment_fog_range(), owned_environment_fog_units()));
        }
        void light() {
            float shone = LIGHT_IS_DIRECTIONAL ? 1.0 : ATTENUATION;
            DIFFUSE_LIGHT += LIGHT_COLOR * max(dot(NORMAL, LIGHT), 0.0) * shone / PI;
            SPECULAR_LIGHT += LIGHT_COLOR * pow(max(dot(NORMAL, normalize(LIGHT + VIEW)), 0.0), sun_power) * shone * 0.35;
        }
        """;
}
