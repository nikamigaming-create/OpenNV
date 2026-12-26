using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>A clear night with its stars, and the bright band of dust and light that runs through them.</summary>
internal static class ClassicStarSky
{
    // Every star has a cell of its own on one of the six sides of a cube, so none is cut and none is drawn out.
    private const string Night = """
        shader_type sky;
        uniform vec3 zenith : source_color;
        uniform vec3 horizon : source_color;
        uniform vec3 dust : source_color;
        float spot(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
        float grain(vec3 p) {
            vec3 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            vec2 next = vec2(0., 1.);
            return mix(mix(mix(spot(c), spot(c + next.yxx), f.x), mix(spot(c + next.xyx), spot(c + next.yyx), f.x), f.y),
                mix(mix(spot(c + next.xxy), spot(c + next.yxy), f.x), mix(spot(c + next.xyy), spot(c + next.yyy), f.x), f.y), f.z);
        }
        float smoke(vec3 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 5; turn++) { sum += grain(p) * share; p = p * 2.03 + 7.; share *= .5; }
            return sum;
        }
        vec3 stars(vec3 way, float cells, float seldom) {
            vec3 size = abs(way);
            float side = max(size.x, max(size.y, size.z));
            vec2 at = size.x == side ? way.zy / way.x : size.y == side ? way.xz / way.y : way.xy / way.z;
            float face = size.x == side ? sign(way.x) : size.y == side ? 2. * sign(way.y) : 3. * sign(way.z);
            vec2 cell = floor(at * cells);
            vec3 name = vec3(cell, face * 17. + cells);
            float shines = max(spot(name) - seldom, 0.) / (1. - seldom);
            vec2 middle = .25 + .5 * vec2(spot(name + 5.), spot(name + 11.));
            float away = length(fract(at * cells) - middle);
            vec3 tint = mix(vec3(1., .82, .66), vec3(.68, .78, 1.), spot(name + 23.));
            return tint * shines * shines * (smoothstep(.10, 0., away) + .10 * smoothstep(.25, 0., away) * shines);
        }
        void sky() {
            float up = max(EYEDIR.y, 0.);
            vec3 colour = mix(horizon, zenith, 1. - exp(-up * 4.));
            float band = exp(-pow(dot(EYEDIR, normalize(vec3(.62, -.34, .71))) * 2.6, 2.));
            float veil = smoothstep(.28, .8, smoke(EYEDIR * 3.4));
            float gap = smoothstep(.45, .75, smoke(EYEDIR * 6. + 9.));
            colour += dust * (band * veil * (1. - .7 * gap) + .10 * veil);
            if (!AT_CUBEMAP_PASS) {
                vec3 light = stars(EYEDIR, 34., .80) * 2.6 + stars(EYEDIR, 90., .72) * .9 + stars(EYEDIR, 190., .55) * .5 * (.25 + band);
                colour += light * smoothstep(.0, .14, up) * (1. - .55 * gap * band);
            }
            COLOR = colour;
        }
        """;

    /// <param name="dust">The colour of the bright band.</param>
    internal static Sky Over(Color zenith, Color horizon, Color dust)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Night }) });
        look.SetShaderParameter("zenith", zenith);
        look.SetShaderParameter("horizon", horizon);
        look.SetShaderParameter("dust", dust);
        return NativeHold.Keep(new Sky { SkyMaterial = look, RadianceSize = Sky.RadianceSizeEnum.Size128, ProcessMode = Sky.ProcessModeEnum.Quality });
    }
}
