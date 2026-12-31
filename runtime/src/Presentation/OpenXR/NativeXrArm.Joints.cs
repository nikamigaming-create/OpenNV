using Godot;

namespace OpenNV.Runtime.Presentation.OpenXR;

// What a person's arm can do. The elbow goes where it leaves the forearm and wrist the least to do, and neither ever turns further than a real one.
internal sealed partial class NativeXrArm
{
    /// <summary>Degrees either way from a thumb-up hand, bent towards the palm or the back, and leaning to the thumb or the little finger.</summary>
    internal const float MostTwist = 85, MostFlex = 72, MostThumbward = 25, MostLittleward = 38;

    /// <summary>How the joints stand, in degrees, after the limits, and how far the hand was asked to turn beyond them.</summary>
    internal (float Twist, float Flex, float Lean, float Refused) Joints { get; private set; }
    private Vector3? _elbowSide;

    private readonly record struct Bend(Vector3 Upper, Vector3 Lower, Vector3 Hinge, Vector3 Elbow);

    private Bend Bent(Vector3 shoulder, Vector3 wrist, Vector3 side)
    {
        var line = wrist - shoulder;
        var reach = line.Length();
        line /= reach;
        var along = (_upperLength * _upperLength - _forearmLength * _forearmLength + reach * reach) / (2 * reach);
        var elbow = shoulder + line * along + side * MathF.Sqrt(Math.Max(0, _upperLength * _upperLength - along * along));
        return new((elbow - shoulder).Normalized(), (wrist - elbow).Normalized(), side.Cross(line).Normalized(), elbow);
    }

    // The hand as an OpenXR grip has it: the left palm faces +X, the right one -X, the fingers run along -Y and the thumb lies at -Z.
    private (float Twist, float Flex, float Lean) Measure(Bend bend, Basis grip)
    {
        var palm = grip.X * (Left ? 1 : -1);
        var fingers = -grip.Y;
        var straight = Turn(fingers, bend.Lower);
        // A bent arm with the thumb up has its palm along the elbow's hinge.
        var neutral = bend.Hinge * (Left ? 1 : -1);
        var twist = neutral.SignedAngleTo((straight * palm).Slide(bend.Lower).Normalized(), bend.Lower);
        var flat = straight * palm;
        var thumb = straight * -grip.Z;
        var away = bend.Lower.Cross(fingers);
        var angle = MathF.Atan2(away.Length(), bend.Lower.Dot(fingers));
        var swing = away.LengthSquared() < 1e-10f ? Vector3.Zero : (fingers - bend.Lower * fingers.Dot(bend.Lower)).Normalized() * angle;
        return (Mathf.RadToDeg(twist), Mathf.RadToDeg(swing.Dot(flat)), Mathf.RadToDeg(swing.Dot(thumb)));
    }

    private Basis Hand(Bend bend, (float Twist, float Flex, float Lean) joints)
    {
        var palm = bend.Hinge * (Left ? 1 : -1);
        palm = new Basis(bend.Lower, Mathf.DegToRad(joints.Twist)) * palm;
        palm = palm.Slide(bend.Lower).Normalized();
        var y = -bend.Lower;
        var x = palm * (Left ? 1 : -1);
        var straight = new Basis(x, y, x.Cross(y));
        var swing = palm * Mathf.DegToRad(joints.Flex) - straight.Z * Mathf.DegToRad(joints.Lean);
        var angle = swing.Length();
        return angle < .0001f ? straight : new Basis(bend.Lower.Cross(swing / angle).Normalized(), angle) * straight;
    }

    private static (float Twist, float Flex, float Lean) Limited((float Twist, float Flex, float Lean) asked)
    {
        var outside = MathF.Sqrt(MathF.Pow(asked.Flex / MostFlex, 2) + MathF.Pow(asked.Lean / (asked.Lean > 0 ? MostThumbward : MostLittleward), 2));
        var share = outside > 1 ? 1 / outside : 1;
        return (Math.Clamp(asked.Twist, -MostTwist, MostTwist), asked.Flex * share, asked.Lean * share);
    }

    private static float Between(Basis one, Basis other) => Mathf.RadToDeg(one.GetRotationQuaternion().AngleTo(other.GetRotationQuaternion()));

    /// <summary>How hard a way of holding something is on the arm, for a palm placed from the middle of the shoulders of somebody standing straight:
    /// nothing for a hand at ease, and a great deal for one that would have to turn further than it can.</summary>
    internal float Effort(Transform3D palm)
    {
        var kept = _elbowSide;
        _elbowSide = null;
        try
        {
            var (bend, wants, turned, over) = Standing(palm);
            var may = Limited(wants);
            float Part(float value, float end) => MathF.Pow(value / end, 2);
            return Part(may.Twist, MostTwist) + Part(may.Flex, MostFlex) + Part(may.Lean, may.Lean > 0 ? MostThumbward : MostLittleward) * .6f + Between(Hand(bend, may), turned) * .25f + over * 20;
        }
        finally { _elbowSide = kept; }
    }

    /// <summary>
    /// Turns the hand round what it holds, about the middle of the palm, until the wrist can point it straight ahead from each of these places,
    /// measured like <see cref="Effort"/>. The original bends some wrists further than a person's goes. Gives how to turn what is held within the hand.
    /// </summary>
    internal Transform3D Ease(params Vector3[] palms)
    {
        if (_aimFromHand is not { } held) return Transform3D.Identity;
        const float AtEase = .93f;
        var palm = _gripFromHand.AffineInverse().Origin;
        var start = held.Basis.Orthonormalized();
        var now = start;
        var grip = _gripFromHand.Basis.Orthonormalized();
        var kept = _elbowSide;
        try
        {
            // As little as will do: every degree of it moves the fingers off the place they were made for. A handle turns freely within the fist,
            // but swung far across it, it is no longer in the hand at all.
            var through = (grip.Inverse() * Vector3.Back).Normalized();
            Basis By(Vector3 degrees) => degrees.LengthSquared() < .0001f ? start : start * new Basis(degrees.Normalized(), Mathf.DegToRad(degrees.Length()));
            float Cost(Vector3 degrees)
            {
                var held = By(degrees);
                var across = degrees.Slide(through).Length();
                var cost = degrees.LengthSquared() * .002f + MathF.Pow(Math.Max(0, across - MostAcross), 2) * 20;
                foreach (var place in palms)
                {
                    _elbowSide = null;
                    var (bend, wants, _, _) = Standing(new(held * grip.Inverse(), place));
                    var may = Limited((wants.Twist / AtEase, wants.Flex / AtEase, wants.Lean / AtEase));
                    var over = Between(Hand(bend, (may.Twist * AtEase, may.Flex * AtEase, may.Lean * AtEase)), Hand(bend, wants));
                    cost += over * over;
                }
                return cost;
            }
            var best = Vector3.Zero;
            var least = Cost(best);
            var ways = new[] { Vector3.Right, Vector3.Left, Vector3.Up, Vector3.Down, Vector3.Forward, Vector3.Back };
            foreach (var way in ways) foreach (var far in new[] { 40f, 80f, 120f }) if (Cost(way * far) is var cost && cost < least) (least, best) = (cost, way * far);
            for (var step = 16f; step > .4f; step /= 2)
                for (var better = true; better;)
                {
                    better = false;
                    foreach (var way in ways) if (Cost(best + way * step) is var cost && cost < least - .001f) (least, best, better) = (cost, best + way * step, true);
                }
            now = By(best).Orthonormalized();
        }
        finally { _elbowSide = kept; }
        EasedDegrees = Between(start, now);
        var eased = start.Inverse() * now;
        EasedAcross = EasedDegrees < .5f ? 0 : (eased.GetRotationQuaternion().GetAxis() * EasedDegrees).Slide((grip.Inverse() * Vector3.Back).Normalized()).Length();
        _aimFromHand = new(now, -(now * palm));
        var turn = now.Inverse() * start;
        var hollow = Hollow;
        return new(turn, hollow - turn * hollow);
    }
    /// <summary>What the wrist would not turn, what is held turns within the fist instead: how, within the hand and about the hollow of the fist.
    /// So a gun points where the controller does, and the arm stays a person's.</summary>
    internal Transform3D Slip { get; private set; } = Transform3D.Identity;
    private const float MostSlip = 50;
    private Transform3D Slipped(Basis missing)
    {
        if (Joints.Refused < .05f) return Transform3D.Identity;
        var turn = missing.GetRotationQuaternion();
        if (turn.GetAngle() > Mathf.DegToRad(MostSlip)) turn = new(turn.GetAxis(), Mathf.DegToRad(MostSlip));
        var by = new Basis(turn);
        var hollow = Hollow;
        return new(by, hollow - by * hollow);
    }

    /// <summary>The hollow of the closed fist, where a handle runs: in front of the palm and out towards the first joints of the fingers. The original's
    /// own handles lie here. What turns in the hand turns about this place, or it leaves the fist.</summary>
    internal Vector3 HollowNow => Hollow;
    private Vector3 Hollow
    {
        get
        {
            var hand = _gripFromHand.AffineInverse();
            var along = (hand.Basis.Orthonormalized() * new Vector3(0, 1, 0)).Normalized();
            if (along.Dot(hand.Origin) < 0) along = -along;
            return hand.Origin + along * .031f + (hand.Basis.Orthonormalized() * Vector3.Right).Normalized() * (Left ? .028f : -.028f);
        }
    }
    private const float MostAcross = 42;
    internal float EasedDegrees { get; private set; }
    /// <summary>How much of that swings the handle across the fist instead of turning it within.</summary>
    internal float EasedAcross { get; private set; }
    /// <summary>Which way what is held points, within the hand.</summary>
    internal Vector3 HeldAhead => _aimFromHand is { } held ? held.Basis.Orthonormalized().Inverse() * Vector3.Forward : Vector3.Zero;

    private (Bend Bend, (float Twist, float Flex, float Lean) Wants, Basis Turned, float Over) Standing(Transform3D palm)
    {
        var rest = _skeleton.Transform;
        var other = _skeleton.FindBone(Left ? "Bip01 R UpperArm" : "Bip01 L UpperArm");
        var shoulder = _skeleton.GetBoneGlobalRest(_upper).Origin;
        var middle = rest * ((shoulder + _skeleton.GetBoneGlobalRest(other).Origin) / 2);
        var grip = rest.AffineInverse() * new Transform3D(palm.Basis, middle + palm.Origin);
        var turned = grip.Basis.Orthonormalized();
        var wrist = (new Transform3D(turned, grip.Origin) * _gripFromHand).Origin;
        var line = wrist - shoulder;
        var far = line.Length();
        var most = _upperLength + _forearmLength - .001f;
        var over = Math.Max(0, far - most);
        if (over > 0) wrist = shoulder + line / far * most;
        var bend = Bent(shoulder, wrist, ElbowSide(shoulder, wrist, turned, Basis.Identity, 0));
        return (bend, Measure(bend, turned), turned, over);
    }

    private float _refusedMove;
    private bool _strained;
    // A hand held at the end of its reach does not flip over to the other end. It has to turn all the way back, at a hand's own pace.
    private (float Twist, float Flex, float Lean) Kept((float Twist, float Flex, float Lean) may, (float Twist, float Flex, float Lean) wants, double delta)
    {
        var beyond = Math.Max(MathF.Abs(wants.Twist - may.Twist), Math.Max(MathF.Abs(wants.Flex - may.Flex), MathF.Abs(wants.Lean - may.Lean))) > .5f;
        if (delta <= 0) return _strained ? (Joints.Twist, Joints.Flex, Joints.Lean) : may;
        if (_strained || beyond && _elbowSide is not null && _posed)
        {
            var most = 540 * (float)delta;
            var now = (Twist: Mathf.MoveToward(Joints.Twist, may.Twist, most), Flex: Mathf.MoveToward(Joints.Flex, may.Flex, most), Lean: Mathf.MoveToward(Joints.Lean, may.Lean, most));
            _strained = beyond || now != may;
            may = now;
        }
        _posed = true;
        return may;
    }
    private bool _posed;

    private static Basis Turn(Vector3 from, Vector3 to) =>
        from.Dot(to) < -.9999f ? new Basis(from.Cross(MathF.Abs(from.Y) < .9f ? Vector3.Up : Vector3.Right).Normalized(), MathF.PI) : new Basis(new Quaternion(from, to));

    // Which way the elbow points. It weighs what each way would ask of the forearm and the wrist against where an elbow likes to hang.
    private Vector3 ElbowSide(Vector3 shoulder, Vector3 wrist, Basis grip, Basis body, double delta)
    {
        var line = (wrist - shoulder).Normalized();
        var inward = _skeleton.Transform.Basis.Orthonormalized().Inverse();
        var up = (body * inward * Vector3.Up).Normalized();
        var outward = (body * inward * (Left ? Vector3.Left : Vector3.Right)).Normalized();
        var back = (body * inward * Vector3.Back).Normalized();
        var hang = (up * -.85f + outward * .45f + back * .3f).Slide(line);
        if (hang.LengthSquared() < .0004f) hang = outward.Slide(line);
        hang = hang.Normalized();
        var before = _elbowSide is { } last && last.Slide(line) is var kept && kept.LengthSquared() > .01f ? kept.Normalized() : (Vector3?)null;
        float Cost(float turn)
        {
            var side = new Basis(line, turn) * hang;
            var bend = Bent(shoulder, wrist, side);
            var (twist, flex, lean) = Measure(bend, grip);
            var outside = bend.Elbow - shoulder;
            static float Over(float value, float easy, float most)
            {
                var over = Math.Max(0, MathF.Abs(value) - easy) / (most - easy);
                return over * over;
            }
            return .5f * turn * turn + Over(twist, 35, MostTwist) * 2.2f + Over(flex, 25, MostFlex) * 1.6f + Over(lean, 10, lean > 0 ? MostThumbward : MostLittleward) * .8f
                + 14 * MathF.Pow(Math.Max(0, outside.Dot(up) / _upperLength + .1f), 2) + 14 * MathF.Pow(Math.Max(0, -outside.Dot(outward) / _upperLength - .15f), 2)
                + (before is { } held ? .3f * MathF.Pow(held.AngleTo(side), 2) : 0);
        }
        // An elbow swings through half a circle at most: never up over the shoulder and round.
        const float Widest = 1.9f;
        var best = 0f;
        var least = float.MaxValue;
        for (var turn = -Widest; turn <= Widest; turn += .1f) if (Cost(turn) is var cost && cost < least) (least, best) = (cost, turn);
        for (var step = .05f; step > .004f; step /= 2) foreach (var turn in new[] { best - step, best + step }) if (MathF.Abs(turn) <= Widest && Cost(turn) is var cost && cost < least) (least, best) = (cost, turn);
        var wanted = new Basis(line, best) * hang;
        if (before is { } from && delta > 0)
        {
            // No quicker than an elbow can swing.
            var angle = from.SignedAngleTo(wanted, line) * (1 - MathF.Exp(-14 * (float)delta));
            var most = 7 * (float)delta;
            wanted = new Basis(line, Math.Clamp(angle, -most, most)) * from;
        }
        _elbowSide = wanted.Slide(line).Normalized();
        return _elbowSide.Value;
    }
}
