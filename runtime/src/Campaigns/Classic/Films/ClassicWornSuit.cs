using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The vault suit after a long way: its blue is washed out, the number is painted large over the whole back, dust lies on
/// it, the right sleeve is torn off and the arm below is scratched and bandaged. Only the body that it is given wears it so.
/// </summary>
internal sealed class ClassicWornSuit
{
    private static readonly string[] Pieces = ["Body", "Arms"];

    private const string Worn = """
        shader_type spatial;
        uniform sampler2D colour_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D bump_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
        // The way from the world to somebody's back: X to their right, Y up, Z out of the back.
        uniform mat4 to_back;
        uniform vec3 shoulder;
        uniform vec3 elbow;
        uniform vec3 wrist;
        varying vec3 place;
        varying vec3 out_of;

        const float TORN = .42, SLEEVE = .085, BACK_HIGH = 1.27;

        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p);
            f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float bar(vec2 p, vec2 a, vec2 b) {
            vec2 way = b - a;
            return length(p - a - way * clamp(dot(p - a, way) / dot(way, way), 0., 1.));
        }
        // How far a place on the back is from the middle of the brush stroke that drew the number.
        float one(vec2 p) { return min(bar(p, vec2(0., -.15), vec2(0., .15)), bar(p, vec2(0., .15), vec2(-.035, .105))); }
        float three(vec2 p) {
            const vec2 middle = vec2(-.004, -.060);
            const float wide = .090, begins = 1.45, ends = -2.45;
            vec2 from = p - middle;
            float angle = atan(from.y, from.x);
            vec2 low_end = middle + wide * vec2(cos(ends), sin(ends));
            float bowl = angle < begins && angle > ends ? abs(length(from) - wide) : length(p - low_end);
            return min(bowl, min(bar(p, vec2(-.070, .150), vec2(.066, .150)), bar(p, vec2(.066, .150), vec2(.006, .030))));
        }

        // X is how far along the arm a place lies: 0 at the shoulder, 1 at the elbow, 2 at the wrist. Y is how far from its bone.
        vec2 on_arm(vec3 at) {
            vec3 upper = elbow - shoulder, lower = wrist - elbow;
            float u = clamp(dot(at - shoulder, upper) / dot(upper, upper), 0., 1.), w = clamp(dot(at - elbow, lower) / dot(lower, lower), 0., 1.);
            float to_upper = distance(at, shoulder + upper * u), to_lower = distance(at, elbow + lower * w);
            return to_upper < to_lower ? vec2(u, to_upper) : vec2(1. + w, to_lower);
        }

        void vertex() {
            place = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
            out_of = normalize(MODEL_NORMAL_MATRIX * NORMAL);
        }

        void fragment() {
            vec3 cloth = texture(colour_map, UV).rgb;
            vec3 back = (to_back * vec4(place, 1.)).xyz;
            vec3 facing = mat3(to_back) * normalize(out_of);
            float behind = smoothstep(.05, .35, facing.z);
            float light = dot(cloth, vec3(.3, .55, .15));
            float fine = grain(UV * 90.), blotches = grain(UV * 14.) * .5 + grain(UV * 37.) * .3 + fine * .2;

            // Whatever is blue is the suit, and so is the small number that it came with.
            float blue = smoothstep(.02, .22, (cloth.b - cloth.r) / (max(cloth.b, cloth.r) + .004));
            float small = behind * step(abs(back.x), .15) * step(.04, back.y) * step(back.y, .29) * smoothstep(.25, .5, (cloth.r - cloth.b) / (cloth.r + .004));
            float suit = max(blue, small);
            float shade = mix(clamp(light * 9., 0., 1.), .45, small);

            // Paint and dye wear off in streaks that run down the cloth.
            float streaks = grain(vec2(back.x * 70., back.y * 9.)) * .55 + grain(vec2(back.x * 170., back.y * 30.)) * .45;
            float faded = smoothstep(.45, .80, streaks * .6 + blotches * .5);
            vec3 dyed = mix(vec3(.010, .026, .075), vec3(.060, .135, .300), shade);
            dyed = mix(dyed, vec3(.150, .220, .320), faded * .55);
            vec3 colour = mix(cloth, dyed, suit);

            float stroke = min(one(back.xy - vec2(-.085, .035)) - .024, three(back.xy - vec2(.055, .035)) - .026);
            float number = smoothstep(.002, -.002, stroke + .004 * (fine - .5)) * behind * suit;
            number *= .94 - .60 * smoothstep(.55, .78, streaks) - .25 * smoothstep(.6, .8, blotches);
            colour = mix(colour, mix(vec3(.42, .33, .012), vec3(.70, .56, .035), shade), max(number, 0.));

            // Dust: on the legs most, and on what looks upward.
            float much = .07 + .55 * smoothstep(.75, .05, back.y + BACK_HIGH) + .10 * smoothstep(.4, .9, out_of.y);
            colour = mix(colour, mix(vec3(.09, .08, .06), vec3(.34, .29, .21), blotches), clamp(much * smoothstep(.28, .72, blotches + much * .28), 0., .75));

            // The torn sleeve, the scratched arm and the dirty bandage round it.
            vec2 arm = on_arm(place);
            float round_it = atan(dot(place - elbow, to_back[0].xyz), dot(place - elbow, vec3(0., 0., 1.)));
            float edge = TORN + .10 * grain(vec2(round_it * 3., 2.)) + .05 * grain(vec2(round_it * 11., 5.));
            float bare = step(edge, arm.x) * step(arm.x, 1.97) * step(arm.y, SLEEVE);
            vec3 skin = mix(vec3(.17, .075, .04), vec3(.30, .15, .085), grain(place.xy * 30.) * .5 + light * 3.);
            float scratch = smoothstep(.90, .97, grain(vec2(arm.x * 26. + round_it * 3., round_it * 1.5)));
            skin = mix(skin, vec3(.16, .015, .010), scratch * .8);
            float winds = arm.x * 9. + round_it * .35;
            float lap = fract(winds);
            vec3 linen = mix(vec3(.17, .13, .09), vec3(.36, .30, .22), grain(vec2(floor(winds), 3.)) * .5 + fine * .5) * (.35 + .65 * smoothstep(0., .16, lap));
            linen = mix(linen, vec3(.13, .022, .012), smoothstep(.62, .80, grain(vec2(arm.x * 5., round_it * 1.3))) * .7);
            colour = mix(colour, mix(skin, linen, smoothstep(1.02, 1.05, arm.x)), bare);
            // The torn edge throws a little shadow on the skin.
            colour *= 1. - .6 * bare * smoothstep(edge + .06, edge, arm.x);

            ALBEDO = colour;
            NORMAL_MAP = texture(bump_map, UV).xyz;
            NORMAL_MAP_DEPTH = mix(1., .4, bare);
            ROUGHNESS = mix(.62, .9, suit);
            SPECULAR = .25;
        }
        """;

    private readonly List<ShaderMaterial> _looks = [];
    private readonly Node3D _back = new(), _shoulder = new(), _elbow = new(), _wrist = new();

    internal ClassicWornSuit(ClassicPlayerBody hero)
    {
        foreach (var (mark, bone) in new[] { (_back, "Bip01 Spine2"), (_shoulder, "Bip01 R UpperArm"), (_elbow, "Bip01 R Forearm"), (_wrist, "Bip01 R Hand") })
            hero.Wear(mark, bone, Basis.Identity, Vector3.Zero);
        var shader = NativeHold.Keep(new Shader { Code = Worn });
        // Hair is made of thin sheets, and no dust lies on eyes; so only the suit is made anew.
        foreach (var mesh in hero.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().Where(mesh => Pieces.Any(piece => mesh.Name.ToString().Contains(piece, StringComparison.OrdinalIgnoreCase))))
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (Pictures(mesh.GetActiveMaterial(surface)) is not { } pictures) continue;
                var look = NativeHold.Keep(new ShaderMaterial { Shader = shader });
                look.SetShaderParameter("colour_map", pictures.Colour);
                if (pictures.Bumps is { } bumps) look.SetShaderParameter("bump_map", bumps);
                mesh.SetSurfaceOverrideMaterial(surface, look);
                _looks.Add(look);
            }
    }

    /// <summary>The number moves with the back and the bandage with the arm. To be called once the body has its pose.</summary>
    internal void Follow()
    {
        var back = new Projection(_back.GlobalTransform.AffineInverse());
        foreach (var look in _looks)
        {
            look.SetShaderParameter("to_back", back);
            look.SetShaderParameter("shoulder", _shoulder.GlobalPosition);
            look.SetShaderParameter("elbow", _elbow.GlobalPosition);
            look.SetShaderParameter("wrist", _wrist.GlobalPosition);
        }
    }

    private static (Texture2D Colour, Texture2D? Bumps)? Pictures(Material? material) => material switch
    {
        ShaderMaterial owned when owned.GetShaderParameter("base_map").AsGodotObject() is Texture2D colour => (colour, owned.GetShaderParameter("normal_map").AsGodotObject() as Texture2D),
        BaseMaterial3D { AlbedoTexture: { } colour } plain => (colour, plain.NormalTexture),
        _ => null,
    };
}
