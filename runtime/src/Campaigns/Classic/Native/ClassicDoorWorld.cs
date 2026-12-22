using System.Buffers.Binary;
using System.Text.Json;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicDoorDefinition(ClassicMapLevel Level, Fallout1NativeMapObject Object, string Art,
    string Identity, int Frames, int ActionFrame, int Fps, bool CanUse, string? Script, ClassicIntProgram? Program);
internal sealed record ClassicDoorPose(bool Open, bool Locked, int Frame, int Direction = 0, double Elapsed = 0)
{
    internal bool Blocked(ClassicDoorDefinition source) => Direction switch
    {
        1 => Frame < source.ActionFrame,
        -1 => Frame <= source.ActionFrame,
        _ => !Open,
    };
}
internal sealed record ClassicDoorSave(string Map, string MapSha256, int Serial, int Pid, string Identity,
    ClassicDoorPose Pose, ClassicIntProcedureState? ScriptState, string? Failure);
internal sealed record ClassicMapExports(string MapSha256, IReadOnlyDictionary<string, int> Values,
    IReadOnlyDictionary<string, string> Owners);
internal sealed record ClassicDoorWorldSave(ClassicDoorSave[] Doors, IReadOnlyDictionary<string, int> Externals,
    IReadOnlyDictionary<int, int> Globals, IReadOnlyDictionary<string, Dictionary<int, int>> MapVariables,
    ClassicDoorClockSave? Clock = null)
{
    public IReadOnlyDictionary<string, string>? ExternalOwners { get; init; }
    public IReadOnlyDictionary<string, ClassicMapExports>? InactiveExports { get; init; }
}

/// <summary>Live source doors, their INT events and FRM clock. No donor collision or animation owns passage.</summary>
internal sealed partial class ClassicDoorWorld(ClassicPlayerSession player)
{
    private sealed record Entry(ClassicDoorDefinition Definition, ClassicDoorPose Pose, ClassicIntProcedureState? State, string? Failure);
    private sealed record Execution(ClassicIntProcedureResult Result, IReadOnlyDictionary<string, ClassicIntProcedureState> States);
    private readonly Dictionary<string, Entry> _entries = [];
    private readonly ClassicNativeScriptMessages _messages = new(path => player.Catalog.Read(path, out _));
    internal ClassicNativeScriptMessages Messages => _messages;
    private readonly Queue<string> _pendingMessages = [];
    private Dictionary<string, int> _externals = new(player.Initialization?.ExternalVariables ?? new Dictionary<string, int>(), StringComparer.Ordinal);
    private Dictionary<string, string> _externalOwners = new(player.Initialization?.ExternalOwners ?? new Dictionary<string, string>(), StringComparer.Ordinal);
    private readonly Dictionary<string, ClassicMapExports> _inactiveExports = new(StringComparer.Ordinal);

    // A program export is shared by modules in the active map. Unloading
    // their namespace frees those names for the destination's startup.
    private void SwitchExports(string destination)
    {
        _inactiveExports[player.MapPath] = new(player.Level.Sha256, _externals, _externalOwners);
        _inactiveExports.Remove(destination, out var scope);
        _externals = scope is null ? new(StringComparer.Ordinal) : new(scope.Values, StringComparer.Ordinal);
        _externalOwners = scope is null ? new(StringComparer.Ordinal) : new(scope.Owners, StringComparer.Ordinal);
    }

    private static void ValidateExports(IReadOnlyDictionary<string, int> values, IReadOnlyDictionary<string, string> owners)
    {
        if (owners.Any(row => !values.ContainsKey(row.Key) || string.IsNullOrWhiteSpace(row.Value)) ||
            values.Keys.Any(name => values.Keys.Count(other => ClassicIntExportNames.Equal(name, other)) != 1))
            throw new InvalidDataException("Saved exported-variable ownership is invalid.");
    }

    private Dictionary<int, int> _globals = new(player.Initialization?.ScriptState?.GlobalVariables ??
        ClassicCampaignInitialization.Variables(player.Catalog.Read("data/vault13.gam", out _), "GAME_GLOBAL_VARS"));
    private Dictionary<string, Dictionary<int, int>> _mapVariables = player.Initialization?.ScriptState is { } initial
        ? new(StringComparer.Ordinal) { [player.Initialization.Map] = new(initial.MapVariables) } : new(StringComparer.Ordinal);
    internal event Action<int>? FrameChanged;
    internal event Action? PassageChanged;
    internal IReadOnlyList<string> Failures => Current.Where(row => row.Failure is not null).Select(row => row.Failure!)
        .Concat(_timerFailure is null ? [] : new[] { _timerFailure }).ToArray();
    private IEnumerable<Entry> Current => _entries.Values.Where(row => row.Definition.Level.Path == player.MapPath && row.Definition.Object.Elevation == player.Elevation);
    internal IReadOnlyList<int> Serials => Current.Select(row => row.Definition.Object.Serial).ToArray();
    internal static bool IsDoor(Fallout1NativeMapObject row) => row.Prototype is { ObjectType: 2, Subtype: 0 };
    private static string Key(string map, int serial) => map + ":" + serial;
    private Entry Get(int serial) => _entries.TryGetValue(Key(player.MapPath, serial), out var entry) ? entry : throw new InvalidDataException("Door is absent from the active map.");
    internal ClassicDoorDefinition Definition(int serial) => Get(serial).Definition;
    internal ClassicDoorPose Pose(int serial) => Get(serial).Pose;
    private readonly Queue<ClassicIntMessageEffect> _floating = [];
    internal ClassicIntMessageEffect[] TakeFloatingMessages()
    {
        var messages = _floating.ToArray();
        _floating.Clear();
        return messages;
    }

    private void PublishMessages(IReadOnlyList<ClassicIntMessageEffect> effects)
    {
        foreach (var effect in effects)
        {
            if (effect.ObjectHandle is not null) _floating.Enqueue(effect);
            else _pendingMessages.Enqueue(effect.Text!);
        }
    }

    internal void DescribeScenery(Fallout1NativeMapObject source)
    {
        var pro = player.Catalog.Read(source.Prototype.LogicalPath!, out _);
        var id = BinaryPrimitives.ReadInt32BigEndian(pro.AsSpan(4));
        var messages = ClassicNativeScriptMessages.ReadMessages(player.Catalog.Read("text/english/game/pro_scen.msg", out _));
        if (!messages.TryGetValue(checked(id + 1), out var description))
            throw new InvalidDataException("Scenery prototype description is absent from its source message list.");
        _pendingMessages.Enqueue(description);
    }

    internal string[] TakeMessages()
    {
        var result = _pendingMessages.ToArray(); _pendingMessages.Clear(); return result;
    }
    internal bool? Blocks(Fallout1NativeMapObject row) => BlocksAt(player.MapPath, row);
    internal bool? BlocksAt(string map, Fallout1NativeMapObject row) => _entries.TryGetValue(Key(map, row.Serial), out var entry)
        ? entry.Failure is not null || entry.Pose.Blocked(entry.Definition) : null;

    internal void Enter(Action? beforeObjectEvents = null)
    {
        var level = player.Level;
        // Preserve MAP script-list ordering for source door entry events.
        var scriptOrder = level.Map.LiveScripts.Select((row, index) => (row.ScriptId, index)).ToDictionary(row => row.ScriptId, row => row.index);
        var pending = new List<string>();
        foreach (var door in level.Objects.TopLevelObjects.Where(IsDoor).OrderBy(row => scriptOrder.GetValueOrDefault(row.ScriptId, int.MaxValue)).ThenBy(row => row.Serial))
        {
            var key = Key(level.Path, door.Serial);
            if (_entries.ContainsKey(key)) continue;
            var definition = ReadDefinition(level, door);
            var pose = new ClassicDoorPose(door.Frame != 0, (door.InstanceValues[0] & 0x02000000) != 0, door.Frame);
            var entry = new Entry(definition, pose, null, null);
            _entries.Add(key, entry); pending.Add(key);
        }
        // All source handles and door states exist before the first script can
        // refer to another door later in the MAP object section.
        // The system program declares the exports needed by the resident
        // door scripts. All doors must already exist before it runs.
        beforeObjectEvents?.Invoke();
        // Complete the startup pass before any map-entry handler. Later source
        // modules may declare exports that earlier objects read during entry.
        foreach (var action in new[] { 1, 15 })
            foreach (var key in pending)
            {
                var entry = _entries[key]; var definition = entry.Definition; var door = definition.Object;
                if (definition.Program is null || entry.Failure is not null ||
                    action == 15 && !ClassicIntEvents.HasHandler(definition.Program, player.Choice.Campaign, action)) continue;
                try
                {
                    var state = entry.State ?? InitialState(definition);
                    var result = Execute(entry with { State = state }, action, initializeModule: action == 1);
                    Validate(result.Result, level.Path);
                    Commit(entry, result);
                }
                catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
                { _entries[key] = entry with { Failure = $"{level.Path}:{door.Serial} {definition.Script}: {error.Message}" }; }
            }
    }

    private ClassicDoorDefinition ReadDefinition(ClassicMapLevel level, Fallout1NativeMapObject row)
    {
        if (row.InstanceValues.Count != 1) throw new InvalidDataException("Door instance layout is invalid.");
        var pro = player.Catalog.Read(row.Prototype.LogicalPath!, out _);
        var art = Fallout1NativePrototypeReader.ResolveArt(player.Catalog, row.Fid);
        var bytes = player.Catalog.Read(art, out _);
        var frame = Fallout1NativeFrmReader.ReadFrame(bytes, row.Rotation, row.Frame);
        var action = BinaryPrimitives.ReadUInt16BigEndian(bytes.AsSpan(6));
        if (frame.FramesPerDirection < 2 || action >= frame.FramesPerDirection) throw new InvalidDataException("Door FRM action/frame extent is invalid.");
        // Validate the complete source animation before the object can open.
        for (var index = 0; index < frame.FramesPerDirection; index++) _ = Fallout1NativeFrmReader.ReadFrame(bytes, row.Rotation, index);
        string? path = null; byte[]? scriptBytes = null; ClassicIntProgram? program = null;
        if (row.ScriptId != uint.MaxValue)
        {
            var slot = level.Map.LiveScripts.SingleOrDefault(slot => slot.ScriptId == row.ScriptId)
                ?? throw new InvalidDataException("Placed door has no live MAP script slot.");
            if (slot.ObjectId != row.ObjectId) throw new InvalidDataException("MAP script owner does not match its door.");
            var names = Fallout1NativeLists.Read(player.Catalog.Read("scripts/scripts.lst", out _));
            if (slot.ScriptProgramIndex < 0 || slot.ScriptProgramIndex >= names.Count) throw new InvalidDataException("Door script index exceeds scripts.lst.");
            path = ClassicMapCatalog.Canonical("scripts/" + Path.ChangeExtension(names[slot.ScriptProgramIndex], ".int"));
            scriptBytes = player.Catalog.Read(path, out _); program = ClassicNativeIntReader.Read(scriptBytes, path);
        }
        var identity = ClassicPremadeReader.Hash(JsonSerializer.SerializeToUtf8Bytes(new
        { pro = ClassicPremadeReader.Hash(pro), art = ClassicPremadeReader.Hash(bytes), script = scriptBytes is null ? null : ClassicPremadeReader.Hash(scriptBytes) }));
        return new(level, row, art, identity, frame.FramesPerDirection, action, frame.StoredFps == 0 ? 10 : frame.StoredFps,
            (BinaryPrimitives.ReadUInt32BigEndian(pro.AsSpan(24)) & 0x800) != 0, path, program);
    }

    // Scenery owns its script locals and animation poses. A user interaction
    // may call a linked door, but only the door transaction commits that
    // target's script state, locks and movement.
    internal ClassicIntProcedureState InitialSceneryState(ClassicMapLevel level, Fallout1NativeMapObject row)
    {
        if (!_mapVariables.TryGetValue(level.Path, out var variables))
            _mapVariables.Add(level.Path, variables = ClassicCampaignInitialization.MapVariables(player.Catalog.Read(level.Path, out _)));
        if (level.Residents.Any(resident => resident.Object == row && resident.ScriptIndex >= 0))
            return new(new Dictionary<int, int>(), new Dictionary<int, int>(), new Dictionary<int, int>(), variables, _globals, [], null);
        var slot = level.Map.LiveScripts.Single(item => item.ScriptId == row.ScriptId);
        if (slot.ObjectId != row.ObjectId) throw new InvalidDataException("Scenery script owner differs from its MAP object.");
        var bytes = player.Catalog.Read(level.Path, out _);
        var offset = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 24));
        var count = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 28));
        return new(new Dictionary<int, int>(), new Dictionary<int, int>(), ClassicMapScriptLocals.Read(bytes, offset, count),
            variables, _globals, [], null);
    }

    internal ClassicIntProcedureState InitialSpatialState(ClassicSpatialSite site)
    {
        var source = player.Catalog.Read(player.MapPath, out _);
        var offset = BinaryPrimitives.ReadInt32BigEndian(source.AsSpan(site.Slot.SourceOffset + 32));
        var count = BinaryPrimitives.ReadInt32BigEndian(source.AsSpan(site.Slot.SourceOffset + 36));
        return new(new Dictionary<int, int>(), new Dictionary<int, int>(), ClassicMapScriptLocals.Read(source, offset, count),
            new Dictionary<int, int>(), _globals, [], null);
    }

    internal ClassicIntProcedureResult SpatialEvent(ClassicSpatialSite site, ClassicIntProgram program,
        ClassicIntProcedureState state, bool initialize, Action<int> request, int action = 2) =>
        WorldScriptEvent(player.Level, null, program, state, action, initialize, player.CombatActive?.Invoke(),
            player.Animations.AcceptEventCommands, spatial: site, requestElevator: request);

    internal ClassicIntProcedureResult SceneryEvent(ClassicMapLevel level, Fallout1NativeMapObject row,
        ClassicIntProgram program, ClassicIntProcedureState state, int action, bool initializeModule,
        bool? combatActive, Action<IReadOnlyList<ClassicIntAnimationCommand>> acceptAnimations, ClassicIntTimerDelivery? timer = null)
    {
        return WorldScriptEvent(level, row, program, state, action, initializeModule, combatActive, acceptAnimations,
            fixedParameter: timer?.Event.FixedParameter, sourceObject: timer is null ? int.MaxValue : 0, timerState: timer?.State);
    }

    internal ClassicIntProcedureResult MapTimerEvent(ClassicIntProgram program, ClassicIntProcedureState state,
        ClassicIntTimerDelivery timer) => WorldScriptEvent(player.Level, null, program, state, 22, false,
            player.CombatActive?.Invoke(), player.Animations.AcceptEventCommands,
            fixedParameter: timer.Event.FixedParameter, sourceObject: 0, timerState: timer.State);

    internal ClassicIntProcedureResult MapHeaderEvent(ClassicIntProgram program, ClassicIntProcedureState? state,
        bool entering, Action<IReadOnlyList<ClassicIntAnimationCommand>> acceptAnimations)
    {
        var initial = state ?? new ClassicIntProcedureState(new Dictionary<int, int>(), new Dictionary<int, int>(),
            new Dictionary<int, int>(), new Dictionary<int, int>(), _globals, [], null);
        return WorldScriptEvent(player.Level, null, program, initial, entering ? 15 : 23, state is null,
            player.CombatActive?.Invoke(), acceptAnimations);
    }

    internal ClassicConversation? Conversation { get; private set; }
    internal ClassicIntProcedureResult ActorEvent(ClassicMapLevel level, Fallout1NativeMapObject row,
        ClassicIntProgram program, ClassicIntProcedureState state, int action, bool initializeModule,
        int? fixedParameter, int sourceObject, ClassicIntTimerState? timers, int? hitPoints, int? choice = null) =>
        WorldScriptEvent(level, row, program, state, action, initializeModule, player.CombatActive?.Invoke(),
            acceptAnimations: null,
            actorEvent: true, fixedParameter: fixedParameter, sourceObject: sourceObject, timerState: timers, actorHitPoints: hitPoints, dialogueChoice: choice);

    private ClassicIntProcedureResult WorldScriptEvent(ClassicMapLevel level, Fallout1NativeMapObject? row,
        ClassicIntProgram program, ClassicIntProcedureState state, int action, bool initializeModule,
        bool? combatActive, Action<IReadOnlyList<ClassicIntAnimationCommand>>? acceptAnimations,
        bool actorEvent = false, int? fixedParameter = null, int sourceObject = int.MaxValue, ClassicIntTimerState? timerState = null, int? actorHitPoints = null,
        ClassicSpatialSite? spatial = null, Action<int>? requestElevator = null, int? dialogueChoice = null)
    {
        if (level.Path != player.MapPath) throw new InvalidOperationException("Script event belongs to an inactive map.");
        level = player.Level;
        const int dude = int.MaxValue;
        var objects = level.Objects.TopLevelObjects.ToDictionary(item => item.Serial + 1,
            item => new ClassicIntWorldObject(item.Serial + 1, item.Pid, player.ActorMotion.Tile(level.Path, item), item.Elevation, (item.Flags & 1) == 0));
        objects.Add(dude, new(dude, 0x01000000, player.Tile, player.Elevation, true));
        // Entry procedures receive whether this is the map's first run.
        if (action == 15) fixedParameter ??= player.FirstVisit ? 1 : 0;
        if (row is null) objects.Add(MapController, new(MapController, -1, spatial?.Tile ?? 1, spatial?.Elevation ?? 0, false));
        var doors = _entries.Values.Where(item => item.Definition.Level.Path == level.Path)
            .ToDictionary(item => item.Definition.Object.Serial + 1, item => new ClassicIntDoorObjectState(item.Pose.Open, item.Pose.Locked));
        // Item containers share lock and lid operations with doors.
        foreach (var container in level.Objects.TopLevelObjects.Where(item => item.Prototype is { ObjectType: 0, Subtype: 1 }))
            doors.Add(container.Serial + 1, new(container.Frame != 0 || (container.InstanceFlags & 1) != 0, (container.InstanceFlags & 0x02000000) != 0));
        var world = ClassicIntWorldObjectState.Empty with { Objects = objects, Doors = doors, Timers = timerState ?? _timers, CombatActive = combatActive };
        if (!_mapVariables.TryGetValue(level.Path, out var variables))
            _mapVariables.Add(level.Path, variables = ClassicCampaignInitialization.MapVariables(player.Catalog.Read(level.Path, out _)));
        state = state with { GlobalVariables = _globals, MapVariables = variables, RandomState = player.CampaignRandom };
        var stats = Enumerable.Range(0, 7).ToDictionary(stat => (dude, stat), stat => player.Stats.Special[stat]);
        stats[(dude, 34)] = player.Choice.Character.Female ? 1 : 0;
        stats[(dude, 35)] = player.HitPoints;
        stats[(dude, 7)] = player.Stats.HitPoints; stats[(dude, 8)] = player.Stats.ActionPoints; stats[(dude, 9)] = player.ArmorClass;
        var critterStates = new Dictionary<int, int> { [dude] = player.HitPoints == 0 ? 1 : 0 };
        foreach (var actor in level.Objects.TopLevelObjects.Where(item => item.Prototype.ObjectType == 1))
        {
            var bytes = player.Catalog.Read(actor.Prototype.LogicalPath!, out _);
            if (bytes.Length is not (412 or 416)) throw new InvalidDataException("Actor stat source has an unsupported extent.");
            for (var stat = 0; stat < 35; stat++)
                stats[(actor.Serial + 1, stat)] = checked(BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(48 + stat * 4)) +
                    BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(188 + stat * 4)));
            stats[(actor.Serial + 1, 35)] = actor.Serial == row?.Serial && actorHitPoints is { } proposed ? proposed :
                player.Combat.ActorHitPoints(actor.Serial) ?? actor.InstanceValues[8];
            critterStates[actor.Serial + 1] = ClassicCritterInstance.ScriptState(
                (player.Combat.ActorResults(actor.Serial) ?? ClassicCritterInstance.Read(actor).Results) | player.Combat.Injuries(player.MapPath, actor.Serial),
                stats[(actor.Serial + 1, 35)], (int)((actor.Fid >> 16) & 0xff));
        }

        var metarules = Metarules();
        var interaction = row?.Prototype.ObjectType == 2 && action is 3 or 6 && !initializeModule;
        var use = interaction ? new UseTransaction(this, level.Path, row!.Serial + 1) : null;
        ClassicMapResidents.Creation? residents = row is null && action == 15 ? new(player.Catalog, level, program) : null;
        var granted = residents is null ? player.Inventory.CreateScriptItems() : null;
        var context = new ClassicIntExpressionContext(state.ProgramVariables, state.LocalVariables, state.ScriptLocalVariables,
            state.MapVariables, state.GlobalVariables, dude, row is null ? MapController : row.Serial + 1, null, null,
            stats, metarules, new Dictionary<int, int>(), new Dictionary<(int, int), int>(),
            _externals, TimerContract is null ? null : _timers.CurrentTick,
            TimerContract is { } clock ? ClassicIntTimerOwner.GameTimeHour(clock, _timers.CurrentTick) : null, Today?.Month,
            granted is null ? residents! : granted,
            SourceObject: sourceObject, TimerContract: TimerContract, CurrentMapIndex: level.Map.MapIndex,
            FixedParameter: fixedParameter, Traits: ScriptTraits(level), Day: Today?.Day,
            ScriptAction: action, MessageSource: _messages, ObjectUse: use, ExternalOwners: _externalOwners, CritterStates: critterStates,
            PartyMembersByPid: player.Choice.Campaign == "fallout-2" ? player.PartyMembersByPid : null,
            RequestElevator: requestElevator,
            ObjectArt: handle =>
            {
                if (handle != dude) return unchecked((int)level.Objects.TopLevelObjects.Single(o => o.Serial == handle - 1).Fid);
                var art = ClassicPlayerAnimation.SourceArt(path => player.Catalog.Read(path, out _),
                    player.Choice.Character.Female, player.Choice.Campaign, player.Inventory);
                return 0x01000000 | (art.Weapon << 12) | art.Index;
            },
            ObjectName: handle => handle == dude ? player.Choice.Character.Name : player.Inventory.HostName(handle - 1),
            Equipment: player.Inventory.ScriptEquipment(), AnimationBusy: AnimationBusy,
            ActorQueries: new ClassicSight(player, objects, stats), DaysSinceVisited: player.DaysSinceVisited, CanPlaceActor: player.CanPlaceActor);
        var talking = actorEvent && row is not null && action == 11 && !initializeModule;
        ClassicConversation? dialogue = null;
        ClassicIntProcedureResult result;
        if (talking)
            (result, dialogue) = ClassicConversation.Execute(row!.Serial, player.Choice.Campaign, program, state, context,
                world, player.RandomContract, _messages, stats[(dude, 4)], Conversation, dialogueChoice);
        else
            result = ClassicIntEvents.Execute(program, player.Choice.Campaign, action, state, context, world, player.RandomContract,
                initializeModule: initializeModule);
        var changed = result.WorldObjects;
        Action? placement = null;
        var movements = changed.Movements;
        // An immediate relocation has a destination floor and no gait.
        foreach (var handle in movements.Where(move => move is { Speed: null, DestinationElevation: not null })
            .Select(move => move.ObjectHandle).Distinct().ToArray())
        {
            if (player.Actors is not { } actors || !objects.ContainsKey(handle) || !changed.Objects.TryGetValue(handle, out var moved))
                throw new NotSupportedException("A script relocates an object without its runtime owner.");
            placement += handle == dude ? player.PrepareRelocation(moved)
                : actors.PreparePlacement(level.Objects.TopLevelObjects.Single(item => item.Serial == handle - 1), moved);
            objects[handle] = moved;
            movements = movements.Where(move => move.ObjectHandle != handle).ToArray();
        }
        // Any event may show or hide a placed object, including another one.
        foreach (var (handle, live) in changed.Objects.Where(item => objects.TryGetValue(item.Key, out var known) &&
            known.Visible != item.Value.Visible && known with { Visible = item.Value.Visible } == item.Value).ToArray())
        {
            if (level.Objects.TopLevelObjects.SingleOrDefault(item => item.Serial == handle - 1) is not { } source || player.Actors is not { } owner) continue;
            placement += owner.PreparePlacement(source, live, changed.Destroyed.Contains(handle));
            objects[handle] = live;
        }
        if (residents is not null)
        {
            var ledger = player.Inventory.CreateScriptItems();
            if (residents.ReleaseItems(changed, ledger) is { } released) { changed = released; granted = ledger; residents = null; }
        }
        foreach (var (handle, lid) in changed.Doors.Where(item => doors.GetValueOrDefault(item.Key) != item.Value && !_entries.ContainsKey(Key(level.Path, item.Key - 1))))
        {
            if (player.Actors is null) throw new NotSupportedException("A container changed before its runtime owner exists.");
            var container = level.Objects.TopLevelObjects.Single(item => item.Serial == handle - 1);
            if (lid.Open != doors[handle].Open) throw new NotSupportedException("A script moves a container lid without its animation owner.");
            placement += player.Actors.PrepareLock(container, lid.Locked);
        }
        var commitResidents = residents?.Prepare(player, changed);
        if (changed.Destroyed.Any(handle => objects[handle].Visible || player.Actors is null))
            throw new NotSupportedException("A destroyed object has no runtime owner.");
        var commitItems = player.Inventory.PrepareScriptItems(changed, granted);
        var commitArrival = row is null && action == 15 && changed.MapStartOverride is { } start ? player.PrepareMapStart(start) : null;
        if (row is null && changed.LightLevel is < 0 or > 100)
            throw new InvalidDataException("Map header set a light percentage outside 0 through 100.");
        Validate(result with
        {
            WorldObjects = changed with
            {
                AnimationCommands = [],
                Movements = [],
                TraitAssignments = player.Actors is null ? changed.TraitAssignments : [],
                MapStartOverride = commitArrival is null ? changed.MapStartOverride : null,
                CreatedObjects = new Dictionary<int, ClassicIntCreatedObject>(),
                Inventory = [],
                HeldItems = ClassicIntWorldObjectState.Empty.HeldItems,
                CurrencyGrants = ClassicIntWorldObjectState.Empty.CurrencyGrants,
                Destroyed = [],
                LightLevel = row is null && spatial is null ? null : changed.LightLevel
            }
        }, level.Path);
        if ((!actorEvent && !interaction && changed.ScriptOverrides) || changed.CombatActive != combatActive ||
            changed.Objects.Keys.Any(handle => !objects.ContainsKey(handle) && !changed.CreatedObjects.ContainsKey(handle)) ||
            objects.Any(item => !changed.Objects.TryGetValue(item.Key, out var live) || live != item.Value) ||
            changed.Timers.CurrentTick != world.Timers.CurrentTick || changed.DialogueReplies.Count != 0 ||
            changed.DialogueOptions.Count != 0 || changed.DialogueReady)
            throw new NotSupportedException("Unbound script effect for " + program.Identity +
                $" objects={objects.Count}/{changed.Objects.Count} differences=" +
                string.Join(", ", objects.Where(entry => !changed.Objects.TryGetValue(entry.Key, out var updated) || entry.Value != updated)
                    .Take(2).Select(entry => $"{entry.Key}: {entry.Value} => {changed.Objects.GetValueOrDefault(entry.Key)}")) +
                $" overrides={changed.ScriptOverrides} doors=[{string.Join(", ", changed.Doors.Where(item => doors.GetValueOrDefault(item.Key) != item.Value).Select(item => item.Key + ":" + item.Value))}]" +
                $" dialogue={changed.DialogueReplies.Count + changed.DialogueOptions.Count} clock={changed.Timers.CurrentTick != world.Timers.CurrentTick}");
        // All effects must validate before either owner changes. The callback
        // prepares the entire command list before publishing its replacement.
        var doorChanges = PrepareDoorChanges(level.Path, result, use?.States ?? []);
        var sounds = result.SoundEffects.Count == 0 ? null : player.Sounds.Prepare(result.SoundEffects);
        var commitTraits = player.Actors?.PrepareTraits(changed.TraitAssignments,
            born: changed.CreatedObjects.Values.Where(item => item.Source.Pid >> 24 == 1).Select(item => item.ObjectHandle).ToHashSet());
        var commitWalks = player.ActorMotion.Prepare(movements, actorEvent ? changed.AnimationCommands : []);
        player.ValidateRandomCommit(result.State.RandomState);
        if (!actorEvent)
            (acceptAnimations ?? throw new InvalidOperationException("Scenery animation owner is missing."))(changed.AnimationCommands);
        commitResidents?.Invoke();
        commitArrival?.Invoke();
        commitItems?.Invoke();
        placement?.Invoke();
        commitTraits?.Invoke();
        commitWalks();
        if (sounds is not null) player.Sounds.Commit(sounds);
        doorChanges();
        _timers = changed.Timers;
        player.CommitRandom(result.State.RandomState);
        _globals = new(result.State.GlobalVariables); _mapVariables[level.Path] = new(result.State.MapVariables);
        _externals = new(result.ExternalVariables, StringComparer.Ordinal);
        _externalOwners = new(result.ExternalOwners, StringComparer.Ordinal);
        if (talking) Conversation = dialogue;
        PublishMessages(result.MessageEffects);
        if (!doors.OrderBy(item => item.Key).SequenceEqual(changed.Doors.OrderBy(item => item.Key)))
            PassageChanged?.Invoke();
        return result with { State = result.State with { RandomState = null } };
    }

    // Source map scripts have an internal system-script object, not a
    // presented actor or hand-placed gameplay entity.
    internal const int MapController = int.MaxValue - 1;

    private Dictionary<(int, int), int> Metarules()
    {
        // These events run on a live session. Cold restoration validates the
        // retained prefix without reissuing map-enter, so nothing is loading.
        // Rule 30 is the town holding the car. No campaign step can hand the
        // car over yet, so it is in none. No character can take a drug yet
        // either, which rule 18 asks about.
        var rules = new Dictionary<(int, int), int> { [(14, 0)] = player.FirstVisit ? 1 : 0, [(22, 0)] = 0, [(30, 0)] = -1, [(18, int.MaxValue)] = 0 };
        foreach (var actor in player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1)) rules[(18, actor.Serial + 1)] = 0;
        if (player.WorldPosition is { } at) { rules[(44, 0)] = at.X; rules[(45, 0)] = at.Y; }
        return rules;
    }

    private bool AnimationBusy(int handle)
    {
        if (handle == int.MaxValue) return player.Moving;
        var serial = handle - 1;
        return player.ActorMotion.Moving(serial) || player.Combat.ActorActionPose(serial) is not null && !player.Combat.Dead(serial) ||
            _entries.TryGetValue(Key(player.MapPath, serial), out var door) && door.Pose.Direction != 0 ||
            player.Animations?.Running(serial) == true;
    }

    // Script events are delivered to whichever owner holds the object's program.
    private bool OwnsTimer(string map, int handle) => handle == MapController || player.Level.Path == map &&
        player.Level.BoundScripts.Any(slot => player.Level.Objects.TopLevelObjects.Any(row => row.Serial == handle - 1 &&
            row.ScriptId == slot.ScriptId && row.ObjectId == slot.ObjectId));

    private (int Year, int Month, int Day)? Today => TimerContract is { } clock
        ? ClassicIntCalendar.Date(player.Choice.Campaign, clock, _timers.CurrentTick) : null;

    // Every event can ask about any resident or the player. Source MAP words
    // supply the AI packet, team and facing until a script assigns another.
    private Dictionary<(int, int, int), int> ScriptTraits(ClassicMapLevel level)
    {
        var traits = Enumerable.Range(0, 16).ToDictionary(trait => (2, int.MaxValue, trait),
            trait => player.Choice.Character.Traits.Contains(trait) ? 1 : 0);
        traits[(1, int.MaxValue, 10)] = player.Rotation;
        foreach (var actor in level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 && row.InstanceValues.Count == 11))
        {
            var instance = ClassicCritterInstance.Read(actor);
            traits[(1, actor.Serial + 1, 5)] = instance.AiPacket;
            traits[(1, actor.Serial + 1, 6)] = instance.Team;
            traits[(1, actor.Serial + 1, 10)] = player.ActorMotion.Rotation(level.Path, actor);
        }
        // Doors enter before the actor owner exists; nothing is assigned yet.
        if (player.Actors is { } actors) foreach (var (key, value) in actors.TraitValues) traits[key] = value;
        return traits;
    }

    private ClassicIntProcedureState InitialState(ClassicDoorDefinition definition)
    {
        if (!_mapVariables.TryGetValue(definition.Level.Path, out var variables))
            _mapVariables.Add(definition.Level.Path, variables = ClassicCampaignInitialization.MapVariables(player.Catalog.Read(definition.Level.Path, out _)));
        var slot = definition.Level.Map.LiveScripts.Single(row => row.ScriptId == definition.Object.ScriptId);
        var bytes = player.Catalog.Read(definition.Level.Path, out _);
        var localOffset = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 24));
        var count = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 28));
        var locals = ClassicMapScriptLocals.Read(bytes, localOffset, count);
        return new(new Dictionary<int, int>(), new Dictionary<int, int>(), locals, variables, _globals, [], null);
    }

    private Execution Execute(Entry entry, int action,
        ClassicIntTimerState? timerState = null, int? fixedParameter = null, int budget = 100000, bool initializeModule = false)
    {
        var level = entry.Definition.Level;
        var objects = level.Objects.TopLevelObjects.ToDictionary(row => row.Serial + 1,
            row => new ClassicIntWorldObject(row.Serial + 1, row.Pid, row.Tile, row.Elevation, (row.Flags & 1) == 0));
        const int dude = int.MaxValue;
        objects.Add(dude, new(dude, 0x01000000, player.Tile, player.Elevation, true));
        var doors = _entries.Values.Where(row => row.Definition.Level.Path == level.Path).ToDictionary(row => row.Definition.Object.Serial + 1,
            row => new ClassicIntDoorObjectState(row.Pose.Open, row.Pose.Locked));
        var world = ClassicIntWorldObjectState.Empty with { Objects = objects, Doors = doors, Timers = timerState ?? _timers, CombatActive = player.CombatActive?.Invoke() };
        var state = entry.State! with
        {
            GlobalVariables = _globals,
            MapVariables = _mapVariables[level.Path],
            RandomState = player.CampaignRandom
        };
        var transaction = new UseTransaction(this, level.Path);
        if (action == 15) fixedParameter ??= player.FirstVisit ? 1 : 0;
        var result = Invoke(entry with { State = state }, action, world,
            _externals, transaction, fixedParameter, action == 22 ? 0 : dude, budget, _externalOwners, initializeModule);
        if (!result.WorldObjects.Objects.OrderBy(row => row.Key).SequenceEqual(world.Objects.OrderBy(row => row.Key)))
            throw new NotSupportedException("Door event changes a world object's placement or visibility without its runtime owner.");
        return new(result, transaction.States);
    }

    private ClassicIntProcedureResult Invoke(Entry entry, int action, ClassicIntWorldObjectState world,
        IReadOnlyDictionary<string, int> externals, UseTransaction transaction, int? fixedParameter, int sourceObject, int budget,
        IReadOnlyDictionary<string, string> externalOwners, bool initializeModule = false)
    {
        const int dude = int.MaxValue;
        var state = entry.State!;
        var level = entry.Definition.Level;
        var stats = Enumerable.Range(0, 7).ToDictionary(stat => (dude, stat), stat => player.Stats.Special[stat]);
        stats[(dude, 34)] = player.Choice.Character.Female ? 1 : 0;
        var game = new ClassicIntExpressionContext(state.ProgramVariables, state.LocalVariables, state.ScriptLocalVariables,
            state.MapVariables, state.GlobalVariables, dude, entry.Definition.Object.Serial + 1, null, null,
            stats, Metarules(), new Dictionary<int, int>(),
            new Dictionary<(int, int), int>(), externals, TimerContract is null ? null : world.Timers.CurrentTick,
            TimerContract is { } clock ? ClassicIntTimerOwner.GameTimeHour(clock, world.Timers.CurrentTick) : null, Today?.Month,
            new ClassicIntObjectHandleTable(new Dictionary<ClassicIntObjectCreation, int>()), SourceObject: sourceObject,
            TimerContract: TimerContract, FixedParameter: fixedParameter, Traits: ScriptTraits(level), Day: Today?.Day,
            CurrentMapIndex: level.Map.MapIndex, ScriptAction: action, MessageSource: _messages, ObjectUse: transaction, ExternalOwners: externalOwners,
            Equipment: player.Inventory.ScriptEquipment(), AnimationBusy: AnimationBusy,
            DaysSinceVisited: player.DaysSinceVisited);
        var result = ClassicIntEvents.Execute(entry.Definition.Program!, player.Choice.Campaign, action, state, game, world, player.RandomContract, budget, initializeModule);
        transaction.States[Key(level.Path, entry.Definition.Object.Serial)] = result.State;
        return result;
    }

    private void Validate(ClassicIntProcedureResult result, string map)
    {
        player.ValidateRandomCommit(result.State.RandomState);
        var world = result.WorldObjects;
        if (world.AnimationCommands.Count != 0 || result.State.ValueStack.Count != 0 || result.MessageEffects.Any(row =>
                row.Text is null || row.ObjectHandle.HasValue != row.Color.HasValue ||
                row.ObjectHandle is { } handle && (!world.Objects.ContainsKey(handle) || row.Color is < -2 or > 12)) ||
            world.CreatedObjects.Count != 0 || world.Inventory.Count != 0 || world.MapStartOverride is not null ||
            world.AttackRequests.Count != 0 || world.Movements.Count != 0 || world.TraitAssignments.Count != 0 ||
            world.HeldItems.Count != 0 || world.CurrencyGrants.Count != 0 || world.Destroyed.Count != 0 ||
            world.DialogueSystemEntered || world.DialogueStart is not null || world.LightLevel is not null)
            throw new NotSupportedException("Source event requires runtime effect owners: " +
                $"animation={world.AnimationCommands.Count}, messages={result.MessageEffects.Count}, sounds={result.SoundEffects.Count}, " +
                $"created={world.CreatedObjects.Count}, inventory={world.Inventory.Count + world.HeldItems.Count + world.CurrencyGrants.Count}, destroyed={world.Destroyed.Count}, mapStart={world.MapStartOverride is not null}, " +
                $"attacks=[{string.Join(';', world.AttackRequests.Select(row => row.ActorHandle + "->" + row.TargetHandle + "(" + string.Join(',', row.SourceArguments) + ")"))}], " +
                $"moves=[{string.Join(';', world.Movements.Select(row => row.ObjectHandle + "->" + row.DestinationTile + "/" + row.Speed))}], " +
                $"traits={world.TraitAssignments.Count}, dialogue={world.DialogueSystemEntered || world.DialogueStart is not null}, light={world.LightLevel}.");
        foreach (var pending in world.Timers.Pending)
            if (!OwnsTimer(map, pending.TargetHandle))
                throw new NotSupportedException("Script timer target has no native event owner.");
    }

    private Action PrepareDoorChanges(string map, ClassicIntProcedureResult result,
        IReadOnlyDictionary<string, ClassicIntProcedureState> states)
    {
        // A script is one transaction: validate every target before applying
        // its locals, locks, map/global writes and open/close requests.
        var updates = new List<(string Key, Entry Entry)>();
        foreach (var (handle, state) in result.WorldObjects.Doors)
        {
            var key = Key(map, handle - 1);
            if (!_entries.TryGetValue(key, out var target)) continue; // containers belong to the item owner
            if (state.Open == target.Pose.Open && state.Locked == target.Pose.Locked) continue;
            if (state.Open != target.Pose.Open && !state.Open) CheckClear(target.Definition.Object);
            var pose = target.Pose with { Locked = state.Locked };
            if (state.Open != pose.Open) pose = pose with { Open = state.Open, Direction = state.Open ? 1 : -1, Elapsed = 0 };
            updates.Add((key, target with { Pose = pose }));
        }
        if (states.Keys.Any(key => !_entries.ContainsKey(key)))
            throw new InvalidOperationException("Nested object-use event has an unknown door target.");
        return () =>
        {
            foreach (var (key, update) in updates) _entries[key] = update;
            foreach (var (key, state) in states)
                _entries[key] = _entries[key] with { State = state with { RandomState = null }, Failure = null };
        };
    }

    private void Commit(Entry entry, Execution execution)
    {
        var result = execution.Result;
        var applyDoors = PrepareDoorChanges(entry.Definition.Level.Path, result, execution.States);
        var sounds = player.Sounds.Prepare(result.SoundEffects);
        player.Sounds.Commit(sounds);
        applyDoors();
        player.CommitRandom(result.State.RandomState);
        _timers = result.WorldObjects.Timers;
        _globals = new(result.State.GlobalVariables); _mapVariables[entry.Definition.Level.Path] = new(result.State.MapVariables);
        _externals = new(result.ExternalVariables, StringComparer.Ordinal);
        _externalOwners = new(result.ExternalOwners, StringComparer.Ordinal);
        PublishMessages(result.MessageEffects);
        PassageChanged?.Invoke();
    }

    internal void DispatchMapUpdate(int serial)
    {
        var entry = Get(serial);
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        if (entry.Definition.Program is null || !ClassicIntEvents.HasHandler(entry.Definition.Program, player.Choice.Campaign, 23)) return;
        if (entry.State is null) throw new NotSupportedException("Door has no completed startup state.");
        var execution = Execute(entry, 23);
        Validate(execution.Result, player.MapPath);
        Commit(entry, execution);
    }

    internal void Use(int serial)
    {
        if (_timerFailure is not null) throw new NotSupportedException(_timerFailure);
        var entry = Get(serial); var source = entry.Definition.Object;
        if (player.Moving || source.Elevation != player.Elevation || ClassicHexGrid.Distance(player.Tile, source.Tile) > 1 || !player.Actors.Visible(player.MapPath, source))
            throw new InvalidOperationException("Move next to the door first.");
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        if (entry.Pose.Direction != 0) throw new InvalidOperationException("The door is moving.");
        if (entry.Definition.Program is not null)
        {
            var result = Execute(entry, 6); Validate(result.Result, player.MapPath); Commit(entry, result);
            if (result.Result.WorldObjects.ScriptOverrides) return;
            entry = Get(serial);
        }
        if (!entry.Definition.CanUse) throw new InvalidOperationException("This door requires its control or another source interaction.");
        if (entry.Pose.Locked) throw new InvalidOperationException("The door is locked.");
        if (entry.Pose.Open) CheckClear(source);
        _entries[Key(player.MapPath, serial)] = entry with { Pose = entry.Pose with { Open = !entry.Pose.Open, Direction = entry.Pose.Open ? -1 : 1, Elapsed = 0 } };
        FrameChanged?.Invoke(serial); PassageChanged?.Invoke();
    }

    internal void Examine(int serial)
    {
        var entry = Get(serial); var source = entry.Definition.Object;
        if (source.Elevation != player.Elevation || !player.Actors.Visible(player.MapPath, source))
            throw new InvalidOperationException("That door is not visible on this level.");
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        if (entry.Definition.Program is not null)
        {
            var result = Execute(entry, 3); Validate(result.Result, player.MapPath); Commit(entry, result);
            if (result.Result.WorldObjects.ScriptOverrides) return;
        }
        DescribeScenery(source);
    }

    private void CheckClear(Fallout1NativeMapObject door)
    {
        var footprint = ((door.Flags & 0x800) != 0 ? ClassicHexGrid.Neighbors(door.Tile).Append(door.Tile) : [door.Tile]).ToHashSet();
        if (door.Elevation == player.Elevation && (footprint.Contains(player.Tile) || player.Moving && footprint.Contains(player.NextTile)) ||
            player.Level.Objects.TopLevelObjects.Any(row => row.Serial != door.Serial && row.Elevation == door.Elevation &&
                row.Prototype.ObjectType is 1 or 2 or 3 && (row.Flags & 0x11) == 0 &&
                (footprint.Contains(row.Tile) || (row.Flags & 0x800) != 0 && ClassicHexGrid.Neighbors(row.Tile).Any(footprint.Contains))))
            throw new InvalidOperationException("The doorway is blocked.");
    }

    internal void Advance(double delta)
    {
        if (delta < 0 || !double.IsFinite(delta)) throw new ArgumentOutOfRangeException(nameof(delta));
        foreach (var entry in Current.Where(row => row.Pose.Direction != 0).ToArray())
        {
            var pose = entry.Pose; var elapsed = pose.Elapsed + delta; var frame = pose.Frame;
            while (elapsed >= 1.0 / entry.Definition.Fps && frame != (pose.Open ? entry.Definition.Frames - 1 : 0))
            { elapsed -= 1.0 / entry.Definition.Fps; frame += pose.Direction; }
            var done = frame == (pose.Open ? entry.Definition.Frames - 1 : 0);
            var next = pose with { Frame = frame, Direction = done ? 0 : pose.Direction, Elapsed = done ? 0 : elapsed };
            _entries[Key(player.MapPath, entry.Definition.Object.Serial)] = entry with { Pose = next };
            if (frame != pose.Frame) FrameChanged?.Invoke(entry.Definition.Object.Serial);
            if (pose.Blocked(entry.Definition) != next.Blocked(entry.Definition)) PassageChanged?.Invoke();
        }
        AdvanceScriptTime(delta);
    }

    internal ClassicDoorWorldSave Save() => new(_entries.Values.Select(row => new ClassicDoorSave(row.Definition.Level.Path,
        row.Definition.Level.Sha256, row.Definition.Object.Serial, row.Definition.Object.Pid, row.Definition.Identity, row.Pose, row.State, row.Failure)).ToArray(),
        _externals, _globals, _mapVariables, SaveClock())
    { ExternalOwners = _externalOwners, InactiveExports = new Dictionary<string, ClassicMapExports>(_inactiveExports) };

    internal void Restore(ClassicDoorWorldSave save)
    {
        var owners = save.ExternalOwners ?? new Dictionary<string, string>();
        ValidateExports(save.Externals, owners);
        _inactiveExports.Clear();
        foreach (var (path, scope) in save.InactiveExports ?? new Dictionary<string, ClassicMapExports>())
        {
            if (player.MapPath == path || ClassicMapCatalog.Canonical(path) != path || player.Catalog.Load(path).Sha256 != scope.MapSha256)
                throw new InvalidDataException("An inactive export namespace does not match its source map.");
            ValidateExports(scope.Values, scope.Owners);
            _inactiveExports.Add(path, scope);
        }
        var restored = new Dictionary<string, Entry>();
        foreach (var row in save.Doors)
        {
            var level = player.Catalog.Load(row.Map);
            var source = level.Objects.TopLevelObjects.SingleOrDefault(item => item.Serial == row.Serial && item.Pid == row.Pid && IsDoor(item));
            if (level.Path != row.Map || level.Sha256 != row.MapSha256 || source is null) throw new InvalidDataException("Saved door source map changed.");
            var definition = ReadDefinition(level, source); var pose = row.Pose;
            if (definition.Identity != row.Identity || pose.Frame < 0 || pose.Frame >= definition.Frames || pose.Direction is < -1 or > 1 ||
                !double.IsFinite(pose.Elapsed) || pose.Elapsed < 0 || pose.Elapsed >= 1.0 / definition.Fps ||
                pose.Direction == 0 && (pose.Frame != (pose.Open ? definition.Frames - 1 : 0) && pose.Frame != source.Frame || pose.Elapsed != 0) ||
                pose.Direction != 0 && pose.Direction != (pose.Open ? 1 : -1) || row.ScriptState?.ValueStack.Count > 0 ||
                row.ScriptState?.RandomState is not null || (definition.Program is null && row.ScriptState is not null) ||
                (definition.Program is not null && row.ScriptState is null && row.Failure is null) ||
                !restored.TryAdd(Key(row.Map, row.Serial), new(definition, pose, row.ScriptState, row.Failure)))
                throw new InvalidDataException("Saved door/script state no longer matches its source.");
        }
        _entries.Clear(); foreach (var (key, entry) in restored) _entries.Add(key, entry);
        _externals = new(save.Externals, StringComparer.Ordinal); _globals = new(save.Globals);
        _externalOwners = new(owners, StringComparer.Ordinal);
        _mapVariables = save.MapVariables.ToDictionary(row => row.Key, row => new Dictionary<int, int>(row.Value), StringComparer.Ordinal);
        RestoreClock(save.Clock);
        Enter(); PassageChanged?.Invoke();
    }
}
