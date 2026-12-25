namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Leaves, wires and torn paper are cards with gaps cut out of their picture. Once a whole card is only a few dots large, its smallest pictures know
/// no gaps any more, merely how much of the card is there. Cutting at a fixed solidity would then take all of it or nothing: trees lose their leaves
/// and only bare wood is left. So from there on as many dots are drawn as there is leaf, each always at the same place in the world.
/// </summary>
/// <remarks>After Wyman and McGuire, "Hashed Alpha Testing", 2017. The pictures larger than that are prepared by <c>FalloutLeafPicture</c>.</remarks>
internal static class NativeLeafGaps
{
    internal const string ShaderSource = """
        float leaf_dice(vec3 cell) {
            vec3 mixed = fract(cell * 0.1031); mixed += dot(mixed, mixed.zyx + 31.32);
            return fract((mixed.x + mixed.y) * mixed.z);
        }
        // Dice as fine as the dots of the screen. They lie still in the world, and going nearer blends slowly from coarser to finer ones.
        float leaf_chance(vec3 spot) {
            float finer = -log2(max(max(length(dFdx(spot)), length(dFdy(spot))), 0.00001)); float between = fract(finer);
            float chance = mix(leaf_dice(floor(spot * exp2(floor(finer)))), leaf_dice(floor(spot * exp2(floor(finer) + 1.0))), between);
            // Two dice mixed fall into the middle too often. This makes every share as likely as any other again.
            float rarer = max(min(between, 1.0 - between), 0.0001);
            float low = chance * chance / (2.0 * rarer * (1.0 - rarer)); float high = 1.0 - (1.0 - chance) * (1.0 - chance) / (2.0 * rarer * (1.0 - rarer));
            return clamp(chance < rarer ? low : chance < 1.0 - rarer ? (chance - 0.5 * rarer) / (1.0 - rarer) : high, 0.001, 0.999);
        }
        // How solid a dot has to be to be drawn. What is mixed with whatever lies behind it needs no dice for that.
        float leaf_least(float usual, float level, ivec2 size, vec3 spot, bool mixes) {
            float few = smoothstep(-5.0, -3.0, level - log2(float(max(size.x, size.y))));
            return few <= 0.0 ? usual : mix(usual, mixes ? 0.0 : leaf_chance(spot), few);
        }
        """;
}
