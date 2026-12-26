using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Guns;

namespace OpenNV.Runtime.Tools;

/// <summary>Two tracked hands and a head with nobody in the headset. They do only what the guide beside the gun says, through the headset's own controls.</summary>
public abstract partial class GunHandsRobot : Node
{
    private protected readonly Dictionary<string, XRPositionalTracker> _trackers = [];
    private protected NativeXrRig _rig = null!;
    private protected Vector3 _left, _right;
    private protected Basis _rightTurn = Basis.Identity;
    private protected bool _grip;
    private protected string _film = "-";
    private protected int _shots;
    private protected Camera3D? _eye;
    private protected Transform3D? _look;
    private protected Transform3D _head = new(Basis.Identity.Rotated(Vector3.Right, -.42f), new(0, 1.7f, 0));
    private protected Basis _leftTurn = Basis.Identity;
    private protected (Transform3D Aim, Transform3D Load, Vector3 Far)? _stance;
    private protected bool _loading;
    private protected float _nearest = 1;
    // Only where a hand arrives counts: on the way between two holds a person's wrist simply takes another road.
    private protected bool _settled;
    private protected readonly Dictionary<string, (float Twist, float Flex, float Lean, float Refused)> _strain = [];
    private protected string _nearestAt = "";
    private protected Func<Vector3>? _watch;


    internal abstract GunInHands? Held { get; }
    internal abstract RuntimeNativePlayerActor? Arms { get; }
    /// <summary>Something worth a picture is to be seen.</summary>
    private protected virtual Task Seen(string what) => Task.CompletedTask;
    internal GunInHands Hands => Held ?? throw new InvalidOperationException("The gun is not in the tracked hands.");
    internal WorkedGun Gun => Hands.Gun;

    private protected void Trackers()
    {
        foreach (var name in new[] { "head", "left_hand", "right_hand" })
        {
            XRPositionalTracker tracker = name == "head" ? new XRPositionalTracker() : new XRControllerTracker();
            tracker.Name = name;
            tracker.Type = name == "head" ? XRServer.TrackerType.Camera : XRServer.TrackerType.Controller;
            if (name != "head")
            {
                foreach (var input in new[] { "grab", "reload", "menu", "jump", "sprint", "save" }) tracker.Call("set_input", input, false);
                foreach (var input in new[] { "fire", "activate", "pipboy", "finger_trigger", "thumb_touch" }) tracker.Call("set_input", input, 0f);
                tracker.Call("set_input", "move", Vector2.Zero);
                tracker.Call("set_input", "turn", Vector2.Zero);
            }
            XRServer.AddTracker(tracker);
            _trackers.Add(name, tracker);
        }
        _trackers["head"].SetPose("default", _head, Vector3.Zero, Vector3.Zero, XRPose.TrackingConfidenceEnum.High);
    }

    private protected static void Require(bool good, string why)
    {
        if (!good) throw new InvalidOperationException(why);
    }
    private protected void Input(string hand, string name, Variant value) => _trackers[hand].Call("set_input", name, value);

    private protected void Publish()
    {
        if (_rig is null) return;
        var inside = _rig.Origin.GlobalTransform.AffineInverse();
        // The gun is held out to shoot and brought in and tipped over to be loaded. The eyes go where the work is.
        if (_stance is { } stance)
        {
            var to = _loading ? stance.Load : stance.Aim;
            _right = _right.Lerp(to.Origin, .075f);
            _rightTurn = _rightTurn.Orthonormalized().Slerp(to.Basis.Orthonormalized(), .075f);
            var eye = inside.AffineInverse() * _head;
            var watch = _watch?.Invoke() ?? stance.Far;
            var seen = eye.Basis.Orthonormalized().Slerp(Basis.LookingAt(watch - eye.Origin, Vector3.Up), .06f);
            _head = new((inside.Basis * seen).Orthonormalized(), _head.Origin);
        }
        // For a close look the head itself goes there.
        _trackers["head"].SetPose("default", _look is { } look ? inside * look : _head, Vector3.Zero, Vector3.Zero, XRPose.TrackingConfidenceEnum.High);
        foreach (var name in new[] { "default", "grip", "aim" })
        {
            _trackers["left_hand"].SetPose(name, new((inside.Basis * _leftTurn).Orthonormalized(), inside * _left), Vector3.Zero, Vector3.Zero, XRPose.TrackingConfidenceEnum.High);
            _trackers["right_hand"].SetPose(name, new((inside.Basis * _rightTurn).Orthonormalized(), inside * _right), Vector3.Zero, Vector3.Zero, XRPose.TrackingConfidenceEnum.High);
        }
        Input("left_hand", "pipboy", _grip ? 1f : 0f);
        // Two controllers in two fists knock together at about this distance.
        if (_stance is not null && _left.DistanceTo(_right) is var between && between < _nearest)
        {
            _nearest = between;
            _nearestAt = Held?.Gun.Step.ToString() ?? "";
        }
        if (_stance is not null && _settled && Arms is { XrArmsReady: true } body)
            foreach (var arm in new[] { body.XrLeftArm, body.XrRightArm })
            {
                var at = (arm.Left ? "left " : "right ") + Held?.Gun.Step;
                if (arm.Joints.Refused > _strain.GetValueOrDefault(at).Refused) _strain[at] = arm.Joints;
            }
        if (_eye is not null)
        {
            _eye.MakeCurrent();
            _eye.GlobalTransform = _look ?? _rig.Camera.GlobalTransform;
        }
    }

    private protected async Task Frames(int frames)
    {
        for (var frame = 0; frame < frames; frame++)
        {
            Publish();
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
    }

    // A hand starts and stops gently and swings a little out on the way, and it gets where the thing is by then.
    private protected async Task Reach(Func<Transform3D> palm, float seconds, float swing = 0)
    {
        var from = new Transform3D(_leftTurn, _left);
        var frames = Math.Max(2, (int)(seconds * 60));
        var side = _rig.Camera.GlobalBasis.X * -.7f + Vector3.Down * .5f;
        for (var frame = 1; frame <= frames; frame++)
        {
            var s = (float)frame / frames;
            s = s * s * s * (s * (s * 6 - 15) + 10);
            var to = palm();
            _left = from.Origin.Lerp(to.Origin, s) + side * (swing * MathF.Sin(MathF.PI * s));
            _leftTurn = from.Basis.Orthonormalized().Slerp(to.Basis.Orthonormalized(), s);
            // On the way it goes round the other hand. Where it ends is for the gun to answer for.
            var clear = Math.Min(.125f, Math.Min(from.Origin.DistanceTo(_right), to.Origin.DistanceTo(_right)));
            if (_left.DistanceTo(_right) < clear) _left = _right + (_left - _right).Normalized() * clear;
            await Frames(1);
        }
        _settled = true;
        for (var frame = 0; frame < 3; frame++)
        {
            (_leftTurn, _left) = (palm().Basis.Orthonormalized(), palm().Origin);
            await Frames(1);
        }
        _settled = false;
    }
    private protected Task Reach(Func<Vector3> where, float seconds = .35f) => Reach(() => new Transform3D(_leftTurn, where()), seconds);

    // The free hand hangs ready by the ribs.
    private protected Transform3D Rest()
    {
        var body = _stance!.Value.Aim.Basis;
        var fingers = (body * new Vector3(.15f, -.35f, -1)).Normalized();
        var palm = (body * new Vector3(1, -.3f, 0)).Slide(fingers).Normalized();
        return new(new Basis(palm, -fingers, palm.Cross(-fingers)), _rig.Camera.GlobalPosition + body * new Vector3(-.2f, -.45f, -.28f));
    }

    private protected async Task Press()
    {
        Input("right_hand", "reload", true);
        await Frames(3);
        Input("right_hand", "reload", false);
        await Frames(3);
    }

    /// <summary>Does the one thing the guide asks for.</summary>
    private protected async Task Obey()
    {
        var how = Gun.How;
        var feed = how.Feed;
        var work = how.Work;
        var step = Gun.Step;
        // What it has just said about something else stands there for a moment.
        for (var frame = 0; frame < 120 && Hands.Words != GunInHands.Say(step, how); frame++) await Frames(1);
        Require(Hands.Words == GunInHands.Say(step, how) && Hands.Words.Length > 0, "The guide does not say what comes next.");
        _loading = true;
        var hands = Hands;
        var part = (float open) => hands.RealWork(open);
        _watch = step == GunStep.TakeSpare ? () => hands.BeltPlace : () => hands.Frame.Origin;
        switch (step)
        {
            case GunStep.Eject when feed.Pull:
                await Reach(() => hands.PalmWithSpare(hands.RealSpare(0)), .4f, .04f);
                _grip = true;
                await Frames(3);
                await Reach(() => hands.PalmWithSpare(hands.RealSpare(1.5f)), .25f);
                _grip = false;
                await Frames(3);
                break;
            case GunStep.Open when work is { Chambers: true }:
                _grip = false;
                await Frames(2);
                await Reach(() => part(Gun.Open), .42f, .05f);
                _grip = true;
                await Frames(5);
                await Reach(() => part(1.02f), .17f);
                _grip = false;
                await Frames(6);
                break;
            case GunStep.Open:
                await Frames(6);
                await Press();
                await Frames(18);
                break;
            case GunStep.Eject:
                await Frames(14);
                await Press();
                await Frames(6);
                break;
            case GunStep.TakeSpare:
                await Reach(() => hands.PalmWithSpare(hands.BeltSpare), .5f, .05f);
                _grip = true;
                await Frames(8);
                break;
            case GunStep.Insert:
                // Up to the mouth, a moment to line it up, and in with one push. What takes rounds singly gets the next from the same hand.
                await Reach(() => hands.PalmWithSpare(hands.RealSpare(1.15f)), .5f, .06f);
                await Frames(4);
                await Reach(() => hands.PalmWithSpare(hands.RealSpare(0)), .24f);
                await Frames(3);
                if (Gun.Carrying) await Reach(() => hands.PalmWithSpare(hands.RealSpare(1.1f)), .2f);
                else
                {
                    _grip = false;
                    await Frames(4);
                }
                break;
            case GunStep.Close:
                if (work!.Springs)
                {
                    await Frames(10);
                    break;
                }
                _grip = false;
                await Frames(2);
                await Reach(() => part(Gun.Open), .35f, .04f);
                _grip = true;
                await Frames(3);
                await Reach(() => part(0), .22f);
                _grip = false;
                await Frames(12);
                break;
            case GunStep.Work:
                _grip = false;
                await Frames(2);
                await Reach(() => part(Gun.Open), .42f, .05f);
                _grip = true;
                await Frames(5);
                await Seen("work");
                await Reach(() => part(1.02f), .17f);
                break;
            case GunStep.LetGo:
                if (!work!.Springs) await Reach(() => part(0), .18f); else await Frames(3);
                _grip = false;
                await Frames(10);
                break;
            default: throw new InvalidOperationException("The guide ends at " + step + ".");
        }
    }

    /// <param name="stop">Only works the gun, and never puts a new magazine in.</param>
    private protected async Task Load(string when, bool stop = false)
    {
        var steps = new List<GunStep>();
        while (!Gun.Ready)
        {
            if (stop && Gun.Step is (GunStep.Eject or GunStep.TakeSpare or GunStep.Insert)) return;
            steps.Add(Gun.Step);
            Require(steps.Count <= 40, when + ": never ready: " + string.Join(" ", steps.TakeLast(12)));
            await Obey();
        }
        _grip = false;
        await Frames(3);
        _loading = false;
        _watch = null;
        await Reach(Rest, .45f);
        await Frames(12);
        Require(Gun.Ready && Hands.Words == "", when + ": still being told something");
        GD.Print($"  {when}: {string.Join(" > ", steps)}  rounds={Gun.Rounds}");
    }
}
