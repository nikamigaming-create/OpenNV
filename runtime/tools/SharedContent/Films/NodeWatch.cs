using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>One node of a film while the film goes on.</summary>
internal sealed class NodeWatch
{
    private readonly PlaceWatch _place = new();
    private readonly TrackLine _seen = new(1, steps: true);
    private readonly PlaceWatch[] _bones;
    private readonly TrackLine[] _face;
    private readonly ulong? _shape;
    private readonly TrackLine _colour = new(3), _energy = new(1), _range = new(1), _angle = new(1), _on = new(1, steps: true);

    internal NodeWatch(Node3D node, int? view, int firstSample)
    {
        (Node, View) = (node, view);
        _bones = node is Skeleton3D body ? [.. Enumerable.Range(0, body.GetBoneCount()).Select(_ => new PlaceWatch())] : [];
        _face = node is MeshInstance3D mesh ? [.. Enumerable.Range(0, mesh.GetBlendShapeCount()).Select(_ => new TrackLine(1))] : [];
        _shape = Shape(node);
        // Before it was there it was not to be seen.
        if (firstSample > 0) _seen.Add(0, [0]);
    }

    internal Node3D Node { get; }

    /// <summary>The number of the view in whose world it stands.</summary>
    internal int? View { get; }

    private static ulong? Shape(Node3D node) => (node as MeshInstance3D)?.Mesh?.GetInstanceId();

    /// <summary>It moves, comes, goes, or is more than a still thing, so that it has to be a node of its own in the film.</summary>
    internal bool Lives => _place.Changes || _seen.Changes || Bends || _face.Any(shape => !shape.Is(0)) || Node is Skeleton3D or BoneAttachment3D or Light3D or Camera3D or GpuParticles3D;

    /// <summary>It bends with the bones of a body.</summary>
    internal bool Bends => Node is MeshInstance3D { Skin: not null };

    internal bool Crooked => _place.Crooked || _bones.Any(bone => bone.Crooked);

    internal bool Hidden => _seen.Is(0);

    /// <summary>It got another shape on the way, not only another place.</summary>
    internal bool Rebuilt { get; private set; }

    internal void Add(int sample)
    {
        if (!GodotObject.IsInstanceValid(Node) || !Node.IsInsideTree()) { _seen.Add(sample, [0]); return; }
        _seen.Add(sample, [Node.Visible ? 1 : 0]);
        // What hangs on a bone goes where the bone goes.
        _place.Add(sample, Node is BoneAttachment3D ? Transform3D.Identity : Node.Transform);
        Rebuilt |= Shape(Node) != _shape;
        for (var shape = 0; shape < _face.Length; shape++) _face[shape].Add(sample, [((MeshInstance3D)Node).GetBlendShapeValue(shape)]);
        switch (Node)
        {
            case Skeleton3D body:
                for (var bone = 0; bone < _bones.Length; bone++) _bones[bone].Add(sample, body.GetBonePose(bone));
                break;
            case Light3D light:
                _colour.Add(sample, light.LightColor.Light());
                _energy.Add(sample, [light.LightEnergy]);
                if (light is OmniLight3D lamp) _range.Add(sample, [lamp.OmniRange]);
                if (light is SpotLight3D spot) _range.Add(sample, [spot.SpotRange]);
                break;
            case Camera3D camera:
                _angle.Add(sample, [Mathf.DegToRad(camera.Fov)]);
                break;
            case GpuParticles3D cloud:
                _on.Add(sample, [cloud.Emitting ? 1 : 0]);
                break;
        }
    }

    internal FilmNode Write(SharedArrays file, FilmBounds bounds, int? parent, int? view)
    {
        var (at, turn, size) = _place.Write(file, bounds);
        return new(Node.Name.ToString().TrimStart('@'), at, turn, size, parent, view, Node is BoneAttachment3D socket ? Bone(socket) : null,
            _seen.Is(1) ? null : _seen.Write(file, 0), Body: _bones.Length == 0 ? null : Body((Skeleton3D)Node, file, bounds),
            Light: Node is Light3D light ? Light(light, file, bounds) : null,
            Camera: Node is Camera3D eye ? new(_angle.Write(file, bounds.Turn), eye.Near, eye.Far) : null);
    }

    /// <summary>When a cloud of small things begins.</summary>
    internal FilmTrack On(SharedArrays file) => _on.Write(file, 0);

    private static int Bone(BoneAttachment3D socket) => socket.BoneIdx >= 0 ? socket.BoneIdx : ((Skeleton3D)socket.GetParent()).FindBone(socket.BoneName);

    private FilmBody Body(Skeleton3D body, SharedArrays file, FilmBounds bounds) => new([.. _bones.Select((bone, number) =>
    {
        var (at, turn, size) = bone.WriteUnlessNone(file, bounds);
        return new FilmBone(body.GetBoneName(number), body.GetBoneParent(number) is >= 0 and var parent ? parent : null, at, turn, size);
    })]);

    private FilmLight Light(Light3D light, SharedArrays file, FilmBounds bounds)
    {
        var said = SharedLight.Read(light, Transform3D.Identity);
        return new(said.Kind, said.Shadows, _colour.Write(file, bounds.Share), _energy.Write(file, bounds.Share),
            said.Range is null ? null : _range.Write(file, bounds.Metres), said.Fade, said.Angle);
    }

    /// <summary>The ways of drawing the face that the film makes use of.</summary>
    internal FilmFace[]? Face(SharedArrays file, FilmBounds bounds)
    {
        var used = Enumerable.Range(0, _face.Length).Where(shape => !_face[shape].Is(0)).ToArray();
        return used.Length == 0 ? null : [.. used.Select(shape => new FilmFace(Name(shape), _face[shape].Write(file, bounds.Share), Moves(shape, file)))];
    }

    private string Name(int shape) => ((MeshInstance3D)Node).Mesh is ArrayMesh made ? made.GetBlendShapeName(shape) : $"{shape}";

    private SharedArray[] Moves(int shape, SharedArrays file)
    {
        var mesh = ((MeshInstance3D)Node).Mesh;
        // A normalized shape is the whole face drawn that way, any other only the difference.
        var whole = mesh is ArrayMesh { BlendShapeMode: Mesh.BlendShapeMode.Normalized };
        return [.. Enumerable.Range(0, mesh.GetSurfaceCount()).Select(surface =>
        {
            var ways = mesh.SurfaceGetBlendShapeArrays(surface);
            var plain = mesh.SurfaceGetArrays(surface);
            var from = plain[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var to = ways[shape][(int)Mesh.ArrayType.Vertex].AsVector3Array();
            return file.Add<float>([.. to.SelectMany((point, corner) => (whole ? point - from[corner] : point).Row())], 3);
        })];
    }
}
