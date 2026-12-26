using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What the mutants are made in: a thick green fluid that shines by itself, turns over slowly, throws bubbles and takes in whatever falls.</summary>
internal sealed partial class ClassicVatFluid(int fineness) : MeshInstance3D
{
    internal const float Radius = 2.29f, Shines = .30f;

    private const string Thick = """
        shader_type spatial;
        uniform vec3 deep : source_color;
        uniform vec3 bright : source_color;
        uniform float power;
        // Where something fell in, how hard, and how many seconds ago. The same for something that stands in the fluid and moves.
        uniform vec4 fell;
        uniform vec4 stands;
        varying vec2 at;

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
        // The fluid drags itself along: noise that is bent by slower noise.
        vec2 dragged(vec2 p) {
            float time = TIME * .10;
            return p + .55 * vec2(layers(p * .9 + time, 3), layers(p * .9 + 5.2 - time * .8, 3));
        }
        // Rings run out from where something fell in, and the first of them is the highest.
        float rings(vec2 p, vec4 source) {
            float away = distance(p, source.xy), front = source.w * 1.05;
            float reached = smoothstep(front + .12, front - .10, away);
            float hole = -.9 * exp(-away * away * 16.) * exp(-source.w * 2.6) * smoothstep(0., .1, source.w);
            return source.z * (sin((front - away) * 13.) * reached * exp(-(front - away) * .9) * exp(-source.w * .42) / (1. + away * 1.4) * .15 + hole * .4);
        }
        // Small waves about something that stands in it, and the fluid that clings to its foot.
        float about(vec2 p, vec4 source) {
            float away = distance(p, source.xy);
            return source.z * (.028 * sin(away * 34. - TIME * 6.5) * exp(-away * 3.2) + .045 * exp(-away * away * 260.));
        }
        // A bubble swells up, stands as a dome and is gone, leaving a small ring.
        float bubbles(vec2 p, float each, float own) {
            vec2 q = p / each + own, cell = floor(q);
            float sum = 0.;
            float pick = spot(cell + own);
            float life = fract(TIME * mix(.10, .28, spot(cell + 3.7)) + pick * 9.);
            float wide = mix(.10, .36, pick * pick) * smoothstep(0., .55, life);
            vec2 middle = cell + .5 + (vec2(spot(cell + 1.3), spot(cell + 8.1)) - .5) * .28;
            float d = distance(q, middle) / max(wide, .001);
            float dome = sqrt(max(0., 1. - d * d)) * wide * step(life, .84);
            float ring = exp(-pow((d - 1. - (life - .84) * 7.) * 5., 2.)) * .05 * step(.84, life) * (1. - life) / .16;
            return (dome * .75 + ring) * each * step(.35, spot(cell + 5.5));
        }
        float height(vec2 p) {
            float rolls = (layers(dragged(p * 1.5), 4) - .5) * .085;
            // Where something stands the fluid is watched closely, and there only small bubbles come up.
            float quiet = 1. - stands.z;
            return rolls + rings(p, fell) + about(p, stands) + bubbles(p, .30, 0.) * quiet * .7 + bubbles(p, .13, 31.) * mix(.8, .3, stands.z);
        }
        void vertex() {
            at = VERTEX.xz;
            VERTEX.y += height(at);
        }
        void fragment() {
            if (length(at) > 2.29) discard;
            const float STEP = .007;
            float here = height(at);
            vec3 up = normalize(vec3(here - height(at + vec2(STEP, 0.)), STEP, here - height(at + vec2(0., STEP))));
            NORMAL = normalize((VIEW_MATRIX * vec4(up, 0.)).xyz);
            vec2 flow = dragged(at * 1.15);
            float body = layers(flow * 1.6, 5);
            float veins = 1. - abs(layers(flow * 2.3 + 4.1, 5) * 2. - 1.);
            float hot = smoothstep(.72, .97, veins) * smoothstep(.36, .62, layers(at * .8 + vec2(TIME * .05, 3.), 2));
            float scum = smoothstep(.56, .70, layers(flow * 2.9 + 12., 5));
            float edge = smoothstep(2.29, 1.95, length(at));
            float raised = clamp(here * 9., -.5, .8);
            vec3 shine = mix(deep, bright, smoothstep(.28, .72, body + raised * .4));
            shine = mix(shine, vec3(.50, .85, .30), hot * .45);
            shine *= mix(1., .34, scum) * mix(.55, 1., edge);
            ALBEDO = mix(mix(deep, bright, .4), shine, .4) * .27;
            EMISSION = shine * power * (1. + .7 * hot);
            ROUGHNESS = mix(.10, .45, scum);
            SPECULAR = .6;
        }
        """;

    private readonly ShaderMaterial _look = NativeHold.Keep(new ShaderMaterial { Shader = NativeHold.Keep(new Shader { Code = Thick }) });

    internal float Power { set => _look.SetShaderParameter("power", value); }

    public override void _Ready()
    {
        _look.SetShaderParameter("deep", new Color("123f0c"));
        _look.SetShaderParameter("bright", new Color("5a9c40"));
        Mesh = NativeHold.Keep(new PlaneMesh { Size = Vector2.One * Radius * 2, SubdivideWidth = fineness, SubdivideDepth = fineness, Material = _look });
        CastShadow = ShadowCastingSetting.Off;
        Power = Shines;
        Still();
    }

    private void Still()
    {
        _look.SetShaderParameter("fell", Vector4.Zero);
        _look.SetShaderParameter("stands", Vector4.Zero);
    }

    /// <summary>Something fell in at a place of the hall, so many seconds ago.</summary>
    internal void Fallen(Vector3 where, float since)
    {
        var from = where - GlobalPosition;
        _look.SetShaderParameter("fell", since < 0 ? Vector4.Zero : new(from.X, from.Z, 1, since));
    }

    /// <summary>Something stands in the fluid at a place of the hall and stirs it, by 0 to 1.</summary>
    internal void Stirred(Vector3 where, float how)
    {
        var from = where - GlobalPosition;
        _look.SetShaderParameter("stands", new Vector4(from.X, from.Z, how, 0));
    }

    /// <summary>A drop of the fluid, for what drips and splashes.</summary>
    internal static StandardMaterial3D Drop() => new() { AlbedoColor = new("2f8a18"), Roughness = .12f, EmissionEnabled = true, Emission = new("2fa81a"), EmissionEnergyMultiplier = .22f };
}
