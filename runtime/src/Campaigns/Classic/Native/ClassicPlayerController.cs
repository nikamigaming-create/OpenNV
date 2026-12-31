using OpenNV.Runtime.Campaigns.Classic.Native;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Ordinary pointer/keyboard adapter and player presentation; state lives in ClassicPlayerSession.</summary>
internal sealed partial class ClassicPlayerController : Node3D
{
    internal HexStackFan StackPicker { get; } = new(false);
    private ClassicWorldPreview _world = null!;
    private ClassicArtCache _art = null!;
    private Lazy<HashSet<string>> _headFiles = null!;
    private ClassicPlayerAnimation _animation = null!;
    private ClassicPlayerBody? _body;
    private Sprite3D? _sprite;
    private Node3D _position = null!;
    private ClassicWalkSounds? _footfalls;
    private bool _walkSoundError;
    internal int PlayedFootfalls => _footfalls?.Played ?? 0;
    private MeshInstance3D _hover = null!;
    private MeshInstance3D _selection = null!;
    private string _savePath = "";
    private readonly HashSet<string> _reportedSceneryFailures = new(StringComparer.Ordinal);
    private bool _saveRequested;
    private bool _menuRequested;
    private ClassicWorldPick? _pendingLoot;
    internal ClassicPlayerSession Player { get; private set; } = null!;
    internal ClassicPlayerHud Hud { get; private set; } = null!;
    internal Vector3 PlayerPosition => _position.Position;
    internal ClassicPlayerBody? Body => _body;
    internal event Action<ClassicMapExit>? ExitRequested;
    internal event Action? MenuRequested;
    internal event Action<IReadOnlyList<string>>? FilmsRequested;
    private bool _trackedView;

    internal void Configure(IFalloutClassicOwnedSource source, ClassicWorldPreview world, ClassicPlayerSession player,
        string savePath, string? appearanceRoot, bool firstPerson = false, bool trackedView = false)
    {
        Name = "ClassicPlayerController";
        _world = world;
        Player = player;
        _savePath = savePath;
        _art = new(path => source.Read(path, out _));
        _headFiles = new(() => source.EffectiveLogicalPaths("art/heads/", ".frm")
            .Select(ClassicMapCatalog.Canonical).ToHashSet(StringComparer.OrdinalIgnoreCase));
        _animation = new(path => source.Read(path, out _), player.Choice.Character.Female, player.Choice.Campaign, player.Inventory);
        _position = new Node3D { Name = "ClassicPlayerPosition" };
        AddChild(_position);
        _sprite = new Sprite3D
        {
            Name = "ClassicOriginalPlayerArt",
            PixelSize = 1 / world.Policy.PixelsPerMeter,
            Layers = ClassicWorldPreview.SpriteLayer,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            Billboard = BaseMaterial3D.BillboardModeEnum.Enabled,
            Shaded = false,
            AlphaCut = SpriteBase3D.AlphaCutMode.OpaquePrepass,
            TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest
        };
        _position.AddChild(_sprite);
        try
        {
            _body = world.PlayerAnalog(_animation.IdlePath, player.Choice, player.Inventory.Held);
            if (_body is not null)
            {
                ClassicGroundContact.Follow(_body);
                _position.AddChild(_body);
                world.RegisterPair(_sprite, _body);
            }
            else if (player.Choice.Appearance is not null) throw new NotSupportedException("Custom player body has no source-art family binding.");
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            if (player.Choice.Appearance is not null) throw;
            world.ReportPresentationFailure("player humanoid: " + error.Message);
        }
        world.PlayerModelMissing(_body is null);
        _hover = new MeshInstance3D
        {
            Name = "ClassicMoveTarget",
            Visible = false,
            Mesh = ClassicHexBlockout.HexRing(0.96f, 0.86f),
            MaterialOverride = NativeHold.Keep(new StandardMaterial3D
            {
                AlbedoColor = new Color(0.25f, 1, 0.3f, 0.45f),
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded
            })
        };
        AddChild(_hover);
        _selection = new MeshInstance3D
        {
            Name = "ClassicPlayerHex",
            Mesh = ClassicHexBlockout.HexRing(0.96f, 0.90f),
            MaterialOverride = NativeHold.Keep(new StandardMaterial3D
            {
                AlbedoColor = new Color(0.96f, 0.75f, 0.15f),
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                CullMode = BaseMaterial3D.CullModeEnum.Disabled
            })
        };
        AddChild(_selection);
        var layer = new CanvasLayer { Layer = 5 };
        AddChild(layer);
        Hud = new ClassicPlayerHud();
        layer.AddChild(Hud);
        Hud.Configure(_art, player, world);
        layer.AddChild(StackPicker);
        Hud.FocusRequested += Focus;
        Hud.MenuRequested += Menu;
        player.Arrived += Arrived;
        Hud.InventoryRequested += () => OpenInventory();
        Hud.PipBoyRequested += PipBoy;
        player.Inventory.Changed += RefreshItems;
        player.Inventory.EquipmentChanged += RefreshEquipment;
        RefreshItems();
        player.Doors.FrameChanged += RefreshDoor;
        player.Actors.VisibilityChanged += RefreshVisibility;
        foreach (var serial in player.Doors.Serials) RefreshDoor(serial);
        foreach (var failure in player.Doors.Failures) _world.ReportPresentationFailure("Source door event: " + failure);
        world.Caption.Text = $"FALLOUT / {world.MapName} / {player.Choice.Character.Name}\n" +
            "Click floor: walk · Shift-click door: examine · Space: stop · F5: save · C: character · I: inventory · K: skills · U: use item · P: Pip-Boy · L: improve · Z: rest · Home: player";
        world.Caption.Visible = false;
        world.GetNode<ClassicPresentationControls>("ClassicPresentationControls").EnterGameplay();
        world.ApplyCampaignInitialization(player);
        world.PresentResidents(player, _art);
        world.PresentCreated(player, _art);
        BindScenery(world);
        player.Combat.ActionChanged += CombatActionChanged;
        BindRequests();
        ReportSceneryFailures();
        _trackedView = trackedView;
        // The map browser fits non-entry floors to their entire bounds.
        // Reset its orbit before the player's first frame on any elevation.
        if (!trackedView) EnterHex();
        _animation.Tick(player, 0);
        Publish();
        Focus();
        if (firstPerson || trackedView)
        {
            _position.Visible = false;
            _selection.Visible = false;
        }
        if (trackedView)
        {
            Hud.ShowControls(false);
            Hud.Message("Left stick moves. Right stick turns. X opens inventory. Click left stick + X for controls.");
            BindTrackedArms();
        }
        if (firstPerson && !trackedView)
        {
            world.Camera.CullMask = world.EyeMask;
            var neighbor = Fo1HexMath.TileInDirection(player.Tile, player.Rotation);
            var direction = neighbor < 0 ? Vector3.Forward : Fo1HexMath.Center(neighbor) - PlayerPosition;
            world.Camera.EnterFirstPerson(PlayerPosition, direction);
            Hud.Message("WASD walks. Right drag looks. V switches to hex.");
        }
    }

    private void BindScenery(Node node)
    {
        if (node is ClassicScenerySprite sprite) sprite.BindOwner(Player.Animations);
        if (node is ClassicSourceActorSprite actor) actor.BindCombat(Player.Combat, Player.ActorMotion);
        foreach (var child in node.GetChildren()) BindScenery(child);
    }

    private void CombatActionChanged(string message) => Hud.Message(message);

    private void ReportSceneryFailures()
    {
        foreach (var contact in Player.ActorMotion.ObstacleContacts)
        {
            var reason = $"actor={contact.Serial} from={contact.Tile} target={contact.Destination} obstacle={contact.ObstacleSerial}";
            if (_reportedSceneryFailures.Add(reason)) GD.Print("OPENNV_CLASSIC_WALK_COLLISION " + reason);
        }
        foreach (var failure in Player.Actors.Failures.Concat(Player.Animations.Failures).Concat(Player.ActorMotion.Failures))
            if (_reportedSceneryFailures.Add(failure)) _world.ReportPresentationFailure("Source scenery event: " + failure);
    }

    internal void SetTrackedBoard(Camera3D? observer)
    {
        if (!_trackedView) return;
        _world.BoardObserver = observer;
        _position.Visible = _selection.Visible = observer is not null;
        _hover.Visible = false;
        Publish();
    }

    private void EnterHex()
    {
        _world.Camera.CullMask = ClassicWorldPreview.SharedLayer |
            (_world.ShowModels ? ClassicWorldPreview.ModelView : ClassicWorldPreview.SpriteLayer);
        _world.Camera.EnterTactical(_world.Policy);
    }

    private void Focus()
    {
        _world.Camera.SubjectHeight = 1.875f;
        if (!_trackedView) _world.Camera.FocusHex(PlayerPosition);
    }
    private void OpenElevator(ClassicElevator lift)
    {
        var layer = new CanvasLayer { Layer = 8, ProcessMode = ProcessModeEnum.Always };
        AddChild(layer);
        var panel = new ClassicElevatorScreen();
        layer.AddChild(panel);
        try
        {
            panel.Configure(_art, lift, selection =>
            {
                var target = Player.Spatial.Select(selection);
                if (target is not null) ExitRequested?.Invoke(target);
            });
            panel.TreeExiting += layer.QueueFree;
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or FileNotFoundException or NotSupportedException)
        {
            layer.QueueFree();
            Player.Spatial.Select(null);
            Hud.Message(error.Message);
            _world.ReportPresentationFailure(error.Message);
        }
    }

    private ClassicDeparture? _departure;

    // By car when the player is in it, otherwise on foot. The tracked headset board and first person go at once.
    private void Leave(Action left)
    {
        if (_departure is not null) return;
        if (_trackedView || _world.Camera.FirstPerson)
        {
            left();
            return;
        }
        void Gone()
        {
            _departure = null;
            _position.Visible = true;
            left();
        }
        var departure = new ClassicDeparture();
        Node3D[] Drawn(int pid) => [.. _world.GetChildren().OfType<Node3D>().Where(node => node.HasMeta("source_pid") && node.GetMeta("source_pid").AsInt32() == pid)];
        if (Player.Progress.Driving && Drawn(ClassicPlayerSession.CarBody) is { Length: > 0 } car &&
            Player.Level.Objects.TopLevelObjects.FirstOrDefault(row => row.Pid == ClassicPlayerSession.CarBody && row.Elevation == Player.Elevation && (row.Flags & 1) == 0) is { } placed)
        {
            // The car's front, as it stands in the original picture.
            var heading = new Vector3(.5f, 0, .866f).Rotated(Vector3.Up, -placed.Rotation * Mathf.Pi / 3);
            var from = car.First(node => node is not Sprite3D).Position;
            var (turn, reach) = ClassicDeparture.Way(Player, from, heading, 22);
            _position.Visible = _selection.Visible = _hover.Visible = false;
            departure.Configure([.. car, .. Drawn(ClassicPlayerSession.CarTrunk)], from, heading, turn, reach, 2.6f, (_, at, _) => _world.Camera.FocusHex(at), Gone);
        }
        else
        {
            var neighbor = Fo1HexMath.TileInDirection(Player.Tile, Player.Rotation);
            var facing = neighbor < 0 ? Vector3.Forward : Fo1HexMath.Center(neighbor) - Fo1HexMath.Center(Player.Tile);
            _selection.Visible = _hover.Visible = false;
            departure.Configure([_position], _position.Position, facing, 0, 2.6f, 1.1f, (share, _, _) =>
            {
                // The turn of the whole is already in the direction walked.
                _position.Basis = Basis.Identity;
                _body?.Publish(true, share * 1.5 % 1, facing);
            }, Gone);
        }
        _departure = departure;
        AddChild(departure);
    }

    private void OpenWorldMap()
    {
        var layer = new CanvasLayer { Layer = 8, ProcessMode = ProcessModeEnum.Always };
        AddChild(layer);
        var screen = new ClassicWorldTravelScreen();
        layer.AddChild(screen);
        try
        {
            screen.Configure(_art, Player, () => _world.PlayerAnalog(_animation.IdlePath, Player.Choice), Leave, target => ExitRequested?.Invoke(target));
            screen.TreeExiting += layer.QueueFree;
        }
        catch
        {
            layer.QueueFree();
            throw;
        }
    }

    private void Arrived()
    {
        if (Player.Spatial.Elevator is { } lift)
        {
            _pendingLoot = null;
            OpenElevator(lift);
            return;
        }
        if (_pendingUse is { } use)
        {
            _pendingUse = null;
            if (use.Target.Serial is { } serial) Apply(serial, use.Skill, use.Item);
            return;
        }
        if (_pendingLoot is { } host)
        {
            _pendingLoot = null;
            Loot(host);
            return;
        }
        if (_menuRequested)
        {
            _menuRequested = false;
            MenuRequested?.Invoke();
            return;
        }
        try
        {
            if (Player.ExitAtPlayer(out var worldMap) is { } exit)
            {
                Leave(() => ExitRequested?.Invoke(exit));
                return;
            }
            if (worldMap)
            {
                if (!StepOutside()) OpenWorldMap();
                return;
            }
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or
            FileNotFoundException or NotSupportedException or FormatException or OverflowException)
        {
            Hud.Message(error.Message);
            _world.ReportPresentationFailure(error.Message);
        }
        if (_saveRequested) Save();
    }

    private void RefreshItems()
    {
        try { _world.RefreshItems(Player, _art); }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
        { _world.ReportPresentationFailure("World item presentation: " + error.Message); }
    }

    private void RefreshVisibility(int serial)
    {
        RefreshItems();
        var source = Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        if (source.Elevation != Player.Elevation || (source.Flags & 1) != 0) return;
        try
        {
            if (source.Prototype.ObjectType == 1) _world.PresentResidents(Player, _art);
            else _world.PresentCreated(Player, _art);
            if (source.Prototype.ObjectType is not (0 or 1 or 5) && !_world.HasSource(serial)) throw new NotSupportedException("a revealed object needs its first model on a live map.");
        }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
        { _world.ReportPresentationFailure($"Object {serial}: {error.Message}"); }
    }

    private void RefreshDoor(int serial)
    {
        try { _world.RefreshDoor(Player, _art, serial); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        { _world.ReportPresentationFailure($"Door {serial}: {error.Message}"); }
    }

    private void RefreshEquipment()
    {
        if (_sprite is null) return;
        _footfalls = null;
        _walkSoundError = false;
        if (_body is not null)
        {
            _position.RemoveChild(_body);
            _body.QueueFree();
            _body = null;
        }
        _world.RemovePair(_sprite);
        try
        {
            _animation = new(path => _art.Read(path), Player.Choice.Character.Female, Player.Choice.Campaign, Player.Inventory);
            _animation.Tick(Player, 0);
            _body = _world.PlayerAnalog(_animation.IdlePath, Player.Choice, Player.Inventory.Held);
            if (_body is not null)
            {
                ClassicGroundContact.Follow(_body);
                _position.AddChild(_body);
                _world.RegisterPair(_sprite, _body);
            }
            else _world.ReportPresentationFailure($"Player equipment has no 3D binding: {_animation.IdlePath}; pid={Player.Inventory.Held?.Object.Pid}");
        }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
        {
            _world.ReportPresentationFailure("Player equipment: " + error.Message);
            Hud.Message(error.Message);
        }
        if (_trackedView) BindTrackedArms();
        _world.PlayerModelMissing(_body is null);
        Publish();
    }

    private void OpenInventory(int? host = null, string? containerId = null)
    {
        try
        {
            if (host is not null || containerId is not null) Player.Combat.RequireExploration();
            else if (!Player.Combat.Pay(4)) throw new InvalidOperationException("Opening the inventory takes 4 action points on your turn.");
            if (host is { } serial) Player.Inventory.CheckAccess(serial);
            if (containerId is not null && !Player.Inventory.Open(containerId)) return;
            var layer = new CanvasLayer { Layer = 8, ProcessMode = ProcessModeEnum.Always };
            AddChild(layer);
            var screen = new ClassicInventoryScreen();
            layer.AddChild(screen);
            try
            {
                screen.Configure(_art, Player, _world, host, containerId);
                screen.TreeExiting += layer.QueueFree;
            }
            catch
            {
                layer.QueueFree();
                throw;
            }
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException)
        {
            Hud.Message(error.Message);
        }
    }

    private void Loot(ClassicWorldPick target)
    {
        try
        {
            Player.Combat.RequireExploration();
            if (target.Serial is { } actor && Player.Combat.IsLivingTarget(actor))
            {
                Talk(actor);
                return;
            }
            if (target.Serial is { } door && ClassicDoorWorld.IsDoor(Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == door)))
            {
                Player.Doors.Use(door);
                if (!PublishMessages()) Hud.Message(Player.Doors.Pose(door).Direction switch { 1 => "Opening door.", -1 => "Closing door.", _ => "The door did not move." });
                return;
            }
            if (target.Serial is { } scenery && Player.Animations.Interactive(scenery))
            {
                Player.Animations.Interact(scenery);
                PublishMessages();
                return;
            }
            if (target.ItemId is { } id)
            {
                var item = Player.Inventory.GroundItems.Single(row => row.Id == id);
                if (item.Definition.Subtype == 1)
                {
                    OpenInventory(containerId: id);
                    return;
                }
                if (Player.Inventory.TakeGround(id)) Hud.Message($"Taken: {item.Definition.Name}\n{item.Amount}"); else PublishMessages();
            }
            else OpenInventory(target.Serial);
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException)
        {
            Hud.Message(error.Message);
        }
    }

    private bool ChooseLootStack(ClassicWorldPick target)
    {
        if (_trackedView ? _world.BoardObserver is null : _world.Camera.FirstPerson) return false;
        var map = Player.MapPath;
        var elevation = Player.Elevation;
        var ground = Player.Inventory.GroundItems;
        int tile;
        if (target.ItemId is { } id) tile = ground.Single(row => row.Id == id).Location.Tile!.Value;
        else
        {
            var host = Player.Inventory.Host(target.Serial!.Value);
            if (!ClassicInventory.IsLootHost(host) && !Player.Combat.Dead(host.Serial)) return false;
            tile = Player.ActorMotion.CurrentTile(host);
        }
        var point = _world.Relief.Foot(Fo1HexMath.Center(tile)) + Vector3.Up * .15f;
        var rows = new List<(ClassicWorldPick Target, HexStackChoice Entry)>();
        foreach (var item in ground.Where(item => item.Location.Tile == tile))
        {
            var action = item.Definition.Subtype != 1 ? "Take" :
                (item.Object.InstanceFlags & 0x06000000) != 0 ? "Locked" : "Search";
            var count = item.Amount > 1 ? $" ({item.Amount})" : "";
            rows.Add((new(ItemId: item.Id), new(item.Definition.Name + count, action, point)));
        }
        foreach (var item in Player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 &&
            row.Elevation == elevation && (row.Flags & 1) == 0 && Player.ActorMotion.CurrentTile(row) == tile &&
            (ClassicInventory.IsLootHost(row) || Player.Combat.Dead(row.Serial)) && !Player.Inventory.Taken(map, row.Serial)))
            rows.Add((new(Serial: item.Serial), new(Player.Inventory.HostName(item.Serial), "Search", point)));
        if (rows.Count < 2) return false;
        StackPicker.Open(rows.Select(row => row.Entry).ToArray(), _world.BoardObserver ?? _world.Camera, _trackedView,
            () => IsInsideTree() && !IsQueuedForDeletion() && map == Player.MapPath && elevation == Player.Elevation &&
                _talk is null && !GetTree().Paused && (_trackedView ? _world.BoardObserver is not null : !_world.Camera.FirstPerson),
            index =>
            {
                try
                {
                    var selected = rows[index].Target;
                    if (selected.ItemId is { } key)
                    {
                        if (!Player.Inventory.GroundItems.Any(entry => entry.Id == key && entry.Location.Tile == tile))
                            throw new InvalidOperationException("That item is no longer here.");
                    }
                    else
                    {
                        var row = Player.Inventory.Host(selected.Serial!.Value);
                        if (Player.ActorMotion.CurrentTile(row) != tile || !ClassicInventory.IsLootHost(row) && !Player.Combat.Dead(row.Serial))
                            throw new InvalidOperationException("That object is no longer here.");
                    }
                    Interact(selected);
                }
                catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException)
                { Hud.Message(error.Message); }
            });
        return true;
    }

    private void Interact(ClassicWorldPick target)
    {
        // An item can be handled from beside it, and something large from beside the hexes it takes up.
        int tile;
        IEnumerable<int> beside;
        if (target.ItemId is { } id)
        {
            tile = Player.Inventory.GroundItems.Single(row => row.Id == id).Location.Tile!.Value;
            beside = ClassicHexGrid.Neighbors(tile);
        }
        else
        {
            var thing = Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == target.Serial);
            tile = Player.ActorMotion.CurrentTile(thing);
            beside = Player.ActorMotion.Beside(thing);
        }
        var near = beside.Append(tile).ToArray();
        if (!Player.Moving && near.Contains(Player.Tile))
        {
            Loot(target);
            return;
        }
        var from = Player.Moving ? Player.NextTile : Player.Tile;
        var paths = near.Where(Player.Walkable.Contains)
            .Select(tile => (Tile: tile, Path: ClassicHexGrid.Path(from, tile, Player.Walkable)))
            .Where(row => row.Path.Length > 0 || row.Tile == from).OrderBy(row => row.Path.Length).ToArray();
        if (paths.Length == 0)
        {
            Hud.Message("That object cannot be reached.");
            return;
        }
        _pendingLoot = target;
        Player.RequestMove(paths[0].Tile);
        if (!Player.Moving)
        {
            _pendingLoot = null;
            Loot(target);
        }
    }
    private void Menu()
    {
        if (Player.Moving)
        {
            _menuRequested = true;
            Player.Stop();
            return;
        }
        MenuRequested?.Invoke();
    }
    internal void Save()
    {
        if (Player.Moving)
        {
            _pendingLoot = null;
            _saveRequested = true;
            Player.Stop();
            Hud.Message("Stopping at next hex to save.");
            return;
        }
        try
        {
            Player.Save(_savePath);
            _saveRequested = false;
            Hud.Message("Game saved.\n" + Player.Choice.Character.Name);
        }
        catch (Exception error)
        {
            _saveRequested = false;
            Hud.Message("Save failed. " + error.Message);
            GD.PushError($"OPENNV_CLASSIC_SAVE_FAILED {error}");
        }
    }

    // Somebody flying about sees the player standing there.
    private bool _watched;
    public override void _Process(double delta)
    {
        if (Player is not null) _world.PresentCreated(Player, _art);
        if (Player is null || _departure is not null) return;
        if (_country is not null)
        {
            Wander(delta);
            return;
        }
        if (Presentation.FreeFlight.Active != _watched)
        {
            _watched = Presentation.FreeFlight.Active;
            _position.Visible = _watched || !_world.Camera.FirstPerson;
        }
        if (_world.Camera.FirstPerson && !_watched && !Player.Moving && !_menuRequested && !_saveRequested && _pendingLoot is null)
        {
            var input = new Vector3(
                (Input.IsPhysicalKeyPressed(Key.D) ? 1 : 0) - (Input.IsPhysicalKeyPressed(Key.A) ? 1 : 0),
                0, (Input.IsPhysicalKeyPressed(Key.S) ? 1 : 0) - (Input.IsPhysicalKeyPressed(Key.W) ? 1 : 0));
            if (input != Vector3.Zero) WalkRelative(input);
        }
        Player.Doors.Advance(delta);
        Player.ActorMotion.Advance(delta);
        Player.Animations.Advance(delta);
        Player.Combat.AdvanceAction(delta);
        ReportSceneryFailures();
        foreach (var failure in Player.CampaignEvents.Failures.Concat(Player.Spatial.Failures))
            if (_reportedSceneryFailures.Add(failure)) _world.ReportPresentationFailure("Campaign source event: " + failure);
        PublishMessages();
        AnswerRequests(delta);
        if (Player.FreeToLeave()) Arrived();
        SpeakFirst();
        _animation.Tick(Player, delta);
        if (_body is not null && !_walkSoundError && (_animation.Moving || _footfalls is not null))
        {
            try
            {
                _footfalls ??= _body.CreateWalkSounds(Player.Catalog.SoundSettings);
                _footfalls.Tick(_animation.WalkPhase, _world.StepMaterial(Player.Tile));
            }
            catch (Exception error) when (error is NotSupportedException or InvalidDataException or IOException)
            {
                _walkSoundError = true;
                GD.PushError($"OPENNV_CLASSIC_GAIT_SOUND_DIVERGENCE {error.Message}");
            }
        }
        Publish();
    }

    internal bool WalkRelative(Vector3 input, float? heading = null)
    {
        if (_country is not null)
        {
            _push = input.Rotated(Vector3.Up, heading ?? _world.Camera.Rotation.Y);
            return true;
        }
        if (Player.Moving || _menuRequested || _saveRequested || _pendingLoot is not null || input == Vector3.Zero)
            return false;
        var direction = input.Rotated(Vector3.Up, heading ?? _world.Camera.Rotation.Y);
        var origin = Fo1HexMath.Center(Player.Tile);
        var next = ClassicHexGrid.Neighbors(Player.Tile)
            .MaxBy(tile => (Fo1HexMath.Center(tile) - origin).Dot(direction));
        return Player.Walkable.Contains(next) && Player.RequestMove(next);
    }

    private bool PublishMessages()
    {
        var messages = Player.Doors.TakeMessages();
        foreach (var message in messages)
        {
            Hud.Message(message);
            Player.Meet(message);
        }
        var floats = Player.Doors.TakeFloatingMessages();
        foreach (var effect in floats)
        {
            Hud.FloatingMessage(effect);
            if (effect.ObjectHandle is { } handle && effect.Text is { } text)
            {
                var line = effect.MessageList > 0 ? Player.Doors.Messages.Line(effect.MessageList, effect.MessageId)
                    : Player.Doors.Messages.Joined(text, effect.Lines);
                Player.Meet(text);
                Speak(handle, line with { Text = text }, $"{effect.MessageList}/{effect.MessageId}");
            }
        }
        return messages.Length != 0 || floats.Length != 0;
    }

    private ClassicDrawnActor? _pose;

    private void Publish()
    {
        if (_country is not null) return;
        if (Player.ExitTile != true) _inner = Player.Tile;
        var start = Fo1HexMath.Center(Player.Tile);
        var end = Fo1HexMath.Center(Player.NextTile);
        var fromFloor = _world.Relief.Foot(start);
        var toFloor = _world.Relief.Foot(end);
        _position.Position = fromFloor.Lerp(toFloor, (float)Player.StepFraction) + Vector3.Up * 0.02f;
        _world.RevealPlayer(_position.Position, Player.Tile, Player.ActorMotion.Passages);
        if (_world.Camera.FirstPerson)
        {
            _world.Camera.FollowPlayer(PlayerPosition);
            return;
        }
        if (!_trackedView) _world.Camera.TrackHex(PlayerPosition);
        _selection.Position = fromFloor + Vector3.Up * 0.04f;
        var neighbor = Fo1HexMath.TileInDirection(Player.Tile, Player.Rotation);
        var facing = neighbor < 0 ? Vector3.Forward : Fo1HexMath.Center(neighbor) - start;
        var bodily = _body?.Act(_animation.Action?.Animation, _animation.Action?.Phase ?? 0) == true;
        if (_body is not null) _body.Visible = bodily;
        _body?.Publish(_animation.Moving, _animation.Phase, facing);
        if (_sprite is not null)
        {
            // A pose the body has no clip for is shaped from the original pictures of it.
            var drawn = !bodily;
            if (drawn && _pose is null)
            {
                _pose = _world.DrawnActor(_art);
                _pose.Layers = ClassicWorldPreview.ModelLayer;
                _position.AddChild(_pose);
            }
            if (_pose is not null) _pose.Visible = drawn;
            if (drawn) _pose!.Show(_animation.CurrentPath, _animation.FrameIndex, !_animation.Acting, facing);
            // Orient source sprites in screen space even when the user orbits
            // the 3D map. Stored source rotation still owns the gameplay path.
            var projected = _world.Camera.UnprojectPosition(_position.Position + facing) - _world.Camera.UnprojectPosition(_position.Position);
            Vector2[] directions = [new(16, -12), new(32, 0), new(16, 12), new(-16, 12), new(-32, 0), new(-16, -12)];
            var rotation = Enumerable.Range(0, 6).MaxBy(index => directions[index].Normalized().Dot(projected.Normalized()));
            var image = _art.Frame(_animation.CurrentPath, rotation, _animation.FrameIndex);
            _sprite.Texture = image.Texture;
            _sprite.Offset = new(image.Frame.DirectionX + (_animation.Acting ? image.Frame.FrameX : 0),
                image.Frame.Height / 2f - image.Frame.DirectionY - (_animation.Acting ? image.Frame.FrameY : 0));
        }
    }

    private int PointerTile(Vector3 origin, Vector3 ray) => _world.Relief.Pick(origin, ray);

    internal void Point(Vector3 origin, Vector3 direction, bool attack, bool examine = false)
    {
        if (StackPicker.Visible || _talk is not null || Player.Progress.InterfaceDisabled || !origin.IsFinite() || !direction.IsFinite() || direction.IsZeroApprox()) return;
        direction = direction.Normalized();
        try
        {
            if (attack)
            {
                if (GunRefuses()) return;
                var actor = ClassicWorldPicking.Actor(_world, Player, origin, direction);
                Hud.Message(actor?.Serial is { } serial ? Player.Combat.RequestPlayerAttack(serial) : "No unobstructed living source actor selected.");
                return;
            }
            if (_applying is not null)
            {
                var aimed = PointerTile(origin, direction);
                var pointed = ClassicWorldPicking.Actor(_world, Player, origin, direction) ?? ClassicWorldPicking.Item(_world, Player, origin, direction, true);
                if (pointed?.Serial is null && Player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == Player.Elevation && row.Tile == aimed && (row.Flags & 1) == 0 &&
                    row.Prototype.ObjectType is 0 or 2).OrderByDescending(row => row.ScriptId != uint.MaxValue).FirstOrDefault() is { } beneath) pointed = new(Serial: beneath.Serial);
                if (Aim(pointed, aimed)) return;
            }
            if (!examine && ClassicWorldPicking.Actor(_world, Player, origin, direction) is { } speaker)
            {
                Interact(speaker);
                return;
            }
            var tile = PointerTile(origin, direction);
            var picked = ClassicWorldPicking.Item(_world, Player, origin, direction, examine);
            if (picked is null && !_world.ShowModels)
            {
                var ground = Player.Inventory.GroundItems.FirstOrDefault(row => row.Location.Tile == tile);
                if (ground is not null) picked = new(ItemId: ground.Id);
                else
                {
                    var host = Player.Level.Objects.TopLevelObjects.FirstOrDefault(row => row.Tile == tile && row.Elevation == Player.Elevation &&
                        (ClassicInventory.IsLootHost(row) || Player.Combat.Dead(row.Serial) || ClassicDoorWorld.IsDoor(row) || Player.Animations.Interactive(row.Serial, examine)) && (row.Flags & 1) == 0 && !Player.Inventory.Taken(Player.MapPath, row.Serial));
                    if (host is not null) picked = new(Serial: host.Serial);
                }
            }
            if (examine && picked?.Serial is { } door && ClassicDoorWorld.IsDoor(Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == door)))
            {
                try
                {
                    Player.Doors.Examine(door);
                    PublishMessages();
                }
                catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException)
                {
                    Hud.Message(error.Message);
                }
            }
            else if (examine && picked?.Serial is { } scenery && Player.Animations.Interactive(scenery, true))
            {
                Player.Animations.Interact(scenery, true);
                PublishMessages();
            }
            else if (picked is not null)
            {
                if (examine || !ChooseLootStack(picked)) Interact(picked);
            }
            else if (tile >= 0)
            {
                _pendingLoot = null;
                Player.RequestMove(tile);
            }
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException)
        { Hud.Message(error.Message); }
    }

    public override void _UnhandledInput(InputEvent input)
    {
        if (Player is null || _departure is not null || _trackedView && input is InputEventMouse) return;
        if (_country is not null && input is InputEventMouse)
        {
            if (input is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } spot && !_world.Camera.FirstPerson)
            {
                CountryClick(_world.Camera.ProjectRayOrigin(spot.Position), _world.Camera.ProjectRayNormal(spot.Position));
                GetViewport().SetInputAsHandled();
            }
            return;
        }
        if (input is InputEventMouseMotion motion)
        {
            var tile = PointerTile(_world.Camera.ProjectRayOrigin(motion.Position), _world.Camera.ProjectRayNormal(motion.Position));
            _hover.Visible = Player.Walkable.Contains(tile);
            if (_hover.Visible) _hover.Position = _world.Relief.Foot(Fo1HexMath.Center(tile)) + Vector3.Up * 0.025f;
        }
        if (input is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click)
        {
            Point(_world.Camera.ProjectRayOrigin(click.Position), _world.Camera.ProjectRayNormal(click.Position), click.CtrlPressed, click.ShiftPressed);
            GetViewport().SetInputAsHandled();
        }
        if (input is InputEventKey { Pressed: true, Echo: false } key && Command(key.PhysicalKeycode))
            GetViewport().SetInputAsHandled();
    }

    internal bool Command(Key command)
    {
        if (_talk is not null) return true;
        // A scene keeps the player's hands off everything but the menu.
        if (Player.Progress.InterfaceDisabled && command is not (Key.Escape or Key.Home or Key.F1 or Key.V or Key.F6)) return true;
        if (StackPicker.Visible)
        {
            StackPicker.DismissStack();
            return true;
        }
        switch (command)
        {
            case Key.M when _country is not null:
                _goal = null;
                _speed = 0;
                OpenWorldMap();
                break;
            case Key.Space when _country is not null:
                _goal = null;
                break;
            case Key.Space:
                _pendingLoot = null;
                if (Player.Combat.Active == true)
                {
                    try { Hud.Message(Player.Combat.EndTurn()); }
                    catch (Exception error) when (error is NotSupportedException or InvalidOperationException or InvalidDataException or FileNotFoundException)
                    { Hud.Message(error.Message); }
                }
                else Player.Stop();
                break;
            case Key.F5:
                Save();
                break;
            case Key.Home:
                Focus();
                break;
            case Key.V or Key.F6 when !_trackedView:
                if (_world.Camera.FirstPerson)
                {
                    _position.Visible = true;
                    _selection.Visible = true;
                    EnterHex();
                    Focus();
                    Hud.Message("Click a hex to walk. V returns to first person.");
                }
                else
                {
                    _position.Visible = false;
                    _selection.Visible = false;
                    _hover.Visible = false;
                    _world.Camera.CullMask = _world.EyeMask;
                    if (_country is not null)
                    {
                        _world.Camera.EnterFirstPerson(_feet, _facing);
                        Hud.Message("WASD walks. Shift runs. Right drag looks. V switches to hex.");
                        break;
                    }
                    var neighbor = Fo1HexMath.TileInDirection(Player.Tile, Player.Rotation);
                    var facing = neighbor < 0 ? Vector3.Forward : Fo1HexMath.Center(neighbor) - Fo1HexMath.Center(Player.Tile);
                    _world.Camera.EnterFirstPerson(PlayerPosition, facing);
                    Hud.Message("WASD walks. Right drag looks. V switches to hex.");
                }
                Publish();
                break;
            case Key.C:
                Hud.ShowCharacter();
                break;
            case Key.I:
                OpenInventory();
                break;
            case Key.K:
                ChooseSkill();
                break;
            case Key.U:
                ChooseItem();
                break;
            case Key.P:
                PipBoy();
                break;
            case Key.L:
                Improve();
                break;
            case Key.Z:
                Rest();
                break;
            case Key.B:
                if (Player.Combat.Phase is ClassicCombatPhase.AttackPending or ClassicCombatPhase.ActorTurn) Hud.Message("Wait for your turn.");
                else Player.Inventory.SwitchHand();
                break;
            case Key.N:
                Player.Combat.ToggleMode();
                Hud.Message(Player.Combat.UseSecondary ? "Second attack mode." : "First attack mode.");
                break;
            case Key.T:
                Player.Combat.Aim((Player.Combat.AimedLocation + 1) % (ClassicCombatEncounter.Uncalled + 1));
                Hud.Message(Player.Combat.AimedLocation == ClassicCombatEncounter.Uncalled ? "Not aiming." : $"Aiming at the {ClassicCombatEncounter.LocationName(Player.Combat.AimedLocation)}. Costs 1 more action point.");
                break;
            case Key.R:
                try
                {
                    var held = Player.Inventory.Held ?? throw new InvalidOperationException("Equip a weapon first.");
                    if (!Player.Combat.Pay(2)) throw new InvalidOperationException("Reloading takes 2 action points on your turn.");
                    Hud.Message($"Reloaded {Player.Inventory.Reload(held.Id)} rounds.");
                }
                catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException)
                {
                    Hud.Message(error.Message);
                }
                break;
            case Key.Escape when _applying is not null:
                _applying = null;
                Hud.Message("Never mind.");
                break;
            case Key.Escape:
                Menu();
                break;
            case Key.F1:
                _world.Caption.Visible = !_world.Caption.Visible;
                break;
            default: return false;
        }
        return true;
    }

    public override void _ExitTree()
    {
        if (Player is not null)
        {
            Player.Arrived -= Arrived;
            Player.Inventory.Changed -= RefreshItems;
            Player.Inventory.EquipmentChanged -= RefreshEquipment;
            Player.Doors.FrameChanged -= RefreshDoor;
            Player.Actors.VisibilityChanged -= RefreshVisibility;
            Player.Combat.ActionChanged -= CombatActionChanged;
        }
    }
}
