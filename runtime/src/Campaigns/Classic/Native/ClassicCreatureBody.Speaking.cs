using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Talking and listening with a body the later games gave nothing to say.</summary>
internal sealed partial class ClassicCreatureBody : IClassicPortraitActor
{
    private const float TurnPerSecond = 2.6f;

    private readonly ClassicDemeanour _demeanour = new();
    private ClassicCreatureFace? _face;
    private Vector3 _facing = Vector3.Forward;
    private bool _turned;
    /// <summary>The share of its idle that went by in conversations, while the original's clock stood still.</summary>
    private double _talked;
    internal bool Rooted => _binding.Speech?.Rooted == true;

    public string SpeaksWith => _face switch { null => "nothing", { HasLips: true } => "face", { HasJaw: true } => "jaw", _ => "head" };
    public Vector3 FacePosition => _face?.Position ?? GlobalPosition + Vector3.Up * PresentationHeight * .9f;

    public ClassicLamp[] Lamps { get; internal set; } = ClassicLamp.Ordinary;
    public ClassicFraming Framing { get; internal set; } = new();

    public Vector3 Facing => (GlobalBasis * _facing).Slide(Vector3.Up).Normalized();
    private ClassicPortraitPose? _framed;
    private double _unframedPhase;
    private ClassicPortraitDirection _direction;
    private Basis _portraitLens;
    public ClassicPortraitStep PortraitStep { get; set; }
    public int? MouthPicture { get; set; }
    public ClassicMood PortraitMood => _demeanour.Mood;

    public void BeginPortrait(Vector3 from, float size, ClassicFraming camera)
    {
        if (camera.Pose is null || _face is null) return;
        _unframedPhase = _phase;
        _direction = ClassicPortraitDirection.At(camera, size);
        _portraitLens = Basis.LookingAt(-from);
        _framed = camera.Pose;
    }

    public void EndPortrait()
    {
        if (_framed is null) return;
        _framed = null;
        _face!.ReleasePortrait();
        _phase = _unframedPhase;
        PortraitStep = default;
        MouthPicture = null;
        if (_own is null) Publish();
        else PassIdle(0);
    }

    public void AttendTo(Vector3 target, double delta)
    {
        _demeanour.Advance(delta);
        if (!Rooted)
        {
            var direction = GlobalBasis.Inverse() * (target - GlobalPosition);
            direction.Y = 0;
            if (direction.LengthSquared() > .0001f) TurnTo(direction, delta);
        }
        _face?.LookAt(_demeanour.LookingFrom(FacePosition, target), delta, _demeanour.Mood);
        if (_framed is not null)
        {
            _face!.Direct(_framed, _portraitLens, _direction.Head(PortraitStep.Head, Vector3.Zero), PortraitStep);
            if (_own is not null) Seek("idle", 0);
            else
            {
                _phase = 0;
                Publish();
            }
            return;
        }
        if (_own is not null)
        {
            PassIdle(delta);
            return;
        }
        var share = delta / (_idle ? _cycleSeconds : _animation.Sequence.StopTime - _animation.Sequence.StartTime);
        _talked = (_talked + share) % 1;
        _phase = (_phase + share) % 1;
        Publish();
    }

    public void TurnAway()
    {
        EndPortrait();
        _demeanour.Forget();
    }
    public void Feel(ClassicMood mood) => _demeanour.Feel(mood);
    public void Say(double? seconds, double length) => _demeanour.Speaking = seconds is not null;
    public void Shape(ClassicMouth mouth)
    {
        if (_face is null) return;
        _face.Mouth = mouth.ForPortrait(_framed is null ? null : MouthPicture);
        _face.Apply();
    }

    /// <summary>Turns the way the original has it facing, a little at a time when it comes from a conversation.</summary>
    internal void Face(Vector3 facing)
    {
        if (_face is { Looking: true }) _face.LookAt(null, GetProcessDeltaTime());
        if (_turned) _turned = !TurnTo(facing, GetProcessDeltaTime());
        else
        {
            _facing = facing;
            Stand(facing);
        }
    }

    /// <summary>True once it faces that way.</summary>
    private bool TurnTo(Vector3 facing, double delta)
    {
        _turned = true;
        var angle = _facing.SignedAngleTo(facing, Vector3.Up);
        var step = TurnPerSecond * (float)delta;
        var arrived = Math.Abs(angle) <= step;
        _facing = arrived ? facing : _facing.Rotated(Vector3.Up, Math.Sign(angle) * step);
        Stand(_facing);
        return arrived;
    }
}
