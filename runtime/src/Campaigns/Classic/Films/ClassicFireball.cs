using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>How a ball of fire behaves.</summary>
/// <param name="Wide">How far it reaches from its middle, in metres.</param>
/// <param name="Bursts">How many seconds it needs to grow to most of that.</param>
/// <param name="Cools">After how many seconds most of its light is gone. 0 makes it a cloud of dust that never burned.</param>
/// <param name="Climbs">How many metres it rises in a second.</param>
/// <param name="Flat">How high it is for its width.</param>
/// <param name="Smoulders">How hot its clefts stay for good, from 0 to 1.</param>
internal readonly record struct ClassicBlaze(float Wide, float Bursts, float Cools, float Climbs = 0, float Flat = 1, float Smoulders = 0);

/// <summary>
/// A ball of fire that billows, white at first. Its outer lobes cool to smoke while the clefts between them still burn.
/// The moment alone decides how it looks, so a film can be shown from anywhere.
/// </summary>
internal sealed partial class ClassicFireball : MeshInstance3D
{
    private const string Billowing = """
        shader_type spatial;
        render_mode unshaded, shadows_disabled;
        uniform float heat;
        uniform float age;
        uniform float own;
        uniform vec3 smoke : source_color;
        uniform vec3 lit : source_color;
        uniform vec3 toward_light;
        varying vec3 way;
        varying float crest;

        float spot(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
        float grain(vec3 p) {
            vec3 c = floor(p), f = fract(p);
            f = f * f * (3. - 2. * f);
            vec4 near = vec4(spot(c), spot(c + vec3(1, 0, 0)), spot(c + vec3(0, 1, 0)), spot(c + vec3(1, 1, 0)));
            c.z += 1.;
            vec4 far = vec4(spot(c), spot(c + vec3(1, 0, 0)), spot(c + vec3(0, 1, 0)), spot(c + vec3(1, 1, 0)));
            vec4 both = mix(near, far, f.z);
            return mix(mix(both.x, both.y, f.x), mix(both.z, both.w, f.x), f.y);
        }
        // Round heads with sharp clefts between them, like a cauliflower.
        float lobes(vec3 p) { return min(1., abs(grain(p) * 2. - 1.) * 1.7); }

        void vertex() {
            way = normalize(VERTEX);
            vec3 at = way * 2.3 + vec3(own, own * .7 - age * .22, 0.);
            float large = lobes(at), small = lobes(at * 2.4 + 5.), least = lobes(at * 5.3 + 9.);
            crest = large * .50 + small * .32 + least * .18;
            VERTEX *= .66 + .26 * large + .15 * small + .05 * least;
        }

        void fragment() {
            vec3 at = way * 14. + vec3(own, own * .7 - age * .9, 0.);
            float fine = lobes(at) * .6 + lobes(at * 2.3) * .4;
            float head = crest * .68 + fine * .32;
            float warmth = heat * 2.3 - head * 1.5 * (1. - heat) - .12;
            // Without light of its own it shows the light from outside, darker in its clefts.
            float side = clamp(dot(way, toward_light) * .6 + .4, 0., 1.);
            vec3 colour = mix(smoke * (.4 + 1.2 * head), lit, side * side * smoothstep(.1, .75, head));
            // Where the smoke is thin, at its rim, the light shines through.
            float rim = pow(1. - abs(dot(NORMAL, VIEW)), 3.);
            colour += lit * rim * (.15 + .5 * side) * head;
            colour = mix(colour, vec3(.55, .05, .01), smoothstep(-.05, .22, warmth));
            colour = mix(colour, vec3(2.2, .55, .08), smoothstep(.18, .55, warmth));
            colour = mix(colour, vec3(5., 2.6, .8), smoothstep(.5, .95, warmth));
            colour = mix(colour, vec3(11., 9., 6.5), smoothstep(.9, 1.5, warmth));
            ALBEDO = colour;
        }
        """;

    private static readonly Lazy<Shader> Shader = new(() => NativeHold.Keep(new Shader { Code = Billowing }));

    private readonly ClassicBlaze _blaze;
    private readonly Vector3 _from;
    private readonly ShaderMaterial _look;

    /// <param name="light">The way to the light that falls on its smoke from outside.</param>
    internal ClassicFireball(Vector3 at, ClassicBlaze blaze, Vector3 light, Color smoke, Color lit)
    {
        (_blaze, _from) = (blaze, at);
        _look = NativeHold.Keep(new ShaderMaterial { Shader = Shader.Value });
        _look.SetShaderParameter("own", at.X * .37f + at.Y * .11f + blaze.Wide);
        _look.SetShaderParameter("smoke", smoke);
        _look.SetShaderParameter("lit", lit);
        _look.SetShaderParameter("toward_light", light.Normalized());
        Mesh = NativeHold.Keep(new SphereMesh { Radius = 1, Height = 2, RadialSegments = 180, Rings = 90, Material = _look });
        CastShadow = ShadowCastingSetting.Off;
        Show(-1);
    }

    /// <param name="since">How many seconds ago it burst. Below 0 it is not there yet.</param>
    internal void Show(float since)
    {
        Visible = since > 0;
        if (!Visible) return;
        var grown = 1 - MathF.Exp(-since / _blaze.Bursts * 2.2f) + .035f * since;
        Position = _from + Vector3.Up * (_blaze.Climbs * since);
        Scale = new Vector3(1, _blaze.Flat, 1) * _blaze.Wide * grown;
        _look.SetShaderParameter("age", since);
        _look.SetShaderParameter("heat", Math.Max(_blaze.Smoulders, _blaze.Cools > 0 ? 1 / (1 + 2.6f * since * since / (_blaze.Cools * _blaze.Cools)) : 0));
    }
}
