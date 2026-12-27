using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Talking and listening: the eyes on whom this body talks with, the mouth on the words, the hands and the face on the mood.</summary>
internal sealed partial class ClassicPlayerBody : IClassicPortraitActor
{
    /// <summary>How long the head and the face take to go back to what they did before, in seconds.</summary>
    private const double LettingGo = 1.2;

    private static readonly Dictionary<string, float> NoExpression = [];
    private static readonly Dictionary<string, float> Pleased = new() { ["MoodPleasant"] = 1, ["Happy"] = .5f };
    private static readonly Dictionary<string, float> Displeased = new() { ["MoodAnnoyed"] = 1, ["Anger"] = .8f };

    private readonly ClassicDemeanour _demeanour = new();
    private ClassicGesturing? _gesturing;
    private double _gesturedAt;
    private double _letGo;
    private Action? _headSetup;
    private bool _turning;

    public string SpeaksWith => _actor.HasFaceShapes(default(ClassicMouth).Shapes.Select(row => row.Shape)) ? "face" : "head";
    public Vector3 FacePosition => Rooted && Framing.FaceHeight is { } height
        ? ToGlobal(Vector3.Up * height)
        : _actor.HeadTargetPoint ?? GlobalPosition + Vector3.Up * 1.56f;

    public ClassicLamp[] Lamps { get; internal set; } = ClassicLamp.Ordinary;
    public ClassicFraming Framing { get; internal set; } = new();
    internal bool Rooted { get; set; }

    public Vector3 Facing => (-_actor.GlobalBasis.Z).Slide(Vector3.Up).Normalized();

    public void AttendTo(Vector3 target, double delta) => LookTo(target, delta, withHands: true);

    /// <summary>Looks at somebody as in conversation, but the hands stay where a part in a film has put them.</summary>
    internal void Watch(Vector3 target, double delta) => LookTo(target, delta, withHands: false);

    private void LookTo(Vector3 target, double delta, bool withHands)
    {
        _headSetup?.Invoke();
        _headSetup = null;
        _demeanour.Advance(delta);
        if (withHands && !Rooted && !SittingForPortrait) Gesturing().Attend(_demeanour.Mood);
        var direction = GlobalBasis.Inverse() * (target - GlobalPosition);
        direction.Y = 0;
        // A seated/anchored animation is local to its station. Never swing
        // the furniture towards the camera when the player talks to its owner.
        if (!Rooted && _station is null && direction.LengthSquared() > .0001f) _turning = true;
        else direction = -_actor.Basis.Z;
        Publish(false, 0, direction, delta);
        if (SittingForPortrait) DirectPortrait();
        else _actor.PublishHeadTarget(_demeanour.LookingFrom(FacePosition, target));
        _letGo = LettingGo;
    }

    public void TurnAway()
    {
        EndPortrait();
        _demeanour.Forget();
        _actor.Express(NoExpression);
        _gesturing?.Release();
    }

    public void Feel(ClassicMood mood)
    {
        _demeanour.Feel(mood);
        _actor.Express(mood switch { ClassicMood.Good => Pleased, ClassicMood.Bad => Displeased, _ => NoExpression });
    }

    public void Say(double? seconds, double length)
    {
        _demeanour.Speaking = seconds is not null;
        if (Rooted || SittingForPortrait) return;
        if (seconds is { } said) Gesturing().Say(length - said);
        else _gesturing?.Say(null);
    }

    public void Shape(ClassicMouth mouth) => _actor.ShapeMouth(mouth.ForPortrait(SittingForPortrait ? MouthPicture : null).Shapes);

    /// <summary>Lays the gestures of a conversation over the idle, for the time since they were last seen.</summary>
    private void Gesture(bool moving)
    {
        // Whoever walks away takes their hands along.
        if (moving) _gesturing?.Drop();
        else _gesturing?.Apply(Math.Max(0, _idleSeconds - _gesturedAt));
        _gesturedAt = _idleSeconds;
    }

    private void LetGo(double delta)
    {
        if (_letGo <= 0) return;
        _actor.PublishHeadTarget(null);
        _actor.AdvanceFaceAnimation(delta);
        _letGo -= delta;
    }

    private ClassicGesturing Gesturing()
    {
        if (_gesturing is not null) return _gesturing;
        var skeleton = _actor.Skeleton;
        var seated = _station is not null;
        return _gesturing = new(ClassicGestureLibrary.Of(_source), skeleton, seated, _actor.Appearance.Female, Moves);

        bool Moves(int bone)
        {
            // Hands that hold something stay with it.
            if (_heldPose is not null)
                return skeleton.Node.GetBoneName(bone).ToString() is var name && (name.StartsWith("Bip01 Neck", StringComparison.Ordinal) || name.StartsWith("Bip01 Head", StringComparison.Ordinal));
            return !_curled.ContainsKey(bone) && (!seated || Under(bone, skeleton.BoneIndex("Bip01 Spine")));
        }

        bool Under(int bone, int ancestor)
        {
            while (bone >= 0 && bone != ancestor) bone = skeleton.Node.GetBoneParent(bone);
            return bone == ancestor;
        }
    }
}
