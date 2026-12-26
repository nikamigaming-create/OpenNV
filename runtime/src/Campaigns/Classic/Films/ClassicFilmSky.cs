using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>The colours of an evening sky. Shaded and Lit are the two sides of its clouds, and Cover is how much of the sky they take, from 0 to 1. Blaze is how bright the sun itself stands in it, 0 when it is gone.</summary>
internal readonly record struct ClassicEvening(Color High, Color Low, Color Glow, Color Shaded, Color Lit, float Cover, float Blaze = 0);

/// <summary>Evening skies with clouds drawn out by the wind, for films that need another hour of the day than the game has.</summary>
internal static class ClassicFilmSky
{
    // The clouds lie on a flat ceiling, so they crowd together toward the horizon. Where a cloud is thinner toward the sun
    // than here, the light reaches it. What the sky lends to shiny things is only its plain colours.
    private const string Clouds = """
        shader_type sky;
        uniform vec3 high : source_color;
        uniform vec3 low : source_color;
        uniform vec3 glow : source_color;
        uniform vec3 shaded : source_color;
        uniform vec3 lit : source_color;
        uniform vec3 toward_sun;
        uniform float cover;
        uniform float blaze;

        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float layers(vec2 p, int count) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < count; turn++) { sum += grain(p) * share; p = mat2(vec2(.8, .6), vec2(-.6, .8)) * p * 2.03 + 7.; share *= .5; }
            return sum;
        }
        float cloud(vec2 at) {
            vec2 bend = vec2(layers(at * .8 + 3.1, 3), layers(at * .8 + 8.4, 3));
            float edge = mix(.66, .34, cover);
            return smoothstep(edge, edge + .26, layers(at * vec2(.55, 1.25) + bend * .8, 6));
        }

        void sky() {
            float up = max(EYEDIR.y, 0.);
            float near_sun = max(dot(EYEDIR, toward_sun), 0.);
            vec3 open = mix(low, high, pow(up, .55));
            open += glow * (.45 * pow(near_sun, 7.) + 1.6 * pow(near_sun, 90.));
            COLOR = open;
            if (!AT_CUBEMAP_PASS) {
                vec2 at = EYEDIR.xz / (up + .16) * 1.6 + vec2(TIME * .012, TIME * .004);
                float here = cloud(at), sunward = cloud(at + normalize(toward_sun.xz) * .22);
                float light = clamp(.30 + (here - sunward) * 1.5, 0., 1.);
                vec3 body = mix(shaded, lit, light) + glow * pow(near_sun, 10.) * (1.1 - here);
                COLOR = mix(open, body, here * smoothstep(0., .10, EYEDIR.y));
                // The sun burns through whatever hangs before it.
                COLOR += glow * blaze * (6. * smoothstep(.99960, .99985, near_sun) + 3. * pow(near_sun, 700.) + .5 * pow(near_sun, 60.));
            }
        }
        """;

    /// <param name="sun">The way to the sun. The sky glows there, whether the sun itself is lit or already below the hills.</param>
    internal static Sky Evening(ClassicEvening evening, Vector3 sun)
    {
        var look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Clouds }) });
        look.SetShaderParameter("high", evening.High);
        look.SetShaderParameter("low", evening.Low);
        look.SetShaderParameter("glow", evening.Glow);
        look.SetShaderParameter("shaded", evening.Shaded);
        look.SetShaderParameter("lit", evening.Lit);
        look.SetShaderParameter("cover", evening.Cover);
        look.SetShaderParameter("blaze", evening.Blaze);
        look.SetShaderParameter("toward_sun", sun.Normalized());
        return NativeHold.Keep(new Sky { SkyMaterial = look, RadianceSize = Sky.RadianceSizeEnum.Size64, ProcessMode = Sky.ProcessModeEnum.Incremental });
    }
}
