using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    /// <summary>
    /// Puts a body that already hangs on this skeleton in the place of everything the person looked like. Its face moves by the
    /// shapes it has. To be done before the face and the animations are set up, which take hold of what they find.
    /// </summary>
    internal void ReplaceBody(Node3D body) => Replace(Parts, body);

    private Node3D? _sculptedHead;
    private (Node3D Part, bool Visible)[] _faceGen = [];

    /// <summary>The two rigged heads share the skeleton and current morph values.
    /// A change of portrait keeps the exact same speech clock, blink and clothing.</summary>
    internal void ReplaceHead(Node3D head, IReadOnlyCollection<string> speech)
    {
        var original = Parts.Where(part => part.Root.HasMeta("opennv_source_part") &&
            FalloutNpcAppearanceSelfView.IsOfTheHead(part.Root.GetMeta("opennv_source_part").AsString())).ToArray();
        var native = FaceTargets(original);
        if (!speech.All(native.ContainsKey) || !native.ContainsKey("BlinkLeft") || !native.ContainsKey("BlinkRight"))
        {
            Replace(original, head);
            return;
        }
        _faceGen = [.. original.Select(part => (part.Root, part.Root.Visible))];
        _sculptedHead = head;
        foreach (var (part, _) in _faceGen) part.Visible = false;
        Replace([], head);
    }

    internal bool OffersFaceGen => _sculptedHead is not null;

    internal void ShowFaceGen(bool enabled)
    {
        if (_sculptedHead is null)
        {
            if (enabled) throw new InvalidOperationException("The speaker has no alternate animated face.");
            return;
        }
        foreach (var (part, visible) in _faceGen) part.Visible = enabled && visible;
        _sculptedHead.Visible = !enabled;
    }

    private void Replace(IEnumerable<RuntimeNativeNifScene> parts, Node3D sculpture)
    {
        var retired = parts.Select(part => part.Root).ToHashSet();
        Skeleton.MaterialChannels.ReplaceWith(Skeleton.MaterialChannels.PrepareReplacement(retired, new()));
        foreach (var part in retired) part.Free();
        var surfaces = sculpture.GetChildren().OfType<MeshInstance3D>().Select(mesh => (ArrayMesh)mesh.Mesh)
            .SelectMany(mesh => Enumerable.Range(0, mesh.GetSurfaceCount()).Select(index => (mesh, index))).ToArray();
        Parts = [.. Parts.Where(part => !retired.Contains(part.Root)), new(sculpture, Nodes: 1, surfaces.Length, surfaces.Sum(row => row.mesh.SurfaceGetArrayLen(row.index)),
            surfaces.Sum(row => row.mesh.SurfaceGetArrayIndexLen(row.index)) / 3, CollisionBodies: 0, CollisionShapes: 0, CollisionTriangles: 0)];
        BindFaceTargets();
    }
}
