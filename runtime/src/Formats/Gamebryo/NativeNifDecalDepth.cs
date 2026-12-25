using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>
/// Posters, grime, signs and trim lie in the very plane of the wall they belong to. Their source flags ask for them to win against it;
/// without that, wall and poster take turns dot by dot and the surface flickers. They are drawn a thousandth nearer to the eye along the
/// line of sight, so nothing of them shifts in the picture.
/// </summary>
internal static class NativeNifDecalDepth
{
    private const float Nearness = 0.999f;
    private static readonly StringName Parameter = "decal_nearness";

    internal const string Declaration = "uniform float decal_nearness = 1.0;";

    // The sun's own view has no eye to come nearer to.
    internal const string Vertex = """
        if (PROJECTION_MATRIX[3][3] == 0.0) {
            for (int axis = 0; axis < 4; axis++) MODELVIEW_MATRIX[axis].xyz *= decal_nearness;
        }
        """;

    internal static bool Marks(uint shaderFlags) => (shaderFlags & FalloutNifSurfaceInputs.SinglePassDecalFlags) != 0;

    internal static void Configure(ShaderMaterial material, uint shaderFlags)
    {
        if (Marks(shaderFlags)) material.SetShaderParameter(Parameter, Nearness);
    }
}
