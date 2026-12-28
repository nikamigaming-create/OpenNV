using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>How the ground and the walls of a mission are drawn. All of it can be cut away above a height.</summary>
internal static class TacticsSurfaces
{
    private const string Spatial = "shader_type spatial;\n";

    private const string Head = """
        uniform sampler2DArray stuffs : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2DArray reliefs : filter_linear_mipmap_anisotropic, repeat_enable;
        // Of every stuff: how wide and high its picture is, how rough and how metallic it is. A picture less than nothing wide is folded back where it ends.
        uniform vec4 ways[32];
        // Its relief, whether it was laid in rows, how far the painted colours show through, and its contrast.
        uniform vec4 habits[32];
        uniform float cut_above = 1000.;
        // Measured from where the mission begins, so that nothing slides when it is moved.
        varying vec3 place;
        varying vec3 facing;
        varying float elevation;

        // Where on the picture of a stuff a place of a surface lies.
        vec2 on_picture(vec2 metres, int stuff) {
            vec2 p = metres / abs(ways[stuff].xy);
            return ways[stuff].x > 0. ? p : 1. - abs(mod(p, 2.) - 1.);
        }
        // A reflected crop changes both the tangent frame and the footprint
        // of a pixel. Derive the sign before folding, even at negative metres.
        vec2 orientation(vec2 metres, int stuff) {
            vec2 p = metres / abs(ways[stuff].xy);
            return ways[stuff].x > 0. ? vec2(1.) : 1. - 2. * step(vec2(1.), mod(p, 2.));
        }
        vec3 usual(int stuff) { return textureLod(stuffs, vec3(.5, .5, float(stuff)), 9.).rgb; }
        // The two directions in which a surface is measured, by the way it faces.
        void measures(vec3 way, out vec3 across, out vec3 down) {
            vec3 size = abs(way);
            across = size.y > .7 || size.z >= size.x ? vec3(1., 0., 0.) : vec3(0., 0., 1.);
            down = size.y > .7 ? vec3(0., 0., 1.) : vec3(0., -1., 0.);
        }

        """;

    private const string Solid = Spatial + Head + """
        uniform sampler2D painted : source_color, filter_linear_mipmap;
        // How far the painter's strokes are blurred, for every stuff.
        uniform float blurs[32];
        varying flat int stuff;

        void vertex() {
            place = VERTEX;
            elevation = (MODEL_MATRIX * vec4(VERTEX, 1.)).y;
            facing = NORMAL;
            stuff = int(UV2.x + .5);
        }

        void fragment() {
            if (elevation > cut_above) discard;
            vec3 across, down;
            measures(facing, across, down);
            vec2 metres = vec2(dot(place, across), dot(place, down)), at = on_picture(metres, stuff), span = abs(ways[stuff].xy);
            vec2 flip = orientation(metres, stuff);
            vec3 colour = textureGrad(stuffs, vec3(at, float(stuff)), dFdx(metres) * flip / span, dFdy(metres) * flip / span).rgb;
            vec4 bump = textureGrad(reliefs, vec3(at, float(stuff)), dFdx(metres) * flip / span, dFdy(metres) * flip / span);
            vec3 guide = textureLod(painted, UV, blurs[stuff]).rgb;
            float share = habits[stuff].z;
            colour = mix(vec3(1.), colour / max(usual(stuff), vec3(.01)), habits[stuff].w);
            ALBEDO = colour * mix(usual(stuff), guide, share) * UV2.y;
            vec2 lean = (bump.xy * 2. - 1.) * flip * habits[stuff].x;
            NORMAL = normalize((VIEW_MATRIX * vec4(facing + across * lean.x + down * lean.y, 0.)).xyz);
            ROUGHNESS = clamp(ways[stuff].z - (bump.a - .3) * .25, .2, 1.);
            METALLIC = ways[stuff].w;
            SPECULAR = .3;
        }
        """;

    /// <summary>Open ground of up to sixteen stuffs, which every corner has its shares of.</summary>
    private const string Loose = """
        varying vec4 first;
        varying vec4 second;
        varying vec4 third;
        varying vec4 fourth;

        // A stuff as it lies there. Loose stuff lies in patches, each from somewhere else of its picture.
        void lay_stuff(int stuff, vec2 metres, mat2 steps, Patches from, out vec3 colour, out vec2 lean) {
            vec2 span = abs(ways[stuff].xy); float layer = float(stuff);
            vec4 bump;
            if (habits[stuff].y > .5) {
                vec3 at = vec3(on_picture(metres, stuff), layer);
                vec2 flip = orientation(metres, stuff);
                colour = textureGrad(stuffs, at, steps[0] * flip / span, steps[1] * flip / span).rgb;
                bump = textureGrad(reliefs, at, steps[0] * flip / span, steps[1] * flip / span);
                lean = (bump.xy * 2. - 1.) * flip;
            } else {
                vec2 p = metres / span.x; mat2 near = steps / span.x;
                mat2 a = from.turn_one * near, b = from.turn_two * near, c = from.turn_three * near;
                vec3 one = vec3(from.turn_one * p + from.one, layer), two = vec3(from.turn_two * p + from.two, layer), three = vec3(from.turn_three * p + from.three, layer);
                colour = textureGrad(stuffs, one, a[0], a[1]).rgb * from.shares.x + textureGrad(stuffs, two, b[0], b[1]).rgb * from.shares.y + textureGrad(stuffs, three, c[0], c[1]).rgb * from.shares.z;
                lean = (textureGrad(reliefs, one, a[0], a[1]).xy * 2. - 1.) * from.turn_one * from.shares.x + (textureGrad(reliefs, two, b[0], b[1]).xy * 2. - 1.) * from.turn_two * from.shares.y
                    + (textureGrad(reliefs, three, c[0], c[1]).xy * 2. - 1.) * from.turn_three * from.shares.z;
            }
            colour = mix(vec3(1.), colour / max(usual(stuff), vec3(.01)), habits[stuff].w);
            lean *= habits[stuff].x;
        }

        // The colour of the ground, and the way it faces with all its bumps.
        void loose_ground(vec3 at, vec3 way, vec3 tint, out vec3 colour, out vec3 up, out float rough, out float metal) {
            vec3 across, down;
            measures(way, across, down);
            vec2 metres = vec2(dot(at, across), dot(at, down)); mat2 steps = mat2(dFdx(metres), dFdy(metres));
            // Where two stuffs meet, one reaches into the other in tongues and spots.
            float shares[16] = { first.x, first.y, first.z, first.w, second.x, second.y, second.z, second.w,
                                 third.x, third.y, third.z, third.w, fourth.x, fourth.y, fourth.z, fourth.w };
            float ragged = field(metres * .9) * .7 + grain(metres * 6.) * .3;
            int most = 0, next = 0; float best = -1., other = -1.;
            for (int one = 0; one < 16; one++) {
                float share = shares[one] <= .004 ? 0. : shares[one] + (one % 2 == 0 ? ragged - .5 : .5 - ragged) * .9 * min(1., shares[one] * 4.);
                if (share > best) { next = most; other = best; most = one; best = share; } else if (share > other) { next = one; other = share; }
            }
            Patches from = patches_at(metres);
            vec2 lean; lay_stuff(most, metres, steps, from, colour, lean);
            float reach = other <= 0. ? 0. : .5 * (1. - smoothstep(0., .16, best - other));
            if (reach > .004) { vec3 colour2; vec2 lean2; lay_stuff(next, metres, steps, from, colour2, lean2); colour = mix(colour, colour2, reach); lean = mix(lean, lean2, reach); }
            // Wind and feet have left lighter and darker ground.
            // The colours come as roots, for dark ones would show steps otherwise.
            colour *= tint * tint * mix(.84, 1.16, field(metres * .06 + 3.));
            up = normalize(way + across * lean.x + down * lean.y);
            rough = ways[most].z;
            metal = ways[most].w;
        }

        """;

    private const string LooseCorners = """
        void vertex() {
            place = VERTEX;
            elevation = (MODEL_MATRIX * vec4(VERTEX, 1.)).y;
            facing = NORMAL;
            first = CUSTOM0;
            second = CUSTOM1;
            third = CUSTOM2;
            fourth = CUSTOM3;
        }

        """;

    private const string Land = Spatial + Head + ClassicGroundPatches.Look + Loose + LooseCorners + """
        uniform bool only_from_below = false;

        void fragment() {
            if (elevation > cut_above) discard;
            // From a cellar the ground overhead is its earth ceiling. The back of a bank is never seen.
            float side = FRONT_FACING ? 1. : -1.;
            if (side < 0. && normalize(facing).y < .5 || only_from_below && side > 0.) discard;
            vec3 colour, up; float rough, metal;
            loose_ground(place, normalize(facing), COLOR.rgb, colour, up, rough, metal);
            ALBEDO = colour;
            NORMAL = side * normalize((VIEW_MATRIX * vec4(up, 0.)).xyz);
            ROUGHNESS = rough;
            METALLIC = metal;
            SPECULAR = .25;
        }
        """;

    // The ground of a mission goes over into that of the country it stands in, in tongues and spots as two stuffs do.
    private const string Seam = Spatial + Head + ClassicCountryLand.LandLook + Loose + LooseCorners + """
        // Where the mission begins in the country, how the cells of that lie, and the field the mission has to itself.
        uniform vec3 beginning;
        uniform vec2 map_east;
        uniform vec2 map_south;
        uniform vec4 own_field;
        uniform float seam;

        void fragment() {
            vec2 outside = max(max(own_field.xy - place.xz, place.xz - own_field.zw), vec2(0.));
            float ragged = field(place.xz * .35) * .7 + grain(place.xz * 3.) * .3;
            float country = smoothstep(.2, .7, length(outside) / seam + (ragged - .5) * .5) * smoothstep(0., .12, length(outside) / seam);
            country = max(country, smoothstep(.85, .97, length(outside) / seam));
            vec3 way = normalize(facing), colour = vec3(0.), up = way; float rough = .95, metal = 0.;
            if (country < 1.) loose_ground(place, way, COLOR.rgb, colour, up, rough, metal);
            if (country > 0.) {
                vec3 on_land = place + beginning, ground, relief;
                float away = clamp(length(VERTEX) / 260., 0., 1.);
                land_look(vec2(dot(on_land.xz, map_east), dot(on_land.xz, map_south)), on_land.y, way, away, ground, relief);
                vec3 along = normalize(vec3(.8660254, 0., .5) - way * dot(way, vec3(.8660254, 0., .5)));
                vec2 lean = (relief.xy * 2. - 1.) * mix(.65, .12, sqrt(away));
                colour = mix(colour, ground, country);
                up = normalize(mix(up, normalize(way + along * lean.x + normalize(cross(way, along)) * lean.y), country));
                rough = mix(rough, .95, country);
                metal *= 1. - country;
            }
            ALBEDO = colour;
            NORMAL = normalize((VIEW_MATRIX * vec4(up, 0.)).xyz);
            ROUGHNESS = rough;
            METALLIC = metal;
            SPECULAR = mix(.25, .18, country);
        }
        """;

    private static readonly StringName CutAt = "cut_above", Painted = "painted";
    private static Shader? _solid, _land, _seam, _power;
    private const string Discharge = """
        shader_type spatial;
        render_mode unshaded, blend_add, depth_draw_never;
        uniform float cut_above = 1000.;
        varying float elevation;

        void vertex() {
            elevation = (MODEL_MATRIX * vec4(VERTEX, 1.)).y;
        }

        void fragment() {
            if (elevation > cut_above) discard;
            float facing = clamp(dot(normalize(NORMAL), VIEW), 0., 1.);
            vec3 tint = vec3(UV, UV2.x);
            ALBEDO = OUTPUT_IS_SRGB ? tint : pow(tint, vec3(2.2));
            ALPHA = UV2.y * facing * facing * facing;
        }
        """;

    private static Shader? _carved;

    internal static ShaderMaterial OfCarving(Texture2D page)
    {
        const string code = """
            shader_type spatial;
            uniform sampler2D painted : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
            uniform float cut_above = 1000.;
            varying float elevation;
            void vertex() {
                elevation = (MODEL_MATRIX * vec4(VERTEX, 1.)).y;
            }
            void fragment() {
                if (elevation > cut_above) discard;
                ALBEDO = texture(painted, UV).rgb;
                ROUGHNESS = .76;
                SPECULAR = .23;
            }
            """;
        var material = NativeHold.Keep(new ShaderMaterial { Shader = _carved ??= NativeHold.Keep(new Shader { Code = code }) });
        material.SetShaderParameter(Painted, page);
        return material;
    }

    internal static ShaderMaterial OfPower() => NativeHold.Keep(new ShaderMaterial
    {
        Shader = _power ??= NativeHold.Keep(new Shader { Code = Discharge }),
    });

    internal static ShaderMaterial OfSolids(TacticsStuffs stuffs, Texture2D sheet)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = _solid ??= NativeHold.Keep(new Shader { Code = Solid }) });
        material.SetShaderParameter(Painted, sheet);
        stuffs.Lend(material);
        return material;
    }

    /// <param name="ceiling">Whether this is the land as the ceiling of a cellar, which nobody sees from above.</param>
    internal static ShaderMaterial OfLand(TacticsStuffs stuffs, bool ceiling = false)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = _land ??= NativeHold.Keep(new Shader { Code = Land.Replace("shader_type spatial;", "shader_type spatial;\nrender_mode cull_disabled;", StringComparison.Ordinal) }) });
        material.SetShaderParameter("only_from_below", ceiling);
        stuffs.Lend(material);
        return material;
    }

    /// <summary>What lies between a mission and the country it stands in.</summary>
    /// <param name="beginning">Where in the country the mission begins.</param>
    /// <param name="field">What the mission has to itself, in its own metres.</param>
    internal static ShaderMaterial OfSeam(TacticsStuffs stuffs, ClassicCountryLand country, Vector3 beginning, Rect2 field, float width)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = _seam ??= NativeHold.Keep(new Shader { Code = Seam }) });
        stuffs.Lend(material);
        country.Lend(material);
        material.SetShaderParameter("beginning", beginning);
        material.SetShaderParameter("map_east", ClassicCountryTerrain.East / ClassicCountryTerrain.Metres);
        material.SetShaderParameter("map_south", ClassicCountryTerrain.South / ClassicCountryTerrain.Metres);
        material.SetShaderParameter("own_field", new Vector4(field.Position.X, field.Position.Y, field.End.X, field.End.Y));
        material.SetShaderParameter("seam", width);
        return material;
    }

    internal static void CutAbove(ShaderMaterial material, float? height) => material.SetShaderParameter(CutAt, height ?? 1000);
}
