using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// The dipping: somebody bound from head to foot stands on a platform in the hall of the vats. The claw fetches them, carries
/// them over the fluid and lets go. A hand comes up once more, closes on nothing and goes down.
/// </summary>
internal sealed partial class ClassicVatFilm(ClassicFilmSet set) : ClassicCutFilm(set, length: 40.8f, darkens: 1.1f)
{
    private const string Hall = "Hall";
    // What the claw does, and when.
    private const float BridgeLeaves = 3, BridgeArrives = 13.2f, Reaches = 13.1f, Touches = 15.3f, Closes = 15.4f, Holds = 16f, Lifts = 16.4f, Lifted = 18.4f;
    private const float Swings = 18.3f, Over = 23.5f, Lowers = 24.3f, Lowered = 28.8f, LetsGo = 31f, Opened = 31.25f, Climbs = 32.4f;
    private const float Travels = 10.7f, AtTheRing = 6.77f, High = 8.45f, Low = 7.4f;
    private const float BehindTheBridge = 1.3f, RingAt = 2.03f, Weight = 9.8f;
    // What the hand does, and when.
    private const float HandRises = 33.95f, HandStands = 35f, HandCloses = 35.7f, HandShut = 37.7f, HandSinks = 37.8f, HandGone = 39.3f;
    private const float HandHidden = 1.93f, HandHighest = 2.49f;
    private static readonly Vector3 Drop = new(5.45f, ClassicVatHall.FluidLevel, 12), Reaching = new(5.75f, 0, 11.9f);
    private static readonly string[] Fingers = ["thumb", "index", "middle", "ring", "little"];

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Hall, new(.0f, 5.55f, .6f), new(.9f, 4.9f, 12), new(.3f, 6.6f, 7.0f), new(2.5f, 4.9f, 12), 56),
        new(5.5f, Hall, new(-.2f, 9.1f, 6.6f), new(1.7f, 3.9f, 11.9f), new(1.1f, 8.9f, 6.5f), new(2.2f, 3.9f, 11.9f), 54),
        new(9.5f, Hall, new(1.0f, 12.9f, 8.3f), new(2.6f, 4.6f, 11.8f), new(1.7f, 12.9f, 11.0f), new(2.9f, 4.6f, 12.3f), 54),
        new(13, Hall, new(.9f, 6.15f, 6.9f), new(2.5f, 5.5f, 12), new(1.0f, 6.2f, 7.2f), new(2.6f, 6.0f, 12), 48),
        new(20, Hall, new(1.4f, 7.3f, 6.2f), new(2.9f, 6.3f, 12), new(2.7f, 7.7f, 6.4f), new(5.2f, 5.6f, 12), 50),
        new(24.1f, Hall, new(5.75f, 11.6f, 10.0f), new(5.85f, 2.25f, 12.7f), new(5.75f, 11.1f, 10.0f), new(5.85f, 2.25f, 12.7f), 41),
        new(29.2f, Hall, new(4.05f, 7.0f, 9.75f), new(5.38f, 6.43f, 12), new(4.2f, 7.0f, 9.95f), new(5.4f, 7.05f, 12), 42),
        new(31.62f, Hall, new(4.5f, 3.75f, 8.0f), new(5.75f, 2.5f, 12), new(4.6f, 3.6f, 8.3f), new(5.85f, 2.4f, 12), 44),
        new(34.2f, Hall, new(5.62f, 3.20f, 10.72f), new(5.74f, 2.40f, 11.9f), new(5.66f, 3.16f, 10.80f), new(5.75f, 2.38f, 11.9f), 20),
    ];

    // Hanging in the straps, the head low, and then again with everything there is against it: away from the vat, the knees drawn up.
    private static readonly ClassicBearing[] Bound =
    [
        new("head", new(24, 0, 5), Stresses: new(-44, 26, -16), Wanders: new(3, 9, 5)),
        new("belly", new(3, 0, 0), Stresses: new(-6, -10, 9), Wanders: new(1, 2, 1.2f)),
        new("hips", Vector3.Zero, Stresses: new(-6, -12, 7), Wanders: new(0, 2, 1)),
        new("thighs", Vector3.Zero, Stresses: new(-34, -6, 5), Wanders: new(1, 0, .6f)),
        new("shins", Vector3.Zero, Stresses: new(52, 0, 0)),
        new("feet", Vector3.Zero, Stresses: new(30, 0, 0)),
    ];

    // They have seen this many times: the weight on one leg, the gun low, the head going slowly from side to side.
    private static readonly ClassicBearing[] Bored =
    [
        new("Bip01 Spine", new(-6, 0, 4), Wanders: new(1.5f, 2, 3)),
        new("Bip01 Spine1", new(-5, 4, 3), Wanders: new(1, 2, 1.5f)),
        new("Bip01 Spine2", new(-5, 3, 0), Wanders: new(1, 2, 1)),
        new("Bip01 Neck", new(-4, 0, -4), Wanders: new(2, 7, 2)),
        new("Bip01 Head", new(4, 0, -5), Wanders: new(3, 14, 4)),
    ];

    private readonly List<(ClassicCreatureBody Body, ClassicActing Acting, float Own)> _guards = [];
    private readonly (float From, float Lasts, float Strength)[] _struggles = [(3.2f, .9f, .16f), (7.6f, .8f, .18f), (13.6f, 1.4f, .24f), (16.3f, 1.8f, .8f), (20.6f, 1.3f, .75f), (22.6f, 1.5f, .9f), (25.2f, 1.2f, .7f), (27.0f, 1.6f, .95f), (29.3f, 1.4f, 1)];
    private ClassicVatHall _hall = null!;
    private Node3D _bound = null!, _hand = null!;
    private ClassicActing _victim = null!;
    private Skeleton3D _handBones = null!;
    private GpuParticles3D _splash = null!, _spout = null!, _wet = null!;
    private SpotLight3D _key = null!, _rim = null!, _handKey = null!;

    protected override void Build()
    {
        var scene = Place(Hall, ClassicVatHall.Air(Indoors(new Color("6a6c5c"), .13f)));
        scene.AddChild(_hall = new(Stage) { Power = .5f });
        var stand = _hall.Loose("stand");
        (stand.Position, stand.Rotation) = (ClassicVatHall.Platform + Vector3.Up * .01f, new(0, Mathf.Pi, 0));
        scene.AddChild(stand);
        scene.AddChild(_bound = Stage.Own("film_vat_bound"));
        _victim = new(Bones(_bound), Bound);
        LightFigure(scene);
        // On the wet fluid every lamp would be a white patch.
        foreach (var light in new[] { _key, _rim, _handKey }) light.LightSpecular = .04f;
        PlaceGuards(scene);
        RaiseHand(scene);
        scene.AddChild(_splash = Splash(Drop, around: .36f, throws: 4.4f, ClassicVatFluid.Drop()));
        scene.AddChild(_spout = Splash(Drop, around: .10f, throws: 6f, ClassicVatFluid.Drop()));
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        Ride(seconds);
        _hall.Advance(seconds);
        MoveFigure(seconds, _hall.Hang(Claw(Math.Min(seconds, LetsGo))));
        if (seconds > LetsGo) _hall.Hang(Claw(seconds));
        MoveHand(seconds);
        foreach (var (guard, acting, own) in _guards)
        {
            guard.PublishPhase(0, (seconds / 6.5f + own) % 1);
            acting.Play(seconds + own * 40, 0);
        }
        var falls = LetsGo + Mathf.Sqrt(2 * FallHeight / Weight);
        _hall.Fluid(2).Fallen(Drop, seconds - falls);
        if (seconds >= falls && seconds < falls + .3f && !_splash.Emitting)
        {
            _splash.Restart();
            _spout.Restart();
        }
        var fromAbove = seconds >= Cuts[5].From && seconds < Cuts[6].From;
        var close = seconds >= Cuts[8].From;
        // The lamps stay with the empty claw for as long as it is seen.
        var falling = seconds >= Cuts[7].From;
        Follow(falling ? Drop : seconds < LetsGo ? _bound.GlobalPosition + Vector3.Up : _hall.Part("claw_head").GlobalPosition, falling || fromAbove ? .3f : 1);
        // Seen from above everything stands black before the fluid. Behind the hand it is darker, so that the hand is what shines.
        _hall.Live(2, fromAbove ? 1.8f : close ? .28f : 1);
        _handKey.Visible = close;
    }

    // In the third shot the camera sits on the crane, behind its bridge.
    private void Ride(float seconds)
    {
        if (seconds < Cuts[2].From || seconds >= Cuts[3].From) return;
        var way = Way(Cuts[2].From, Cuts[3].From, seconds);
        Camera.Position = Camera.Position with { Z = Claw(seconds).Along - BehindTheBridge };
        Camera.LookAt(Cuts[2].Aim.Lerp(Cuts[2].LastAim, way));
    }

    // The hard lamp and the one behind go with whom they are meant for.
    private void Follow(Vector3 whom, float share)
    {
        foreach (var (light, energy) in new[] { (_key, 6f), (_rim, 4.5f) })
        {
            light.LookAt(whom);
            light.LightEnergy = energy * share;
        }
    }

    private static float FallHeight => Low - ClassicVatHall.Grip - RingAt - ClassicVatHall.FluidLevel;

    private static float Way(float from, float to, float seconds) => Mathf.SmoothStep(from, to, seconds);

    private static ClassicClawPlace Claw(float seconds)
    {
        var along = Mathf.Lerp(3.5f, 12, Way(BridgeLeaves, BridgeArrives, seconds));
        var across = Mathf.Lerp(ClassicVatHall.Platform.X, Drop.X, Way(Swings, Over, seconds));
        var head = Travels
            - (Travels - AtTheRing) * Way(Reaches, Touches, seconds)
            + (High - AtTheRing) * Way(Lifts, Lifted, seconds)
            - (High - Low) * Way(Lowers, Lowered, seconds)
            + 1.6f * Way(Climbs, Climbs + 5, seconds);
        var closed = Way(Closes, Holds, seconds) - Way(LetsGo - .05f, Opened, seconds);
        // Every start and stop leaves the cable swinging. Without its load it jumps.
        var swing = new Vector2(
            Swing(seconds, Swings + .4f, -.10f) + Swing(seconds, Over - .5f, .13f) + Swing(seconds, LetsGo + .1f, .07f),
            Swing(seconds, BridgeLeaves, .08f) + Swing(seconds, BridgeArrives - 1.6f, -.11f) + Swing(seconds, Lifts, .025f) + Swing(seconds, LetsGo, -.05f));
        return new(across, along, head, closed, swing);
    }

    private static float Swing(float seconds, float begins, float wide)
    {
        var since = seconds - begins;
        return since < 0 ? 0 : wide * MathF.Exp(-since * .42f) * Mathf.Sin(since * 1.75f);
    }

    private void MoveFigure(float seconds, Transform3D held)
    {
        var strain = 0f;
        foreach (var (from, lasts, strength) in _struggles)
        {
            var share = (seconds - from) / lasts;
            if (share is > 0 and < 1) strain = strength * Mathf.Sin(share * Mathf.Pi) * (.8f + .2f * Mathf.Sin(seconds * 17));
        }
        var hangs = Way(Lifts, Lifted, seconds);
        _victim.Play(seconds, Math.Min(1, strain + .20f * hangs));
        var stands = new Transform3D(new Basis(Vector3.Up, Mathf.Pi + .10f), ClassicVatHall.Platform + Vector3.Up * .035f);
        if (seconds < Lifts)
        {
            // On their feet they can only lean and turn a little.
            _bound.Transform = stands * new Transform3D(Basis.FromEuler(new(.05f * strain * Mathf.Sin(seconds * 9), .5f * strain * Mathf.Sin(seconds * 6), .16f * strain * Mathf.Sin(seconds * 7.3f))), Vector3.Zero);
            return;
        }
        // From the ring down they swing by themselves, and turn slowly.
        var fallen = Math.Max(0, seconds - LetsGo);
        var turns = Mathf.Pi + .10f + hangs * (.55f * Mathf.Sin((seconds - Lifts) * .62f) + .10f * strain * Mathf.Sin(seconds * 8));
        var sways = new Basis(Vector3.Right, .05f * hangs * Mathf.Sin(seconds * 2.3f) + .09f * strain * Mathf.Sin(seconds * 6.1f)) * new Basis(Vector3.Back, .04f * hangs * Mathf.Sin(seconds * 1.9f + 1) + .07f * strain * Mathf.Sin(seconds * 7.7f));
        _bound.Transform = held * new Transform3D(sways * new Basis(Vector3.Up, turns), Vector3.Zero) * new Transform3D(Basis.Identity, Vector3.Down * RingAt);
        _bound.GlobalPosition += Vector3.Down * (Weight * fallen * fallen / 2);
        _bound.Visible = fallen < 1.2f;
    }

    private void MoveHand(float seconds)
    {
        var up = Way(HandRises, HandStands, seconds) - Way(HandSinks, HandGone, seconds);
        var trembles = .012f * Mathf.Sin(seconds * 15) * Mathf.Sin(seconds * 2.7f);
        _hand.Visible = seconds > HandRises;
        _hand.Position = Reaching + Vector3.Up * Mathf.Lerp(HandHidden, HandHighest, up);
        _hand.Rotation = new(-.10f + .10f * up + trembles, Mathf.Pi - .28f + .25f * Way(HandRises, HandGone, seconds), .10f - .16f * up + trembles);
        _hall.Fluid(2).Stirred(Reaching, seconds > HandRises ? Mathf.Clamp(up * 1.4f, .15f, 1) : 0);
        _wet.Emitting = up > .5f;
        for (var finger = 0; finger < Fingers.Length; finger++)
        {
            // It opens as it comes up, feels about, and closes from the little finger on.
            var late = (Fingers.Length - 1 - finger) * .16f;
            var opens = Way(HandRises + .5f, HandStands + .2f, seconds);
            var shuts = Way(HandCloses + late, HandShut + late * .6f, seconds);
            var feels = .10f * Mathf.Sin(seconds * 4.1f + finger * 1.3f) * (1 - shuts);
            var bend = Mathf.Lerp(Mathf.Lerp(.95f, .20f, opens), 1, shuts) + feels;
            var most = finger == 0 ? new Vector3(.45f, .60f, .75f) : new Vector3(1.20f, 1.55f, .85f);
            for (var joint = 0; joint < 3; joint++) Bend($"{Fingers[finger]}_{joint + 1}", most[joint] * bend);
        }
        Bend("palm", .30f * Way(HandCloses, HandShut, seconds) - .12f * up);
    }

    private void Bend(string joint, float angle)
    {
        var bone = _handBones.FindBone(joint);
        _handBones.SetBonePoseRotation(bone, _handBones.GetBoneRest(bone).Basis.GetRotationQuaternion() * new Quaternion(Vector3.Right, angle));
    }

    private static Skeleton3D Bones(Node3D model) => model.FindChildren("*", nameof(Skeleton3D), true, false).OfType<Skeleton3D>().Single();

    private void PlaceGuards(Node3D scene)
    {
        foreach (var (number, where, looks) in new[] { (0, new Vector3(-.12f, ClassicVatHall.Deck, 13.9f), new Vector3(1, 0, -.75f)), (1, _hall.Jetty(5.9f), new Vector3(-.65f, 0, -1)) })
        {
            var guard = Guard(number);
            guard.Position = where;
            scene.AddChild(guard);
            guard.Face(looks.Normalized());
            // One light behind each of them, high up, draws their shoulders.
            scene.AddChild(Beam(where + new Vector3(-2.6f, 4.8f, 2.6f), where + Vector3.Up * 1.6f, new("dfe6cf"), energy: 6, angle: 20, haze: .25f));
            scene.AddChild(Beam(where + new Vector3(2.4f, 3.6f, -3.4f), where + Vector3.Up * 1.5f, ClassicVatHall.Lamp, energy: 1.8f, angle: 20, haze: 0));
            _guards.Add((guard, new(guard, Bored), number * .43f));
        }
    }

    private void LightFigure(Node3D scene)
    {
        // One hard lamp hangs over the platform. Everything else has to come from the vats.
        scene.AddChild(_key = Beam(new(4.6f, 12.2f, 8.6f), ClassicVatHall.Platform + Vector3.Up * .5f, ClassicVatHall.Lamp, energy: 7.5f, angle: 15, haze: 1.3f));
        scene.AddChild(_rim = Beam(new(1.0f, 9.4f, 16.6f), ClassicVatHall.Platform + Vector3.Up, new("c4e8d0"), energy: 5, angle: 20, haze: .3f));
        scene.AddChild(_handKey = Beam(new(4.1f, 5.6f, 9.9f), Reaching + Vector3.Up * 2.55f, new("eef0e6"), energy: 8, angle: 9, haze: .2f));
        var behind = Beam(new(8.3f, 4.8f, 14.4f), Reaching + Vector3.Up * 2.55f, new("dcf0d8"), energy: 5, angle: 14, haze: .2f);
        behind.LightSpecular = 0;
        scene.AddChild(behind);
    }

    private void RaiseHand(Node3D scene)
    {
        scene.AddChild(_hand = Stage.Own("film_vat_hand"));
        _handBones = Bones(_hand);
        _hand.AddChild(_wet = Drops(new(0, .05f, 0), around: .05f, falls: .22f, ClassicVatFluid.Drop()));
        ((ParticleProcessMaterial)_wet.ProcessMaterial).ScaleMin = .1f;
        ((ParticleProcessMaterial)_wet.ProcessMaterial).ScaleMax = .25f;
    }
}
