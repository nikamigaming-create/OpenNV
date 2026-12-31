using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

/// <summary>The face that a securitron wears on its screen, once a script has given it another.</summary>
internal sealed partial class RuntimeNativeReferencePresentation
{
    private const string Screen = "Screen01:0";

    /// <summary>What a script calls a face and a mood, as the number that is kept in the save.</summary>
    internal static int SecuritronFace(string personality, string mood)
    {
        var face = Array.FindIndex(SecuritronFaces, name => name.Equals(personality, StringComparison.OrdinalIgnoreCase));
        var alert = mood.Equals("alert", StringComparison.OrdinalIgnoreCase);
        if (face < 0 || !alert && !mood.Equals("neutral", StringComparison.OrdinalIgnoreCase))
            throw new NotSupportedException($"A securitron has no face called {personality} {mood}.");
        return face * 2 + (alert ? 1 : 0);
    }

    private static readonly string[] SecuritronFaces = ["Infantry", "Jane", "Marilyn", "MrHouse", "Police", "Victor", "YesMan"];

    internal void ShowSecuritronFace(FalloutFormKey key, Node3D node)
    {
        if (_world.ScriptFact(FalloutScriptFactKind.SecuritronFace, key) is not { } face) return;
        var number = (int)face.Number;
        var picture = ReplacementTexture($"creatures/securitron/{SecuritronFaces[number / 2]}_{(number % 2 == 0 ? "neutral" : "alert")}");
        foreach (var mesh in NodeTraversal.SelfAndDescendants<MeshInstance3D>(node).Where(mesh => mesh.GetMeta("opennv_nif_source_name", "").AsString() == Screen))
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
                // The screen of one securitron is its own, and its picture rolls and flickers: only the picture is exchanged.
                if (mesh.GetActiveMaterial(surface) is ShaderMaterial material) ShowPicture(material, picture);
    }
}
