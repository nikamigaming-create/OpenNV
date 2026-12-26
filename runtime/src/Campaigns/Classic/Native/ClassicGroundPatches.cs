namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What every ground shader needs to lay pictures of loose stuff without a repeat.</summary>
internal static class ClassicGroundPatches
{
    internal const string Look = """

        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float field(vec2 p) { return grain(p) * .55 + grain(p * 2.7 + 5.) * .3 + grain(p * 7.1 + 9.) * .15; }

        // Stuff lies there in patches of a few metres, each from somewhere else in its picture, so that nothing ever stands in rows. Three patches
        // meet at a spot at most. (Heitz and Neyret, "By-Example Noise", 2018; the simple blending is Mikkelsen's, 2022)
        struct Patches { vec2 one; vec2 two; vec2 three; vec3 shares; mat2 turn_one; mat2 turn_two; mat2 turn_three; };
        mat2 turned(vec2 by) { float a = by.x * 6.2832; return mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))); }
        vec2 elsewhere(vec2 c) { return fract(sin(vec2(dot(c, vec2(127.1, 311.7)), dot(c, vec2(269.5, 183.3)))) * 43758.5453); }
        Patches patches_at(vec2 metres) {
            vec2 skewed = mat2(vec2(1., 0.), vec2(-.57735, 1.1547)) * metres / 4.6, corner = floor(skewed); vec2 inside = skewed - corner; float third = 1. - inside.x - inside.y;
            float over = step(third, 0.), turn = 2. * over - 1.; vec3 near = vec3(-third * turn, over - inside.y * turn, over - inside.x * turn); near *= near * near; near *= near;
            vec2 one = elsewhere(corner + over), two = elsewhere(corner + vec2(over, 1. - over)), three = elsewhere(corner + vec2(1. - over, over));
            return Patches(one, two, three, near / (near.x + near.y + near.z), turned(one), turned(two), turned(three));
        }

        """;
}
