using Godot;

public partial class NativeActorPerformanceAudit
{
    private static void Compare(Node a, Node b)
    {
        if (a.GetType() != b.GetType() || a.GetChildCount() != b.GetChildCount() ||
            a is Node3D x && b is Node3D y && (!x.Transform.IsEqualApprox(y.Transform) || x.Visible != y.Visible) ||
            a is BoneAttachment3D boneA && b is BoneAttachment3D boneB &&
                (boneA.BoneName != boneB.BoneName || boneA.UseExternalSkeleton != boneB.UseExternalSkeleton || boneA.ExternalSkeleton != boneB.ExternalSkeleton) ||
            a.GetMeta("opennv_nif_geometry_block", -1).AsInt32() != b.GetMeta("opennv_nif_geometry_block", -1).AsInt32() ||
            a.GetMeta("opennv_nif_skin_partition", -1).AsInt32() != b.GetMeta("opennv_nif_skin_partition", -1).AsInt32())
            throw new InvalidDataException($"Worker-built actor hierarchy differs at {a.Name}: " +
                $"type={a.GetType().Name}/{b.GetType().Name} children={a.GetChildCount()}/{b.GetChildCount()} " +
                $"names=[{string.Join(',', a.GetChildren().Select(child => child.Name.ToString()))}]/[{string.Join(',', b.GetChildren().Select(child => child.Name.ToString()))}].");
        if (a is MeshInstance3D ma && b is MeshInstance3D mb)
        {
            if (ma.Skin?.GetBindCount() != mb.Skin?.GetBindCount() || ma.Mesh?.GetSurfaceCount() != mb.Mesh?.GetSurfaceCount())
                throw new InvalidDataException("Worker-built actor skin or surface count differs.");
            if (ma.Skin is { } sa && mb.Skin is { } sb)
                for (var i = 0; i < sa.GetBindCount(); i++)
                    if (sa.GetBindBone(i) != sb.GetBindBone(i) || sa.GetBindName(i) != sb.GetBindName(i) || !sa.GetBindPose(i).IsEqualApprox(sb.GetBindPose(i)))
                        throw new InvalidDataException("Worker-built actor bone palette differs.");
            if (ma.Mesh is { } meshA && mb.Mesh is { } meshB)
                for (var i = 0; i < meshA.GetSurfaceCount(); i++)
                {
                    var materialA = meshA.SurfaceGetMaterial(i);
                    var materialB = meshB.SurfaceGetMaterial(i);
                    if (materialA is ShaderMaterial shaderA &&
                        (materialB is not ShaderMaterial shaderB || shaderA.Shader?.Code != shaderB.Shader?.Code) ||
                        materialA is not ShaderMaterial && materialB is ShaderMaterial)
                        throw new InvalidDataException("Worker-built actor shader source differs from the scene thread's.");
                    var aa = meshA.SurfaceGetArrays(i);
                    var ab = meshB.SurfaceGetArrays(i);
                    if (!aa[(int)Mesh.ArrayType.Vertex].AsVector3Array().SequenceEqual(ab[(int)Mesh.ArrayType.Vertex].AsVector3Array()) ||
                        !aa[(int)Mesh.ArrayType.Index].AsInt32Array().SequenceEqual(ab[(int)Mesh.ArrayType.Index].AsInt32Array()) ||
                        !aa[(int)Mesh.ArrayType.Bones].AsInt32Array().SequenceEqual(ab[(int)Mesh.ArrayType.Bones].AsInt32Array()) ||
                        !aa[(int)Mesh.ArrayType.Weights].AsFloat32Array().SequenceEqual(ab[(int)Mesh.ArrayType.Weights].AsFloat32Array()))
                        throw new InvalidDataException("Worker-built actor vertex or skin arrays differ.");
                }
        }
        for (var i = 0; i < a.GetChildCount(); i++) Compare(a.GetChild(i), b.GetChild(i));
    }
}
