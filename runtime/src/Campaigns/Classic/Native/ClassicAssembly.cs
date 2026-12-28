using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicAssemblyPose(float X, float Y, float Z, float Roll);
internal sealed record ClassicAssemblyMount(ClassicAuthoredSourceFrame SourceFrame, ClassicAssemblyPose[]? Poses = null,
    bool AnimatedOverlay = false);

/// <summary>
/// Authored moving components share a local origin with their MAP anchor.
/// The script already owns which frame is current, including reversal and reload.
/// </summary>
internal static class ClassicAssembly
{
    internal static void Pose(Node3D instance, ClassicAssemblyMount mount, Fallout1NativeFrmFrame frame,
        int rotation, int frameIndex)
    {
        var expected = mount.SourceFrame;
        var actual = new ClassicAuthoredSourceFrame(frame.Width, frame.Height, frame.DirectionX, frame.DirectionY,
            frame.FrameX, frame.FrameY, frame.FramesPerDirection, frame.Rotation);
        if (actual != expected || rotation != expected.Rotation || frameIndex < 0 || frameIndex >= expected.FramesPerDirection)
            throw new NotSupportedException("Authored assembly does not match source frame dimensions, direction or count.");
        if (mount.Poses is not { } poses)
        {
            if (frame.FramesPerDirection > 1 && !mount.AnimatedOverlay)
                throw new InvalidDataException("Moving assembly has no source frame adapter.");
            return;
        }
        if (poses.Length != expected.FramesPerDirection) throw new InvalidDataException("Missing assembly pose.");
        var pose = poses[frameIndex];
        var position = new Vector3(pose.X, pose.Y, pose.Z);
        if (!position.IsFinite() || !float.IsFinite(pose.Roll)) throw new InvalidDataException("Assembly pose must be finite.");
        instance.Position = position;
        instance.Rotation = new Vector3(0, 0, pose.Roll);
    }

    private static readonly Shader Glazing = new() { Code = """
        shader_type spatial;
        render_mode depth_draw_opaque;
        uniform sampler2D texture_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        varying vec3 world;
        void vertex() { world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
        void fragment() {
            float flecks = texture(texture_map,world.xy * vec2(1.2,.6)).r;
            float rim = pow(1. - clamp(dot(NORMAL,VIEW),0.,1.), 3.);
            ALBEDO = vec3(.11,.21,.23) + vec3(flecks*.11);
            ROUGHNESS = .18 + .18*flecks;
            SPECULAR = .71;
            ALPHA = .14 + rim*.39 + flecks*.27;
        }
        """ };

    private static readonly Shader WornSurface = new() { Code = """
        shader_type spatial;
        render_mode diffuse_burley;
        uniform sampler2D texture_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform vec4 paint : source_color;
        uniform float rough;
        uniform float metal;
        uniform float glow;
        uniform float grain;
        uniform bool fixed_stone;
        uniform bool cloth;
        uniform bool aged_paper;
        uniform bool joinery;
        uniform bool stained_glass;
        uniform bool reveal_player = false;
        uniform vec3 camera_world;
        uniform vec3 player_world;
        varying vec3 world;
        varying vec3 point;
        varying vec3 facing;
        varying mat3 object_normals;
        void vertex() {
            world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
            point = VERTEX;
            facing = NORMAL;
            object_normals = MODEL_NORMAL_MATRIX;
        }
        float hash(vec3 p) {
            p = fract(p * vec3(.1031,.11369,.13787));
            p += dot(p, p.yzx + 19.19);
            return fract((p.x + p.y) * p.z);
        }
        float variation(vec3 p) {
            vec3 f = fract(p);
            f = f*f*(3.0-2.0*f);
            vec3 i = floor(p);
            vec4 h = vec4(hash(i), hash(i+vec3(1,0,0)), hash(i+vec3(0,1,0)), hash(i+vec3(1,1,0)));
            i.z += 1.0;
            vec4 j = vec4(hash(i), hash(i+vec3(1,0,0)), hash(i+vec3(0,1,0)), hash(i+vec3(1,1,0)));
            vec4 k = mix(h,j,f.z);
            return mix(mix(k.x,k.y,f.x),mix(k.z,k.w,f.x),f.y);
        }
        // Panes of coloured glass, no two alike, in leads: how bright this one is, and whether this is the lead.
        vec2 pane(vec2 at) {
            vec2 cell = floor(at);
            float nearest = 9.0, next = 9.0, shade = 0.0;
            for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) {
                vec2 beside = cell + vec2(float(x), float(y));
                vec2 heart = beside + .15 + .7 * vec2(hash(vec3(beside, 3.0)), hash(vec3(beside, 8.0)));
                float away = length(heart - at);
                if (away < nearest) { next = nearest; nearest = away; shade = hash(vec3(beside, 5.0)); }
                else next = min(next, away);
            }
            return vec2(.35 + 1.1 * shade, smoothstep(.05, .10, next - nearest));
        }
        void fragment() {
            if (reveal_player) {
                vec3 axis = camera_world - player_world;
                float along = dot(world - player_world, axis) / max(dot(axis,axis),.0001);
                if (along > .02 && along < .98 && length(world-player_world-axis*along) < 1.17) discard;
            }
            vec3 n = normalize(fixed_stone ? object_normals * facing : facing);
            vec3 w = pow(abs(n),vec3(5.0));
            w /= max(dot(w,vec3(1.0)),.0001);
            vec3 p = (fixed_stone ? world : point)*grain;
            if (fixed_stone) {
                // Broad discoloration follows the courses, with small deposits
                // across the joints. The material scale stays in world meters.
                p *= 1.29;
            }
            vec3 stone = texture(texture_map,p.zy).rgb*w.x + texture(texture_map,p.xz).rgb*w.y + texture(texture_map,p.xy).rgb*w.z;
            float mottling = variation(p*4.5);
            float grain_value = variation(p*46.0);
            float oxidation = smoothstep(.51,.88, .6*mottling + .31*grain_value + .45*stone.r);
            vec3 base = paint.rgb * clamp(0.58 + 1.37*stone + grain_value*.32, vec3(.38), vec3(1.62));
            if (joinery) {
                // The boards and their contents share a mesh but not a grain.
                base = paint.rgb * clamp(.53 + 1.51*stone + grain_value*.23,vec3(.53), vec3(1.43));
            }
            vec3 fibres = vec3(0.);
            if (cloth || aged_paper) {
                // Fade the fine weave once it becomes smaller than a pixel.
                vec3 thread = point * (cloth ? 242. : 85.);
                vec3 coverage = 1. - smoothstep(vec3(.16), vec3(.49), fwidth(thread));
                vec3 warp = sin(thread*6.283185)*coverage;
                fibres = warp*(1.-w);
                float lint = variation(point*vec3(126.,98.,115.));
                float shade = .68 + .34*mottling + .32*lint + grain_value*.19;
                base = paint.rgb * (shade + dot(fibres,vec3(.057)));
                if (cloth) {
                    RIM = .14;
                    RIM_TINT = .63;
                }
            }
            if (fixed_stone) {
                float soil = 1.0-smoothstep(0.0,.58,world.y + (mottling-.5)*.43);
                float damp = variation(p*vec3(3.1,.67,3.1))*.69 + variation(p*8.3)*.31;
                float wear = smoothstep(.48,.78,damp + soil*.38);
                vec3 stained = mix(vec3(.36,.28,.24), vec3(.37,.45,.29),smoothstep(.51,.74,mottling));
                base *= mix(vec3(.98), stained, wear*.83) * (.73+stone.r*.87+grain_value*.22);
                base *= .91 + .18*variation(world*vec3(1.15,2.06,1.));
                // Broken mineral seams follow the material, not the camera.
                float veins = abs(variation(p*7.2 + .21*grain_value)-.54);
                float fissure = (1.-smoothstep(.002,.017,veins)) * (1.-smoothstep(.01,.1,fwidth(veins)));
                base *= 1.0 - fissure * smoothstep(.41,.76,mottling) * .38;
            }
            vec3 oxide = mix(vec3(.125,.045,.018), base * vec3(.66,.42,.24),.59);
            float polish = smoothstep(.64,.78,variation(p*vec3(31.,3.9,71.))*.63 + grain_value*.37);
            ALBEDO = mix(base,oxide,oxidation * metal) * (1.+polish*metal*.38);
            AO = .78 + .22*smoothstep(.02,.22,stone.r);
            ROUGHNESS = clamp(rough + .24*(grain_value-.45) + oxidation*.23,.25,1.0);
            METALLIC = metal * (1.0-.92*oxidation);
            SPECULAR = mix(.28,.53,metal);
            if (cloth || aged_paper) {
                SPECULAR = cloth ? .16 : .23;
                ROUGHNESS = .86 + .13*grain_value;
                AO = .93 + .07*mottling;
            }
            EMISSION = paint.rgb * glow;
            if (stained_glass) {
                vec2 glass = pane(point.xy * vec2(9.0, 6.5));
                ALBEDO = mix(vec3(.015), paint.rgb * glass.x, glass.y);
                EMISSION *= glass.x * glass.y;
                METALLIC = 0.0;
                ROUGHNESS = mix(.8, .25, glass.y);
            }
            // Keep the grain in the moving part's own coordinates.
            vec2 x = texture(normal_texture,p.zy).xy * 2.0 - 1.0;
            vec2 y = texture(normal_texture,p.xz).xy * 2.0 - 1.0;
            vec2 z = texture(normal_texture,p.xy).xy * 2.0 - 1.0;
            vec3 ridges = w.x * vec3(0.0,x.y,x.x) + w.y*vec3(y.x,0.0,y.y) + w.z*vec3(z,0.0);
            if (cloth || aged_paper) ridges = fibres*.27;
            vec3 mapped = normalize(n + ridges*(.58-.48*metal));
            NORMAL = normalize(mat3(VIEW_MATRIX) * (fixed_stone ? mapped : object_normals * mapped));
        }
        """ };

    private static readonly Dictionary<Shader, Shader> OpenSides = [];
    // What has no back of its own is drawn from behind as well.
    private static Shader Open(Shader front)
    {
        lock (OpenSides) return OpenSides.TryGetValue(front, out var both) ? both : OpenSides[front] = NativeHold.Keep(new Shader { Code = front.Code.Replace("render_mode ", "render_mode cull_disabled, ", StringComparison.Ordinal) });
    }

    /// <summary>Makes everything about a dressed model darker but what glows.</summary>
    internal static void Darken(Node3D instance, float share)
    {
        foreach (var finish in Finishes(instance).Select(at => at.Finish).Distinct())
            if (finish.GetShaderParameter("glow").AsSingle() == 0 && finish.GetShaderParameter("paint") is { VariantType: Variant.Type.Color } paint)
                finish.SetShaderParameter("paint", (paint.AsColor().SrgbToLinear() * share).LinearToSrgb() with { A = 1 });
    }

    /// <summary>Puts coloured glass in leads where a dressed model has its lit panes.</summary>
    internal static void Stain(Node3D instance, Func<ShaderMaterial, ShaderMaterial> glass)
    {
        foreach (var (part, surface, finish) in Finishes(instance).ToArray())
            if (finish.GetShaderParameter("glow").AsSingle() > 0) part.SetSurfaceOverrideMaterial(surface, glass(finish));
    }

    internal static ShaderMaterial Stained(ShaderMaterial pane, Color colour)
    {
        const float glow = 1.5f;
        var glass = NativeHold.Keep((ShaderMaterial)pane.Duplicate());
        glass.SetShaderParameter("paint", colour);
        glass.SetShaderParameter("glow", glow);
        glass.SetShaderParameter("stained_glass", true);
        return glass;
    }

    private static IEnumerable<(MeshInstance3D Part, int Surface, ShaderMaterial Finish)> Finishes(Node3D instance) =>
        from part in instance.FindChildren("*", "MeshInstance3D", true, false).Prepend(instance).OfType<MeshInstance3D>()
        where part.Mesh is not null
        from surface in Enumerable.Range(0, part.Mesh.GetSurfaceCount())
        where part.GetActiveMaterial(surface) is ShaderMaterial
        select (part, surface, (ShaderMaterial)part.GetActiveMaterial(surface));

    internal static void Dress(Node3D instance, StandardMaterial3D substrate, Dictionary<(ulong, ulong), ShaderMaterial> cache,
        StandardMaterial3D? hardware = null, StandardMaterial3D? wood = null)
    {
        foreach (var part in instance.FindChildren("*", "MeshInstance3D", true, false).Prepend(instance).OfType<MeshInstance3D>())
            for (var i = 0; i < part.Mesh.GetSurfaceCount(); i++)
            {
                var color = part.GetActiveMaterial(i) as StandardMaterial3D ??
                    throw new InvalidDataException("Architecture mesh needs a physical material.");
                var timber = color.ResourceName is "Weathered wood" or "Varnished oak" or "Pine end grain" or "Dry edge" or "Oiled timber";
                var cloth = color.ResourceName is "Frayed tweed" or "Worn teal wool" or "Mattress ticking" or "Coarse canvas";
                var paper = color.ResourceName is "Yellowed paper";
                var source = (timber ? wood : color.Metallic >= .32f ? hardware : null) ?? substrate;
                var key = (color.GetInstanceId(), source.GetInstanceId());
                if (!cache.TryGetValue(key, out var finish))
                {
                    finish = NativeHold.Keep(new ShaderMaterial { Shader = (color.ResourceName == "Wire glass" ? Glazing : WornSurface) is var front && color.CullMode == BaseMaterial3D.CullModeEnum.Disabled ? Open(front) : front, ResourceName = color.ResourceName });
                    finish.SetShaderParameter("paint", color.AlbedoColor);
                    finish.SetShaderParameter("rough", color.Roughness);
                    finish.SetShaderParameter("metal", color.Metallic);
                    var emission = color.ResourceName switch
                    {
                        "Amber glass" => 2.8f,
                        "Milk glass" => 2.1f,
                        "Alarm lens" => 3.15f,
                        "Cathode phosphor" => 1.74f,
                        _ => 0f
                    };
                    finish.SetShaderParameter("glow", emission);
                    finish.SetShaderParameter("texture_map", source.AlbedoTexture);
                    finish.SetShaderParameter("normal_texture", source.NormalTexture);
                    finish.SetShaderParameter("grain", source.Uv1Scale.X);
                    finish.SetShaderParameter("cloth", cloth);
                    finish.SetShaderParameter("aged_paper", paper);
                    finish.SetShaderParameter("joinery", timber);
                    finish.SetShaderParameter("fixed_stone", !cloth && !paper && !timber && color.Metallic < .10f && emission == 0 &&
                        color.ResourceName is not ("Rubber" or "Wire glass") &&
                        !source.ResourceName.EndsWith("/vmetal01.dds", StringComparison.OrdinalIgnoreCase));
                    cache.Add(key, finish);
                }
                part.SetSurfaceOverrideMaterial(i, finish);
            }
    }
}
