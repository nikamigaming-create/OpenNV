using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>One of our own cartoons or advertisements, drawn picture by picture.</summary>
/// <param name="Rate">Pictures a second.</param>
/// <param name="Throws">The colour that its light has in the room.</param>
internal sealed record ClassicPictureStrip(string Name, int Pictures, float Rate, Color Throws)
{
    internal static readonly ClassicPictureStrip
        Machine = new("machine", 6, 8, new("998463")),
        Door = new("door", 6, 6, new("8d866a")),
        VaultAdvertisement = new("vault_ad", 4, 4, new("7d7b6e")),
        Globe = new("globe", 16, 10, new("626e75")),
        NewsCard = new("news_night", 1, 1, new("2c2b29")),
        WarBonds = new("war_bonds", 3, 4, new("9d8261")),
        Car = new("car", 24, 10, new("8f6044")),
        Robot = new("robot", 6, 6, new("969083")),
        Title = new("leaving_title", 1, 1, new("9c9a95")),
        Rules = new("rules", 4, 4, new("7e7c78")),
        Eyes = new("eyes", 4, 3, new("92908b")),
        World = new("leaving_globe", 2, 1, new("808080")),
        GardenKit = new("garden_kit", 5, 3, new("817f7b")),
        WhiteHouse = new("white_house", 3, 4, new("908e89"));

    /// <param name="number">Which picture, from 1.</param>
    internal string Path(int number) => $"res://assets/classic/films/reels/{Name}-{number}.jpg";
}

/// <summary>What a screen shows from a moment on. Without a strip it is the picture that is taken live.</summary>
/// <param name="First">The picture it begins with, from 1.</param>
/// <param name="Last">The picture after which it begins again; 0 stands for the last there is.</param>
/// <param name="Once">Stay on the last picture instead of beginning again.</param>
internal readonly record struct ClassicShowing(float From, ClassicPictureStrip? Strip, int First = 1, int Last = 0, bool Once = false)
{
    /// <summary>The number of the picture that is due.</summary>
    internal int Due(float seconds)
    {
        var count = (Last > 0 ? Last : Strip!.Pictures) - First + 1;
        var passed = (int)(Math.Max(0, seconds - From) * Strip!.Rate);
        return First + (Once ? Math.Min(passed, count - 1) : passed % count);
    }
}

/// <summary>
/// Plays a programme of strips on the screen of a television or of a cinema. All pictures are fetched ahead on another
/// thread, so that none keeps the film waiting.
/// </summary>
internal sealed class ClassicPictureShow
{
    // A tube draws its picture in lines, rolls when the programme changes and has a curved glass before it. A cinema's
    // screen is cloth, and the strip runs through the projector with all its dust.
    private const string Shown = """
        shader_type spatial;
        uniform sampler2D picture : source_color, filter_linear_mipmap, repeat_disable;
        uniform float clock;
        uniform float power;
        uniform float changed;
        uniform float colour;
        uniform float torn;
        uniform bool tube;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        void fragment() {
            float tick = floor(clock * 24.);
            vec2 at = UV;
            if (tube) {
                vec2 out_ = at - .5;
                at = out_ * (.965 + .10 * dot(out_, out_)) + .5;
                at.x += (spot(vec2(floor(UV.y * 90.), tick)) - .5) * (.0012 + .05 * changed);
                at.y = fract(at.y + changed * changed * .8);
            } else {
                at += (vec2(spot(vec2(tick, 3.)), spot(vec2(tick, 8.))) - .5) * vec2(.0016, .0030);
                at.y = fract(at.y + torn * 1.4 * clock);
            }
            vec3 seen = texture(picture, at).rgb;
            seen = mix(vec3(dot(seen, vec3(.3, .59, .11))), seen, colour);
            // The old tube draws shadows black and never gets to white.
            if (tube) seen = pow(seen, vec3(1.7)) * vec3(.80, .83, .88);
            float grain = spot(floor(UV * vec2(512., 384.)) + tick * 17.3) - .5;
            seen += grain * (tube ? .012 + .07 * seen.g : .05);
            if (tube) {
                seen *= .84 + .16 * sin(UV.y * 1507.);
                seen *= 1. + .10 * smoothstep(.07, 0., abs(fract(UV.y + clock * .13) - .5));
            } else {
                for (int hair = 0; hair < 3; hair++) {
                    float stays = floor(clock * (1.7 + float(hair)));
                    float line = smoothstep(.0014, .0002, abs(UV.x - spot(vec2(float(hair), stays)) - .0006 * sin(UV.y * 9. + tick)));
                    seen *= 1. - .5 * line * step(.45, spot(vec2(stays, float(hair) + 4.)));
                }
                // The bare lamp: brightest a little below the middle, and one sees the weave of the cloth.
                float weave = .94 + .06 * sin(UV.x * 1900.) * sin(UV.y * 1400.);
                vec2 lamp = (UV - vec2(.5, .56)) * vec2(1., .85);
                seen = mix(seen, vec3(1.25, 1.06, .78) * weave * exp(-3.4 * dot(lamp, lamp)), clamp(torn, 0., 1.));
            }
            float beats = 1. - (tube ? .05 : .10) * spot(vec2(tick, 21.));
            vec2 rim = UV - .5;
            float falls = 1. - (tube ? .9 : .45) * dot(rim, rim);
            ALBEDO = tube ? vec3(.010, .012, .012) : vec3(.55, .53, .49);
            ROUGHNESS = tube ? .10 : .95;
            SPECULAR = tube ? .6 : .1;
            EMISSION = max(seen, 0.) * power * beats * falls;
        }
        """;

    // How long the picture rolls after the programme has changed.
    private const float Rolls = .4f;

    private readonly ClassicShowing[] _programme;
    private readonly Texture2D? _live;
    private readonly Dictionary<string, Texture2D> _pictures = [];
    private string _on = "";

    internal ShaderMaterial Look { get; } = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Shown }) });

    /// <param name="live">What is seen while the programme names no strip.</param>
    internal ClassicPictureShow(ClassicShowing[] programme, bool tube, float colour, Texture2D? live = null)
    {
        (_programme, _live) = (programme, live);
        foreach (var strip in programme.Select(row => row.Strip).OfType<ClassicPictureStrip>().Distinct())
            for (var number = 1; number <= strip.Pictures; number++) ResourceLoader.LoadThreadedRequest(strip.Path(number), nameof(Texture2D));
        Look.SetShaderParameter("tube", tube);
        Look.SetShaderParameter("colour", colour);
    }

    /// <summary>Puts on the picture of this moment and tells the light that it throws.</summary>
    /// <param name="torn">How far the strip has torn, from 0 to 1. Then only the lamp is left.</param>
    internal Color Show(float seconds, float power, float torn = 0)
    {
        var row = _programme[Math.Max(0, Array.FindLastIndex(_programme, showing => showing.From <= seconds))];
        Look.SetShaderParameter("clock", seconds);
        Look.SetShaderParameter("power", power);
        Look.SetShaderParameter("torn", torn);
        Look.SetShaderParameter("changed", Mathf.Clamp(1 - (seconds - row.From) / Rolls, 0, 1));
        var due = row.Strip?.Path(row.Due(seconds)) ?? "live";
        if (due != _on) Look.SetShaderParameter("picture", row.Strip is null ? _live! : Fetched(due));
        _on = due;
        var beats = .95f + .05f * Mathf.Sin(seconds * 57) * Mathf.Sin(seconds * 23);
        return (row.Strip?.Throws ?? new Color("7c8084")).Lerp(new Color("fff0d2"), torn) * (power * beats);
    }

    private Texture2D Fetched(string path)
    {
        if (_pictures.TryGetValue(path, out var picture)) return picture;
        picture = ResourceLoader.LoadThreadedGet(path) as Texture2D ?? throw new FileNotFoundException("A reel lacks a picture.", path);
        _pictures.Add(path, NativeHold.Keep(picture));
        return picture;
    }
}
