using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What a town is built of, in the order in which the painter of the town surfaces lays the surfaces out.</summary>
internal enum ClassicTownStuff { Iron, Timber, Ply, Adobe, Concrete, Brick, Rubble, Ashlar, Steel, Hide, Lime, Felt, Gravel, Tiles, Earth, Boards }

/// <summary>How a face takes its surface: anywhere on it, or on from its neighbours along one of the two ways walls run.</summary>
internal enum ClassicTownLie { Loose, AlongX, AlongZ }

/// <summary>One coat for a face: its stuff, how it lies, its tint (white leaves the stuff as it was painted) and how open to the sky it is.</summary>
internal readonly record struct ClassicTownCoat(ClassicTownStuff Stuff, ClassicTownLie Lie, Color Tint, float Open = 1);

/// <summary>
/// The one material every wall and roof of a town wears. All surfaces lie in one stack of pictures, so a whole wall of
/// iron, timber and plaster is a single draw, near and far alike. The pictures are our own.
/// </summary>
internal static class ClassicTownSurface
{
    /// <summary>One repeat of every surface is this many metres wide and tall.</summary>
    internal const float Repeat = 3;

    private const string Colours = "res://assets/classic/materials/town/town_colour.webp";
    private const string Reliefs = "res://assets/classic/materials/town/town_relief.webp";

    private static readonly Lazy<Shader> Program = new(() => new Shader
    {
        Code = """
            shader_type spatial;
            render_mode diffuse_burley, cull_disabled;
            uniform sampler2DArray colours : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
            uniform sampler2DArray reliefs : filter_linear_mipmap_anisotropic, repeat_enable;
            uniform float repeat_metres = 3.0;
            uniform float shown = 1.0;
            uniform bool reveal_player = false;
            uniform vec3 player_world;
            uniform vec3 camera_world;
            uniform float reveal_radius = 1.25;
            varying vec3 world_position;
            varying float above_ground;
            varying float upright;
            varying vec2 metres;
            varying flat float stuff;

            void vertex() {
                world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
                above_ground = VERTEX.y;
                upright = 1.0 - abs(NORMAL.y);
                stuff = UV2.x;
                // A wall carries on where its neighbour stopped.
                float carried_on = UV2.y > 1.5 ? MODEL_MATRIX[3].z : UV2.y > 0.5 ? MODEL_MATRIX[3].x : 0.0;
                metres = UV + vec2(carried_on, 0.0);
            }

            bool in_the_way(vec3 at) {
                vec3 sight = camera_world - player_world;
                float along = dot(at - player_world, sight) / max(dot(sight, sight), 0.0001);
                float away = length(at - (player_world + clamp(along, 0.0, 1.0) * sight));
                return along > 0.0 && along < 0.98 && away < reveal_radius;
            }

            void fragment() {
                if (reveal_player && in_the_way(world_position)) discard;
                float speck = fract(52.9829189 * fract(dot(floor(FRAGCOORD.xy), vec2(0.06711056, 0.00583715))));
                if (speck >= shown) discard;

                vec2 place = vec2(metres.x, -metres.y) / repeat_metres;
                vec4 colour = texture(colours, vec3(place, stuff));
                vec4 relief = texture(reliefs, vec3(place, stuff));

                // The same surface once more and much larger: no two stretches of it have weathered alike.
                vec3 broad = textureLod(colours, vec3(place * 0.23 + 0.37, stuff), 4.0).rgb;
                vec3 usual = textureLod(colours, vec3(0.5, 0.5, stuff), 11.0).rgb;
                vec3 weather = clamp(broad / max(usual, vec3(0.004)), vec3(0.6), vec3(1.5));
                vec3 paint = colour.rgb * mix(vec3(1.0), weather, 0.45) * COLOR.rgb * 2.0;

                // Rain throws the ground up at the foot of a wall, and it stays there.
                float splash = (1.0 - smoothstep(0.02, 0.75, above_ground + (broad.g - usual.g) * 3.0)) * upright;
                paint = mix(paint, vec3(0.205, 0.150, 0.098) * (0.7 + colour.g), splash * 0.5);

                float depth = relief.b * COLOR.a;
                ALBEDO = paint * mix(0.55, 1.0, depth);
                NORMAL_MAP = vec3(relief.rg, 1.0);
                ROUGHNESS = mix(colour.a, 0.95, splash * 0.7);
                METALLIC = relief.a * 0.45 * (1.0 - splash);
                SPECULAR = 0.35;
                AO = depth;
                AO_LIGHT_AFFECT = 0.25;
            }
            """
    });

    /// <summary>Turns a material the scene already knows into the town's own. The scene goes on telling it who is hidden behind it.</summary>
    internal static Material Wear(Material known)
    {
        if (known is not ShaderMaterial material) return known;
        material.Shader = Program.Value;
        Fill(material);
        return material;
    }

    internal static ShaderMaterial New(float radius)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = Program.Value });
        material.SetShaderParameter("reveal_radius", radius);
        Fill(material);
        return material;
    }

    private static void Fill(ShaderMaterial material)
    {
        material.SetShaderParameter("colours", Load(Colours));
        material.SetShaderParameter("reliefs", Load(Reliefs));
        material.SetShaderParameter("repeat_metres", Repeat);
    }

    private static CompressedTexture2DArray Load(string path)
    {
        var layers = GD.Load<CompressedTexture2DArray>(path);
        if (layers is null || layers.GetLayers() != Enum.GetValues<ClassicTownStuff>().Length || !layers.HasMipmaps())
            throw new InvalidDataException($"Missing town material layers or mipmaps in {path}.");
        return NativeHold.Keep(layers);
    }
}
