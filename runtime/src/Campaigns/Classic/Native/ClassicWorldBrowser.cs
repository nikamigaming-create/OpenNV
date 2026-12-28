using OpenNV.Runtime.Gameplay.Settings;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Campaigns.Classic.Films;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Browse the installation's maps while campaign execution is being restored.</summary>
internal sealed partial class ClassicWorldBrowser : Node
{
    private ClassicMapCatalog _source = null!;
    private string _campaign = "fallout-1";
    private ClassicRetailRandomContract? _initializationContract;
    private ClassicCombatContracts? _combatContracts;
    private IReadOnlyList<string> _maps = [];
    private ClassicWorldPreview? _world;
    private readonly TacticalGridPreference _gridDisplay = new();
    private ClassicScriptSoundPlayback? _sounds;
    private OptionButton _map = null!, _elevation = null!;
    private Label _error = null!;
    private string _selectedMap = "";
    private string _savePath = "";
    private string? _appearanceRoot;
    private ClassicOwnedWorldAssets? _worldAssets;
    private ClassicAuthoredScenery? _authoredScenery;
    private ClassicCharacterDraft? _choice;
    private Button _start = null!, _continue = null!, _intro = null!, _credits = null!, _browse = null!, _choose = null!, _studio = null!;
    private Control _inspection = null!;
    private Control _panel = null!;
    private Button _resume = null!, _save = null!;
    private bool _menuOpen;
    private bool _firstPerson;
    internal ClassicPlayerController? PlayerController { get; private set; }
    private NativeXrRig? _xr;
    private Vector3 _xrEntry;

    internal void Configure(IFalloutClassicOwnedSource source, string savePath, string? appearanceRoot, string campaign = "fallout-1",
        string? fallout3WorldRoot = null, NativeXrRig? xr = null, bool firstPerson = false)
    {
        _firstPerson = firstPerson;
        _xr = xr;
        if (_xr is not null)
        {
            _xr.PreserveCanvasParents = true;
            _xr.ClassicSubject = () => PlayerController?.PlayerPlace;
            _xr.ClassicViewChanged = active => PlayerController?.SetTrackedBoard(active ? _xr.Camera : null);
            _xr.Modal = () => _menuOpen || _error.Visible || GetTree().Paused;
            _xr.GameplayCanvasVisible = () => PlayerController?.Hud.FloatingCount > 0;
            _xr.StackSelectionVisible = () => PlayerController?.StackPicker.Visible == true;
            _xr.ClassicPose = seconds => PlayerController?.PublishTrackedArms(_xr, seconds);
            _xr.ClassicPanel = visible => PlayerController?.Hud.ShowControls(visible);
            _xr.GridLocomotionActive = () => PlayerController is not null && !_menuOpen && !_error.Visible && !GetTree().Paused;
            _xr.MenuRequested = () =>
            {
                if (_menuOpen || PlayerController?.TapMenu(() => SetMenuOpen(true)) != true) SetMenuOpen(!_menuOpen);
            };
            _xr.GridPoint = (aim, attack) => PlayerController?.Point(aim.Origin, -aim.Basis.Z, attack);
            _xr.GridCommand = key =>
            {
                if (key != Key.R || PlayerController?.WorkGun() != true) PlayerController?.Command(key);
            };
        }
        _campaign = campaign;
        _source = new ClassicMapCatalog(source, campaign);
        var policy = campaign switch
        {
            "fallout-1" => "res://config/classic-retail-random-fo1-v1.json",
            "fallout-2" => "res://config/classic-retail-random-fo2-1.02-v1.json",
            _ => throw new NotSupportedException("No classic campaign random policy for " + campaign)
        };
        using var contract = System.Text.Json.JsonDocument.Parse(Godot.FileAccess.GetFileAsString(policy));
        _initializationContract = ClassicRetailRandomContract.Parse(contract.RootElement);
        _initializationContract.RequireCampaign(campaign);
        if (campaign == "fallout-2")
        {
            using var skill = System.Text.Json.JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://config/classic-skill-fo2-1.02-v1.json"));
            _combatContracts = new(ClassicSkillContract.Parse(skill.RootElement));
            _combatContracts.Validate();
        }
        _savePath = ClassicPlayerSession.SavePathFor(savePath);
        _appearanceRoot = appearanceRoot;
        _worldAssets = string.IsNullOrWhiteSpace(appearanceRoot) && string.IsNullOrWhiteSpace(fallout3WorldRoot)
            ? null : new ClassicOwnedWorldAssets(appearanceRoot, fallout3WorldRoot);
        _authoredScenery = new ClassicAuthoredScenery();
        Flight = Presentation.FreeFlight.Attach(this, () => PlayerController is not null && !_menuOpen && !GetTree().Paused);
        _maps = _source.Maps;
        if (_maps.Count == 0) throw new InvalidDataException("The owned installation contains no maps.");
        var ui = new CanvasLayer();
        AddChild(ui);
        var panel = new PanelContainer { Position = new(20, 155) };
        _panel = panel;
        ui.AddChild(panel);
        var column = new VBoxContainer();
        panel.AddChild(column);
        var row = new HBoxContainer();
        _inspection = row;
        column.AddChild(row);
        _map = new OptionButton { Name = "OwnedMapChoice", CustomMinimumSize = new(230, 34) };
        foreach (var map in _maps) _map.AddItem(_source.DisplayName(map));
        row.AddChild(_map);
        _elevation = new OptionButton { Name = "OwnedElevationChoice" };
        row.AddChild(_elevation);
        var frame = new Button { Text = "View whole level", TooltipText = "Frame this map floor and its scenery." };
        row.AddChild(frame);
        frame.Pressed += () => _world?.FrameLevel();
        var character = _studio = new Button
        {
            Text = "Reflectron 2.0",
            Name = "ClassicCharacterStudio",
            Disabled = string.IsNullOrWhiteSpace(appearanceRoot),
            TooltipText = string.IsNullOrWhiteSpace(appearanceRoot) ? "Register the owned New Vegas installation to use its live character renderer." : "Create and save a custom character appearance."
        };
        row.AddChild(character);
        var choose = _choose = new Button { Name = "ClassicCharacterSelection", Text = "Choose character" };
        row.AddChild(choose);
        choose.Pressed += () =>
        {
            var picker = new ClassicCharacterPicker();
            AddChild(picker);
            picker.Selected += choice =>
            {
                _choice = choice;
                RefreshActions();
            };
            try { picker.Configure(_campaign, source.ProfileId, path => _source.Read(path, out _), savePath, appearanceRoot); }
            catch (Exception error)
            {
                RemoveChild(picker);
                picker.Free();
                _error.Text = error.Message;
                _error.Visible = true;
            }
        };
        character.Pressed += () =>
        {
            var studio = new ClassicCharacterStudio();
            AddChild(studio);
            try { studio.Configure(_campaign, source.ProfileId, appearanceRoot!, savePath); }
            catch (Exception error)
            {
                RemoveChild(studio);
                studio.Free();
                _error.Text = error.Message;
                _error.Visible = true;
            }
        };
        var surroundings = new ClassicSurroundings { Name = "Surroundings" };
        surroundings.Configure(_source, () => PlayerController is { Player: var player } controller
            ? new(player.MapPath, player.WorldPosition is not null, controller.CountryDriving) : null, () => PlayerController?.Player.Sounds);
        AddChild(surroundings);
        _error = new Label
        {
            Modulate = new Color("ffb58e"),
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            CustomMinimumSize = new(430, 0),
            Visible = false
        };
        column.AddChild(_error);
        var actions = new HBoxContainer();
        column.AddChild(actions);
        _resume = new Button { Text = "Resume", Visible = false };
        actions.AddChild(_resume);
        _save = new Button { Text = "Save", Visible = false };
        actions.AddChild(_save);
        _resume.Pressed += () => SetMenuOpen(false);
        _save.Pressed += () => PlayerController?.Save();
        _start = new Button { Name = "ClassicEnterWorld", Text = "Enter cave" };
        actions.AddChild(_start);
        _continue = new Button { Name = "ClassicContinue", Text = "Continue" };
        actions.AddChild(_continue);
        _intro = new Button { Name = "ClassicIntro", Text = "Intro", TooltipText = "The films the game opens with." };
        actions.AddChild(_intro);
        _intro.Pressed += () => Show(ClassicFilms.Opening(_campaign), () => { });
        _credits = new Button { Name = "ClassicCreditsButton", Text = "Credits", TooltipText = "The people who made the game." };
        actions.AddChild(_credits);
        _credits.Pressed += () => ClassicCreditsScreen.Show(this, _source, TimeSpan.Zero, () => { });
        _browse = new Button { Name = "ClassicReturnToBrowser", Text = "Save and return to map browser", Visible = false };
        actions.AddChild(_browse);
        var land = new CheckButton { Name = "ClassicConnectedLand", Text = "Connected land", ButtonPressed = OpenCountry, TooltipText = "On: towns lie in one land you walk or drive across, and M still opens the travel map.\nOff: leaving a town opens the travel map. Counts from the next place you enter." };
        actions.AddChild(land);
        land.Toggled += on => Try(() => { _settings.SetConnectedLand(on); });
        var films = new CheckButton { Name = "ClassicStagedFilms", Text = "Films in 3D", ButtonPressed = _settings.StagedFilms, TooltipText = "On: a film that was redone in 3D plays that way, and every other one as the original.\nOff: the original films." };
        actions.AddChild(films);
        films.Toggled += on => Try(() => _settings.SetStagedFilms(on));
        _start.Pressed += () => Try(() =>
        {
            if (File.Exists(_savePath)) throw new InvalidOperationException("A game already occupies this save slot. Use Continue.");
            if (_choice is null) throw new InvalidOperationException("Choose and save a character first.");
            Show([ClassicFilms.NewGame(_campaign)], () => Try(() =>
            {
                Enter(ClassicPlayerSession.Begin(_source, _choice, _initializationContract, combatContracts: _combatContracts));
                PlayerController!.Player.Save(_savePath);
            }));
        });
        _continue.Pressed += () => Try(() => Enter(ClassicPlayerSession.Restore(_source, _savePath, _initializationContract, combatContracts: _combatContracts)));
        _browse.Pressed += () => Try(() =>
        {
            // Whoever died goes on from the last save, which stays as it is.
            if (!PlayerController!.Player.Dead) PlayerController.Player.Save(_savePath);
            _world!.RemoveChild(PlayerController);
            PlayerController.Free();
            PlayerController = null;
            if (_sounds is not null)
            {
                RemoveChild(_sounds);
                _sounds.Free();
                _sounds = null;
            }
            Select(_selectedMap, _elevation.GetSelectedId());
            SetMenuOpen(_xr is not null);
        });
        _map.ItemSelected += index => Select(_maps[(int)index]);
        _elevation.ItemSelected += index => Select(_selectedMap, _elevation.GetItemId((int)index));
        Select(_source.StartingMap);
        if (File.Exists(savePath + ".character.json"))
            Try(() => _choice = ClassicCharacterDraft.Read(savePath + ".character.json", _campaign, source.ProfileId,
                ClassicPremadeReader.Load(_campaign, path => _source.Read(path, out _))));
        SetMenuOpen(_xr is not null);
        if (DisplayServer.GetName() != "headless" && File.Exists(_savePath))
            Try(() => Enter(ClassicPlayerSession.Restore(_source, _savePath, _initializationContract, combatContracts: _combatContracts)));
        else if (!File.Exists(_savePath)) Show(ClassicFilms.Opening(_campaign), () => { });
    }

    /// <summary>Off for tools that press buttons and cannot sit through a film.</summary>
    internal bool ShowsFilms { get; init; } = DisplayServer.GetName() != "headless";
    private void Show(IReadOnlyList<string> films, Action then) =>
        ClassicFilmScreen.Show(this, _source, ShowsFilms ? films : [],
            _settings.StagedFilms && _worldAssets is { } assets ? new(_source, assets, new ClassicArtCache(path => _source.Read(path, out _)), Country, PlayerController?.Player.Choice) : null, then);

    private void RefreshActions()
    {
        if (_start is null) return;
        var active = PlayerController is not null;
        _inspection.Visible = !active;
        _start.Visible = !active;
        _continue.Visible = !active;
        _intro.Visible = !active;
        _credits.Visible = !active;
        _panel.Visible = (_xr is null && !active) || _menuOpen || _error.Visible;
        _resume.Visible = active;
        var dead = PlayerController?.Player.Dead == true;
        _save.Visible = active && !dead;
        _start.Disabled = active || _choice is null || File.Exists(_savePath);
        _start.Text = _choice is null ? "Choose character to begin" : $"Begin · {_choice.Character.Name}";
        _continue.Disabled = active || !File.Exists(_savePath);
        _browse.Visible = active;
        _browse.Text = dead ? "Return to map browser" : "Save and return to map browser";
        _choose.Disabled = active;
        _studio.Disabled = active || string.IsNullOrWhiteSpace(_appearanceRoot);
        _map.Disabled = active;
        _elevation.Disabled = active;
    }

    private ClassicCountry? _country;
    private bool _countryFailed;
    /// <summary>The land between the towns is there to be walked. Turned off, the world map is the only way from one to another.</summary>
    private readonly RuntimeSettingsState _settings = RuntimeSettingsState.Load();
    private bool OpenCountry => _settings.ConnectedLand;

    // The whole land is raised once, when somebody first stands under the open sky.
    private ClassicCountry? Country()
    {
        if (!OpenCountry || _countryFailed || _worldAssets is null || DisplayServer.GetName() == "headless" || !_worldAssets.HasLandscape) return null;
        if (_country is not null) return _country;
        var country = new ClassicCountry();
        AddChild(country);
        var clock = System.Diagnostics.Stopwatch.StartNew();
        try { country.Configure(_source, new ClassicArtCache(path => _source.Read(path, out _)), _worldAssets); }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            RemoveChild(country);
            country.Free();
            _countryFailed = true;
            GD.PushWarning("The open country could not be raised: " + error.Message);
            return null;
        }
        GD.Print($"OPENNV_CLASSIC_COUNTRY campaign={_campaign} places={country.Map.Places.Length} roads={country.Map.Roads.Count} built={clock.ElapsedMilliseconds}ms");
        return _country = country;
    }

    // The country lies around whatever map the player is on now.
    private void Surround(ClassicPlayerController controller)
    {
        controller.CountryWanted = Country;
        controller.Approach = ToTown;
        controller.TownReached += (town, tile, facing) => Callable.From(() => Try(() =>
        {
            var player = controller.Player;
            player.Reach(town.Way);
            Transition(new(town.World.GetMeta("source_map").AsString(), town.World.GetMeta("source_elevation").AsInt32(), tile, Facing(facing)), town.World);
            PlayerController?.Look(facing);
        })).CallDeferred();
        var world = _world!;
        if (!world.Outdoors)
        {
            if (_country is not null)
            {
                _country.Visible = false;
                _country.ProcessMode = ProcessModeEnum.Disabled;
            }
            return;
        }
        if (Country() is not { } country || controller.Player.WorldPosition is not { } at)
        {
            if (_country is { } unwanted)
            {
                unwanted.Visible = false;
                unwanted.ProcessMode = ProcessModeEnum.Disabled;
            }
            return;
        }
        world.JoinCountry(country, country.PlaceAt(at), new(at.X, at.Y));
    }
    private static int Facing(Vector3 facing) => Enumerable.Range(0, 6).MaxBy(way => (Fo1HexMath.Center(Fo1HexMath.TileInDirection(20100, way)) - Fo1HexMath.Center(20100)).Dot(facing));

    private sealed record Rising(ClassicCountryPlace Place, ClassicTravelStop Way, ClassicMapExit Exit, Task<ClassicWorldPreview?> Work, CancellationTokenSource Over);
    private Rising? _rising;
    private readonly List<Task> _left = [];
    private void Abandon()
    {
        _left.RemoveAll(work => work.IsCompleted);
        if (_rising is not { } half) return;
        _rising = null;
        half.Over.Cancel();
        // A town that was whole before anybody heard of it still has to go.
        _left.Add(half.Work.ContinueWith(work =>
        {
            if (work.Status == TaskStatus.RanToCompletion) work.Result?.Discard(); else _ = work.Exception;
            half.Over.Dispose();
        }, TaskScheduler.Default));
    }
    // The other thread waits for the renderer now and then, which only this one can serve.
    private static void Await(Task work)
    {
        while (!work.IsCompleted) RenderingServer.ForceSync();
    }

    // Towns within sight stand on the horizon. Each is a whole map, and becomes the town ahead when the player comes to it.
    private const float Sight = 1000;
    private const int MostTowns = 3;
    private sealed record Town(ClassicCountryPlace Place, ClassicTravelStop Way, ClassicMapExit Exit, ClassicWorldPreview World);
    private readonly Dictionary<ClassicCountryPlace, Town> _towns = [];
    private readonly HashSet<ClassicCountryPlace> _unfit = [];
    // Towns that go as soon as their simple form stands in front of them again.
    private readonly HashSet<ClassicCountryPlace> _going = [];
    private ClassicCountryPlace? _nearest;
    private void Drop(ClassicCountryPlace place)
    {
        if (_towns.Remove(place, out var town))
        {
            RemoveChild(town.World);
            town.World.Free();
        }
    }

    private bool Raise(ClassicCountryPlace place)
    {
        if (PlayerController!.Player.WayInto(place) is not { } way) return false;
        var exit = way.Resolve(_source);
        var over = new CancellationTokenSource();
        var tracked = ClassicWorldPreview.Tracked(this);
        var (source, assets) = (_source, _worldAssets);
        _rising = new(place, way, exit, Task.Factory.StartNew(() => ClassicWorldPreview.BuildAside(tracked, source, exit.MapPath, exit.Elevation, assets, over.Token), over.Token, TaskCreationOptions.LongRunning, TaskScheduler.Default), over);
        return true;
    }

    // Takes a finished town from the other thread and sets it up where it lies.
    private void Collect()
    {
        if (_rising is not { Work.IsCompleted: true } done) return;
        var clock = System.Diagnostics.Stopwatch.StartNew();
        _rising = null;
        done.Over.Dispose();
        try
        {
            var world = done.Work.GetAwaiter().GetResult() ?? throw new InvalidOperationException("The town was given up.");
            if (!world.Outdoors)
            {
                world.Discard();
                throw new NotSupportedException("The town has no open ground.");
            }
            world.Distant();
            if (world.Yard is { } yard) _country!.Growth.Yard(done.Place, yard);
            AddChild(world);
            world.Camera.GridDisplay = _gridDisplay;
            _towns[done.Place] = new(done.Place, done.Way, done.Exit, world);
            SetTowns();
            GD.Print($"OPENNV_CLASSIC_COUNTRY_TOWN place={done.Place.Name} map={done.Exit.MapPath} longest={clock.ElapsedMilliseconds}ms");
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            _unfit.Add(done.Place);
            GD.PushWarning($"{done.Place.Name}: {error.Message}");
        }
    }

    private void SetTowns()
    {
        foreach (var (place, town) in _towns)
        {
            var ground = ClassicCountryMap.Ground(place.At);
            var stands = _country!.Position + new Vector3(ground.X, place.Level + .03f, ground.Y) - ClassicCountry.Middle;
            // Setting it anew, even to the same, would tell every one of its thousands of parts.
            if (!town.World.Position.IsEqualApprox(stands)) town.World.Position = stands;
            town.World.Wear(_country, _country.Position);
            town.World.ProcessMode = place == _nearest ? ProcessModeEnum.Inherit : ProcessModeEnum.Disabled;
            town.World.Visible = _country.Visible && !(PlayerController!.Behind == place && _world!.StillStanding);
        }
    }

    // What of the country can be seen from here, nearest first.
    private bool _flew;
    internal Presentation.FreeFlight Flight { get; private set; } = null!;
    private void Horizon()
    {
        if (_country is not { } country || PlayerController is not { } controller) return;
        _world!.Wear(country, country.Position);
        Collect();
        SetTowns();
        if (!country.Visible) return;
        var eye = Presentation.FreeFlight.Eye?.Origin;
        if (eye is { } flying) country.Look(flying); else if (_flew) country.Look(controller.PlayerPlace);
        _flew = eye is not null;
        var at = country.MapPoint(eye ?? _world!.Camera.GlobalPosition);
        float Far(ClassicCountryPlace place) => ClassicCountryMap.Outside(place, at);
        // The map the player is on, or beside, is there already.
        var own = controller.Afield ? controller.Here : country.PlaceAt(controller.Player.WorldPosition);
        if (own is not null) Drop(own);
        if (controller.Behind is { } left && _towns.ContainsKey(left)) controller.Vanish();
        bool Whole(ClassicCountryPlace place) => place == own || place == controller.Ahead?.Place && controller.Ahead.World.Visible || place == controller.Behind && _world!.StillStanding || _towns.TryGetValue(place, out var there) && there.World.Visible && !_going.Contains(place);
        country.FarTowns.Advance((float)GetProcessDeltaTime(), Whole);
        foreach (var place in _going.Where(country.FarTowns.Covers).ToArray())
        {
            _going.Remove(place);
            Drop(place);
        }
        var wanted = country.Map.Places.Where(place => !place.Under && !place.AtSea && place != own && place != controller.Ahead?.Place && !_unfit.Contains(place) && Far(place) < Sight).OrderBy(Far).Take(MostTowns).ToArray();
        _nearest = wanted.FirstOrDefault(place => Far(place) < 150);
        foreach (var place in _towns.Keys.Where(place => !wanted.Contains(place) && Far(place) > Sight * 1.15f).ToArray()) _going.Add(place);
        _going.ExceptWith(wanted);
        if (_rising is null && wanted.FirstOrDefault(place => !_towns.ContainsKey(place)) is { } next)
        {
            if (_towns.Count >= MostTowns)
            {
                _going.Add(_towns.Keys.MaxBy(Far)!);
                return;
            }
            try
            {
                if (!Raise(next)) _unfit.Add(next);
            }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
            {
                _unfit.Add(next);
                GD.PushWarning($"{next.Name}: {error.Message}");
            }
        }
    }

    // The land moves so that the town stands where it will be entered.
    private (bool Over, ClassicTownAhead? Town) ToTown(ClassicCountryPlace place, bool now)
    {
        var controller = PlayerController!;
        var country = _country!;
        try
        {
            Collect();
            if (_unfit.Contains(place)) return (true, null);
            if (!_towns.ContainsKey(place))
            {
                if (_rising?.Place != place)
                {
                    if (_rising is not null && !now) return (false, null);
                    Abandon();
                    if (!Raise(place)) return (true, null);
                }
                if (!now) return (false, null);
                Await(_rising!.Work);
                Collect();
                if (!_towns.ContainsKey(place)) return (true, null);
            }
            _towns.Remove(place, out var town);
            var next = town!.World;
            next.Position = Vector3.Zero;
            next.ProcessMode = ProcessModeEnum.Inherit;
            if (controller.Ahead is { } old) _towns[old.Place] = new(old.Place, old.Way, old.Way.Resolve(_source), old.World);
            var before = country.Position;
            next.JoinCountry(country, place, place.At);
            controller.Moved(country.Position - before);
            next.Visible = true;
            SetTowns();
            return (true, new(place, town.Way, next, ClassicPlayerController.Inside(_source.Load(town.Exit.MapPath), town.Exit.Elevation, town.Exit.Tile, next.Navigation.Walkable)));
        }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
        {
            Abandon();
            GD.PushWarning($"{place.Name}: {error.Message}");
            controller.Hud.Message(error.Message);
            return (true, null);
        }
    }

    private void Enter(ClassicPlayerSession player)
    {
        if (PlayerController is not null) throw new InvalidOperationException("A classic player is already active.");
        // The source preview already owns this exact static world in the
        // common Begin path. Building a duplicate before retiring it doubles
        // donor mesh/uniform allocations and needlessly discards the view.
        if (_world is null || _selectedMap != player.MapPath ||
            _world.GetMeta("source_elevation").AsInt32() != player.Elevation ||
            _world.SourceSha256 != player.Level.Sha256)
            Select(player.MapPath, player.Elevation);
        if (_selectedMap != player.MapPath || _world!.GetMeta("source_elevation").AsInt32() != player.Elevation)
            throw new InvalidOperationException("Player map or elevation could not be presented.");
        var controller = new ClassicPlayerController();
        _world!.AddChild(controller);
        try { controller.Configure(_source, _world, player, _savePath, _appearanceRoot, _firstPerson, trackedView: _xr is not null); }
        catch
        {
            _world.RemoveChild(controller);
            controller.Free();
            throw;
        }
        PlayerController = controller;
        BindSounds(player.Sounds);
        SetMenuOpen(false);
        if (_xr is not null) controller.SetTrackedBoard(_xr.BoardActive ? _xr.Camera : null);
        controller.ExitRequested += exit => Callable.From(() => Try(() => Transition(exit))).CallDeferred();
        controller.MenuRequested += () => SetMenuOpen(true);
        controller.FilmsRequested += films => Show(films, () => { });
        var afield = player.Afield;
        Surround(controller);
        if (afield && player.WorldPosition is { } left && Country() is { } land) controller.Resume(land, new(left.X, left.Y));
        GD.Print($"OPENNV_CLASSIC_PLAYER_ENTER name={player.Choice.Character.Name} map={player.MapPath} tile={player.Tile} " +
              $"rotation={player.Rotation} appearance={player.Choice.Appearance is not null} " +
              $"scripts={(player.Initialization is null ? "unbound" : "campaign-start-header")} combat={player.Combat.Phase} combatActive={player.Combat.Active?.ToString() ?? "unknown"}");
    }

    private void Try(Action action)
    {
        try
        {
            action();
            _error.Visible = false;
            RefreshActions();
        }
        catch (Exception error)
        {
            _error.Text = error.Message;
            _error.Visible = true;
            _panel.Visible = true;
            GD.PushError($"OPENNV_CLASSIC_PLAYER_UNBOUND {error}");
        }
    }

    private void SetMenuOpen(bool open)
    {
        _menuOpen = open;
        if (_world is not null) _world.ProcessMode = open ? ProcessModeEnum.Disabled : ProcessModeEnum.Inherit;
        if (_sounds is not null) _sounds.ProcessMode = open ? ProcessModeEnum.Disabled : ProcessModeEnum.Inherit;
        RefreshActions();
    }

    // Non-spatial voices belong to the session, not a replaceable map/controller.
    internal void BindSounds(ClassicScriptSounds owner)
    {
        if (_sounds is not null) throw new InvalidOperationException("A classic sound session is already active.");
        _sounds = new ClassicScriptSoundPlayback();
        _sounds.Configure(owner);
        AddChild(_sounds);
        _sounds.Failed += message =>
        {
            GD.PushError(message);
            _world?.ReportPresentationFailure(message);
            PlayerController?.Hud.Message(message);
        };
    }

    public override void _UnhandledInput(InputEvent input)
    {
        if (_menuOpen && input is InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.Escape })
        {
            SetMenuOpen(false);
            GetViewport().SetInputAsHandled();
        }
    }

    private void Transition(ClassicMapExit exit, ClassicWorldPreview? ready = null)
    {
        if (PlayerController is null) return;
        var player = PlayerController.Player;
        var afield = player.Afield;
        ready?.Rest(false);
        if (PlayerController.Ahead is { } ahead && ahead.World != ready)
        {
            RemoveChild(ahead.World);
            ahead.World.Free();
        }
        Abandon();
        var next = ready ?? ClassicWorldPreview.Build(this, _source, exit.MapPath, exit.Elevation,
            sharedAssets: _worldAssets, sharedAuthored: _authoredScenery);
        ClassicPlayerController? controller = null;
        var previous = new ClassicMapExit(player.MapPath, player.Elevation, player.Tile, player.Rotation);
        try
        {
            player.ChangeLevel(exit.MapPath, exit.Elevation, exit.Tile, exit.Rotation);
            if (player.Elevation != exit.Elevation)
            {
                var actual = ClassicWorldPreview.Build(this, _source, player.MapPath, player.Elevation,
                    sharedAssets: _worldAssets, sharedAuthored: _authoredScenery);
                RemoveChild(next);
                next.Free();
                next = actual;
            }
            next.Camera.GridDisplay = _gridDisplay;
            controller = new ClassicPlayerController();
            next.AddChild(controller);
            _firstPerson = _world?.Camera.FirstPerson ?? _firstPerson;
            controller.Configure(_source, next, player, _savePath, _appearanceRoot, _firstPerson, trackedView: _xr is not null);
            if (_xr is not null) controller.SetTrackedBoard(_xr.BoardActive ? _xr.Camera : null);
            controller.ExitRequested += destination => Callable.From(() => Try(() => Transition(destination))).CallDeferred();
            controller.MenuRequested += () => SetMenuOpen(true);
            controller.FilmsRequested += films => Show(films, () => { });
            player.Save(_savePath);
        }
        catch when (!afield)
        {
            if (controller is not null)
            {
                next.RemoveChild(controller);
                controller.Free();
            }
            player.ChangeLevel(previous.MapPath, previous.Elevation, previous.Tile, previous.Rotation);
            RemoveChild(next);
            next.Free();
            _world!.Camera.Current = true;
            throw;
        }
        RemoveChild(_world!);
        _world!.Free();
        _world = next;
        PlayerController = controller;
        BindChrome(next);
        Surround(controller);
        _selectedMap = player.MapPath;
        _map.Select(_maps.ToList().IndexOf(_selectedMap));
        _elevation.Clear();
        foreach (var level in player.Level.Map.Elevations.Keys.Order()) _elevation.AddItem(_source.ElevationName(player.MapPath, level), level);
        _elevation.Select(_elevation.GetItemIndex(player.Elevation));
        RefreshActions();
    }

    public override void _ExitTree()
    {
        if (_xr is not null && IsInstanceValid(_xr))
        {
            _xr.ClassicSubject = null;
            _xr.ClassicViewChanged = null;
            _xr.StackSelectionVisible = null;
            _xr.ClassicPose = null;
            _xr.ClassicPanel = null;
            _xr.Modal = null;
            _xr.MenuRequested = null;
            _xr.GameplayCanvasVisible = null;
            _xr.GridLocomotionActive = null;
            _xr.GridPoint = null;
            _xr.GridCommand = null;
        }
        Abandon();
        foreach (var work in _left) Await(work);
        _worldAssets?.Dispose();
        _authoredScenery?.Dispose();
        _source?.Dispose();
    }

    public override void _Process(double delta)
    {
        Horizon();
        if (_xr is null || _world is null) return;
        if (_xr.BoardActive && PlayerController is { } controller)
        {
            _xr.FollowBoard(controller.PlayerPlace);
            _xr.Camera.CullMask = _world.BoardMask;
            if (_xr.BoardPointing)
            {
                var aim = _xr.RightAim.GlobalTransform;
                _xr.DisplayBoardPointer(_world.Relief.Intersection(aim.Origin, -aim.Basis.Z));
            }
        }
        else
        {
            _xr.Position = PlayerController?.PlayerPlace ?? _xrEntry;
            _xr.Camera.CullMask = _world.EyeMask;
        }
        _xr.Camera.MakeCurrent();
        var movement = _xr.Movement;
        if (_xr.GridLocomotionActive?.Invoke() == true && PlayerController is { } active &&
            !active.Player.Moving && movement != Vector2.Zero)
        {
            var back = _xr.Camera.GlobalBasis.Z;
            if (back.X * back.X + back.Z * back.Z < 0.001f) return;
            try { active.WalkRelative(new(movement.X, 0, -movement.Y), Mathf.Atan2(back.X, back.Z)); }
            catch (InvalidOperationException error) { active.Hud.Message(error.Message); }
        }
    }

    private void BindChrome(ClassicWorldPreview world) =>
        world.PresentationChromeChanged += visible => _panel.Visible = visible && ((_xr is null && PlayerController is null) || _menuOpen || _error.Visible);

    internal void Select(string path, int? elevation = null)
    {
        // Build first, preserving the current view if an unsupported source layout is found.
        try
        {
            path = ClassicMapCatalog.Canonical(path);
            var map = _source.Load(path).Map;
            var next = ClassicWorldPreview.Build(this, _source, path, elevation,
                sharedAssets: _worldAssets, sharedAuthored: _authoredScenery);
            if (_world is not null)
            {
                RemoveChild(_world);
                _world.Free();
            }
            next.Camera.GridDisplay = _gridDisplay;
            _world = next;
            if (_xr is not null)
            {
                _xrEntry = next.Relief.Foot(Fo1HexMath.Center(map.EnteringTile));
                _xr.Position = _xrEntry;
                _xr.Camera.CullMask = next.EyeMask;
                _xr.Camera.MakeCurrent();
                GD.Print($"OPENNV_CLASSIC_XR_READY campaign={_campaign} map={path} sourceTile={map.EnteringTile} mode=world-preview");
            }
            BindChrome(next);
            _selectedMap = path;
            _map.Select(_maps.ToList().FindIndex(candidate => candidate.Replace('\\', '/').Equals(path.Replace('\\', '/'), StringComparison.OrdinalIgnoreCase)));
            _elevation.Clear();
            foreach (var level in map.Elevations.Keys.Order()) _elevation.AddItem(_source.ElevationName(path, level), level);
            _elevation.Select(_elevation.GetItemIndex(elevation ?? map.EnteringElevation));
            _error.Visible = false;
        }
        catch (Exception error)
        {
            _error.Text = $"{path}: {error.Message}";
            _error.Visible = true;
            GD.PushError($"OPENNV_FO1_WORLD_UNBOUND map={path} {error}");
            if (_world is null) throw;
        }
    }
}
