using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>Fire that is seen close by: tongues that lick upward, keep their colour and never turn into a white patch.</summary>
internal static class ClassicFilmFire
{
    private const string Burning = """
        shader_type spatial;
        render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
        uniform float own;
        uniform float power;

        float spot(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
        float grain(vec2 p) {
            vec2 c = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(spot(c), spot(c + vec2(1, 0)), f.x), mix(spot(c + vec2(0, 1)), spot(c + vec2(1, 1)), f.x), f.y);
        }
        float layers(vec2 p) {
            float sum = 0., share = .5;
            for (int turn = 0; turn < 4; turn++) { sum += grain(p) * share; p = p * 2.03 + 7.; share *= .5; }
            return sum;
        }

        // It stands upright and turns to whoever looks at it.
        void vertex() {
            vec3 right = normalize(cross(vec3(0., 1., 0.), INV_VIEW_MATRIX[2].xyz));
            MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(right, 0.), vec4(0., 1., 0., 0.), vec4(normalize(cross(right, vec3(0., 1., 0.))), 0.), MODEL_MATRIX[3]);
        }

        void fragment() {
            float up = 1. - UV.y, across = UV.x * 2. - 1., time = TIME + own;
            across += (grain(vec2(up * 2.4 - time * 1.9, own)) - .5) * up * 1.3;
            float body = 1. - abs(across) / mix(.72, .10, pow(up, .8));
            float tongues = layers(vec2(across * 2.2 + own, up * 1.7 - time * 2.3));
            float heat = clamp(body * 1.25 + (tongues - .52) * 2.2 - up * .75, 0., 1.) * smoothstep(0., .07, up);
            vec3 colour = mix(vec3(.42, .035, .004), vec3(1., .30, .035), smoothstep(0., .5, heat));
            colour = mix(colour, vec3(1.15, .72, .26), smoothstep(.5, 1., heat));
            ALBEDO = colour * power;
            ALPHA = smoothstep(0., .35, heat);
        }
        """;

    private static readonly Lazy<Shader> Shader = new(() => NativeHold.Keep(new Shader { Code = Burning }));

    /// <param name="at">The foot of the flames.</param>
    /// <param name="high">How high they reach, in metres.</param>
    internal static Node3D Flames(Vector3 at, float high, float power = 1)
    {
        var fire = new Node3D { Position = at };
        // Two sheets of flame that move apart from each other look like one body of fire.
        foreach (var (aside, share, own) in new[] { (-.11f, .82f, 3.1f), (.07f, 1f, 11.7f) })
        {
            var look = NativeHold.Keep(new ShaderMaterial { Shader = Shader.Value });
            look.SetShaderParameter("own", own + at.X * 1.7f + at.Z);
            look.SetShaderParameter("power", power);
            var size = new Vector2(.62f, 1) * high * share;
            fire.AddChild(new MeshInstance3D
            {
                Position = new(aside * high, size.Y / 2, 0),
                Mesh = NativeHold.Keep(new QuadMesh { Size = size, Material = look }),
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
        }
        return fire;
    }
}
