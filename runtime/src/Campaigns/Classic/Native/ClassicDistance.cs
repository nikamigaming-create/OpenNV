using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Hands a thing over from its detailed to its simple form, and to nothing, by the distance from the eye alone. Both forms
/// stand there where they meet, and between them they always cover every point exactly once, so nothing jumps.
/// </summary>
internal static class ClassicDistance
{
    private const string Head = """

        uniform vec4 stands_from_to = vec4(-2., -1., 100000., 100001.);
        varying flat vec2 stands_share;
        """;
    private const string Place = """

            { float stands_far = distance(MAIN_CAM_INV_VIEW_MATRIX[3].xyz, MODEL_MATRIX[3].xyz); stands_share = vec2(smoothstep(stands_from_to.x, stands_from_to.y, stands_far), smoothstep(stands_from_to.z, stands_from_to.w, stands_far)); }
        """;
    private const string Sieve = """

            { float stands_grain = fract(52.9829189 * fract(dot(floor(FRAGCOORD.xy), vec2(.06711056, .00583715)))); if (stands_grain >= stands_share.x || stands_grain < stands_share.y) discard; }
        """;
    private static readonly Dictionary<string, Shader> Programs = [];

    /// <summary>The mesh, coming in between the first two distances and going out between the last two.</summary>
    internal static Mesh Between(Mesh mesh, float from, float whole, float until, float gone)
    {
        var result = (Mesh)mesh.Duplicate();
        for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
        {
            if (mesh.SurfaceGetMaterial(surface) is not { } material) continue; var own = (Material)material.Duplicate();
            if (own is ShaderMaterial program) { program.Shader = Program(program.Shader); program.SetShaderParameter("stands_from_to", new Vector4(from, whole, until, gone)); }
            else if (own is BaseMaterial3D plain && until < 90000)
            {
                plain.DistanceFadeMode = BaseMaterial3D.DistanceFadeModeEnum.ObjectDither; plain.DistanceFadeMaxDistance = until; plain.DistanceFadeMinDistance = gone;
            }
            result.SurfaceSetMaterial(surface, NativeHold.Keep(own));
        }
        return NativeHold.Keep(result);
    }

    private static Shader Program(Shader shader)
    {
        var code = shader.Code;
        lock (Programs)
        {
            if (Programs.TryGetValue(code, out var known)) return known;
            var changed = Into(Into(code, "void vertex()", Place), "void fragment()", Sieve); var at = changed.IndexOf("render_mode", StringComparison.Ordinal); at = changed.IndexOf(';', at < 0 ? 0 : at) + 1;
            Programs.Add(code, known = NativeHold.Keep(new Shader { Code = changed[..at] + Head + changed[at..] })); return known;
        }
        static string Into(string code, string opening, string what)
        {
            var at = code.IndexOf(opening, StringComparison.Ordinal); if (at < 0) throw new InvalidDataException("A shader without " + opening + " cannot be handed over by distance.");
            at = code.IndexOf('{', at) + 1; return code[..at] + what + code[at..];
        }
    }
}
