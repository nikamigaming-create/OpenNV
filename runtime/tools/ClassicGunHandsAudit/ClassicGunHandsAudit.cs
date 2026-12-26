using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Guns;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Two tracked hands with nobody in the headset. For every gun that is worked by hand they do only what the guide beside the gun says,
/// through the headset's own controls, then fumble on purpose. Rounds may never appear or vanish. This says nothing about comfort.
/// Arguments: install, campaign, New Vegas data, folder for pictures or "-", guns by name with commas or "all", and the share to do, as "0/2".
/// </summary>
public sealed partial class ClassicGunHandsAudit : GunHandsRobot
{
    private ClassicWorldBrowser _browser = null!;
    private ClassicPlayerController Controller => _browser.PlayerController ?? throw new InvalidOperationException("Nobody is playing.");
    internal override GunInHands? Held => _browser.PlayerController?.GunInHands;
    internal override World.Actors.RuntimeNativePlayerActor? Arms => _browser.PlayerController?.TrackedArms;
    private protected override Task Seen(string what) => _row is { } shown && OS.GetEnvironment("OPENNV_GUN_SIDES") == "1" ? Picture(shown, what) : Task.CompletedTask;
    private ClassicPlayerSession Player => Controller.Player;
    private int Total(int ammunition) => Player.Inventory.Carried.Where(row => row.Object.Pid == ammunition).Sum(row => row.Amount) + Gun.Rounds;

    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-classic-guns-" + Guid.NewGuid().ToString("N"));
        var bad = new List<string>();
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 6) throw new ArgumentException("Provide install, campaign, New Vegas Data, picture folder, guns and share.");
            Directory.CreateDirectory(temporary);
            _film = args[3];
            var campaign = args[1];
            var save = Path.Combine(temporary, "campaign.json");
            IFalloutClassicOwnedSource Source() => campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
            var config = ProjectSettings.GlobalizePath("res://config/");
            JsonElement Rules(string name) => JsonDocument.Parse(File.ReadAllBytes(Path.Combine(config, name))).RootElement;
            using (var source = Source()) using (var catalog = new ClassicMapCatalog(source, campaign))
            {
                var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
                var begun = ClassicPlayerSession.Begin(catalog, new(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null),
                    ClassicRetailRandomContract.Parse(Rules(campaign == "fallout-1" ? "classic-retail-random-fo1-v1.json" : "classic-retail-random-fo2-1.02-v1.json")),
                    combatContracts: campaign == "fallout-1" ? null : new(ClassicSkillContract.Parse(Rules("classic-skill-fo2-1.02-v1.json"))));
                // Somewhere without anybody who picks a fight, for in one a gun is loaded with action points.
                {
                    var quiet = campaign == "fallout-2" ? "maps/arbridge.map" : "maps/shadyw.map";
                    var bridge = catalog.Load(quiet).Map;
                    begun.ChangeLevel(quiet, bridge.EnteringElevation, bridge.EnteringTile, bridge.EnteringRotation);
                }
                begun.Save(save);
            }
            Trackers();
            _rig = new NativeXrRig(RuntimeConfiguration.Load());
            AddChild(_rig);
            _browser = new ClassicWorldBrowser { ShowsFilms = false };
            AddChild(_browser);
            _browser.Configure(Source(), save, args[2], campaign, xr: _rig);
            await Frames(6);
            if (_browser.PlayerController is null) (FindChild("ClassicContinue", true, false) as Button ?? throw new InvalidOperationException("Continue is absent.")).EmitSignal(BaseButton.SignalName.Pressed);
            for (var frame = 0; frame < 900 && _browser.PlayerController is null; frame++) await Frames(1);
            if (_film != "-")
            {
                // Without a headset nothing draws for the tracked eyes, so an ordinary one stands in their place.
                _eye = new Camera3D { Fov = 62, Near = .03f, Far = 400 };
                AddChild(_eye);
            }
            await Frames(20);
            var share = args[5].Split('/').Select(int.Parse).ToArray();
            var recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))!;
            var guns = recipe.HeldItems!.Where(row => GunHandling.For(row.Model) is not null && (args[4] == "all" || args[4].Split(',').Contains(row.Model[4..].Split('@')[0])))
                .Where((_, index) => index % share[1] == share[0]).ToArray();
            Require(guns.Length > 0, "No such gun.");
            var done = 0;
            foreach (var row in guns)
            {
                try
                {
                    if (await Try(row)) done++;
                }
                catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
                {
                    bad.Add(row.Model + ": " + error.Message);
                    GD.Print("  FAILED " + error.Message);
                    _grip = false;
                }
            }
            GD.Print($"OPENNV_CLASSIC_GUN_HANDS_{(bad.Count == 0 ? "PASS" : "FAIL")} campaign={campaign} share={args[5]} worked={done} of={guns.Length} headset=false" + string.Concat(bad.Select(row => "\n  " + row)));
            GetTree().Quit(bad.Count == 0 ? 0 : 1);
        }
        catch (Exception error)
        {
            GD.PrintErr(error.ToString());
            GetTree().Quit(1);
        }
        finally { try { Directory.Delete(temporary, true); } catch (IOException) { } }
    }

    private async Task<bool> Try(ClassicHeldItem row)
    {
        ClassicItemDefinition weapon;
        // The first game lacks the second's guns.
        try
        {
            weapon = Player.Inventory.Definition(row.Pid);
        }
        catch (Exception error) when (error is InvalidDataException or FileNotFoundException or ArgumentException or InvalidOperationException)
        {
            GD.Print($"{row.Model} is not in this game");
            return true;
        }
        if (weapon.Weapon is not { Capacity: > 0 } kind) throw new InvalidOperationException("It takes no ammunition.");
        var ammunition = kind.AmmoPid;
        foreach (var old in Player.Inventory.Carried.ToArray()) Player.Inventory.Drop(old.Id);
        var given = Player.Inventory.Give(row.Pid, 1);
        Player.Inventory.Give(ammunition, kind.Capacity * 4 + 1);
        Player.Inventory.Equip(given, "right");
        if (Player.Inventory.ActiveHand != 0) Player.Inventory.SwitchHand();
        var head = _rig.Camera.GlobalTransform;
        var ahead = -head.Basis.Z;
        ahead.Y = 0;
        ahead = ahead.Normalized();
        var side = ahead.Cross(Vector3.Up);
        _rightTurn = Basis.LookingAt(ahead, Vector3.Up);
        _right = head.Origin + ahead * .42f + side * .06f + Vector3.Down * .24f;
        _left = head.Origin + ahead * .3f - side * .25f + Vector3.Down * .4f;
        _stance = null;
        _nearest = 1;
        _strain.Clear();
        _leftTurn = _rightTurn;
        await Frames(12);
        for (var frame = 0; frame < 900 && Held is null; frame++) await Frames(1);
        GD.Print($"{row.Model} {weapon.Name} capacity {kind.Capacity}");
        _row = row;
        if (_film == "arms")
        {
            NativeXrJointCheck.Run(Controller.TrackedArms!);
            return true;
        }
        // The picture folder "seat" asks only where each gun lies best in the hand.
        if (_film == "seat")
        {
            var now = GunHandling.For(row.Model)!;
            var old = now.Seat is { } seat ? GunHandling.Three(seat) : Vector3.Zero;
            var best = old + Controller.TrackedArms!.BestSeat(GunHandling.Three(now.Trigger!.Pivot) + Vector3.Down * .01f);
            GD.Print(FormattableString.Invariant($"SEAT {row.Model[4..].Split('@')[0]} {best.X:0.000} {best.Y:0.000} {best.Z:0.000}"));
            return true;
        }
        var points = (Hands.Frame.Basis * Vector3.Right).AngleTo(-_rig.RightAim.GlobalBasis.Z);
        Require(points < .03f, $"The barrel is {Mathf.RadToDeg(points):0.0} degrees off where the hand points.");
        Require((Hands.Frame.Basis * Vector3.Up).AngleTo(Vector3.Up) < .1f, "It is not held upright.");
        Require(Hands.Frame.Origin.DistanceTo(_right) < .16f, $"The grip is {Hands.Frame.Origin.DistanceTo(_right) * 100:0} cm from the hand.");
        var shooting = new Transform3D(_rightTurn, _right);
        var tipped = _rightTurn * Basis.FromEuler(new(Mathf.DegToRad(14), Mathf.DegToRad(12), 0)) * new Basis(Vector3.Forward, Mathf.DegToRad(22));
        _stance = (shooting, new(tipped, head.Origin + ahead * .33f + side * .05f + Vector3.Down * .2f), head.Origin + ahead * 6 + Vector3.Down * 1.2f);
        (_leftTurn, _left) = (Rest().Basis, Rest().Origin);
        await Frames(30);
        _strain.Clear();
        var all = Total(ammunition);
        void Kept(string when) => Require(Total(ammunition) == all, $"{when}: {Total(ammunition)} rounds where there were {all}.");
        Require(!Gun.Ready, "An empty gun is ready.");
        await Picture(row, "empty");

        await Load("from empty");
        Kept("loading");
        Require(Gun.Rounds >= Math.Min(kind.Capacity, Gun.How.Feed.Each), "It holds too few rounds.");
        await Picture(row, "ready");
        // Looking at it from the side moves the whole body, and that can work the gun once more.
        if (Gun.How.Feed.Kind == "magazine" && _film == "-") Require(Gun.Rounds == kind.Capacity, "The magazine did not fill it.");

        if (_film != "-")
        {
            await Frames(30);
            return true;
        }
        // Fired: the original's own count goes down, and the gun follows.
        for (var shot = 0; Gun.Rounds > 0 && shot < 3; shot++)
        {
            if (!Gun.Ready) await Load("between shots");
            Shoot(1);
            all--;
            await Frames(14);
            Kept("firing");
            if (Gun.How.Work is { Chambers: true, Springs: false }) Require(!Gun.Ready, "It fires twice without being worked."); else Require(Gun.Ready || Gun.Rounds == 0, "It jammed after a shot.");
        }
        while (Gun.Rounds > 0)
        {
            var rest = Gun.Rounds;
            Shoot(rest);
            all -= rest;
            await Frames(14);
        }
        Require(!Gun.Ready, "It is ready with nothing in it.");
        await Load("shot dry");
        Kept("the second loading");

        // Fumbles. None may lose a round or leave the gun beyond help.
        if (Gun.How.Work is { Chambers: true } work)
        {
            await Reach(() => Hands.RealWork(0), .3f);
            _grip = true;
            await Frames(2);
            await Reach(() => Hands.RealWork(1.05f), .2f);
            await Reach(() => Hands.RealWork(0), .2f);
            _grip = false;
            await Frames(14);
            Kept("working a loaded gun");
            await Reach(() => Hands.RealWork(0), .3f);
            _grip = true;
            await Frames(2);
            await Reach(() => Hands.RealWork(.5f), .2f);
            _grip = false;
            await Frames(20);
            Kept("letting go halfway");
            if (!Gun.Ready) await Load("after half a pull");
        }
        _left = Hands.BeltPlace;
        await Frames(2);
        _grip = true;
        await Frames(3);
        await Reach(() => _right + Vector3.Up * .3f, .3f);
        _grip = false;
        await Frames(3);
        Kept("dropping a spare");
        if (!Gun.Ready) await Load("after dropping a spare");
        await Press();
        await Press();
        await Press();
        await Frames(20);
        Kept("pressing the button three times");
        await Frames(40);
        if (!Gun.Ready && Gun.Step != GunStep.NoAmmunition) await Load("after the button");
        _left = Hands.BeltPlace;
        await Frames(2);
        _grip = true;
        await Frames(3);
        foreach (var name in new[] { "default", "grip", "aim" }) _trackers["left_hand"].InvalidatePose(name);
        for (var frame = 0; frame < 20; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        _grip = false;
        await Frames(20);
        Kept("losing sight of the hand");
        if (!Gun.Ready && Gun.Step != GunStep.NoAmmunition) await Load("after losing sight of the hand");
        Kept("the end");
        GD.Print($"  controllers never nearer than {_nearest * 100:0.0} cm, at {_nearestAt}");
        GD.Print("  asked beyond a person: " + string.Join(", ", _strain.Select(row => FormattableString.Invariant($"{row.Key} {row.Value.Refused:0} (twist {row.Value.Twist:0} flex {row.Value.Flex:0} lean {row.Value.Lean:0})"))));
        Require(_nearest >= .1f, $"The controllers come within {_nearest * 100:0.0} cm of each other.");
        return true;
    }

    private ClassicHeldItem? _row;
    private long _deed = 1_000_000;
    private void Shoot(int rounds)
    {
        Player.Inventory.CommitShot(Player.Inventory.PrepareShot(++_deed, rounds));
        Player.Inventory.PublishShot();
    }

    private async Task Picture(ClassicHeldItem row, string name)
    {
        if (_film == "-" || DisplayServer.GetName() == "headless") return;
        Directory.CreateDirectory(_film);
        await Frames(2);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        void Save(string view)
        {
            using var picture = GetViewport().GetTexture().GetImage();
            picture.SaveJpg(Path.Combine(_film, $"{++_shots:000}-{row.Model[4..].Split('@')[0]}-{name}{view}.jpg"), .88f);
        }
        Save("");
        var gun = Hands.Frame.Origin + Hands.Frame.Basis.X * .03f;
        if (OS.GetEnvironment("OPENNV_GUN_SIDES") != "1") return;
        var kept = _head;
        foreach (var (view, from) in new[] { ("-left", -Hands.Frame.Basis.Z * .42f + Vector3.Up * .08f), ("-right", Hands.Frame.Basis.Z * .42f + Vector3.Up * .04f) })
        {
            _look = new Transform3D(Basis.Identity, gun + from).LookingAt(gun, Vector3.Up);
            await Frames(3);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            Save(view);
        }
        _look = null;
        _head = kept;
        await Frames(2);
    }
}
