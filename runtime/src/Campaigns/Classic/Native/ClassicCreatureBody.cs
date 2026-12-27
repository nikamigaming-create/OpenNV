using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One source critter's skinned presentation. MAP state owns position and pose; AI remains separate.</summary>
internal sealed partial class ClassicCreatureBody : Node3D
{
    private RuntimeNativeNifSkeleton _skeleton = null!;
    private RuntimeNativeNifAnimation _animation = null!;
    private Dictionary<int, RuntimeNativeNifAnimation> _actions = [];
    private ClassicCreatureBinding _binding = null!;
    private int _restState;
    private double _phase;
    private double _cycleSeconds;
    private bool _idle;
    private bool _staticSourceIdle;
    private float _size = 1, _foot, _girth, _fallen, _thrown;
    internal float PresentationHeight { get; private set; }

    /// <summary>How each joint is turned at this moment besides, for something that acts a part.</summary>
    internal Func<string, Vector3>? Bearing { get; set; }
    private Transform3D[] _straight = [];
    private Transform3D[] _restPose = [];
    private (float Standing, float Fallen)? _down;
    private int _missing;
    private Vector3 _root;

    internal void Configure(ClassicCreatureBinding binding, RuntimeLiveContentSource library,
        byte[] skeletonBytes, Func<RuntimeNativeNifSkeleton, Node3D> dress,
        Dictionary<string, (FalloutNifFile File, FalloutNifControllerSequence Sequence)> clips,
        Fallout1NativeMapObject placed, string role, Fallout1NativeFrmFrame frame,
        (ImageTexture Texture, Fallout1NativeFrmFrame Frame) reference, ClassicBlockoutPolicy policy,
        IReadOnlyList<byte[]>? others = null, string? weapon = null, Func<string, Node3D?>? ownWeapon = null)
    {
        _skeleton = NativeNifMeshBuilder.BuildActorSkeleton(skeletonBytes, RuntimeConfiguration.Load().World.GameUnitsToMeters);
        AddChild(_skeleton.Node);
        var body = dress(_skeleton);
        body.SetMeta("opennv_source_model", binding.Model);
        // A robot is put together from its arms, treads and brain, a mutant from a body and what it wears.
        List<Node3D> whole = [body];
        foreach (var other in others ?? []) whole.Add(NativeNifMeshBuilder.AddActorPart(other, _skeleton, contentSource: library).Root);
        RuntimeNativeNifAnimation Bind((FalloutNifFile File, FalloutNifControllerSequence Sequence) clip)
        {
            var animation = new RuntimeNativeNifAnimation(clip.File, clip.Sequence, _skeleton,
                accumulationRoot: sample =>
                {
                    // Classic hex translation/facing owns the actor root. Consume
                    // donor accumulation without applying a second world movement.
                    if (sample.Translation is { } translation && (!float.IsFinite(translation.X) ||
                        !float.IsFinite(translation.Y) || !float.IsFinite(translation.Z)))
                        throw new InvalidDataException("Creature root animation is nonfinite.");
                    if (sample.Translation is { } gone) _root = new(gone.X, gone.Y, gone.Z);
                }, externalObjectTargets: new HashSet<string>());
            // A clip may move parts that this skeleton does not have. They have nothing to show.
            _missing += animation.UnboundChannels.Count;
            return animation;
        }
        var animations = clips.ToDictionary(row => row.Key, row => Bind(row.Value));
        ClearRoot(animations["idle"].Sequence);
        animations["idle"].ApplySourceTime(animations["idle"].Sequence.StartTime);
        _restPose = PoseNow();
        var neighbor = ClassicHexGrid.Neighbor(placed.Tile, placed.Rotation);
        if (neighbor < 0) throw new InvalidDataException("Creature facing leaves the source grid.");
        var facing = Fo1HexMath.Center(neighbor) - Fo1HexMath.Center(placed.Tile);
        Face(facing);
        var bounds = PosedBounds(whole);
        var picture = ClassicDrawnProps.Unshadowed(reference.Texture, reference.Frame);
        var wide = reference.Frame.Width;
        var shown = Enumerable.Range(0, picture.Length).Where(index => picture[index]).ToArray();
        if (shown.Length == 0) throw new InvalidDataException("Creature has no source picture.");
        var side = Basis.LookingAt(new Vector3(.8660254f, 0, .5f), Vector3.Up);
        Vector2 least = new(1e9f, 1e9f), most = -least;
        foreach (var point in whole.SelectMany(Posed))
        {
            var placedPoint = side * point;
            var seen = new Vector2(ClassicSceneryPlacement.ScreenX.Dot(placedPoint), ClassicSceneryPlacement.ScreenY(policy.PixelsPerMeter).Dot(placedPoint));
            least = least.Min(seen);
            most = most.Max(seen);
        }
        var outline = most - least;
        var high = (shown[^1] / wide - shown[0] / wide + 1) / outline.Y;
        // Something that crouches in the picture and stands upright here is no taller for it.
        var scale = Math.Min(high * 1.12f, MathF.Sqrt((shown.Max(index => index % wide) - shown.Min(index => index % wide) + 1) / outline.X * high));
        if (!float.IsFinite(scale) || scale <= 0) throw new InvalidDataException("Creature source-art scale is invalid.");
        _skeleton.Node.Scale = Vector3.One * scale;
        _skeleton.Node.Position = Vector3.Up * -bounds.Position.Y * scale;
        PresentationHeight = bounds.Size.Y * scale;
        _size = scale;
        _foot = -bounds.Position.Y * scale;
        _girth = bounds.Size.X * scale * .42f;
        foreach (var piece in whole)
        {
            // What we made has the colours it is meant to have.
            if (piece != body || !binding.IsOwn) ClassicPropMaterials.Tone(piece, reference.Texture, picture, Color.FromHtml(binding.Hide ?? "ffffff"));
            ClassicDonorPresentation.BindEnvironment(piece, new Vector3(0.22f, 0.23f, 0.20f));
        }
        LayAside(whole, binding.Without ?? []);
        if (binding.Ours is { } ours) new ClassicOwnClothes([ours]).PutOn(_skeleton);
        if (weapon is not null)
        {
            ClassicHeldWeapon.Attach(_skeleton, library, weapon, "Weapon", ownWeapon).Scale *= binding.WeaponScale;
            SetMeta("held_model", weapon);
        }
        _binding = binding;
        if (binding.Speech is { } speech) _face = new(_skeleton.Node, Vector3.Forward, speech, GamebryoCoordinate.ConvertVector, body);
        _restState = (int)((placed.Fid >> 16) & 0xff);
        _actions = binding.SourceAnimations.ToDictionary(row => row.Key, row => animations[row.Value]);
        _animation = animations[role];
        _idle = role == "idle" && frame.StoredFps > 0 && frame.FramesPerDirection > 1;
        _staticSourceIdle = role == "idle" && !_idle;
        _cycleSeconds = frame.StoredFps == 0 ? 0 : (double)frame.FramesPerDirection / frame.StoredFps;
        _phase = frame.FramesPerDirection <= 1 ? 0 : (double)placed.Frame / (frame.FramesPerDirection - 1);
        Publish();
        if (_restState >= 20)
        {
            PublishPhase(null, 1);
            Face(facing);
        }
        SetMeta("owned_model", binding.Model);
        SetMeta("owned_game", library.Game);
        SetMeta("owned_stack", library.StackId);
        SetMeta("source_serial", placed.Serial);
        SetMeta("source_tile", placed.Tile);
        SetMeta("source_rotation", placed.Rotation);
        SetMeta("source_fid", placed.Fid.ToString("x8"));
        SetMeta("source_script", placed.ScriptId.ToString("x8"));
        SetMeta("source_art", binding.ArtBase);
        SetMeta("source_animation", (int)((placed.Fid >> 16) & 0xff));
        SetMeta("owned_animation", binding.Animations[role]);
        SetMeta("bound_animation_roles", animations.Keys.ToArray());
        SetMeta("clip_parts_without_bone", _missing);
        SetMeta("presentation", "owned-skinned-creature; source-pose-and-idle; AI-and-combat-unbound");
    }

    /// <summary>How long what it does in a state of the original takes, and how far its feet carry it meanwhile. Nothing when it has no clip for it.</summary>
    internal (float Seconds, float Metres)? Clip(int state)
    {
        if (!_actions.TryGetValue(state, out var clip)) return null;
        var before = PoseNow();
        var root = _root;
        try
        {
            clip.ApplySourceTime(clip.Sequence.StartTime);
            var from = _root;
            clip.ApplySourceTime(clip.Sequence.StopTime);
            return (clip.Sequence.StopTime - clip.Sequence.StartTime, _root.DistanceTo(from) * RuntimeConfiguration.Load().World.GameUnitsToMeters * _size);
        }
        finally
        {
            Restore(before);
            _root = root;
        }
    }

    public override void _Process(double delta)
    {
        if (!_idle || _framed is not null) return;
        if (_own is not null)
        {
            PublishOwn(null, 0);
            return;
        }
        _phase = (_phase + delta / _cycleSeconds) % 1;
        Publish();
    }

    /// <summary>
    /// Most clips keep the way the body stands and faces in the joint below the root, which then has nothing left to say.
    /// A clip without that joint leaves both to the root, as the skeleton has it.
    /// </summary>
    private void ClearRoot(FalloutNifControllerSequence clip)
    {
        if (clip.ControlledBlocks.Any(block => block.NodeName == clip.TargetName + " NonAccum"))
            _skeleton.Node.SetBonePose(_skeleton.BoneIndex(clip.TargetName), Transform3D.Identity);
    }

    private void Publish()
    {
        var sequence = _animation.Sequence;
        var seconds = sequence.StartTime + (float)_phase * (sequence.StopTime - sequence.StartTime);
        _face?.Restore();
        Straighten();
        ForgetMerged();
        _animation.ApplySourceTime(seconds);
        Merge();
        if (Bearing is not null) _straight = ClassicBodyPose.Hold(_skeleton.Node, Bearing, Vector3.Zero);
        _face?.Apply();
        SetMeta("owned_animation_seconds", seconds);
    }

    // The next moment of a clip goes on from where the clip left the bones, not from where somebody's bearing did.
    private void Straighten()
    {
        for (var bone = 0; bone < _straight.Length; bone++) _skeleton.Node.SetBonePose(bone, _straight[bone]);
        _straight = [];
    }

    private void Stand(Vector3 facing)
    {
        // Something killed goes over onto its side. A blow it has no clip for throws it forward or back.
        if (_own is not null)
        {
            _own.Basis = Basis.LookingAt(-facing, Vector3.Up).Scaled(Vector3.One * _size);
            _own.Position = Vector3.Up * _foot;
            return;
        }
        var way = Basis.LookingAt(facing, Vector3.Up);
        var over = _fallen * 1.45f;
        _skeleton.Node.Basis = (way * new Basis(Vector3.Back, over) * new Basis(Vector3.Right, _thrown * .25f)).Scaled(Vector3.One * _size);
        _skeleton.Node.Position = way * new Vector3(MathF.Sin(over) * PresentationHeight * .4f, _foot * MathF.Cos(over) + MathF.Sin(over) * _girth, _thrown * -.28f);
    }

    /// <summary>Shows a moment of what it does. Given how much time went by, it goes over softly from what it did before.</summary>
    internal bool PublishPhase(int? action, double phase, float passed = 0)
    {
        _merging = passed > 0 ? Math.Max(0, _merging - passed) : 0;
        if (_own is not null)
        {
            PublishOwn(action, phase);
            return true;
        }
        var state = action ?? _restState;
        // Shooting and swinging what it carries is the same blow; drawing and lowering it is standing.
        if (state is >= 41 and <= 47 && !_actions.ContainsKey(state)) state = 16; else if (state is >= 38 and <= 40) state = 0;
        var kind = state is >= 48 and < 64 ? state - 28 : state;
        var clip = _actions.ContainsKey(kind);
        _fallen = kind is >= 20 and < 36 ? state >= 48 ? 1 : (float)Math.Clamp(phase * 1.6, 0, 1) : 0;
        _fallen *= _fallen;
        _thrown = !clip && kind is >= 13 and < 20 or >= 36 and < 48 ? MathF.Sin((float)Math.Clamp(phase, 0, 1) * MathF.PI) * (kind is 14 or 15 ? -1 : 1) : 0;
        if (!clip)
        {
            state = 0;
            action = null;
        }
        if (!_actions.TryGetValue(state, out var next)) return false;
        if (!ReferenceEquals(next, _animation))
        {
            // A partial gesture (for example a tail swish) inherits the ordinary standing pose.
            // Unkeyed joints must not inherit a previous action or drop into the NIF bind pose.
            _face?.Restore();
            Straighten();
            if (passed > 0) RememberPose(state);
            Restore(_restPose);
            ClearRoot(next.Sequence);
            _animation = next;
            _phase = 0;
            SetMeta("owned_animation", _binding.Animations[_binding.SourceAnimations[state]]);
            SetMeta("source_animation", state);
        }
        // Only a static standing source pose permits a free-running 3D idle.
        // Walk, attack and reaction timing belong to the original FRM clock.
        _phase = _fallen > 0 ? 0 : !clip ? _phase : action is null && _staticSourceIdle && IsInsideTree()
            ? (_phase + GetProcessDeltaTime() / (_animation.Sequence.StopTime - _animation.Sequence.StartTime)) % 1
            : action is null && _idle ? (phase + _talked) % 1 : Math.Clamp(phase, 0, 1);
        if (state == GoesDown)
        {
            var span = _down ??= Knockdown();
            _phase = Mathf.Lerp(span.Standing, span.Fallen, (float)_phase);
        }
        Publish();
        return true;
    }

    /// <summary>Hides pieces of the owned gear that somebody does not wear. A piece may be drawn in several parts, all named after it.</summary>
    private static void LayAside(IEnumerable<Node3D> models, string[] pieces)
    {
        var shapes = models.SelectMany(model => model.FindChildren("*", "MeshInstance3D", true, false)).OfType<MeshInstance3D>().ToArray();
        foreach (var piece in pieces)
        {
            var parts = shapes.Where(shape => shape.Name.ToString().StartsWith(piece, StringComparison.Ordinal)).ToArray();
            if (parts.Length == 0) throw new InvalidDataException("The owned model has no piece " + piece);
            foreach (var part in parts) part.Visible = false;
        }
    }

    private Aabb PosedBounds(IEnumerable<Node3D> parts)
    {
        Aabb? bounds = null;
        foreach (var point in parts.SelectMany(Posed)) bounds = bounds?.Expand(point) ?? new Aabb(point, Vector3.Zero);
        return bounds ?? throw new InvalidDataException("Creature has no visible skinned bounds.");
    }

    private IEnumerable<Vector3> Posed(Node3D part)
    {
        // Measure the visible, posed skin rather than its unanimated vertex box.
        var poses = new Transform3D[_skeleton.Node.GetBoneCount()];
        for (var bone = 0; bone < poses.Length; bone++)
        {
            var parent = _skeleton.Node.GetBoneParent(bone);
            // Godot 4 stores the full local pose, including the rest transform.
            poses[bone] = (parent < 0 ? Transform3D.Identity : poses[parent]) *
                _skeleton.Node.GetBonePose(bone);
        }
        foreach (var mesh in part.GetChildren().OfType<MeshInstance3D>().Where(mesh => mesh.Visible && mesh.Skin is not null))
        {
            var arrays = mesh.Mesh.SurfaceGetArrays(0);
            var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var bones = arrays[(int)Mesh.ArrayType.Bones].AsInt32Array();
            var weights = arrays[(int)Mesh.ArrayType.Weights].AsFloat32Array();
            var influences = bones.Length / vertices.Length;
            for (var vertex = 0; vertex < vertices.Length; vertex++)
            {
                var point = Vector3.Zero;
                for (var influence = 0; influence < influences; influence++)
                {
                    var offset = vertex * influences + influence;
                    var bind = bones[offset];
                    point += (poses[mesh.Skin!.GetBindBone(bind)] * mesh.Skin.GetBindPose(bind) * vertices[vertex]) * weights[offset];
                }
                yield return part.Transform * mesh.Transform * point;
            }
        }
    }
}
