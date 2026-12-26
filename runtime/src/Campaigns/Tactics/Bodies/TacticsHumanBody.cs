using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>A person of the owned game: their clothes, their face, what they hold and how they use it.</summary>
/// <remarks>Armour nobody has made yet is not worn. A sign says so.</remarks>
internal sealed partial class TacticsHumanBody : TacticsBody
{
    // The numbers the old games give the ways of dying. Our own bodies go by them.
    private const int FallBack = 20, FallForward = 21, TornApart = 25, Burnt = 29;
    // How quickly somebody goes over from one thing to the next, in seconds.
    private const double Soon = .16;
    private const float SlowestRun = (TacticsBearing.RunMetresPerSecond + 1.4f) / 2;

    private readonly TacticsHandling _hands;
    private readonly Func<string?, ClassicPlayerBody?> _dress;
    private readonly bool _fallsForward;
    private ClassicPlayerBody _body;
    private string? _armour;
    private TacticsGear? _gear;
    private bool _held;
    private string? _emptyBecause, _notWorn;
    private Label3D? _sign;
    private double _gone;
    private bool _moved;
    internal bool Resting { get; set; }
    private (TacticsStance By, double Seconds)? _way;

    /// <param name="dress">Makes the person anew in other armour, by its sprite. Null when nobody has made that armour yet.</param>
    internal TacticsHumanBody(TacticsMotions motions, TacticsHandling hands, Func<string?, ClassicPlayerBody?> dress, string? armour, bool fallsForward) : base(motions)
    {
        (_hands, _dress, _armour, _fallsForward) = (hands, dress, armour, fallsForward);
        _body = dress(armour) ?? throw new InvalidDataException("Somebody wears from the beginning what nobody has made.");
        _hands.Teach(_body);
        AddChild(_body);
    }

    public override string? Missing => _emptyBecause ?? _notWorn;
    public override string SpeaksWith => _body.SpeaksWith;
    public override Vector3 FacePosition => _body.FacePosition;
    public override Vector3 Facing => _body.Facing;
    public override Vector3 Muzzle => _body.HeldNode is { } held ? TacticsShapes.FarEnd(held, Facing) : FacePosition + Facing * .3f;

    public override void Wait(double delta)
    {
        base.Wait(delta);
        _body.Wait(delta);
    }

    public override void Reset()
    {
        Resting = false;
        _body.RestingPose = null;
        _way = null;
        base.Reset();
    }

    public override void Wear(TacticsGear? armour)
    {
        var sprite = armour?.Kind.Sprite;
        if (sprite == _armour) return;
        _armour = sprite;
        _sign?.Free();
        (_sign, _notWorn) = (null, null);
        if (_dress(sprite) is not { } body)
        {
            const float AboveTheHead = 1.9f;
            _notWorn = armour!.Kind.Name;
            _sign = TacticsPaintedBody.Sign(_notWorn, AboveTheHead);
            AddChild(_sign);
            return;
        }
        var (old, turned) = (_body, _body.Facing);
        _body = body;
        AddChild(_body);
        old.Free();
        _hands.Teach(_body);
        _held = false;
        Take(_gear);
        _body.Publish(false, 0, GlobalBasis.Inverse() * turned);
    }

    public override void AttendTo(Vector3 target, double delta)
    {
        Course.Advance(delta, _ => { });
        Prepare(0, delta);
        _body.AttendTo(target, delta);
    }

    public override void TurnAway() => _body.TurnAway();
    public override void Feel(ClassicMood mood) => _body.Feel(mood);
    public override void Say(double? seconds, double length) => _body.Say(seconds, length);
    public override void Shape(ClassicMouth mouth) => _body.Shape(mouth);

    protected override void Take(TacticsGear? gear)
    {
        if (_held && gear?.Kind.Sprite == _gear?.Kind.Sprite) return;
        (_gear, _held) = (gear, true);
        _body.Settle(Soon);
        _emptyBecause = _hands.Fill(_body, gear);
    }

    protected override void Begin() => _body.Settle(Course.Death is not null && Course.Share >= 1 ? 0 : Soon);

    protected override void Change(TacticsStance before, double seconds)
    {
        var far = Math.Abs(before - Stance) > 1;
        _way = far && seconds > 0 ? (TacticsStance.Crouch, seconds / 2) : null;
        _body.Settle(far ? seconds / 2 : seconds);
    }

    protected override void Show(Vector3 facing, float metresPerSecond, double delta)
    {
        Prepare(metresPerSecond, delta);
        _body.Publish(_moved, _gone, facing);
    }

    private void Prepare(float metresPerSecond, double delta)
    {
        Pass(delta);
        _body.RestingPose = Resting && Course.Death is null ? _hands.Poses["sleep"] : null;
        var moves = metresPerSecond > 0 && Course.Death is null;
        if (moves != _moved) _body.Settle(Soon);
        _moved = moves;
        _body.Gait = (_way?.By ?? Stance) switch
        {
            TacticsStance.Crouch => ClassicGait.Crouch,
            TacticsStance.Prone => ClassicGait.Lie,
            _ => metresPerSecond > SlowestRun ? ClassicGait.Run : ClassicGait.Walk,
        };
        _gone += metresPerSecond * delta / _body.Strides[_body.Gait];
        Act();
    }

    // Nobody goes straight from their feet onto their belly.
    private void Pass(double delta)
    {
        if (_way is not { } way) return;
        _way = way.Seconds > delta ? (way.By, way.Seconds - delta) : null;
        if (_way is null) _body.Settle(way.Seconds);
    }

    private void Act()
    {
        var share = Course.Share;
        _body.Perform(null, 0);
        _body.Besides = null;
        if (Course.Death is { } death) _body.Act(NumberOf(death), share);
        else if (Course.Deed is not { } deed) _body.Act(null, 0);
        else if (deed == TacticsDeed.Recoil && Stance != TacticsStance.Stand) _body.Besides = (_hands.Flinch, MathF.Sin((float)share * MathF.PI));
        else if (_hands.MoveFor(deed, _gear) is { } move)
        {
            _body.Act(null, 0);
            _body.Perform(move, share);
        }
        else _body.Act(_hands.ActFor(deed), share);
    }

    private int NumberOf(TacticsDeath death) => death switch
    {
        TacticsDeath.Explode or TacticsDeath.Cutinhalf => TornApart,
        TacticsDeath.Fire or TacticsDeath.Melt => Burnt,
        _ => _fallsForward || Stance == TacticsStance.Prone ? FallForward : FallBack,
    };
}
