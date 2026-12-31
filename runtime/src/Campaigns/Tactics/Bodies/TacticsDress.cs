using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>Fits the worn article to this actor's actual skeleton. Gear and dyes stay with the active set of clothes.</summary>
internal static class TacticsDress
{
    internal static ClassicPlayerBody Apply(ClassicPlayerBody body, TacticsOutfit? outfit, TacticsDyes dyes, ClassicOwnedWorldAssets assets)
    {
        if (outfit is null) return body;
        try
        {
            var actor = body.Actor;
            if (outfit.Asset is { } path)
            {
                if (!TacticsThings.IsThere(path)) throw new FileNotFoundException("Missing Tactics clothing.", path);
                var piece = ClassicOwnSkin.Dress(assets.OwnModel(path), actor.Skeleton);
                piece.Name = "TacticsClothing";
            }

            var colour = outfit.Colour(dyes);
            foreach (var part in actor.Parts)
            {
                var root = part.Root;
                if (!GodotObject.IsInstanceValid(root) || !root.HasMeta("opennv_source_part")) continue;
                var role = root.GetMeta("opennv_source_part").AsString();
                if (outfit.CoversHair && role == "hair" ||
                    outfit.CoversBody && role is "armor" or "armor-addon" or "body" or "hand-left" or "hand-right")
                {
                    root.Visible = false;
                    continue;
                }
                if (role != "armor" || colour is null || colour.First == 0) continue;
                foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
                    Dye(mesh, colour);
            }
            return body;
        }
        catch
        {
            body.Free();
            throw;
        }
    }

    private static void Dye(MeshInstance3D mesh, TacticsDyed dye)
    {
        if (mesh.Mesh is null || !mesh.Visible) return;
        var factor = TacticsClothing.Factor(dye);
        if (factor is (1, 1, 1)) return;
        for (var i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
        {
            // FaceGen skin and hair remain on their own appearance channels. The source lighting
            // material samples its cloth in the same encoded colour domain as the painted sprites.
            if (mesh.GetActiveMaterial(i) is not ShaderMaterial source ||
                source.ResourceName != NativeNifLightingMaterial.ResourceIdentity ||
                source.HasMeta("opennv_hair_rgb") || source.HasMeta("opennv_nif_shader_type") ||
                source.GetShaderParameter("base_factor").VariantType != Variant.Type.Vector4) continue;
            var channels = source.GetShaderParameter("base_factor").AsVector4();
            var tinted = NativeHold.Keep((ShaderMaterial)source.Duplicate());
            tinted.SetShaderParameter("base_factor", channels * new Vector4(factor.Red, factor.Green, factor.Blue, 1));
            if (mesh.MaterialOverride is not null)
            {
                mesh.MaterialOverride = tinted;
                return;
            }
            mesh.SetSurfaceOverrideMaterial(i, tinted);
        }
    }
}
