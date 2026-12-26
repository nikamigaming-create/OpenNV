using System.Text;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering.RayTracing;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Shared clean-room mapping from Fallout's encoded SLS lighting inputs to
/// Godot's light nodes and custom spatial-light processor.
/// </summary>
internal static class RetailLighting
{
    internal const float GodotOmniDecayForRetailRemap = 0.0f;

    internal static Color GodotLightColor(Color sourceShaderColor)
    {
        if (!float.IsFinite(sourceShaderColor.R) ||
            !float.IsFinite(sourceShaderColor.G) ||
            !float.IsFinite(sourceShaderColor.B) ||
            !float.IsFinite(sourceShaderColor.A))
            throw new InvalidOperationException(
                "Retail shader light color must be finite.");

        // Light3D.LightColor is an sRGB property which Godot converts to the
        // linear LIGHT_COLOR value consumed by spatial light() functions.
        // Fallout's WTHR/XCLL/LIGH colors are already the normalized numeric
        // constants observed at the retail shader boundary. Encode that
        // constant for Godot's property boundary so the custom SLS processor
        // receives it unchanged instead of applying an accidental second
        // encoded-to-linear transfer.
        return sourceShaderColor.LinearToSrgb();
    }

    internal static Vector3 SurfaceToLightFromXcllDegrees(
        float rotationXDegrees,
        float rotationZDegrees)
    {
        var ray = FalloutCellDirectionalLight.RayDirection(rotationXDegrees, rotationZDegrees);
        return -GamebryoCoordinate.ConvertVector(new Vector3(ray.X, ray.Y, ray.Z)).Normalized();
    }

    internal static Basis DirectionalLightBasis(Vector3 surfaceToLight)
    {
        var lightAxis = surfaceToLight.Normalized();
        if (!lightAxis.IsFinite() || lightAxis == Vector3.Zero)
            throw new InvalidOperationException(
                "Retail surface-to-light vector is not finite and nonzero.");
        // DirectionalLight3D uses positive local Z as its surface-to-light
        // vector. Choose the zero-roll basis used by the retail conversion.
        var right = Vector3.Up.Cross(lightAxis);
        if (right == Vector3.Zero)
            right = Vector3.Right.Cross(lightAxis);
        right = right.Normalized();
        var up = lightAxis.Cross(right).Normalized();
        return new Basis(right, up, lightAxis);
    }

    internal static void AppendDiffuseLightFunction(StringBuilder source, bool isolatedInputs = false)
    {
        source.AppendLine("void light() {");
        if (isolatedInputs) source.AppendLine("    if (!owned_isolated_world) {");
        var indent = isolatedInputs ? "    " : "";
        source.AppendLine(indent + "    float retail_attenuation = ATTENUATION;");
        source.AppendLine(indent + "    if (LIGHT_IS_DIRECTIONAL) {");
        source.AppendLine(indent + "        retail_attenuation = min(retail_attenuation, owned_sun_seen(FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz));");
        source.AppendLine(indent + "    } else {");
        source.AppendLine(
            indent + "        float godot_edge_root = sqrt(clamp(ATTENUATION, 0.0, 1.0));");
        source.AppendLine(
            indent + "        float normalized_distance_squared = sqrt(clamp(1.0 - godot_edge_root, 0.0, 1.0));");
        source.AppendLine(
            indent + "        retail_attenuation = (1.0 - normalized_distance_squared) * owned_lamp_seen(SPECULAR_AMOUNT, FRAGCOORD, PROJECTION_MATRIX, INV_VIEW_MATRIX[3].xyz);");
        source.AppendLine(indent + "    }");
        source.AppendLine(
            indent + "    DIFFUSE_LIGHT += LIGHT_COLOR * max(dot(NORMAL, LIGHT), 0.0) * retail_attenuation / PI;");
        if (isolatedInputs) source.AppendLine("    }");
        source.AppendLine("}");
    }

    /// <summary>
    /// How unevenly a surface lies within one dot of the picture. All its slopes shine together there, wide and faint; a single one of them
    /// that takes the whole dot flares up and is gone with the next step. After Toksvig and after Tokuyoshi and Kaplanyan.
    /// </summary>
    internal const string ShineSource = """
        varying float owned_unevenness;
        // mapped: the unevenness that was read, before it is made as long as one. The shorter it is, the more slopes went into it.
        float owned_uneven(vec3 normal, vec3 mapped) {
            vec3 across = dFdx(normal); vec3 down = dFdy(normal); float kept = clamp(length(mapped), 0.2, 1.0);
            return min(0.25 * (dot(across, across) + dot(down, down)) + (1.0 - kept) / kept, 0.5);
        }
        float owned_shine(float toward, float narrowness) {
            float wide = 2.0 / (2.0 / (narrowness + 2.0) + 2.0 * owned_unevenness);
            return pow(max(toward, 0.0), max(wide - 2.0, 0.01)) * wide / (narrowness + 2.0);
        }
        """;

    /// <summary>Lets what the light function lights shine back as well: in which colour, and how narrowly.</summary>
    internal static void AddShine(StringBuilder source, string color, string narrowness) => source.Replace("    DIFFUSE_LIGHT +=",
        $"    SPECULAR_LIGHT += {color} * (LIGHT_COLOR / PI) * retail_attenuation * owned_shine(dot(NORMAL, normalize(LIGHT + VIEW)), {narrowness});\n    DIFFUSE_LIGHT +=");
}
