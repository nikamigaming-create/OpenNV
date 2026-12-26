using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>How the ground and the walls of a mission are drawn. All of it can be cut away above a height.</summary>
internal static class TacticsSurfaces
{
    private const string Head = """
        shader_type spatial;
        uniform sampler2DArray stuffs : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2DArray bumps : filter_linear_mipmap_anisotropic, repeat_enable;
        // Of every stuff: how wide and high its picture is, how rough and how metallic it is. A picture less than nothing wide is folded back where it ends.
        uniform vec4 ways[32];
        // Its relief, whether it was laid in rows, and how far the painted colours show through.
        uniform vec4 habits[32];
        uniform float cut_above = 1000.;
        varying vec3 place;
        varying vec3 facing;

        // Where on the picture of a stuff a place of a surface lies.
        vec2 on_picture(vec2 metres, int stuff) {
            vec2 p = metres / abs(ways[stuff].xy);
            return ways[stuff].x > 0. ? p : 1. - abs(mod(p, 2.) - 1.);
        }
        vec3 usual(int stuff) { return textureLod(stuffs, vec3(.5, .5, float(stuff)), 9.).rgb; }
        // The two directions in which a surface is measured, by the way it faces.
        void measures(vec3 way, out vec3 across, out vec3 down) {
            vec3 size = abs(way);
            across = size.y > .7 || size.z >= size.x ? vec3(1., 0., 0.) : vec3(0., 0., 1.);
            down = size.y > .7 ? vec3(0., 0., 1.) : vec3(0., -1., 0.);
        }

        """;

    private const string Solid = Head + """
        uniform sampler2D painted : source_color, filter_linear_mipmap;
        varying flat int stuff;

        void vertex() {
            place = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
            facing = NORMAL;
            stuff = int(UV2.x + .5);
        }

        void fragment() {
            if (place.y > cut_above) discard;
            vec3 across, down;
            measures(facing, across, down);
            vec2 metres = vec2(dot(place, across), dot(place, down)), at = on_picture(metres, stuff), span = abs(ways[stuff].xy);
            vec3 colour = textureGrad(stuffs, vec3(at, float(stuff)), dFdx(metres) / span, dFdy(metres) / span).rgb;
            vec4 bump = textureGrad(bumps, vec3(at, float(stuff)), dFdx(metres) / span, dFdy(metres) / span);
            // The painter's colours without his strokes.
            vec3 guide = textureLod(painted, UV, 3.).rgb;
            float share = habits[stuff].z;
            ALBEDO = colour / max(usual(stuff), vec3(.01)) * mix(usual(stuff), guide, share);
            vec2 lean = (bump.xy * 2. - 1.) * habits[stuff].x;
            NORMAL = normalize((VIEW_MATRIX * vec4(facing + across * lean.x + down * lean.y, 0.)).xyz);
            ROUGHNESS = clamp(ways[stuff].z - (bump.a - .3) * .25, .2, 1.);
            METALLIC = ways[stuff].w;
            SPECULAR = .3;
        }
        """;

    private const string Land = Head + ClassicGroundPatches.Look + """
        varying vec4 first;
        varying vec4 second;

        void vertex() {
            place = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
            facing = NORMAL;
            first = CUSTOM0;
            second = CUSTOM1;
        }

        // A stuff as it lies there. Loose stuff lies in patches, each from somewhere else of its picture.
        void lay(int stuff, vec2 metres, mat2 steps, Patches from, out vec3 colour, out vec2 lean) {
            vec2 span = abs(ways[stuff].xy); float layer = float(stuff);
            vec4 bump;
            if (habits[stuff].y > .5) {
                vec3 at = vec3(on_picture(metres, stuff), layer);
                colour = textureGrad(stuffs, at, steps[0] / span, steps[1] / span).rgb;
                bump = textureGrad(bumps, at, steps[0] / span, steps[1] / span);
                lean = bump.xy * 2. - 1.;
            } else {
                vec2 p = metres / span.x; mat2 near = steps / span.x;
                mat2 a = from.turn_one * near, b = from.turn_two * near, c = from.turn_three * near;
                vec3 one = vec3(from.turn_one * p + from.one, layer), two = vec3(from.turn_two * p + from.two, layer), three = vec3(from.turn_three * p + from.three, layer);
                colour = textureGrad(stuffs, one, a[0], a[1]).rgb * from.shares.x + textureGrad(stuffs, two, b[0], b[1]).rgb * from.shares.y + textureGrad(stuffs, three, c[0], c[1]).rgb * from.shares.z;
                lean = (textureGrad(bumps, one, a[0], a[1]).xy * 2. - 1.) * from.turn_one * from.shares.x + (textureGrad(bumps, two, b[0], b[1]).xy * 2. - 1.) * from.turn_two * from.shares.y
                    + (textureGrad(bumps, three, c[0], c[1]).xy * 2. - 1.) * from.turn_three * from.shares.z;
            }
            colour /= max(usual(stuff), vec3(.01));
            lean *= habits[stuff].x;
        }

        void fragment() {
            if (place.y > cut_above) discard;
            vec3 across, down;
            measures(normalize(facing), across, down);
            vec2 metres = vec2(dot(place, across), dot(place, down)); mat2 steps = mat2(dFdx(metres), dFdy(metres));
            // Where two stuffs meet, one reaches into the other in tongues and spots.
            float shares[8] = { first.x, first.y, first.z, first.w, second.x, second.y, second.z, second.w };
            float ragged = field(metres * .9) * .7 + grain(metres * 6.) * .3;
            int most = 0, next = 0; float best = -1., other = -1.;
            for (int one = 0; one < 8; one++) {
                float share = shares[one] <= .004 ? 0. : shares[one] + (one % 2 == 0 ? ragged - .5 : .5 - ragged) * .9 * min(1., shares[one] * 4.);
                if (share > best) { next = most; other = best; most = one; best = share; } else if (share > other) { next = one; other = share; }
            }
            Patches from = patches_at(metres);
            vec3 colour; vec2 lean; lay(most, metres, steps, from, colour, lean);
            float reach = other <= 0. ? 0. : .5 * smoothstep(.16, 0., best - other);
            if (reach > .004) { vec3 colour2; vec2 lean2; lay(next, metres, steps, from, colour2, lean2); colour = mix(colour, colour2, reach); lean = mix(lean, lean2, reach); }
            // Wind and feet have left lighter and darker ground.
            // The colours come as roots, for dark ones would show steps otherwise.
            ALBEDO = colour * COLOR.rgb * COLOR.rgb * mix(.84, 1.16, field(metres * .06 + 3.));
            NORMAL = normalize((VIEW_MATRIX * vec4(normalize(facing) + across * lean.x + down * lean.y, 0.)).xyz);
            ROUGHNESS = ways[most].z;
            METALLIC = ways[most].w;
            SPECULAR = .25;
        }
        """;

    private static readonly StringName CutAt = "cut_above", Painted = "painted";
    private static Shader? _solid, _land;

    internal static ShaderMaterial OfSolids(TacticsStuffs stuffs, Texture2D sheet)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = _solid ??= NativeHold.Keep(new Shader { Code = Solid }) });
        material.SetShaderParameter(Painted, sheet);
        stuffs.Lend(material);
        return material;
    }

    internal static ShaderMaterial OfLand(TacticsStuffs stuffs)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = _land ??= NativeHold.Keep(new Shader { Code = Land }) });
        stuffs.Lend(material);
        return material;
    }

    internal static void CutAbove(ShaderMaterial material, float? height) => material.SetShaderParameter(CutAt, height ?? 1000);
}
