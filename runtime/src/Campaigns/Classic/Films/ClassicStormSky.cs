using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>A night sky over open water whose clouds are lit by something that comes and goes: lightning, or a blast at the horizon.</summary>
internal sealed class ClassicStormSky
{
    private const string Heaven = """
        shader_type sky;
        uniform vec3 zenith : source_color;
        uniform vec3 horizon : source_color;
        uniform vec3 cloud : source_color;
        uniform vec3 light : source_color;
        uniform vec3 toward;
        uniform float cover;
        uniform float power;
        uniform float drift;
        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float smoke(vec2 p, int layers) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < layers; turn++) { sum += grain(p) * share; p = mat2(vec2(.8, .6), vec2(-.6, .8)) * p * 2.03 + 7.; share *= .5; }
            return sum;
        }
        float bank(vec2 p) { return smoothstep(1. - cover, 1.35 - cover, smoke(p + smoke(p * 1.6 + 4., 3) * .8, 6)); }
        void sky() {
            vec3 way = EYEDIR;
            float up = max(way.y, 0.);
            vec3 source = normalize(toward);
            float near = max(dot(way, source), 0.);
            vec3 colour = mix(horizon, zenith, 1. - exp(-up * 5.)) + light * power * (pow(near, 6.) * .10 + pow(near, 60.) * .35);
            // The clouds lie in one flat layer, so they draw together toward the horizon as real ones do.
            vec2 at = way.xz / (up + .09) * .62 + vec2(drift, drift * .3);
            float here = bank(at), beyond = bank(at + source.xz * .22);
            float lit = clamp(.25 + (here - beyond) * 1.6, 0., 1.) * (.25 + .75 * near * near);
            COLOR = mix(colour, cloud + light * power * lit * .55, here * smoothstep(-.01, .10, up) * .94);
        }
        """;

    private readonly ShaderMaterial _look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Heaven }) });

    /// <param name="cover">How much of the sky the clouds take, from 0 to 1.</param>
    internal ClassicStormSky(Color zenith, Color horizon, Color cloud, float cover)
    {
        _look.SetShaderParameter("zenith", zenith);
        _look.SetShaderParameter("horizon", horizon);
        _look.SetShaderParameter("cloud", cloud);
        _look.SetShaderParameter("cover", cover);
    }

    /// <summary>Sets what lights the clouds at this moment: from where, in which colour and how strongly.</summary>
    internal void Light(Vector3 toward, Color colour, float power)
    {
        _look.SetShaderParameter("toward", toward);
        _look.SetShaderParameter("light", colour);
        _look.SetShaderParameter("power", power);
    }

    internal void Drift(float way) => _look.SetShaderParameter("drift", way);

    /// <summary>The air under this sky. The water mirrors it afresh in every picture.</summary>
    internal Godot.Environment Air(float haze, Color far) => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Sky,
        Sky = NativeHold.Keep(new Sky { SkyMaterial = _look, ProcessMode = Sky.ProcessModeEnum.Realtime, RadianceSize = Sky.RadianceSizeEnum.Size256 }),
        AmbientLightSource = Godot.Environment.AmbientSource.Sky,
        AmbientLightEnergy = .25f,
        ReflectedLightSource = Godot.Environment.ReflectionSource.Sky,
        TonemapMode = Godot.Environment.ToneMapper.Aces,
        GlowEnabled = true,
        GlowIntensity = .7f,
        FogEnabled = true,
        FogDensity = haze,
        FogLightColor = far,
        FogSkyAffect = 0,
    };
}
