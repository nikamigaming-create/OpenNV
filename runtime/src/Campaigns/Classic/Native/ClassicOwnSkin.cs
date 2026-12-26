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
                SoftenStrands((ArrayMesh)mesh.Mesh);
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

    // Strands of hair are thinner than a dot of the screen: they cover their share of it, where a hard cut would leave specks.
    private static void SoftenStrands(ArrayMesh mesh)
    {
        for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
        {
            if (mesh.SurfaceGetMaterial(surface) is not BaseMaterial3D { Transparency: BaseMaterial3D.TransparencyEnum.AlphaScissor } strands) continue;
            strands.AlphaScissorThreshold = .2f;
            strands.AlphaAntialiasingMode = BaseMaterial3D.AlphaAntiAliasing.AlphaToCoverage;
            strands.AlphaAntialiasingEdge = .35f;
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
