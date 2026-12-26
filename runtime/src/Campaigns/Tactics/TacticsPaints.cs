using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>What the scenery is painted with: each sheet once for every way a tile is shown. All of it can be cut away above a height.</summary>
internal sealed class TacticsPaints
{
    private const string Head = """
        shader_type spatial;
        render_mode MODE specular_disabled;
        uniform sampler2D sheet : source_color, filter_linear_mipmap_anisotropic;
        uniform float cut_above = 1000.;
        varying float height;

        """;

    private const string BoxCorners = """
        void vertex() {
            height = (MODEL_MATRIX * vec4(VERTEX, 1.)).y;
        }

        """;

    // Every corner is given at the foot of its card. The card turns about its foot towards whoever looks.
    private const string CardCorners = """
        void vertex() {
            vec3 foot = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
            vec3 across = normalize(cross(vec3(0., 1., 0.), CAMERA_POSITION_WORLD - foot));
            VERTEX += across * UV2.x + vec3(0., UV2.y, 0.);
            height = foot.y;
        }

        """;

    private const string Dots = """
        void fragment() {
            CUT
            vec4 dot = texture(sheet, UV);
            ALBEDO = dot.rgb;
            HOLES
        }
        """;

    private const string Holes = "ALPHA = dot.a; ALPHA_SCISSOR_THRESHOLD = .5;", Cut = "if (height > cut_above) discard;";
    private static readonly StringName CutAt = "cut_above", Sheet = "sheet";

    // Only a view from above pays for leaving something out.
    private static readonly Dictionary<TacticsLook, (Shader All, Shader Below)> Programs = new()
    {
        [TacticsLook.Holed] = Both(Head.Replace("MODE", "") + BoxCorners + Dots.Replace("HOLES", Holes)),
        [TacticsLook.WallPaint] = Both(Head.Replace("MODE", "depth_draw_never,") + BoxCorners + Dots.Replace("HOLES", "ALPHA = dot.a;")),
        // Its clear dots are only the jagged rim of the picture, and a seam would show the light behind it.
        [TacticsLook.Whole] = Both(Head.Replace("MODE", "") + BoxCorners + Dots.Replace("HOLES", "")),
        [TacticsLook.Card] = Both(Head.Replace("MODE", "cull_disabled,") + CardCorners + Dots.Replace("HOLES", Holes)),
    };

    private readonly Dictionary<TacticsLook, ShaderMaterial[]> _materials;
    private bool _isCut;

    internal TacticsPaints(IEnumerable<ImageTexture> sheets)
    {
        var all = sheets.ToArray();
        _materials = Programs.ToDictionary(program => program.Key, program => all.Select(sheet => Paint(program.Value.All, sheet)).ToArray());
    }

    internal Material Of(int sheet, TacticsLook look) => _materials[look][sheet];

    internal void CutAbove(float? height)
    {
        var isCut = height is not null;
        foreach (var (look, materials) in _materials)
            foreach (var material in materials)
            {
                if (isCut != _isCut) material.Shader = isCut ? Programs[look].Below : Programs[look].All;
                if (height is { } above) material.SetShaderParameter(CutAt, above);
            }
        _isCut = isCut;
    }

    private static (Shader All, Shader Below) Both(string code) =>
        (NativeHold.Keep(new Shader { Code = code.Replace("CUT", "") }), NativeHold.Keep(new Shader { Code = code.Replace("CUT", Cut) }));

    private static ShaderMaterial Paint(Shader program, ImageTexture sheet)
    {
        var material = NativeHold.Keep(new ShaderMaterial { Shader = program });
        material.SetShaderParameter(Sheet, sheet);
        return material;
    }
}
