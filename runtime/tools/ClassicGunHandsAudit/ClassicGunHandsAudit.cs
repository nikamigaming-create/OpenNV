using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.OpenXR;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Two tracked hands with nobody in the headset. For every gun that is worked by hand they do only what the guide beside the gun says,
/// through the headset's own controls, then fumble on purpose. Rounds may never appear or vanish. This says nothing about comfort.
/// Arguments: install, campaign, New Vegas data, folder for pictures or "-", guns by name with commas or "all", and the share to do, as "0/2".
/// </summary>
public sealed partial class ClassicGunHandsAudit : Node
{
    private readonly Dictionary<string, XRPositionalTracker> _trackers = [];
    private ClassicWorldBrowser _browser = null!;
    private NativeXrRig _rig = null!;
    private Vector3 _left, _right;
    private Basis _rightTurn = Basis.Identity;
    private bool _grip;
    private string _film = "-";
    private int _shots;
    private Camera3D? _eye;
    private Transform3D? _look;
    private Transform3D _head = new(Basis.Identity.Rotated(Vector3.Right, -.42f), new(0, 1.7f, 0));
    private Basis _leftTurn = Basis.Identity;
    private (Transform3D Aim, Transform3D Load, Vector3 Far)? _stance;
    private bool _loading;
    private float _nearest = 1;
    // Only where a hand arrives counts: on the way between two holds a person's wrist simply takes another road.
    private bool _settled;
    private readonly Dictionary<string, (float Twist, float Flex, float Lean, float Refused)> _strain = [];
    private string _nearestAt = "";
    private Func<Vector3>? _watch;

    private ClassicPlayerController Controller => _browser.PlayerController ?? throw new InvalidOperationException("Nobody is playing.");
    private ClassicPlayerSession Player => Controller.Player;
    private ClassicGunInHands Hands => Controller.GunInHands ?? throw new InvalidOperationException("The gun is not in the tracked hands.");
    private ClassicWorkedGun Gun => Hands.Gun;

    private static void Require(bool good, string why) { if (!good) throw new InvalidOperationException(why); }
    private void Input(string hand, string name, Variant value) => _trackers[hand].Call("set_input", name, value);

    private void Publish()
    {
        var inside = _rig.Origin.GlobalTransform.AffineInverse();
        // The gun is held out to shoot and brought in and tipped over to be loaded. The eyes go where the work is.
        if (_stance is { } stance)
        {
            var to = _loading ? stance.Load : stance.Aim; _right = _right.Lerp(to.Origin, .075f); _rightTurn = _rightTurn.Orthonormalized().Slerp(to.Basis.Orthonormalized(), .075f);
            var eye = inside.AffineInverse() * _head; var watch = _watch?.Invoke() ?? stance.Far; var seen = eye.Basis.Orthonormalized().Slerp(Basis.LookingAt(watch - eye.Origin, Vector3.Up), .06f);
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
        if (_stance is not null && _left.DistanceTo(_right) is var between && between < _nearest) { _nearest = between; _nearestAt = Controller.GunInHands?.Gun.Step.ToString() ?? ""; }
        if (_stance is not null && _settled && Controller.TrackedArms is { XrArmsReady: true } body)
            foreach (var arm in new[] { body.XrLeftArm, body.XrRightArm })
            {
                var at = (arm.Left ? "left " : "right ") + Controller.GunInHands?.Gun.Step;
                if (arm.Joints.Refused > _strain.GetValueOrDefault(at).Refused) _strain[at] = arm.Joints;
            }
        if (_eye is not null) { _eye.MakeCurrent(); _eye.GlobalTransform = _look ?? _rig.Camera.GlobalTransform; }
    }

    private async Task Frames(int frames)
    {
        for (var frame = 0; frame < frames; frame++) { Publish(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
    }

    // A hand starts and stops gently and swings a little out on the way, and it gets where the thing is by then.
    private async Task Reach(Func<Transform3D> palm, float seconds, float swing = 0)
    {
        var from = new Transform3D(_leftTurn, _left); var frames = Math.Max(2, (int)(seconds * 60)); var side = _rig.Camera.GlobalBasis.X * -.7f + Vector3.Down * .5f;
        for (var frame = 1; frame <= frames; frame++)
        {
            var s = (float)frame / frames; s = s * s * s * (s * (s * 6 - 15) + 10); var to = palm();
            _left = from.Origin.Lerp(to.Origin, s) + side * (swing * MathF.Sin(MathF.PI * s)); _leftTurn = from.Basis.Orthonormalized().Slerp(to.Basis.Orthonormalized(), s);
            // On the way it goes round the other hand. Where it ends is for the gun to answer for.
            var clear = Math.Min(.125f, Math.Min(from.Origin.DistanceTo(_right), to.Origin.DistanceTo(_right))); if (_left.DistanceTo(_right) < clear) _left = _right + (_left - _right).Normalized() * clear;
            await Frames(1);
        }
        _settled = true;
        for (var frame = 0; frame < 3; frame++) { (_leftTurn, _left) = (palm().Basis.Orthonormalized(), palm().Origin); await Frames(1); }
        _settled = false;
    }
    private Task Reach(Func<Vector3> where, float seconds = .35f) => Reach(() => new Transform3D(_leftTurn, where()), seconds);

    // The free hand hangs ready by the ribs.
    private Transform3D Rest()
    {
        var body = _stance!.Value.Aim.Basis; var fingers = (body * new Vector3(.15f, -.35f, -1)).Normalized(); var palm = (body * new Vector3(1, -.3f, 0)).Slide(fingers).Normalized();
        return new(new Basis(palm, -fingers, palm.Cross(-fingers)), _rig.Camera.GlobalPosition + body * new Vector3(-.2f, -.45f, -.28f));
    }

    private async Task Press()
    {
        Input("right_hand", "reload", true); await Frames(3); Input("right_hand", "reload", false); await Frames(3);
    }

    /// <summary>Does the one thing the guide asks for.</summary>
    private async Task Obey()
    {
        var how = Gun.How; var feed = how.Feed; var work = how.Work; var step = Gun.Step;
        Require(Hands.Words == ClassicGunInHands.Say(step, how) && Hands.Words.Length > 0, "The guide does not say what comes next.");
        _loading = true; var hands = Hands; var part = (float open) => hands.RealWork(open);
        _watch = step == ClassicGunStep.TakeSpare ? () => hands.BeltPlace : () => hands.Frame.Origin;
        switch (step)
        {
            case ClassicGunStep.Eject when feed.Pull:
                await Reach(() => hands.PalmWithSpare(hands.RealSpare(0)), .4f, .04f); _grip = true; await Frames(3); await Reach(() => hands.PalmWithSpare(hands.RealSpare(1.5f)), .25f); _grip = false; await Frames(3); break;
            case ClassicGunStep.Eject or ClassicGunStep.Open: await Frames(14); await Press(); await Frames(6); break;
            case ClassicGunStep.TakeSpare: await Reach(() => hands.PalmWithSpare(hands.BeltSpare), .5f, .05f); _grip = true; await Frames(8); break;
            case ClassicGunStep.Insert:
                // Up to the mouth, a moment to line it up, and in with one push. What takes rounds singly gets the next from the same hand.
                await Reach(() => hands.PalmWithSpare(hands.RealSpare(1.15f)), .5f, .06f); await Frames(4); await Reach(() => hands.PalmWithSpare(hands.RealSpare(0)), .24f); await Frames(3);
                if (Gun.Carrying) await Reach(() => hands.PalmWithSpare(hands.RealSpare(1.1f)), .2f); else { _grip = false; await Frames(4); }
                break;
            case ClassicGunStep.Close:
                if (work!.Springs) { await Frames(10); break; }
                _grip = false; await Frames(2); await Reach(() => part(Gun.Open), .35f, .04f); _grip = true; await Frames(3);
                await Reach(() => part(0), .22f); _grip = false; await Frames(12); break;
            case ClassicGunStep.Work:
                _grip = false; await Frames(2); await Reach(() => part(Gun.Open), .42f, .05f); _grip = true; await Frames(5); if (_row is { } shown && OS.GetEnvironment("OPENNV_GUN_SIDES") == "1") await Picture(shown, "work");
                await Reach(() => part(1.02f), .17f); break;
            case ClassicGunStep.LetGo:
                if (!work!.Springs) await Reach(() => part(0), .18f); else await Frames(3); _grip = false; await Frames(10); break;
            default: throw new InvalidOperationException("The guide ends at " + step + ".");
        }
    }

    private async Task Load(string when)
    {
        var steps = new List<ClassicGunStep>();
        while (!Gun.Ready)
        {
            steps.Add(Gun.Step); Require(steps.Count <= 40, when + ": never ready: " + string.Join(" ", steps.TakeLast(12))); await Obey();
        }
        _grip = false; await Frames(3); _loading = false; _watch = null; await Reach(Rest, .45f); await Frames(12); Require(Gun.Ready && Hands.Words == "", when + ": still being told something");
        GD.Print($"  {when}: {string.Join(" > ", steps)}  rounds={Gun.Rounds}");
    }

    private int Total(int ammunition) => Player.Inventory.Carried.Where(row => row.Object.Pid == ammunition).Sum(row => row.Amount) + Gun.Rounds;

    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-classic-guns-" + Guid.NewGuid().ToString("N")); var bad = new List<string>();
        try
        {
            var args = OS.GetCmdlineUserArgs(); if (args.Length != 6) throw new ArgumentException("Provide install, campaign, New Vegas Data, picture folder, guns and share.");
            Directory.CreateDirectory(temporary); _film = args[3]; var campaign = args[1]; var save = Path.Combine(temporary, "campaign.json");
            IFalloutClassicOwnedSource Source() => campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
            var config = ProjectSettings.GlobalizePath("res://config/"); JsonElement Rules(string name) => JsonDocument.Parse(File.ReadAllBytes(Path.Combine(config, name))).RootElement;
            using (var source = Source()) using (var catalog = new ClassicMapCatalog(source, campaign))
            {
                var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
                var begun = ClassicPlayerSession.Begin(catalog, new(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null),
                    ClassicRetailRandomContract.Parse(Rules(campaign == "fallout-1" ? "classic-retail-random-fo1-v1.json" : "classic-retail-random-fo2-1.02-v1.json")),
                    combatContracts: campaign == "fallout-1" ? null : new(ClassicSkillContract.Parse(Rules("classic-skill-fo2-1.02-v1.json"))));
                if (campaign == "fallout-2") { var bridge = catalog.Load("maps/arbridge.map").Map; begun.ChangeLevel("maps/arbridge.map", bridge.EnteringElevation, bridge.EnteringTile, bridge.EnteringRotation); }
                begun.Save(save);
            }
            foreach (var name in new[] { "head", "left_hand", "right_hand" })
            {
                XRPositionalTracker tracker = name == "head" ? new XRPositionalTracker() : new XRControllerTracker();
                tracker.Name = name; tracker.Type = name == "head" ? XRServer.TrackerType.Camera : XRServer.TrackerType.Controller;
                if (name != "head")
                {
                    foreach (var input in new[] { "grab", "reload", "menu", "jump", "sprint", "save" }) tracker.Call("set_input", input, false);
                    foreach (var input in new[] { "fire", "activate", "pipboy", "finger_trigger", "thumb_touch" }) tracker.Call("set_input", input, 0f);
                    tracker.Call("set_input", "move", Vector2.Zero); tracker.Call("set_input", "turn", Vector2.Zero);
                }
                XRServer.AddTracker(tracker); _trackers.Add(name, tracker);
            }
            _trackers["head"].SetPose("default", _head, Vector3.Zero, Vector3.Zero, XRPose.TrackingConfidenceEnum.High);
            _rig = new NativeXrRig(RuntimeConfiguration.Load()); AddChild(_rig);
            _browser = new ClassicWorldBrowser(); AddChild(_browser); _browser.Configure(Source(), save, args[2], campaign, xr: _rig);
            await Frames(6);
            if (_browser.PlayerController is null) (FindChild("ClassicContinue", true, false) as Button ?? throw new InvalidOperationException("Continue is absent.")).EmitSignal(BaseButton.SignalName.Pressed);
            for (var frame = 0; frame < 900 && _browser.PlayerController is null; frame++) await Frames(1);
            if (_film != "-")
            {
                // Without a headset nothing draws for the tracked eyes, so an ordinary one stands in their place.
                _eye = new Camera3D { Fov = 62, Near = .03f, Far = 400 }; AddChild(_eye);
            }
            await Frames(20);
            var share = args[5].Split('/').Select(int.Parse).ToArray(); var recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))!;
            var guns = recipe.HeldItems!.Where(row => ClassicGunHandling.For(row.Model) is not null && (args[4] == "all" || args[4].Split(',').Contains(row.Model[4..].Split('@')[0])))
                .Where((_, index) => index % share[1] == share[0]).ToArray();
            Require(guns.Length > 0, "No such gun."); var done = 0;
            foreach (var row in guns)
            {
                try { if (await Try(row)) done++; }
                catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
                { bad.Add(row.Model + ": " + error.Message); GD.Print("  FAILED " + error.Message); _grip = false; }
            }
            GD.Print($"OPENNV_CLASSIC_GUN_HANDS_{(bad.Count == 0 ? "PASS" : "FAIL")} campaign={campaign} share={args[5]} worked={done} of={guns.Length} headset=false" + string.Concat(bad.Select(row => "\n  " + row)));
            GetTree().Quit(bad.Count == 0 ? 0 : 1);
        }
        catch (Exception error) { GD.PrintErr(error.ToString()); GetTree().Quit(1); }
        finally { try { Directory.Delete(temporary, true); } catch (IOException) { } }
    }

    private async Task<bool> Try(ClassicHeldItem row)
    {
        ClassicItemDefinition weapon;
        // The first game lacks the second's guns.
        try { weapon = Player.Inventory.Definition(row.Pid); } catch (Exception error) when (error is InvalidDataException or FileNotFoundException or ArgumentException or InvalidOperationException) { GD.Print($"{row.Model} is not in this game"); return true; }
        if (weapon.Weapon is not { Capacity: > 0 } kind) throw new InvalidOperationException("It takes no ammunition.");
        var ammunition = kind.AmmoPid; foreach (var old in Player.Inventory.Carried.ToArray()) Player.Inventory.Drop(old.Id);
        var given = Player.Inventory.Give(row.Pid, 1); Player.Inventory.Give(ammunition, kind.Capacity * 4 + 1);
        Player.Inventory.Equip(given, "right"); if (Player.Inventory.ActiveHand != 0) Player.Inventory.SwitchHand();
        var head = _rig.Camera.GlobalTransform; var ahead = -head.Basis.Z; ahead.Y = 0; ahead = ahead.Normalized(); var side = ahead.Cross(Vector3.Up);
        _rightTurn = Basis.LookingAt(ahead, Vector3.Up); _right = head.Origin + ahead * .42f + side * .06f + Vector3.Down * .24f; _left = head.Origin + ahead * .3f - side * .25f + Vector3.Down * .4f;
        _stance = null; _nearest = 1; _strain.Clear(); _leftTurn = _rightTurn; await Frames(12); GD.Print($"{row.Model} {weapon.Name} capacity {kind.Capacity}");
        _row = row;
        if (_film == "arms") { NativeXrJointCheck.Run(Controller.TrackedArms!); return true; }
        // The picture folder "seat" asks only where each gun lies best in the hand.
        if (_film == "seat")
        {
            var now = ClassicGunHandling.For(row.Model)!; var old = now.Seat is { } seat ? ClassicGunHandling.Three(seat) : Vector3.Zero;
            var best = old + Controller.TrackedArms!.BestSeat(ClassicGunHandling.Three(now.Trigger!.Pivot) + Vector3.Down * .01f);
            GD.Print(FormattableString.Invariant($"SEAT {row.Model[4..].Split('@')[0]} {best.X:0.000} {best.Y:0.000} {best.Z:0.000}")); return true;
        }
        var points = (Hands.Frame.Basis * Vector3.Right).AngleTo(-_rig.RightAim.GlobalBasis.Z); Require(points < .03f, $"The barrel is {Mathf.RadToDeg(points):0.0} degrees off where the hand points.");
        Require((Hands.Frame.Basis * Vector3.Up).AngleTo(Vector3.Up) < .1f, "It is not held upright.");
        Require(Hands.Frame.Origin.DistanceTo(_right) < .16f, $"The grip is {Hands.Frame.Origin.DistanceTo(_right) * 100:0} cm from the hand.");
        var shooting = new Transform3D(_rightTurn, _right); var tipped = _rightTurn * Basis.FromEuler(new(Mathf.DegToRad(14), Mathf.DegToRad(12), 0)) * new Basis(Vector3.Forward, Mathf.DegToRad(22));
        _stance = (shooting, new(tipped, head.Origin + ahead * .33f + side * .05f + Vector3.Down * .2f), head.Origin + ahead * 6 + Vector3.Down * 1.2f);
        (_leftTurn, _left) = (Rest().Basis, Rest().Origin); await Frames(30); _strain.Clear();
        var all = Total(ammunition); void Kept(string when) => Require(Total(ammunition) == all, $"{when}: {Total(ammunition)} rounds where there were {all}.");
        Require(!Gun.Ready, "An empty gun is ready."); await Picture(row, "empty");

        await Load("from empty"); Kept("loading"); Require(Gun.Rounds >= Math.Min(kind.Capacity, Gun.How.Feed.Each), "It holds too few rounds."); await Picture(row, "ready");
        if (Gun.How.Feed.Kind == "magazine") Require(Gun.Rounds == kind.Capacity, "The magazine did not fill it.");

        if (_film != "-") { await Frames(30); return true; }
        // Fired: the original's own count goes down, and the gun follows.
        for (var shot = 0; Gun.Rounds > 0 && shot < 3; shot++)
        {
            if (!Gun.Ready) await Load("between shots");
            Shoot(1); all--; await Frames(14); Kept("firing");
            if (Gun.How.Work is { Chambers: true, Springs: false }) Require(!Gun.Ready, "It fires twice without being worked."); else Require(Gun.Ready || Gun.Rounds == 0, "It jammed after a shot.");
        }
        while (Gun.Rounds > 0) { var rest = Gun.Rounds; Shoot(rest); all -= rest; await Frames(14); }
        Require(!Gun.Ready, "It is ready with nothing in it."); await Load("shot dry"); Kept("the second loading");

        // Fumbles. None may lose a round or leave the gun beyond help.
        if (Gun.How.Work is { Chambers: true } work)
        {
            await Reach(() => Hands.RealWork(0), .3f); _grip = true; await Frames(2); await Reach(() => Hands.RealWork(1.05f), .2f); await Reach(() => Hands.RealWork(0), .2f); _grip = false; await Frames(14); Kept("working a loaded gun");
            await Reach(() => Hands.RealWork(0), .3f); _grip = true; await Frames(2); await Reach(() => Hands.RealWork(.5f), .2f); _grip = false; await Frames(20); Kept("letting go halfway"); if (!Gun.Ready) await Load("after half a pull");
        }
        _left = Hands.BeltPlace; await Frames(2); _grip = true; await Frames(3); await Reach(() => _right + Vector3.Up * .3f, .3f); _grip = false; await Frames(3); Kept("dropping a spare"); if (!Gun.Ready) await Load("after dropping a spare");
        await Press(); await Press(); await Press(); await Frames(20); Kept("pressing the button three times"); await Frames(40); if (!Gun.Ready && Gun.Step != ClassicGunStep.NoAmmunition) await Load("after the button");
        _left = Hands.BeltPlace; await Frames(2); _grip = true; await Frames(3);
        foreach (var name in new[] { "default", "grip", "aim" }) _trackers["left_hand"].InvalidatePose(name);
        for (var frame = 0; frame < 20; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        _grip = false; await Frames(20); Kept("losing sight of the hand"); if (!Gun.Ready && Gun.Step != ClassicGunStep.NoAmmunition) await Load("after losing sight of the hand");
        Kept("the end"); GD.Print($"  controllers never nearer than {_nearest * 100:0.0} cm, at {_nearestAt}"); GD.Print("  asked beyond a person: " + string.Join(", ", _strain.Select(row => FormattableString.Invariant($"{row.Key} {row.Value.Refused:0} (twist {row.Value.Twist:0} flex {row.Value.Flex:0} lean {row.Value.Lean:0})")))); Require(_nearest >= .1f, $"The controllers come within {_nearest * 100:0.0} cm of each other."); return true;
    }

    private ClassicHeldItem? _row;
    private long _deed = 1_000_000;
    private void Shoot(int rounds)
    {
        Player.Inventory.CommitShot(Player.Inventory.PrepareShot(++_deed, rounds)); Player.Inventory.PublishShot();
    }

    private async Task Picture(ClassicHeldItem row, string name)
    {
        if (_film == "-" || DisplayServer.GetName() == "headless") return;
        Directory.CreateDirectory(_film); await Frames(2); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        void Save(string view) { using var picture = GetViewport().GetTexture().GetImage(); picture.SaveJpg(Path.Combine(_film, $"{++_shots:000}-{row.Model[4..].Split('@')[0]}-{name}{view}.jpg"), .88f); }
        Save("");
        var gun = Hands.Frame.Origin + Hands.Frame.Basis.X * .03f;
        if (OS.GetEnvironment("OPENNV_GUN_SIDES") != "1") return;
        var kept = _head; foreach (var (view, from) in new[] { ("-left", -Hands.Frame.Basis.Z * .42f + Vector3.Up * .08f), ("-right", Hands.Frame.Basis.Z * .42f + Vector3.Up * .04f) })
        {
            _look = new Transform3D(Basis.Identity, gun + from).LookingAt(gun, Vector3.Up); await Frames(3); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); Save(view);
        }
        _look = null; _head = kept; await Frames(2);
    }
}
