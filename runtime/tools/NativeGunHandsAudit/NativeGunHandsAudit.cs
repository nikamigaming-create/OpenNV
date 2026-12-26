using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Guns;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Every gun of Fallout 3 or New Vegas that is loaded by hand, loaded, fired and fumbled with by two tracked hands with nobody in the headset,
/// on the game's own player with its own bag. Rounds may never appear or vanish. This says nothing about comfort.
/// Arguments: Data folder, "fallout-new-vegas" or "fallout-3", folder for pictures or "-", editor names with commas or "all", and the share, as "0/6".
/// </summary>
public sealed partial class NativeGunHandsAudit : GunHandsRobot
{
    private RuntimeNativePlayer _player = null!;
    private FalloutPlayerInventory _bag = null!;
    private string _name = "";
    private int _picked, _changed;
    internal override GunInHands? Held => _player?.GunInHands is { Visible: true } hands ? hands : null;
    internal override RuntimeNativePlayerActor? Arms => _player?.XrPresentation;
    private protected override Task Seen(string what) => Picture(what);

    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 5) throw new ArgumentException("Provide Data, game, picture folder, guns and share.");
            _film = args[2];
            RuntimeLiveContentSource.Configure(args[0], args[1], null, RuntimeLiveContentSource.ResolveVanillaPlugins(args[0]), includeImplicitPlugins: false);
            using var content = RuntimeLiveContentSource.Current!;
            using var records = FalloutPluginStack.Load(content.PluginSources);
            var config = RuntimeConfiguration.Load();
            InputSystem.DesktopInputMap.Configure(config.Player.DesktopInput);
            Trackers();
            AddChild(new OpenNV.Runtime.Formats.Gamebryo.RuntimeNifApplicationClock());
            var share = args[4].Split('/').Select(int.Parse).ToArray();
            var only = args[3] == "all" ? null : args[3].Split(',').ToHashSet(StringComparer.OrdinalIgnoreCase);
            // One gun for every way of loading: most of the rest only differ in name, price and finish.
            var guns = records.EffectiveRecords("WEAP").Where(record => !record.IsDeleted).Select(record => (Name: Text(record, "EDID"), record.FormKey)).Where(row => only?.Contains(row.Name) != false)
                .Select(row =>
                {
                    try
                    {
                        var weapon = FalloutWeaponPresentation.Read(records, row.FormKey);
                        return (row.Name, Weapon: weapon, Plan: weapon.Ammunition.Count == 0 ? null : SourceGunPlan.For(weapon, content, .0142875f));
                    }
                    catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
                    {
                        return (row.Name, Weapon: null!, Plan: null);
                    }
                })
                .Where(row => row.Plan is not null).DistinctBy(row => only is null ? row.Weapon.Model!.ModelPath + row.Weapon.ReloadAnimation : row.Name).OrderBy(row => row.Name, StringComparer.Ordinal).Where((_, index) => index % share[1] == share[0]).ToArray();
            Require(guns.Length > 0 || _film == "flat", "No such gun.");
            var floor = new StaticBody3D { CollisionLayer = config.Player.CollisionMask, CollisionMask = 0, Position = new(0, -.1f, 0) };
            floor.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new(200, .2f, 200) } });
            AddChild(floor);
            _bag = new();
            _bag.BindScriptContainer(records.RuntimeFormKey(0x14));
            _player = new RuntimeNativePlayer();
            _player.Configure(config, Transform3D.Identity);
            AddChild(_player);
            _player.SetPhysicsProcess(false);
            using var world = new FalloutReferenceWorld(records);
            _ = new RuntimeNativePlayerPackage(records, _player, new FalloutScriptSession(), world, () => records.RuntimeFormKey(0x3c));
            var person = records.RuntimeFormKey(7);
            var creation = args[1] == RuntimeLiveContentSource.FalloutNewVegasGame ? FalloutNativeRaceSexResolver.Resolve(records) : null;
            var vitals = new FalloutPlayerVitals(records, person, new FalloutNativeSpecialState(5, 5, 5, 5, 5, 5, 5));
            var appearance = FalloutNpcAppearanceResolver.Resolve(records, person, equippedArmor: [], appearanceState: creation is null ? null : FalloutNativeCharacterCreation.ActorState(records, creation.Player, creation.Initial));
            _player.ConfigureLocomotion(records, () => vitals.State);
            _player.ConfigurePresentation(records, _bag, () => appearance, () => Colors.White);
            _player.ConfigureCombat(records, FalloutGlobalState.Read(records), () => 1, value => value switch { 46 or 72 => 0, < 32 => 5, _ => 100 }, () => [], _ => 0, (_, _) => { });
            if (_film == "flat")
            {
                await Flat(records, args[4].Split('/'), only, config);
                return;
            }
            _rig = new NativeXrRig(config);
            AddChild(_rig);
            _player.AttachXr(_rig);
            if (_film != "-")
            {
                _eye = new Camera3D { Fov = 62, Near = .03f, Far = 400 };
                _eye.CullMask &= ~RuntimeNativePlayerActor.SelfHeadLayer;
                AddChild(_eye);
                AddChild(new DirectionalLight3D { Rotation = new(-.9f, .5f, 0) });
            }
            var bad = new List<string>();
            var done = 0;
            foreach (var gun in guns)
            {
                try
                {
                    await Try(records, gun.Name, gun.Weapon);
                    done++;
                }
                catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
                {
                    bad.Add(gun.Name + ": " + error.Message);
                    GD.Print("  FAILED " + error.Message);
                    _grip = false;
                    Input("right_hand", "fire", 0f);
                    Input("right_hand", "reload", false);
                }
            }
            GD.Print($"OPENNV_NATIVE_GUN_HANDS_{(bad.Count == 0 ? "PASS" : "FAIL")} game={args[1]} share={args[4]} worked={done} of={guns.Length} pickedUp={_picked} changedAmmunition={_changed} headset=false" + string.Concat(bad.Select(row => "\n  " + row)));
            GetTree().Quit(bad.Count == 0 ? 0 : 1);
        }
        catch (Exception error)
        {
            GD.PrintErr(error.ToString());
            GetTree().Quit(1);
        }
    }

    private static string Text(FalloutPluginRecord record, string field) => record.ReadSubrecords().FirstOrDefault(part => part.Signature == field).Data is { Length: > 1 } name ? FalloutDialogueTopic.Text(name.Span) : "";

    private async Task Until(Func<bool> so, int frames, string why)
    {
        for (var frame = 0; frame < frames && !so(); frame++) await Frames(1);
        Require(so(), why);
    }

    private async Task Try(FalloutPluginStack records, string name, FalloutWeaponPresentation weapon)
    {
        _name = name;
        var ammunition = weapon.Ammunition[0];
        if (_bag.Item(weapon.Form) is null) _bag.Add(records, weapon.Form, 1, 1, true);
        _bag.Add(records, ammunition, weapon.ClipSize * 4 + 1, 1, true);
        _bag.Equip(records, weapon.Form);
        var instance = _bag.EnsureWeaponInstance(weapon.Form).Extra.Instance!.Value;
        int Total() => _bag.Item(ammunition)?.Count ?? 0;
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
        if (!_player.CaptureWeaponHandling()!.Drawn) await Press();
        await Until(() => Held is not null, 900, "The gun never came into the hands.");
        GD.Print($"{name} capacity {weapon.ClipSize} {Gun.How.Feed.Piece} {Gun.How.Work?.Name}");
        GD.Print($"  hollow {Arms!.XrRightArm.HollowNow}");
        await Frames(20);
        var points = (Hands.Frame.Basis * Vector3.Right).AngleTo(-_rig.RightAim.GlobalBasis.Z);
        GD.Print($"  barrel {Mathf.RadToDeg(points):0.0} degrees off, grip {Hands.Frame.Origin.DistanceTo(_right) * 100:0} cm from the hand, wrist refuses {Arms!.XrRightArm.Joints.Refused:0}, hold eased by {Arms.XrRightArm.EasedDegrees:0}, {Arms.XrRightArm.EasedAcross:0} across the fist");
        if (points >= .03f) GD.Print("  contact " + System.Text.Json.JsonSerializer.Serialize(_player.XrState) + " joints " + Arms.XrRightArm.Joints);
        Require(points < .03f, $"The barrel is {Mathf.RadToDeg(points):0.0} degrees off where the hand points.");
        // A launcher is held out like any other gun first, which no wrist can do, and then where it belongs, by the shoulder.
        if (weapon.AnimationGroup == "2hl")
        {
            _right = head.Origin + ahead * .26f + side * .2f + Vector3.Down * .24f;
            await Frames(30);
            points = (Hands.Frame.Basis * Vector3.Right).AngleTo(-_rig.RightAim.GlobalBasis.Z);
            GD.Print($"  by the shoulder {Mathf.RadToDeg(points):0.0} degrees off, wrist refuses {Arms!.XrRightArm.Joints.Refused:0}");
            Require(points < .03f, "By the shoulder it does not point where the hand does.");
        }
        var shooting = new Transform3D(_rightTurn, _right);
        var tipped = _rightTurn * Basis.FromEuler(new(Mathf.DegToRad(14), Mathf.DegToRad(12), 0)) * new Basis(Vector3.Forward, Mathf.DegToRad(22));
        _stance = (shooting, new(tipped, head.Origin + ahead * .33f + side * .05f + Vector3.Down * .2f), head.Origin + ahead * 6 + Vector3.Down * 1.2f);
        (_leftTurn, _left) = (Rest().Basis, Rest().Origin);
        await Frames(30);
        _strain.Clear();
        var all = Total();
        void Kept(string when) => Require(Total() == all, $"{when}: {Total()} rounds where there were {all}.");
        Require(!Gun.Ready, "An empty gun is ready.");
        await Picture("empty");
        await Load("from empty");
        Kept("loading");
        Require(Gun.Rounds >= Math.Min(weapon.ClipSize, Gun.How.Feed.Each), "It holds too few rounds.");
        await Picture("ready");
        if (Gun.How.Feed.Kind == "magazine" && _film == "-") Require(Gun.Rounds == weapon.ClipSize, "The magazine did not fill it.");
        if (_film != "-")
        {
            await Frames(20);
            return;
        }

        // Fired with the trigger. The original's own count goes down, and the gun follows.
        async Task Shoot()
        {
            await Until(() => _player.ScriptAnimationAction < 0, 400, "The last movement never ends.");
            await Frames(4);
            var before = Total();
            Input("right_hand", "fire", 1f);
            await Until(() => Total() < before, 240, "It does not fire: " + Gun.Step + " " + Gun.Ready + " " + Gun.Rounds + " " + _player.WeaponActionNotice + _player.HandState + System.Text.Json.JsonSerializer.Serialize(_player.FiringState));
            Input("right_hand", "fire", 0f);
            await Frames(1);
            all = Total();
            await Frames(45);
        }
        for (var shot = 0; shot < 2 && Gun.Rounds > weapon.AmmoUse * 2; shot++)
        {
            if (!Gun.Ready) await Load("between shots");
            await Shoot();
            Kept("firing");
            if (Gun.How.Work is { Chambers: true, Springs: false }) Require(!Gun.Ready, "It fires twice without being worked."); else Require(Gun.Ready || Gun.Rounds == 0, "It jammed after a shot.");
        }
        if (!Gun.Ready) await Load("before the last");
        if (Gun.Rounds > weapon.AmmoUse)
        {
            _bag.SetWeaponMagazine(weapon.Form, instance, new(ammunition, weapon.AmmoUse));
            await Frames(20);
            if (!Gun.Ready) await Load("before the last round", stop: true);
        }
        while (Gun.Rounds >= weapon.AmmoUse)
        {
            if (!Gun.Ready) await Load("before the last round", stop: true);
            await Shoot();
        }
        Kept("the last shot");
        Require(!Gun.Ready, "It is ready with nothing in it.");
        // An empty gun says what it needs and does not fire.
        Input("right_hand", "fire", 1f);
        await Frames(12);
        Input("right_hand", "fire", 0f);
        await Frames(130);
        Kept("pulling the trigger of an empty gun");
        await Load("shot dry");
        Kept("the second loading");

        if (Gun.How.Work is { Chambers: true })
        {
            await Reach(() => Hands.RealWork(0), .3f);
            _grip = true;
            await Frames(2);
            await Reach(() => Hands.RealWork(1.05f), .2f);
            await Reach(() => Hands.RealWork(0), .2f);
            _grip = false;
            await Frames(14);
            Kept("working a loaded gun");
            if (!Gun.Ready) await Load("after working it");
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
        await Frames(60);
        Kept("pressing the button three times");
        if (!Gun.Ready) await Load("after the button");
        // What lies on the floor can be picked up again and goes in like any other.
        if (Gun.How.Feed is { Kind: "magazine", Pull: false } && Gun.How.Work is not { Springs: false, Chambers: false } && weapon.ClipSize > 1)
        {
            await Shoot();
            await Press();
            await Frames(70);
            Require(!Gun.Ready || !Gun.Seated, "The button leaves the magazine in.");
            Require(Hands.Dropped is not null, "What was dropped is nowhere.");
            var lying = Hands.Lying;
            await Reach(() => Hands.Dropped ?? _left, .5f);
            _grip = true;
            await Frames(4);
            Require(Gun.Carrying && Hands.Lying == lying - 1, "What lies on the floor cannot be picked up.");
            _picked++;
            var push = Hands;
            await Reach(() => push.PalmWithSpare(push.RealSpare(1.15f)), .5f, .06f);
            await Frames(4);
            await Reach(() => push.PalmWithSpare(push.RealSpare(0)), .24f);
            _grip = false;
            await Frames(6);
            Kept("picking one up");
            if (!Gun.Ready) await Load("after picking one up");
            Require(Gun.Ready, "It is not ready with what was picked up.");
        }
        // The other hand's trigger, held at the belt, changes to the next kind of ammunition.
        if (weapon.Ammunition.Distinct().Skip(1).FirstOrDefault() is { ObjectId: not 0 } other && _bag.Item(other) is null)
        {
            _bag.Add(records, other, weapon.ClipSize * 2, 1, true);
            _left = Hands.BeltPlace;
            await Frames(4);
            Input("left_hand", "finger_trigger", 1f);
            await Frames(60);
            Input("left_hand", "finger_trigger", 0f);
            await Frames(3);
            Require(Gun.Switching, "The trigger at the belt does not change the ammunition.");
            if (Gun.How.Feed.Kind == "magazine")
            {
                if (Gun.How.Feed.Pull)
                {
                    _left = Hands.PalmWithSpare(Hands.RealSpare(0)).Origin;
                    await Frames(3);
                    _grip = true;
                    await Frames(4);
                    _grip = false;
                    await Frames(3);
                }
                else for (var press = 0; press < 3 && Gun.Seated; press++)
                {
                    await Press();
                    await Frames(18);
                }
                Require(!Gun.Seated, "The old kind does not come out.");
            }
            else
            {
                if (Gun.How.Feed.Open)
                {
                    await Press();
                    await Frames(18);
                }
                await Reach(() => Hands.PalmWithSpare(Hands.BeltSpare), .4f, .05f);
                _grip = true;
                await Frames(8);
                var one = Hands;
                await Reach(() => one.PalmWithSpare(one.RealSpare(1.15f)), .5f, .06f);
                await Frames(4);
                await Reach(() => one.PalmWithSpare(one.RealSpare(0)), .24f);
                _grip = false;
                await Frames(6);
            }
            await Load("with other ammunition");
            Kept("changing the ammunition");
            Require(!Gun.Switching, "The new kind did not go in.");
            {
                var loaded = _bag.EnsureWeaponInstance(weapon.Form).Extra.Magazine?.Ammunition;
                Require(loaded == other, $"It is loaded with {loaded}.");
            }
            _changed++;
        }
        // Held down, the button has the original load it. Held on a gun that is ready, it puts it away.
        if (Gun.How.Feed.Kind == "magazine" && Gun.How.Work is not { Springs: false, Chambers: false })
        {
            await Press();
            await Frames(20);
        }
        if (!Gun.Ready)
        {
            Input("right_hand", "reload", true);
            await Until(() => Held is null, 120, "The held button does not have it loaded.");
            Input("right_hand", "reload", false);
            await Until(() => Held is not null, 900, "The original's loading never ends.");
            Require(Gun.Ready, "It is not ready after the original's loading.");
            Kept("the original's loading");
        }
        Input("right_hand", "reload", true);
        await Until(() => !_player.CaptureWeaponHandling()!.Drawn, 400, "The held button does not put it away.");
        Input("right_hand", "reload", false);
        await Frames(6);
        Kept("the end");
        GD.Print($"  controllers never nearer than {_nearest * 100:0.0} cm, at {_nearestAt}");
        GD.Print("  asked beyond a person: " + string.Join(", ", _strain.Where(row => row.Value.Refused > 3).Select(row => FormattableString.Invariant($"{row.Key} {row.Value.Refused:0}"))));
    }

    private async Task Picture(string what)
    {
        if (_film == "-" || DisplayServer.GetName() == "headless") return;
        Directory.CreateDirectory(_film);
        var kept = _head;
        var sides = OS.GetEnvironment("OPENNV_GUN_SIDES") == "1";
        foreach (var view in sides ? new[] { "", "-left", "-right" } : [""])
        {
            if (view != "")
            {
                var gun = Hands.Frame.Origin + Hands.Frame.Basis.X * .05f;
                _look = new Transform3D(Basis.Identity, gun + Hands.Frame.Basis.Z * (view == "-left" ? -.48f : .48f) + Vector3.Up * .08f).LookingAt(gun, Vector3.Up);
            }
            await Frames(3);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            using var picture = GetViewport().GetTexture().GetImage();
            picture.SaveJpg(Path.Combine(_film, $"{++_shots:000}-{_name}-{what}{view}.jpg"), .88f);
        }
        _look = null;
        _head = kept;
        await Frames(2);
    }
}
