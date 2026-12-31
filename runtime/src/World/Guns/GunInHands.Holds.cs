using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.World.Guns;

// How the other hand takes hold of things: round a magazine, flat beneath it to push it home, and over the top of a slide.
internal sealed partial class GunInHands
{
    private NativeXrArm? _arm;
    private Basis _facing = Basis.Identity;
    private Transform3D _carry = Transform3D.Identity, _push = Transform3D.Identity, _work = Transform3D.Identity;
    private Dictionary<int, Transform3D>? _carryFingers, _pushFingers, _workFingers;
    private Transform3D? _palm;
    private float _settled;
    private string _holding = "";

    /// <summary>Where the other palm lies while it holds something, or nothing while it is free.</summary>
    internal Transform3D? OtherPalm => _palm;
    /// <summary>The palm that has the spare at a place, and the palm that has the moving part so far open.</summary>
    internal Transform3D PalmWithSpare(Transform3D spare) => spare * _carry;
    internal Transform3D PalmAtWork(float open) => Frame.TranslatedLocal(Gun.How.Work is { } work ? GunHandling.Three(work.Way) * open : Vector3.Zero) * _work;
    /// <summary>The spare hangs so that a hand reaching down for it already has it the way it goes into the gun.</summary>
    internal Transform3D BeltSpare => new(_arm is null ? _facing : _turned * Palm(new(1, -.1f, .1f), new(.1f, -.75f, -.65f)) * _carry.Basis.Inverse(), _belt);
    private Basis _turned = Basis.Identity;
    /// <summary>The spare, so far along its way out of the gun.</summary>
    internal Transform3D SpareAt(float share) => Frame.TranslatedLocal(GunHandling.Three(Gun.How.Feed.Grab) + GunHandling.Three(Gun.How.Feed.Way) * share);
    /// <summary>Where the real hand is for it: a little short of home, clear of the controller in the hand that has the gun.</summary>
    internal Transform3D RealSpare(float share) => SpareAt(share).Translated(Frame.Basis * Gun.Short);
    internal Transform3D RealWork(float open) => PalmAtWork(open).Translated(Frame.Basis * _workShort);

    private const float Apart = .12f;
    private Vector3 _workShort;
    private Vector3 _spaced = Vector3.Inf;
    // Two controllers must never have to touch. The gun hand keeps one place on the gun once it has settled, so this seldom has to be worked out.
    private void Space(Vector3 gunHand)
    {
        if (_arm is null || _spaced.IsFinite() && _spaced.DistanceTo(gunHand) < .003f) return;
        _spaced = gunHand;
        var way = GunHandling.Three(Gun.How.Feed.Way);
        var along = way.Normalized();
        var home = PalmWithSpare(SpareAt(0)).Origin;
        home = Frame.AffineInverse() * home;
        var outward = home - gunHand;
        outward -= along * outward.Dot(along);
        outward = outward.LengthSquared() < .00001f ? Vector3.Forward : outward.Normalized();
        var least = float.MaxValue;
        for (var back = 0f; back <= .121f; back += .01f)
            for (var side = 0f; side <= .121f; side += .01f)
            {
                var push = along * back + outward * side;
                var cost = back + side * 1.5f;
                if (cost >= least) continue;
                if (Enumerable.Range(0, 6).All(step => (home + way * (step * .25f) + push).DistanceTo(gunHand) >= Apart)) (least, Gun.Short) = (cost, push);
            }
        if (Gun.How.Work is null) return;
        var places = Enumerable.Range(0, 5).Select(step => Frame.AffineInverse() * PalmAtWork(step * .25f).Origin).ToArray();
        var off = (places[2] - gunHand).Normalized();
        for (var push = 0f; push <= .1f; push += .005f)
        {
            _workShort = off * push;
            if (places.All(place => (place + _workShort).DistanceTo(gunHand) >= Apart)) break;
        }
    }

    private Transform3D SpareIn(Transform3D palm) => palm.Orthonormalized() * _carry.AffineInverse();

    // A left palm facing one way with its fingers running another.
    private static Basis Palm(Vector3 facing, Vector3 fingers)
    {
        facing = facing.Normalized();
        fingers = (fingers - facing * fingers.Dot(facing)).Normalized();
        return new(facing, -fingers, facing.Cross(-fingers));
    }

    private Task? _fitting;
    private NativeXrArm? _coming;

    // Working out how a hand closes round this gun takes a good part of a second. That goes on beside the game.
    private void BeginHolds(NativeXrArm arm)
    {
        var how = Gun.How;
        var spare = RuntimeNativePlayerActor.MeshesIn(_spare).ToArray();
        var gun = _body.Surfaces.ToArray();
        var apart = arm.Apart();
        _coming = arm;
        _fitting = Task.Run(() => { try { FitHolds(how, apart, spare, gun); } finally { apart.LetGo(); } });
    }

    /// <summary>Whether the hand knows how to take hold of everything yet.</summary>
    internal bool Fitted
    {
        get
        {
            if (_fitting is null) return true;
            if (!_fitting.IsCompleted) return false;
            var done = _fitting;
            _fitting = null;
            done.GetAwaiter().GetResult();
            _arm = _coming;
            return true;
        }
    }

    private void FitHolds(GunHandling how, NativeXrArm arm, (Mesh Mesh, Transform3D Place)[] spare, (Mesh Mesh, Transform3D Place)[] gun)
    {
        var knuckles = .045f;
        NativeXrSolid In(Transform3D hand, (Mesh Mesh, Transform3D Place)[] things) => new(things.Select(row => (row.Mesh, hand.AffineInverse() * row.Place)));
        (Transform3D, Dictionary<int, Transform3D>) Take(Vector3 at, Vector3 facing, Vector3 fingers, float before, (Mesh, Transform3D)[] things, float most)
        {
            var palm = arm.Against(new(Palm(facing, fingers), at - facing.Normalized() * .09f - fingers.Normalized() * before), hand => In(hand, things));
            return (palm, arm.Close(In(arm.HandTarget(palm), things), false, most));
        }
        // Of all the ways to take hold of a thing, the one that is easiest on the arm of somebody who has the gun drawn in to load it.
        (Vector3 Facing, Vector3 Fingers) Easiest(IEnumerable<(Vector3 Facing, Vector3 Fingers, float Awkward)> ways, params Vector3[] places) =>
            ways.Select(way => (way.Facing, way.Fingers, Cost: way.Awkward + places.Max(place =>
                arm.Effort(Loading * new Transform3D(Palm(way.Facing, way.Fingers), place - way.Facing.Normalized() * .03f - way.Fingers.Normalized() * knuckles))))).MinBy(way => way.Cost) is var best && Said(best.Cost) ? (best.Facing, best.Fingers) : default;
        bool Said(float cost)
        {
            GD.Print(FormattableString.Invariant($"OPENNV_GUN_HOLD effort={cost:0.00}"));
            return true;
        }
        IEnumerable<Vector3> Round(Vector3 axis, Vector3 from, int steps) => Enumerable.Range(0, steps).Select(step => new Basis(axis.Normalized(), MathF.Tau * step / steps) * from);
        // Up is towards the gun, whichever way the magazine goes in.
        var way = GunHandling.Three(how.Feed.Way);
        var grab = GunHandling.Three(how.Feed.Grab);
        var home = -way.Normalized();
        var ahead = Vector3.Right - home * home.X;
        ahead = ahead.LengthSquared() < .1f ? Vector3.Up : ahead.Normalized();
        var (facing, fingers) = Easiest(Round(home, ahead, 16).SelectMany(row => new[] { 0, 30f, 55 }.SelectMany(under => new[] { -.5f, 0, .4f, .9f, 1.6f }
            // From the side, or with its foot more and more in the palm.
            .Select(lean => (new Basis(row, Mathf.DegToRad(under)) * home.Cross(row) is var side && side.Dot(home) >= -.01f ? side : new Basis(row, -Mathf.DegToRad(under)) * home.Cross(row), row + home * lean, MathF.Abs(lean - .4f) * .15f + under * .003f)))), grab, grab + way);
        (_carry, _carryFingers) = Take(home * .012f, facing, fingers, knuckles, spare, 1);
        (facing, fingers) = Easiest(Round(home, ahead, 16).Select(row => (home, row, 0f)), grab);
        (_push, _pushFingers) = Take(Vector3.Zero, facing, fingers, .012f, spare, .22f);
        // What no palm can get behind goes in with the fingers that hold it.
        if (arm.Effort(Loading * new Transform3D(Basis.Identity, grab) * _push) > arm.Effort(Loading * new Transform3D(Basis.Identity, grab) * _carry) + .8f) (_push, _pushFingers) = (_carry, _carryFingers);
        if (how.Work is not { } work) return;
        // A slide is taken from above or from the left, with the fingers across it and never before the muzzle.
        var hold = GunHandling.Three(work.Grab);
        var over = new[] { -80f, -60, -40, -20, 0, 20 }.Select(turn => new Basis(Vector3.Right, Mathf.DegToRad(turn)) * Vector3.Down);
        (facing, fingers) = Easiest(over.SelectMany(down => Round(down, Vector3.Right, 24).Where(row => MathF.Abs(row.X) < .85f && row.Z > -.2f).Select(row => (down, row, 0f))), hold, hold + GunHandling.Three(work.Way));
        (_work, _workFingers) = Take(hold + Vector3.Right * ((work.Name ?? work.Piece) == "slide" ? .026f : .012f), facing, fingers, .04f, gun, 1.4f);
        if (OS.GetEnvironment("OPENNV_GRIP_TRACE") == "1")
        {
            GD.Print($"GRIP facing={facing} fingers={fingers} hold={hold} palm={_work.Origin} slideInPalm={_work.AffineInverse() * hold} muzzleward={_work.Basis.Inverse() * Vector3.Right}");
            arm.Trace(In(arm.HandTarget(_work), gun), _workFingers);
        }
    }

    /// <summary>Where a gun is held to be loaded, from the middle of the shoulders: drawn in, muzzle a little up, tipped over towards the free hand.</summary>
    internal static readonly Transform3D Loading = new(Basis.FromEuler(new(Mathf.DegToRad(14), Mathf.DegToRad(12), 0)) * new Basis(Vector3.Forward, Mathf.DegToRad(22)) *
        new Basis(Vector3.Forward, Vector3.Up, Vector3.Right), new(.05f, .03f, -.36f));

    private void Hold(Transform3D left, float seconds)
    {
        if (_arm is null) return;
        var holding = Gun.Working ? "work" : Gun.Carrying ? "carry" : "";
        if (holding != _holding)
        {
            _holding = holding;
            _settled = 0;
        }
        _settled = Math.Min(1, _settled + seconds * 7);
        if (holding == "")
        {
            _palm = null;
            _arm.Grasp = null;
            return;
        }
        Transform3D to;
        _arm.Grasp = _carryFingers;
        if (Gun.Working)
        {
            to = PalmAtWork(Gun.Open);
            _arm.Grasp = _workFingers;
        }
        else if (Gun.Entering is { } way)
        {
            // Guided in with the fingers, driven home with the heel of the hand.
            var share = Mathf.SmoothStep(.55f, .2f, way / GunHandling.Three(Gun.How.Feed.Way).Length());
            to = _spare.GlobalTransform * _carry.InterpolateWith(_push, share);
            if (share > .5f) _arm.Grasp = _pushFingers;
        }
        else to = PalmWithSpare(_spare.GlobalTransform);
        _palm = (_settled < 1 ? left.Orthonormalized().InterpolateWith(to, Mathf.SmoothStep(0, 1, _settled)) : to).Orthonormalized();
    }
}
