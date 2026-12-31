using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A bone that opens a mouth, and how far: a turn in degrees about each of its own axes.</summary>
internal sealed record ClassicCreatureJaw(string Bone, float[] Open);

/// <summary>What a creature can speak with. Something <c>Rooted</c> cannot turn round to whom it talks with.</summary>
internal sealed record ClassicCreatureSpeech(string[] Heads, ClassicCreatureJaw[]? Jaws = null, bool Rooted = false);

/// <summary>Turns the heads and opens the jaws of a body that has no clip for talking, over whatever pose it is in.</summary>
internal sealed class ClassicCreatureFace
{
    /// <summary>How far a head turns away from where its pose has it, in radians.</summary>
    private const float Reach = .7f;
    private const float LookPerSecond = 2.2f;
    /// <summary>How far a head without a jaw dips with every open sound, in radians.</summary>
    private const float Dip = .07f;

    private readonly Skeleton3D _skeleton;
    private readonly Vector3 _forward;
    private readonly (int Bone, Vector3 Forward)[] _heads;
    private readonly (int Bone, Vector3 Axis, float Angle)[] _jaws;
    /// <summary>The shapes a modelled mouth can take, by name and on every mesh that has them.</summary>
    private readonly ILookup<string, (MeshInstance3D Mesh, int Shape)> _lips;
    private readonly List<(int Bone, Quaternion Turn)> _before = [];
    private Vector3? _target;
    private float _look;
    private float _expression;
    private double _clock;
    private float _blink;
    private ClassicPortraitPose? _portrait;
    private Basis _aim;
    private ClassicPortraitExpression? _directed;
    private float _bank;
    private readonly int _chest;
    private readonly int _neck;
    private readonly int _upperNeck;
    private readonly int[] _collarBones;

    internal ClassicCreatureFace(Skeleton3D skeleton, Vector3 forward, ClassicCreatureSpeech speech, Func<Vector3, Vector3> axes, Node3D body)
    {
        _skeleton = skeleton;
        _chest = skeleton.FindBone("Bip01 Spine2");
        _neck = skeleton.FindBone("Bip01 Neck");
        _upperNeck = skeleton.FindBone("Bip01 Neck1");
        _collarBones = [.. new[] { "Bip01 L Clavicle", "Bip01 R Clavicle" }.Select(name => skeleton.FindBone(name)).Where(bone => bone >= 0)];
        _forward = forward;
        _heads = speech.Heads.Select(Find).Select(bone => (bone, skeleton.GetBoneGlobalRest(bone).Basis.Orthonormalized().Inverse() * forward)).ToArray();
        if (_heads.Length == 0) throw new InvalidDataException("A creature that speaks has no head.");
        _jaws = (speech.Jaws ?? []).Select(jaw =>
        {
            if (jaw.Open is not { Length: 3 }) throw new InvalidDataException("A jaw opens about three axes.");
            var turn = axes(new(jaw.Open[0], jaw.Open[1], jaw.Open[2]));
            return (Find(jaw.Bone), turn.Normalized(), Mathf.DegToRad(turn.Length()));
        }).ToArray();
        _lips = (from mesh in body.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
                 where mesh.Mesh is ArrayMesh
                 from shape in Enumerable.Range(0, mesh.GetBlendShapeCount())
                 select (mesh, shape)).ToLookup(row => ((ArrayMesh)row.mesh.Mesh).GetBlendShapeName(row.shape).ToString());
        HasLips = default(ClassicMouth).Shapes.All(row => _lips.Contains(row.Shape));
        int Find(string name) => skeleton.FindBone(name) is var bone and >= 0 ? bone : throw new InvalidDataException("A creature that speaks has no bone " + name);
    }

    internal bool Looking => _target is not null;
    internal bool HasJaw => _jaws.Length > 0;
    internal bool HasLips { get; }
    internal ClassicMouth Mouth { get; set; }
    internal Vector3 Position => _skeleton.GlobalTransform * _skeleton.GetBoneGlobalPose(_heads[0].Bone).Origin;

    /// <summary>Looks at a place in the world, or nowhere in particular any more.</summary>
    internal void LookAt(Vector3? target, double delta, ClassicMood mood = ClassicMood.Neutral)
    {
        if (target is not null) _target = target;
        _look = Mathf.MoveToward(_look, target is null ? 0 : 1, (float)delta * LookPerSecond);
        _expression = Mathf.MoveToward(_expression, mood switch { ClassicMood.Good => 1, ClassicMood.Bad => -1, _ => 0 }, (float)delta * 3);
        _clock += delta;
        var through = (float)(_clock % 3.65);
        _blink = Mathf.SmoothStep(2.77f, 2.84f, through) * (1 - Mathf.SmoothStep(2.84f, 2.96f, through));
        if (_look == 0)
        {
            _target = null;
            _blink = _expression = 0;
        }
    }

    /// <summary>Gives every bone back the pose that was there before.</summary>
    internal void Restore()
    {
        foreach (var (bone, turn) in _before) _skeleton.SetBonePoseRotation(bone, turn);
        _before.Clear();
    }

    internal void Direct(ClassicPortraitPose pose, Basis lens, Basis motion, ClassicPortraitStep step)
    {
        var local = _skeleton.GlobalBasis.Orthonormalized().Inverse() * lens;
        _aim = local * motion * local.Inverse();
        _bank = step.Chest.Roll;
        _directed = step.Expression;
        _portrait = pose;
    }

    internal void ReleasePortrait()
    {
        Restore();
        _portrait = null;
        _directed = null;
    }

    private void Align(int bone, Basis attitude)
    {
        var rest = _skeleton.GetBoneGlobalRest(bone).Basis.Orthonormalized();
        Turn(bone, InParent(bone, (attitude * rest).Orthonormalized().GetRotationQuaternion()));
    }

    internal void Apply()
    {
        Restore();
        if (_portrait is { } frame)
        {
            var head = Basis.FromEuler(new Vector3(-Mathf.DegToRad(frame.Nod), Mathf.DegToRad(frame.Turn), Mathf.DegToRad(frame.Roll)));
            if (_chest >= 0)
            {
                var shoulders = Basis.FromEuler(new Vector3(-Mathf.DegToRad(frame.Bend), Mathf.DegToRad(frame.Chest), Mathf.DegToRad(frame.Bank + _bank)));
                Align(_chest, shoulders);
                if ((frame.NeckBend != 0 || frame.Bend != 0) && _neck >= 0)
                {
                    var share = Mathf.SmoothStep(0, 50, Math.Abs(frame.Bend));
                    Align(_neck, ClassicPortraitDirection.Neck(shoulders, _aim * head, frame.NeckBend, .24f * share));
                    if (_upperNeck >= 0)
                        Align(_upperNeck, ClassicPortraitDirection.Neck(shoulders, _aim * head, frame.NeckBend, .48f * share));
                }
                foreach (var bone in _collarBones) Align(bone, ClassicPortraitDirection.Clavicle(_skeleton, bone, shoulders, frame.Shrug));
            }
            foreach (var (bone, _) in _heads) Align(bone, _aim * head);
        }
        else if (_target is { } target)
            foreach (var (bone, forward) in _heads) Turn(bone, Towards(bone, forward, target));
        var expression = _directed ?? new ClassicPortraitExpression(_expression, _blink);
        Set("Happy", expression.Happy);
        Set("Anger", expression.Anger);
        Set("BlinkLeft", expression.Blink);
        Set("BlinkRight", expression.Blink);
        if (HasLips)
        {
            foreach (var (name, weight) in Mouth.Shapes) Set(name, weight);
            return;
        }
        var open = Mouth.Jaw;
        if (open <= 0) return;
        foreach (var (bone, axis, angle) in _jaws) Turn(bone, _skeleton.GetBonePoseRotation(bone) * new Quaternion(axis, angle * open));
        if (HasJaw) return;
        var nod = new Quaternion(_forward.Cross(Vector3.Up).Normalized(), -Dip * open);
        foreach (var (bone, _) in _heads) Turn(bone, InParent(bone, nod * Pose(bone)));
    }

    private void Set(string name, float weight)
    {
        foreach (var (mesh, shape) in _lips[name]) mesh.SetBlendShapeValue(shape, weight);
    }

    private Quaternion Towards(int bone, Vector3 forward, Vector3 target)
    {
        var pose = Pose(bone);
        var from = (pose * forward).Normalized();
        var to = (_skeleton.GlobalTransform.AffineInverse() * target - _skeleton.GetBoneGlobalPose(bone).Origin).Normalized();
        var angle = from.AngleTo(to);
        var axis = from.Cross(to);
        // Straight behind is no direction to turn a head in.
        if (angle < .001f || axis.LengthSquared() < 1e-6f) return _skeleton.GetBonePoseRotation(bone);
        var turn = Math.Min(angle, Reach) * Mathf.SmoothStep(0f, 1f, _look);
        return InParent(bone, new Quaternion(axis.Normalized(), turn) * pose);
    }

    private Quaternion Pose(int bone) => _skeleton.GetBoneGlobalPose(bone).Basis.GetRotationQuaternion();

    private Quaternion InParent(int bone, Quaternion pose)
    {
        var parent = _skeleton.GetBoneParent(bone);
        return parent < 0 ? pose : (Pose(parent).Inverse() * pose).Normalized();
    }

    private void Turn(int bone, Quaternion turn)
    {
        if (_before.All(row => row.Bone != bone)) _before.Add((bone, _skeleton.GetBonePoseRotation(bone)));
        _skeleton.SetBonePoseRotation(bone, turn);
    }
}
