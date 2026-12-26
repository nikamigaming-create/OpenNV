using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Makes everything that is seen look like an old strip of film: black and white, scratched, dusty, never quite steady.</summary>
/// <param name="grey">0 is a hard print of black and white, 1 a tired one that knows only greys.</param>
/// <param name="soft">How far out of focus it was taken, in thousandths of its height.</param>
internal sealed partial class ClassicOldFilm(float grey = 0, float soft = 0) : CanvasLayer
{
    /// <summary>It lies over the picture and over what melts into it, and under what is written.</summary>
    private const int Above = 2;

    private const string Print = """
        shader_type canvas_item;
        uniform sampler2D picture : hint_screen_texture, filter_linear;
        uniform float clock;
        uniform float age;
        uniform float light;
        uniform float grey;
        uniform float soft;
        const int LINES = 6;
        const int SPECKS = 9;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        void fragment() {
            float tick = floor(clock * 12.);
            vec2 weave = (vec2(spot(vec2(tick, 1.)), spot(vec2(tick, 2.))) - .5) * vec2(.0010, .0022) * age;
            vec3 seen = texture(picture, SCREEN_UV + weave).rgb;
            // What was never quite in focus spreads into a small disc.
            vec3 spread = seen;
            for (int number = 0; number < 12; number++) {
                float turn = float(number) * 2.4, away = sqrt((float(number) + .5) / 12.) * soft * .001;
                spread += texture(picture, SCREEN_UV + weave + vec2(cos(turn) * SCREEN_PIXEL_SIZE.x / SCREEN_PIXEL_SIZE.y, sin(turn)) * away).rgb;
            }
            float print = dot(spread / 13., vec3(.34, .54, .12));
            float tired = .045 + .88 * pow(max(print, 0.), 1.);
            // An old print has deep black, few greys and a white that glares.
            print = pow(max(print, 0.), 1.25);
            print = mix(mix(print, smoothstep(.02, .92, print), .75), tired, grey);
            print += (spot(floor(FRAGCOORD.xy * .5) + tick * 31.7) - .5) * (.035 + .085 * print);
            vec2 wide = vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.);
            float dark = 0., bright = 0.;
            for (int number = 0; number < LINES; number++) {
                float own = float(number), stays = floor(clock * (1.1 + own * .83));
                float at = spot(vec2(own + 1., stays)) + .0009 * sin(UV.y * 7. + own + tick);
                float broken = step(.32, spot(vec2(floor(UV.y * 34. + own * 5.), stays + own)));
                float line = smoothstep(1.3, .3, abs(UV.x - at) / SCREEN_PIXEL_SIZE.x) * mix(.5, 1., broken);
                dark += line * step(.42, spot(vec2(stays, own + 11.)));
            }
            for (int number = 0; number < SPECKS; number++) {
                float own = float(number);
                vec2 from = (UV - vec2(spot(vec2(own, tick)), spot(vec2(tick + 5., own)))) * wide;
                float turn = spot(vec2(own + 3., tick)) * 6.28;
                from = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * from;
                from.y += .18 * sin(from.x * 160.) * .02;
                float size = .0015 + .0022 * spot(vec2(tick, own + 7.));
                float speck = smoothstep(1., .4, length(from / vec2(size * (number < 4 ? 5. : 1.), size * (number < 4 ? .35 : 1.))));
                if (number % 3 == 0) bright += speck; else dark += speck;
            }
            print = print * (1. - .62 * min(dark, 1.)) + .45 * min(bright, 1.);
            print *= 1. - .07 * spot(vec2(tick, 40.)) - .05 * spot(vec2(floor(clock * 2.), 41.));
            vec2 rim = UV - .5;
            print *= 1. - .75 * dot(rim, rim);
            COLOR = vec4(mix(seen, print * vec3(1.02, 1., .955), age) * light, 1.);
        }
        """;

    private readonly ShaderMaterial _print = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Print }) });

    public override void _Ready()
    {
        _print.SetShaderParameter("grey", grey);
        _print.SetShaderParameter("soft", soft);
        Layer = Above;
        var sheet = new ColorRect { Material = _print, MouseFilter = Control.MouseFilterEnum.Ignore };
        sheet.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(sheet);
    }

    /// <param name="age">0 leaves the picture as it is, 1 makes it an old print.</param>
    /// <param name="light">0 is a black picture.</param>
    internal void Show(float seconds, float age, float light)
    {
        _print.SetShaderParameter("clock", seconds);
        _print.SetShaderParameter("age", age);
        _print.SetShaderParameter("light", light);
    }
}
