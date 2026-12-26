using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Blows, falls and the dead: the original's animation number and its share of the clip pick the pose, on the same body that walks and talks.</summary>
internal sealed partial class ClassicPlayerBody
{
    private readonly Dictionary<int, Transform3D> _unposed = [];
    private Dictionary<int, ClassicBodyAction> _actions = [];
    private Dictionary<string, ClassicBodyPose> _poses = [];
    private ClassicBodyPose? _stance;
    private Func<string, Node3D>? _remains;
    private (int Animation, double Phase)? _act;
    private Node3D? _left;
    private int _rest = -1;

    /// <summary>How each joint is turned at this moment besides, for somebody who acts a part.</summary>
    internal Func<string, Vector3>? Bearing { get; set; }

    /// <summary>Stance names the pose in which somebody holds themselves whatever they do, when it is not that of everybody else.</summary>
    internal void ConfigureActions(IReadOnlyList<ClassicBodyAction> actions, Dictionary<string, ClassicBodyPose> poses, Func<string, Node3D> remains, int rest, string? stance = null)
    {
        _actions = actions.SelectMany(row => row.Animations.Select(animation => (animation, row))).ToDictionary(row => row.animation, row => row.row);
        _poses = poses;
        _remains = remains;
        _stance = stance is null ? null : Known(stance);
        if (rest >= 20)
        {
            _rest = Kind(rest);
            Act(null, 0);
        }
    }
    // The single-picture endings of the original's deaths are the same deaths, over.
    private static int Kind(int animation) => animation is >= 48 and < 64 ? animation - 28 : animation;

    /// <summary>Sets what the body does from the next publish on. False when it has no such action.</summary>
    internal bool Act(int? animation, double phase)
    {
        if (animation is null or 0)
        {
            _act = _rest >= 0 ? (_rest, 1) : null;
            Leave(null, false);
            if (_rest >= 0) return Act(_rest, 1);
            return true;
        }
        if (!_actions.TryGetValue(Kind(animation.Value), out var action)) return false;
        _act = (Kind(animation.Value), animation.Value >= 48 ? 1 : Math.Clamp(phase, 0, 1));
        Leave(action.Becomes, _act.Value.Phase > .45);
        return true;
    }
    private void Leave(string? model, bool gone)
    {
        if (model is not null && gone && _left is null)
        {
            _left = _remains!(model);
            AddChild(_left);
        }
        if (_left is not null) _left.Visible = model is not null && gone;
        _actor.Visible = model is null || !gone;
    }

    private void Unpose()
    {
        foreach (var (bone, pose) in _unposed) _actor.Skeleton.Node.SetBonePose(bone, pose);
        _unposed.Clear();
    }
    private void Pose()
    {
        if (!_actor.Visible) return;
        if (_act is not { } act)
        {
            if (_stance is null && Bearing is null) return;
            Turn(bone => (_stance?.Turn(bone) ?? Vector3.Zero) + (Bearing?.Invoke(bone) ?? Vector3.Zero), _stance?.Shift ?? Vector3.Zero);
            return;
        }
        var steps = _actions[act.Animation].Steps;
        var next = Array.FindIndex(steps, step => step.At >= act.Phase);
        if (next < 0) next = steps.Length - 1;
        var last = Math.Max(0, next - 1);
        ClassicBodyPose? from = Find(steps[last].Pose), to = Find(steps[next].Pose);
        var span = steps[next].At - steps[last].At;
        var share = span <= 0 ? 1 : (float)((act.Phase - steps[last].At) / span);
        share = share * share * (3 - 2 * share);
        if (from is null && to is null) return;
        Turn(bone => (from?.Turn(bone) ?? Vector3.Zero).Lerp(to?.Turn(bone) ?? Vector3.Zero, share), (from?.Shift ?? Vector3.Zero).Lerp(to?.Shift ?? Vector3.Zero, share));

        ClassicBodyPose? Find(string? name) => name is null ? _stance : Known(name);
    }

    private ClassicBodyPose Known(string name) => _poses.TryGetValue(name, out var pose) ? pose : throw new InvalidDataException("Unknown body pose: " + name);

    private void Turn(Func<string, Vector3> turn, Vector3 shift)
    {
        var before = ClassicBodyPose.Hold(_actor.Skeleton.Node, turn, shift);
        for (var bone = 0; bone < before.Length; bone++) _unposed.Add(bone, before[bone]);
    }
}
