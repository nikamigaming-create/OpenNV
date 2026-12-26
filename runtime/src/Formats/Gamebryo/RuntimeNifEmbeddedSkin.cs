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

    /// <summary>One node between the root and the bones. Its parent stands earlier in the list, or is the root itself.</summary>
    private readonly record struct Joint(Node3D Node, NativeNifWorldAxes? Axes, int Parent)
    {
        internal const int Root = -1;
    }
    private Joint[] _joints = [];
    private int[] _boneJoints = [];
    private Transform3D[] _fromRoot = [];
    private Transform3D[] _published = [];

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
        if (root is null || bones.Any(bone => bone is null))
        {
            _bones = [];
            SetProcess(false);
            return;
        }
        _root = root;
        _bones = bones!;
        if (_bones.Length != GetBoneCount() || _bones.Length == 0)
            throw new InvalidDataException("Embedded skin has incomplete source bone bindings.");
        ResolveJoints();
    }

    // Bones share most of their way up to the root. Each node on it is listed once, parents first, so that one pass gives every pose.
    private void ResolveJoints()
    {
        var root = NativeNifWorldAxes.Effective(_root);
        var joints = new List<Joint>();
        var places = new Dictionary<Node, int>(ReferenceEqualityComparer.Instance) { [root] = Joint.Root };
        int PlaceOf(Node? node)
        {
            if (node is not Node3D spatial)
                throw new InvalidDataException("Embedded skin bone is not below its declared source root.");
            if (places.TryGetValue(spatial, out var known)) return known;
            var parent = PlaceOf(spatial.GetParent());
            joints.Add(new(spatial, spatial as NativeNifWorldAxes, parent));
            return places[spatial] = joints.Count - 1;
        }
        _boneJoints = Array.ConvertAll(_bones, bone => PlaceOf(NativeNifWorldAxes.Effective(bone)));
        _joints = [.. joints];
        _fromRoot = new Transform3D[_joints.Length];
        _published = [];
    }

    // A part taken over by another skeleton keeps the bones it was bound to.
    public override void _Ready()
    {
        if (_bones.Length == 0 || !IsInstanceValid(_root) || _joints.Any(joint => !IsInstanceValid(joint.Node))) Resolve();
        Publish();
    }

    public override void _Process(double delta) => Publish();

    internal void Publish()
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.EmbeddedSkin);
        if (_bones.Length == 0) return;
        for (var joint = 0; joint < _joints.Length; joint++)
        {
            var (node, axes, parent) = _joints[joint];
            axes?.Publish();
            _fromRoot[joint] = parent == Joint.Root ? node.Transform : _fromRoot[parent] * node.Transform;
        }
        var first = _published.Length == 0;
        if (first) _published = new Transform3D[_bones.Length];
        for (var bone = 0; bone < _bones.Length; bone++)
        {
            var pose = _boneJoints[bone] == Joint.Root ? Transform3D.Identity : _fromRoot[_boneJoints[bone]];
            if (!first && _published[bone] == pose) continue;
            _published[bone] = pose;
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
