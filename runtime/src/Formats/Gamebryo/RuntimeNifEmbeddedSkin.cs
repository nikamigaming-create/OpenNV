using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>Publishes this NIF's live visual/physics bones to its hardware skin.</summary>
internal partial class RuntimeNifEmbeddedSkin : Skeleton3D
{
    // Relative paths, unlike C# references, remain valid in duplicated scenes.
    [Export] public NodePath SourceRoot { get; set; } = new();
    [Export] public Godot.Collections.Array<NodePath> SourceBones { get; set; } = [];
    private Node3D _root = null!;
    private Node3D[] _bones = [];

    internal void Bind(Node3D root, Node3D[] bones)
    {
        SourceRoot = GetPathTo(root);
        SourceBones = new(bones.Select(bone => GetPathTo(bone)));
        Resolve();
        for (var bone = 0; bone < _bones.Length; bone++) SetBoneRest(bone, Relative(_root, _bones[bone]));
        ResetBonePoses();
    }

    private void Resolve()
    {
        var root = GetNodeOrNull<Node3D>(SourceRoot);
        var bones = SourceBones.Select(GetNodeOrNull<Node3D>).ToArray();
        // A stump set apart from the body it was cut from keeps the shape it had.
        if (root is null || bones.Any(bone => bone is null)) { _bones = []; SetProcess(false); return; }
        _root = root; _bones = bones!;
        if (_bones.Length != GetBoneCount() || _bones.Length == 0)
            throw new InvalidDataException("Embedded skin has incomplete source bone bindings.");
    }

    // A part taken over by another skeleton keeps the bones it was bound to.
    public override void _Ready() { if (_bones.Length == 0 || !IsInstanceValid(_root) || _bones.Any(bone => !IsInstanceValid(bone))) Resolve(); Publish(); }
    public override void _Process(double delta) => Publish();

    internal void Publish()
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.EmbeddedSkin);
        for (var bone = 0; bone < _bones.Length; bone++)
        {
            var pose = Relative(_root, _bones[bone]);
            SetBonePosePosition(bone, pose.Origin);
            SetBonePoseRotation(bone, pose.Basis.GetRotationQuaternion());
            SetBonePoseScale(bone, pose.Basis.Scale);
        }
    }

    internal static Transform3D Relative(Node3D root, Node3D bone)
    {
        root = NativeNifWorldAxes.Effective(root);
        bone = NativeNifWorldAxes.Effective(bone);
        var result = Transform3D.Identity;
        for (Node? node = bone; node != root; node = node.GetParent())
        {
            if (node is not Node3D spatial)
                throw new InvalidDataException("Embedded skin bone is not below its declared source root.");
            result = spatial.Transform * result;
        }
        return result;
    }
}
