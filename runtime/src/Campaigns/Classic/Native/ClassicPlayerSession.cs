using System.Text.Json;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicPlayerSave(string Schema, string Campaign, string ProfileId, string MapPath, string MapSha256,
    int Elevation, ClassicCharacterDraft Choice, int Tile, int Rotation, int HitPoints, long CompletedSteps,
    ClassicItemOrigin[]? Inventory = null, ClassicInventoryState? Items = null, string? InitializationHash = null,
    ClassicDoorWorldSave? Doors = null, ClassicObjectAnimationSave? Animations = null,
    ClassicCombatEncounterSave? Combat = null, ClassicCampaignEventSave? CampaignEvents = null,
    ClassicRetailRandomLifecycleState? CampaignRandom = null, int Experience = 0, ClassicActorScriptsSave? ActorScripts = null,
    ClassicSpatialSave[]? Spatial = null, IReadOnlyDictionary<string, long>? LeftMaps = null, int[]? WorldPosition = null);

/// <summary>The classic player owns movement and persistence; cameras, meshes and HUDs consume it.</summary>
internal sealed class ClassicPlayerSession
{
    internal const string SaveSchema = "opennv-classic-player/v8";
    private const string AnimationSaveSchema = "opennv-classic-player/v7";
    private const string ExportSaveSchema = "opennv-classic-player/v6";
    private const string ClockSaveSchema = "opennv-classic-player/v5";
    private const string DoorSaveSchema = "opennv-classic-player/v4";
    private const string InitializationSaveSchema = "opennv-classic-player/v3";
    private const string ItemsSaveSchema = "opennv-classic-player/v2";
    private const string LegacySaveSchema = "opennv-classic-player/v1";
    internal static string SavePathFor(string requested)
    {
        if (!File.Exists(requested)) return requested;
        using var document = JsonDocument.Parse(File.ReadAllBytes(requested));
        if (document.RootElement.TryGetProperty("Schema", out var schema) && schema.GetString() is SaveSchema or AnimationSaveSchema or ExportSaveSchema or ClockSaveSchema or DoorSaveSchema or InitializationSaveSchema or ItemsSaveSchema or LegacySaveSchema) return requested;
        // The previous runtime's richer save cannot be converted by discarding
        // inventory, combat or scripts. Retain it and use an adjacent new slot.
        return requested + ".native-player.json";
    }
    private ClassicMapNavigation _navigation;
    private string _mapSha256;
    private readonly ClassicMapCatalog _catalog;
    private ClassicMapLevel _level;
    private readonly IReadOnlyList<ClassicPremade> _premades;
    private readonly Queue<int> _path = new();
    private int? _redirect;
    private byte[]? _sourceRecoveryBackup;
    internal ClassicCharacterDraft Choice { get; }

    // OpenNV sessions begin with the player. Joining and dismissal are
    // unsupported script mutations and must fail before changing the roster.
    // A matching PID among occupants alone does not make a companion.
    internal IReadOnlyDictionary<int, int> PartyMembersByPid { get; } =
        new Dictionary<int, int> { [0x01000000] = int.MaxValue };
    internal ClassicStartingStats Stats { get; }
    internal string MapPath { get; private set; }
    internal int Elevation { get; private set; }
    internal int Tile { get; private set; }
    internal int Rotation { get; private set; }
    internal int HitPoints { get; private set; }
    internal int Experience { get; private set; }
    internal long CompletedSteps { get; private set; }
    internal double StepFraction { get; private set; }
    internal bool Moving => _path.Count != 0;
    internal int NextTile => _path.TryPeek(out var next) ? next : Tile;
    internal IReadOnlyList<int> RemainingPath => _path.ToArray();
    internal IReadOnlySet<int> Walkable => _navigation.Walkable;
    internal string Status { get; private set; } = "Click a floor hex to walk.";
    internal event Action? Changed;
    internal event Action? Arrived;
    internal event Action? LevelChanged;
    internal ClassicMapCatalog Catalog => _catalog;
    internal ClassicMapResidents Residents { get; }
    internal void RefreshResidents()
    {
        _level = Actors.Project(Residents.Load(MapPath));
        RefreshPassages();
    }
    internal ClassicMapLevel Level => _level;
    // A map stays on its first run for the whole visit. Leaving ends it, not
    // the first script event or a change of floor.
    private readonly Dictionary<string, long> _leftMaps = new(StringComparer.Ordinal);
    internal int? DaysSinceVisited => !_leftMaps.TryGetValue(MapPath, out var left) ? -1 :
        Doors.TimerContract is { } clock && Doors.CurrentGameTime is { } now ? (int)((now - left) / (clock.TicksPerSecond * 86400L)) : null;
    private (string Map, bool Unused) _authoredState;
    internal bool FirstVisit
    {
        get
        {
            if (_authoredState.Map != MapPath) _authoredState = (MapPath,
                (System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(_catalog.Read(MapPath, out _).AsSpan(40)) & 1) == 0);
            return _authoredState.Unused && !_leftMaps.ContainsKey(MapPath);
        }
    }
    // Overland coordinates outlive the map that was entered from them.
    private (int X, int Y)? _worldPosition;
    private ClassicTravelStop? _chosenStop;
    internal (int X, int Y)? WorldPosition => _worldPosition ??= _catalog.Destinations
        .Where(stop => stop.X is not null).OrderByDescending(stop => stop.MapPath == _catalog.StartingMap)
        .Select(stop => ((int, int)?)(stop.X!.Value, stop.Y!.Value)).FirstOrDefault();
    internal ClassicInventory Inventory { get; }
    internal ClassicDoorWorld Doors { get; }
    internal ClassicSpatialTriggers Spatial { get; }
    internal ClassicActorScripts Actors { get; }
    internal ClassicActorMotion ActorMotion { get; }
    internal ClassicObjectAnimation Animations { get; }
    internal ClassicCombatEncounter Combat { get; }
    internal ClassicCampaignEvents CampaignEvents { get; }
    internal ClassicRetailRandomContract? RandomContract { get; }
    internal ClassicCombatContracts? CombatContracts { get; }
    internal ClassicRetailRandomLifecycleState? CampaignRandom { get; private set; }
    internal bool HasCampaignClock { get; }

    internal void ValidateRandomCommit(ClassicRetailRandomLifecycleState? next)
    {
        if (CampaignRandom is null)
        {
            if (next is not null) throw new InvalidDataException("A script cannot manufacture campaign RNG state.");
            return;
        }
        if (RandomContract is null || next is null) throw new InvalidDataException("Campaign RNG owner disappeared.");
        next.Validate(RandomContract);
        if (!next.Exact || next.SeedState != CampaignRandom.SeedState || next.Events.Count < CampaignRandom.Events.Count ||
            !next.Events.Take(CampaignRandom.Events.Count).SequenceEqual(CampaignRandom.Events))
            throw new InvalidDataException("Campaign RNG transaction does not extend its shared source prefix.");
    }

    internal void CommitRandom(ClassicRetailRandomLifecycleState? next)
    {
        ValidateRandomCommit(next); CampaignRandom = next;
    }
    // Explicit supplied context is retained for other owners; native sessions
    // use their actual encounter lifecycle, including unknown/refused states.
    internal Func<bool?>? CombatActive { get; }

    internal ClassicScriptSounds Sounds { get; }
    internal ClassicCampaignInitialization? Initialization { get; private set; }
    internal int ArmorClass => Stats.ArmorClass + (Inventory.Worn?.Definition.Armor?.ArmorClass ?? 0);

    internal ClassicPlayerSession(IFalloutClassicOwnedSource source, string mapPath, ClassicCharacterDraft choice,
        int? elevation = null, int? tile = null, int? rotation = null, ClassicDoorWorldSave? savedDoors = null,
        ClassicCampaignInitialization? initialization = null, ClassicObjectAnimationSave? savedAnimations = null,
        Func<bool?>? combatActive = null, ClassicAttackModeCatalog? combatModes = null,
        bool freshCampaign = false, ClassicCombatEncounterSave? savedCombat = null,
        ClassicCampaignEventSave? savedCampaignEvents = null, ClassicRetailRandomContract? randomContract = null,
        ClassicRetailRandomLifecycleState? savedRandom = null, ClassicCombatContracts? combatContracts = null, ClassicActorScriptsSave? savedActors = null)
    {
        _catalog = source as ClassicMapCatalog ?? new ClassicMapCatalog(source, choice.Campaign);
        Sounds = new(choice.Campaign, path => _catalog.Read(path, out _), () => _catalog.SoundSettings);
        _premades = ClassicPremadeReader.Load(_catalog.Campaign, path => _catalog.Read(path, out _));
        choice.Validate(_catalog.Campaign, source.ProfileId, _premades);
        // Freeze all arrays in the accepted character; an open editor cannot
        // mutate the identity of a game which has already started.
        Choice = JsonSerializer.Deserialize<ClassicCharacterDraft>(JsonSerializer.Serialize(choice))!;
        Stats = ClassicStartingStats.From(Choice.Character); HitPoints = Stats.HitPoints;
        Initialization = initialization;
        RandomContract = randomContract;
        CombatContracts = combatContracts;
        HasCampaignClock = choice.Campaign == "fallout-1" || freshCampaign || savedDoors?.Clock?.Timers.CurrentTick >= 302400;
        if (randomContract is not null)
        {
            randomContract.RequireCampaign(choice.Campaign);
            if (freshCampaign) CampaignRandom = initialization?.ScriptState?.RandomState;
            else if (savedRandom is not null || (choice.Campaign == "fallout-1" && initialization is not null))
            {
                savedRandom?.Validate(randomContract);
                // Retail load resets the stream. A prepared action retains its
                // resolved roll/result; it must never reroll after restoration.
                CampaignRandom = ClassicRetailRandomLifecycle.ResetForLoad(
                    ClassicRetailRandomLifecycle.InitializeFromExactBuildClock(randomContract), randomContract);
            }
        }
        Residents = new ClassicMapResidents(_catalog);
        Residents.Restore(savedActors?.Created ?? []);
        _level = Residents.Load(mapPath); MapPath = _level.Path; _mapSha256 = _level.Sha256;
        var map = _level.Map;
        Elevation = elevation ?? map.EnteringElevation; Tile = tile ?? map.EnteringTile; Rotation = rotation ?? map.EnteringRotation;
        _navigation = new(map, _level.Objects, Elevation);
        ActorMotion = new ClassicActorMotion(this);
        Combat = new ClassicCombatEncounter(this, combatModes, freshCampaign, null, combatContracts);
        CombatActive = combatActive ?? (() => Combat.Active);
        Inventory = new ClassicInventory(this);
        Doors = new ClassicDoorWorld(this);
        if (savedDoors is null) Doors.Enter(); else Doors.Restore(savedDoors);
        Actors = new ClassicActorScripts(this);
        if (savedActors is null) Actors.Enter(); else { Actors.Restore(savedActors); RefreshResidents(); }
        if (savedCombat is not null) Combat.Restore(savedCombat);
        Animations = new ClassicObjectAnimation(this);
        if (savedAnimations is null) Animations.Enter(); else Animations.Restore(savedAnimations);
        Spatial = new(this);
        CampaignEvents = new ClassicCampaignEvents(this);
        if (savedCampaignEvents is not null) CampaignEvents.Restore(savedCampaignEvents);
        Combat.CommittedExit += CampaignEvents.CommittedCombatExit;
        Combat.WorldChanged += RefreshNavigation;
        ActorMotion.Changed += RefreshNavigation;
        Doors.PassageChanged += RefreshPassages; RefreshPassages();
        if (Tile is < 0 or >= ClassicHexGrid.Count) throw new InvalidDataException("Source MAP entry is outside its map.");
    }

    internal Action PrepareMapStart(ClassicIntMapStartOverride arrival)
    {
        if (arrival.TileX is < 0 or >= ClassicHexGrid.Width || arrival.TileY is < 0 or >= ClassicHexGrid.Width ||
            arrival.Rotation is < 0 or >= 6 || !_level.Map.Elevations.ContainsKey(arrival.Elevation))
            throw new InvalidDataException("Invalid start override from the destination map.");
        var destination = checked(arrival.TileY * ClassicHexGrid.Width + arrival.TileX);
        var grid = new ClassicMapNavigation(_level.Map, _level.Objects, arrival.Elevation,
            row => Combat.Dead(row.Serial) ? false : Doors.Blocks(row), row => ActorMotion.Tile(MapPath, row));
        return () =>
        {
            Elevation = arrival.Elevation;
            Tile = destination;
            Rotation = arrival.Rotation;
            _navigation = grid;
        };
    }

    internal Action PrepareRelocation(ClassicIntWorldObject target)
    {
        if (target.Elevation != Elevation)
            throw new NotSupportedException("A script moves the player to another floor without its level transition owner.");
        var place = PrepareMapStart(new(target.Tile % ClassicHexGrid.Width, target.Tile / ClassicHexGrid.Width, target.Elevation, Rotation));
        return () =>
        {
            _path.Clear(); _redirect = null; StepFraction = 0;
            place();
            RefreshNavigation();
        };
    }

    internal bool CanPlaceActor(int handle, int tile, int elevation) => _level.Map.Elevations.ContainsKey(elevation) &&
        !(elevation == Elevation && tile == Tile) &&
        new ClassicMapNavigation(_level.Map, _level.Objects, elevation, row => row.Serial == handle - 1 || Combat.Dead(row.Serial) ? false : Doors.Blocks(row),
            row => ActorMotion.Tile(MapPath, row)).Walkable.Contains(tile);

    private void RefreshPassages()
    {
        ActorMotion.InvalidatePassages();
        RefreshNavigation();
    }

    private void RefreshNavigation()
    {
        _navigation = ActorMotion.PlayerNavigation();
        if (Moving && StepFraction == 0 && !Walkable.Contains(NextTile))
        { _path.Clear(); _redirect = null; Status = "The passage is blocked."; }
        Changed?.Invoke();
    }

    internal static ClassicPlayerSession Begin(ClassicMapCatalog catalog, ClassicCharacterDraft choice, ClassicRetailRandomContract? initializationContract = null, Func<bool?>? combatActive = null, ClassicAttackModeCatalog? combatModes = null, ClassicCombatContracts? combatContracts = null)
    {
        var initialization = initializationContract is null && catalog.Campaign != "fallout-1"
            ? null : ClassicCampaignInitialization.Execute(catalog, choice, initializationContract);
        var arrival = initialization?.Arrival;
        var player = new ClassicPlayerSession(catalog, catalog.StartingMap, choice, arrival?.Elevation,
            arrival is null ? null : checked(arrival.TileY * 200 + arrival.TileX), arrival?.Rotation, initialization: initialization, combatActive: combatActive, combatModes: combatModes, freshCampaign: true, randomContract: initializationContract, combatContracts: combatContracts);
        if (initialization is not null) player.Inventory.InitializeCreatedItems(initialization.Items);
        return player;
    }

    // The renderer builds the destination before calling this commit. Failure
    // leaves the active map, player and save intact.
    internal void ChangeLevel(string mapPath, int elevation, int tile, int rotation)
    {
        if (Moving) throw new InvalidOperationException("A map transition must occur at a completed hex.");
        Combat.RequireExploration();
        var previousMap = MapPath; var previousElevation = Elevation;
        var next = Actors.Project(Residents.Load(mapPath));
        if (!next.Map.Elevations.ContainsKey(elevation) || rotation is < 0 or >= 6)
            throw new InvalidDataException("Source exit destination elevation or rotation is invalid.");
        var navigation = new ClassicMapNavigation(next.Map, next.Objects, elevation, row => Combat.Dead(next.Path, row.Serial) ? false : Doors.BlocksAt(next.Path, row),
            row => ActorMotion.Tile(next.Path, row));
        // Authored arrivals can share a hex with scenery or a resident. The map
        // script or the player's next step leaves it, exactly as after a door.
        if (tile is < 0 or >= ClassicHexGrid.Count) throw new InvalidDataException("Source exit arrival is outside its map.");
        Animations.Leave(next.Path);
        if (next.Path != MapPath) _leftMaps[MapPath] = Doors.CurrentGameTime ?? 0;
        if (_chosenStop is { X: { } worldX, Y: { } worldY } stop && stop.MapPath == next.Path) _worldPosition = (worldX, worldY);
        _chosenStop = null;
        Doors.Leave(next.Path);
        _level = next; _navigation = navigation; _mapSha256 = next.Sha256;
        MapPath = next.Path; Elevation = elevation; Tile = tile; Rotation = rotation; StepFraction = 0; _redirect = null;
        ActorMotion.InvalidatePassages();
        Doors.Enter(previousMap != MapPath ? CampaignEvents.EnteredMap : null);
        if (previousMap != MapPath)
        {
            Actors.Enter();
            Animations.Enter();
        }
        RefreshNavigation();
        CampaignEvents.CommittedElevation(previousMap, previousElevation);
        Status = "Click a floor hex to walk."; Changed?.Invoke(); LevelChanged?.Invoke();
    }

    internal ClassicMapExit? ExitAtPlayer(out bool worldMap)
    {
        worldMap = false;
        var exits = _level.Objects.TopLevelObjects.Where(row => row.Elevation == Elevation && row.Tile == Tile &&
            Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) && (row.Flags & 1) == 0).ToArray();
        if (exits.Length == 0) return null;
        var destinations = exits.Select(row => row.InstanceValues.ToArray()).ToArray();
        if (destinations.Any(values => values.Length != 4) || destinations.Skip(1).Any(values => !values.SequenceEqual(destinations[0])))
            throw new InvalidDataException("Source exit grids disagree on this hex.");
        var target = destinations[0];
        worldMap = target[0] == ClassicMapCatalog.WorldExitIndex;
        return worldMap ? null : new(_catalog.ResolveMap(target[0]), target[2], target[1], target[3]);
    }

    internal ClassicTravelStop[] WorldDestinations()
    {
        Combat.RequireExploration();
        ExitAtPlayer(out var gateway);
        if (!gateway || Moving || Doors.Conversation is not null || HitPoints <= 0)
            throw new InvalidOperationException("Travel requires a completed step on a world exit.");
        return _catalog.Destinations.Where(stop => stop.MapPath != MapPath).ToArray();
    }

    internal ClassicMapExit ChooseDestination(ClassicTravelStop stop)
    {
        if (!WorldDestinations().Contains(stop))
            throw new InvalidDataException("That world entrance is unavailable.");
        _chosenStop = stop;
        return stop.Resolve(_catalog);
    }

    internal bool RequestMove(int destination)
    {
        if (Doors.Conversation is not null) return false;
        try { Combat.RequireExploration(); }
        catch (NotSupportedException error) { Status = error.Message; Changed?.Invoke(); return false; }
        var from = Moving && StepFraction > 0 ? NextTile : Tile;
        if (destination != from && ClassicHexGrid.Path(from, destination, Walkable).Length == 0)
        { Status = "That hex cannot be reached."; Changed?.Invoke(); return false; }
        if (Moving && StepFraction > 0) _redirect = destination;
        else Plan(destination);
        Changed?.Invoke(); return true;
    }

    internal void Stop()
    {
        if (Moving && StepFraction > 0) _redirect = NextTile;
        else { _path.Clear(); _redirect = null; }
        Status = "Stopping at the next hex."; Changed?.Invoke();
    }

    internal void CommitCombatHitPoints(int before, int after)
    {
        if (HitPoints != before || after < 0 || after > before)
            throw new InvalidDataException("Prepared enemy damage no longer matches player HP.");
        HitPoints = after; Changed?.Invoke();
    }

    internal void AwardCombatExperience(int experience)
    {
        if (experience < 0 || HitPoints <= 0) throw new InvalidOperationException("Invalid combat reward commit.");
        Experience = checked(Experience + experience); Changed?.Invoke();
    }

    internal void FaceCombatTarget(int tile)
    {
        if (Moving || ClassicHexGrid.Distance(Tile, tile) != 1)
            throw new InvalidOperationException("Basic punch facing requires an adjacent completed hex.");
        Rotation = ClassicHexGrid.Rotation(Tile, tile);
    }

    private void Plan(int destination)
    {
        _path.Clear(); _redirect = null;
        foreach (var tile in ClassicHexGrid.Path(Tile, destination, Walkable)) _path.Enqueue(tile);
        if (Moving) Rotation = ClassicHexGrid.Rotation(Tile, NextTile);
        Status = Moving ? $"Walking · {_path.Count} hexes" : "Click a floor hex to walk.";
    }

    // Source FRM deltas advance hex distance. No presentation transform is read
    // back into gameplay. A redirect finishes the current edge before replanning.
    internal void Advance(double hexDistance)
    {
        if (!double.IsFinite(hexDistance) || hexDistance < 0) throw new ArgumentOutOfRangeException(nameof(hexDistance));
        if (!Moving) return;
        StepFraction += hexDistance;
        while (Moving && StepFraction >= 1)
        {
            Tile = _path.Dequeue(); CompletedSteps++; StepFraction -= 1;
            if (Spatial.Step() || _level.Objects.TopLevelObjects.Any(row => row.Tile == Tile && row.Elevation == Elevation &&
                (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype)))
            { _path.Clear(); _redirect = null; break; }
            if (_redirect is { } target) Plan(target);
            // A door can finish closing after this route was planned. Check
            // the live owner again at every completed edge before taking it.
            if (Moving && !Walkable.Contains(NextTile)) { _path.Clear(); _redirect = null; }
            if (Moving) Rotation = ClassicHexGrid.Rotation(Tile, NextTile);
        }
        if (!Moving) { StepFraction = 0; Status = "Click a floor hex to walk."; }
        Changed?.Invoke();
        if (!Moving) Arrived?.Invoke();
    }

    internal void Save(string path)
    {
        if (Doors.Conversation is not null) throw new InvalidOperationException("Finish this conversation before saving.");
        if (Spatial.Elevator is not null) throw new InvalidOperationException("Finish elevator selection before saving.");
        if (Moving) throw new InvalidOperationException("Finish the current walk before saving.");
        var save = new ClassicPlayerSave(SaveSchema, Choice.Campaign, Choice.ClassicProfileId, MapPath, _mapSha256,
            Elevation, Choice, Tile, Rotation, HitPoints, CompletedSteps, Items: Inventory.State, InitializationHash: Initialization?.Identity, Doors: Doors.Save(), Animations: Animations.Save(),
            Combat: Combat.Save(), CampaignEvents: CampaignEvents.Save(), CampaignRandom: CampaignRandom, Experience: Experience, ActorScripts: Actors.Save(), Spatial: Spatial.Save(),
            LeftMaps: new Dictionary<string, long>(_leftMaps), WorldPosition: WorldPosition is { } at ? [at.X, at.Y] : null);
        var target = Path.GetFullPath(path); Directory.CreateDirectory(Path.GetDirectoryName(target)!);
        if (_sourceRecoveryBackup is { } recovered)
        {
            var backup = target + ".before-dat1-fix-" + ClassicPremadeReader.Hash(recovered)[..12];
            if (!File.Exists(backup)) File.WriteAllBytes(backup, recovered);
        }
        var temporary = target + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try { File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(save)); File.Move(temporary, target, true); }
        finally { if (File.Exists(temporary)) File.Delete(temporary); }
    }

    internal static ClassicPlayerSession Restore(IFalloutClassicOwnedSource source, string path, ClassicRetailRandomContract? initializationContract = null, Func<bool?>? combatActive = null, ClassicAttackModeCatalog? combatModes = null, ClassicCombatContracts? combatContracts = null)
    {
        var originalBytes = File.ReadAllBytes(path);
        var save = JsonSerializer.Deserialize<ClassicPlayerSave>(originalBytes) ?? throw new InvalidDataException("Classic player save is empty.");
        var campaign = source is ClassicMapCatalog catalog ? catalog.Campaign : save.Campaign;
        if (campaign is not ("fallout-1" or "fallout-2") || save.Schema is not (SaveSchema or AnimationSaveSchema or ExportSaveSchema or ClockSaveSchema or DoorSaveSchema or InitializationSaveSchema or ItemsSaveSchema or LegacySaveSchema) || save.Campaign != campaign ||
            save.ProfileId != source.ProfileId || save.Choice is null || save.Choice.Campaign != campaign)
            throw new InvalidDataException("This save belongs to another campaign, installation or unsupported save format.");
        if (save.Schema is SaveSchema or AnimationSaveSchema or ExportSaveSchema or ClockSaveSchema or DoorSaveSchema or InitializationSaveSchema or ItemsSaveSchema && (save.Items is null || save.Inventory is not null))
            throw new InvalidDataException("The current save requires its complete item state.");
        var sourceCatalog = source as ClassicMapCatalog ?? new ClassicMapCatalog(source, campaign);
        var recovered = ClassicNativeSaveRecovery.Rebase(sourceCatalog, save);
        var sourceChanged = !ReferenceEquals(recovered, save); save = recovered;
        ClassicCampaignInitialization? initialization = null;
        if (save.InitializationHash is not null || initializationContract is not null)
        {
            if (initializationContract is null && campaign != "fallout-1") throw new NotSupportedException("This save requires its campaign initialization contract.");
            initialization = ClassicCampaignInitialization.Execute(sourceCatalog, save.Choice, initializationContract);
            if (save.InitializationHash is not null && save.InitializationHash != initialization.Identity &&
                save.InitializationHash != initialization.PreviousIdentity)
                throw new InvalidDataException("Campaign initialization source or results changed.");
        }
        if (save.Schema is SaveSchema or AnimationSaveSchema && save.Animations is null) throw new InvalidDataException("The current save requires its scenery animation/event state.");
        if (save.Schema == SaveSchema && (save.Combat is null || save.CampaignEvents is null))
            throw new InvalidDataException("The current save requires its combat lifecycle and campaign event prefix.");
        var result = new ClassicPlayerSession(sourceCatalog, save.MapPath, save.Choice, save.Elevation, save.Tile, save.Rotation,
            save.Doors, initialization, save.Animations, combatActive, combatModes, savedCombat: save.Combat,
            savedCampaignEvents: save.CampaignEvents, randomContract: initializationContract, savedRandom: save.CampaignRandom, combatContracts: combatContracts, savedActors: save.ActorScripts);
        result.Spatial.Restore(save.Spatial ?? []);
        // Earlier saves retained every map's event ledger instead of this list.
        var left = save.LeftMaps ?? save.CampaignEvents?.Events.Select(row => row.Map).Distinct().Where(map => map != save.MapPath).ToDictionary(map => map, _ => 0L) ?? [];
        if (left.Any(row => row.Value < 0 || !sourceCatalog.Maps.Contains(row.Key)) || save.WorldPosition is { } saved && (saved.Length != 2 || saved.Any(value => value < 0)))
            throw new InvalidDataException("Saved travel history names an unknown map or position.");
        foreach (var (map, tick) in left) result._leftMaps[map] = tick;
        if (save.WorldPosition is { } world) result._worldPosition = (world[0], world[1]);
        if (sourceChanged) result._sourceRecoveryBackup = originalBytes;
        if (save.Schema is SaveSchema or AnimationSaveSchema or ExportSaveSchema or ClockSaveSchema or DoorSaveSchema && save.Doors is null) throw new InvalidDataException("The current save requires its complete door state.");
        if (save.Schema is SaveSchema or AnimationSaveSchema or ExportSaveSchema && save.Doors?.ExternalOwners is null) throw new InvalidDataException("The current save requires exported-variable ownership.");
        if (save.Schema is SaveSchema or AnimationSaveSchema or ExportSaveSchema or ClockSaveSchema && save.Doors?.Clock is null) throw new InvalidDataException("The current save requires its script clock and pending events.");
        if (save.MapSha256 != result._mapSha256 || save.Elevation != result.Elevation || save.Tile is < 0 or >= ClassicHexGrid.Count ||
            save.Rotation is < 0 or >= 6 || save.HitPoints is < 0 || save.HitPoints > result.Stats.HitPoints || save.CompletedSteps < 0 || save.Experience < 0 || save.Combat is not null && save.Combat.AwardedExperience != save.Experience || save.Combat?.PlayerHitPoints is >= 0 && save.Combat.PlayerHitPoints != save.HitPoints)
            throw new InvalidDataException("Saved player state no longer matches the owned map or character.");
        result.Tile = save.Tile; result.Rotation = save.Rotation; result.HitPoints = save.HitPoints; result.CompletedSteps = save.CompletedSteps; result.Experience = save.Experience;
        if (initialization is not null)
        {
            // Older native saves contained exploration and MAP item changes only.
            // Introduce their missing source-created baseline once, preserving
            // current position, original loot and every subsequent item change.
            result.Inventory.InitializeCreatedItems(initialization.Items);
        }
        if (save.Items is { } items) result.Inventory.Restore(items);
        else result.Inventory.Restore(save.Inventory ?? []);
        return result;
    }
}
