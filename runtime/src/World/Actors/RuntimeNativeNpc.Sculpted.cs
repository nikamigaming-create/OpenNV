using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    /// <summary>
    /// Puts a body that already hangs on this skeleton in the place of everything the person looked like. Its face moves by the
    /// shapes it has. To be done before the face and the animations are set up, which take hold of what they find.
    /// </summary>
    internal void ReplaceBody(Node3D body)
    {
        var retired = Parts.Select(part => part.Root).ToHashSet();
        Skeleton.MaterialChannels.ReplaceWith(Skeleton.MaterialChannels.PrepareReplacement(retired, new()));
        foreach (var part in retired) part.Free();
        var surfaces = body.GetChildren().OfType<MeshInstance3D>().Select(mesh => (ArrayMesh)mesh.Mesh)
            .SelectMany(mesh => Enumerable.Range(0, mesh.GetSurfaceCount()).Select(index => (mesh, index))).ToArray();
        Parts = [new(body, Nodes: 1, surfaces.Length, surfaces.Sum(row => row.mesh.SurfaceGetArrayLen(row.index)),
            surfaces.Sum(row => row.mesh.SurfaceGetArrayIndexLen(row.index)) / 3, CollisionBodies: 0, CollisionShapes: 0, CollisionTriangles: 0)];
        BindFaceTargets();
    }
}
