using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Hangs a model of our own on a skeleton of the owned game, so that it moves with that game's animations. Our bones carry the
/// same names and stand in the same attitude, but in places of our own; each is brought to where the owned bone rests.
/// </summary>
internal static class ClassicOwnSkin
{
    /// <summary>Takes the meshes out of the model and gives them back under one node on the skeleton. The model itself is used up.</summary>
    internal static Node3D Dress(Node3D model, RuntimeNativeNifSkeleton skeleton)
    {
        var worn = new Node3D { Name = "OwnBody" };
        skeleton.Node.AddChild(worn);
        try
        {
            foreach (var mesh in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().ToArray())
            {
                if (mesh.Skin is not { } skin || mesh.GetNodeOrNull<Skeleton3D>(mesh.Skeleton) is not { } bones)
                    throw new InvalidDataException($"{model.Name}: {mesh.Name} hangs on no bones.");
                mesh.Skin = Fitted(skin, bones, skeleton);
                mesh.Owner = null;
                mesh.GetParent().RemoveChild(mesh);
                worn.AddChild(mesh);
                mesh.Transform = Transform3D.Identity;
                mesh.Skeleton = new NodePath("../..");
                SurfaceResponse(mesh);
            }
            return worn;
        }
        catch
        {
            worn.Free();
            throw;
        }
        finally { model.Free(); }
    }

    // A glTF roughness map sets the spread of the highlight. Treat its strength
    // separately so that black wool and dark hair keep their colour in a hard key.
    internal static void SurfaceResponse(MeshInstance3D mesh)
    {
        for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
        {
            // A shared mesh can have a distinct fabric on each instance. Style the active material.
            if (mesh.GetActiveMaterial(surface) is not BaseMaterial3D strands) continue;
            var finish = strands.ResourceName;
            // Blender numbers additional swatches of a named fabric within one wardrobe.
            if (finish.Length > 4 && finish[^4] == '.' && finish.AsSpan()[^3..].IndexOfAnyExceptInRange('0', '9') < 0)
                finish = finish[..^4];
            if (finish.EndsWith("_head", StringComparison.Ordinal))
                strands.MetallicSpecular = .247f;
            else if (finish.StartsWith("Left eye ", StringComparison.Ordinal) || finish.StartsWith("Right eye ", StringComparison.Ordinal))
            {
                // The cornea and iris share one surface. A broad close light can cover
                // the whole pupil on this scale. Keep the glint tight, preserving any
                // additional roughness on opaque or injured eyes.
                strands.MetallicSpecular = .072f;
                strands.Roughness = Math.Max(strands.Roughness, .184f);
            }
            else if (finish == "Ground glass")
                strands.MetallicSpecular = .095f;
            else if (finish.EndsWith("_hair", StringComparison.Ordinal) ||
                finish is "Pomade" or "Locks" or "Grizzled beard" or "Brow fibres")
                strands.MetallicSpecular = .078f;
            else if (finish is "Charcoal jersey" or "Rib knit" or "Inside collar" or "Worn twill" or "Underlayer" or "Heavy sleeve" or
                "Heavy linen" or "Lining" or "Chafed fold" or "Waxed cord" or "Denim" or "Hem")
                strands.MetallicSpecular = .041f;
            else if (finish is "Old ochre leather" or "Leather in shadow" or "Worn calf edge" or "Worked leather" or "Bound edge" or
                "Under belt" or "Turned edges" or "Suede")
                strands.MetallicSpecular = .116f;
            // Subpixel strands use fractional coverage instead of a hard silhouette.
            if (strands.Transparency != BaseMaterial3D.TransparencyEnum.AlphaScissor) continue;
            strands.AlphaScissorThreshold = .12f;
            strands.AlphaAntialiasingMode = BaseMaterial3D.AlphaAntiAliasing.AlphaToCoverage;
            strands.AlphaAntialiasingEdge = .18f;
        }
    }

    private static Skin Fitted(Skin ours, Skeleton3D bones, RuntimeNativeNifSkeleton skeleton)
    {
        var fitted = NativeHold.Keep(new Skin());
        fitted.SetBindCount(ours.GetBindCount());
        for (var bind = 0; bind < ours.GetBindCount(); bind++)
        {
            var name = ours.GetBindName(bind).ToString();
            var from = name.Length > 0 ? bones.FindBone(name) : ours.GetBindBone(bind);
            name = bones.GetBoneName(from);
            var to = skeleton.BoneIndex(name);
            var rest = bones.GetBoneGlobalRest(from);
            var target = skeleton.Node.GetBoneGlobalRest(to);
            var moved = new Transform3D(Basis.Identity, target.Origin - rest.Origin);
            fitted.SetBindBone(bind, to);
            fitted.SetBindName(bind, name);
            fitted.SetBindPose(bind, target.AffineInverse() * moved * rest * ours.GetBindPose(bind));
        }
        return fitted;
    }
}
