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
            else if (effect.Text!.Length > 0) _pendingMessages.Enqueue(effect.Text);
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
        var result = _pendingMessages.ToArray();
        _pendingMessages.Clear();
        return result;
    }
    internal bool? Blocks(Fallout1NativeMapObject row) => BlocksAt(player.MapPath, row);
    internal bool? BlocksAt(string map, Fallout1NativeMapObject row) => _entries.TryGetValue(Key(map, row.Serial), out var entry)
        ? entry.Failure is not null || entry.Pose.Blocked(entry.Definition) : null;

    /// <summary>Sends one source event to a door's own program. False means it has no procedure for it.</summary>
    internal bool Send(int serial, int action, int? fixedParameter = null)
    {
        var entry = Get(serial);
        if (entry.Definition.Program is not { } program || entry.State is null || !ClassicIntEvents.HasHandler(program, player.Choice.Campaign, action)) return false;
        _ = Run(entry, action, fixedParameter: fixedParameter);
        return true;
    }

    internal ClassicIntProgram? Program(int serial) => _entries.TryGetValue(Key(player.MapPath, serial), out var entry) && entry.State is not null ? entry.Definition.Program : null;

    internal IEnumerable<ClassicIntProcedureState> Memories(string program) => _entries.Values.Where(row => row.State is not null && row.Definition.Program?.Identity == program).Select(row => row.State!);
    internal int? External(string name) => _externals.Where(row => ClassicIntExportNames.Equal(row.Key, name)).Select(row => (int?)row.Value).FirstOrDefault();
    internal int? MapVariable(string map, int index) => _mapVariables.TryGetValue(map, out var variables) ? variables.GetValueOrDefault(index) : null;

    internal bool Offer(int serial, int action, int procedure)
    {
        var key = Key(player.MapPath, serial);
        if (Program(serial) is not { } program) return false;
        OpenFor(serial, action, procedure, program, _entries[key].State!, false, state => _entries[key] = _entries[key] with { State = state });
        return true;
    }

    internal void AbandonConversation()
    {
        Conversation = null;
        _speaker = null;
    }

    /// <summary>A shut door nobody locked and whose program still runs.</summary>
    internal bool Openable(Fallout1NativeMapObject row) => _entries.TryGetValue(Key(player.MapPath, row.Serial), out var entry) &&
        entry is { Failure: null, Pose.Locked: false };

    internal int? ShutAt(int elevation, int tile) => Current.Where(entry => entry.Definition.Object.Tile == tile && entry.Definition.Object.Elevation == elevation &&
        entry.Pose.Blocked(entry.Definition)).Select(entry => (int?)entry.Definition.Object.Serial).FirstOrDefault();

    /// <summary>A walking character works a door in its way. False means it stays shut.</summary>
    internal bool OpenFor(int serial, int actor)
    {
        var entry = Get(serial);
        if (entry.Failure is not null || entry.Pose.Locked) return false;
        if (entry.Pose.Direction > 0) return true;
        if (entry.Definition.Program is not null)
        {
            try
            {
                if (Run(entry, 6, source: actor + 1).WorldObjects.ScriptOverrides) return Get(serial).Pose.Open;
            }
            catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                _entries[Key(player.MapPath, serial)] = entry with { Failure = $"{player.MapPath}:{serial} {entry.Definition.Script}: {error.Message}" };
                return false;
            }
            entry = Get(serial);
            if (entry.Pose.Open) return true;
            if (entry.Pose.Locked) return false;
        }
        _entries[Key(player.MapPath, serial)] = entry with { Pose = entry.Pose with { Open = true, Direction = 1, Elapsed = 0 } };
        FrameChanged?.Invoke(serial);
        PassageChanged?.Invoke();
        return true;
    }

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
            var definition = ReadDefinition(player.Catalog, level, door);
            var pose = new ClassicDoorPose(door.Frame != 0, (door.InstanceValues[0] & 0x02000000) != 0, door.Frame);
            var entry = new Entry(definition, pose, null, null);
            _entries.Add(key, entry);
            pending.Add(key);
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
                var entry = _entries[key];
                var definition = entry.Definition;
                var door = definition.Object;
                if (definition.Program is null || entry.Failure is not null ||
                    action == 15 && !ClassicIntEvents.HasHandler(definition.Program, player.Choice.Campaign, action)) continue;
                try
                {
                    var state = entry.State ?? InitialState(definition);
                    _ = Run(entry with { State = state }, action, initializeModule: action == 1);
                }
                catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
                { _entries[key] = entry with { Failure = $"{level.Path}:{door.Serial} {definition.Script}: {error.Message}" }; }
            }
    }

    /// <summary>What the map, the prototype and the original's picture say about a door.</summary>
    internal static ClassicDoorDefinition ReadDefinition(ClassicMapCatalog catalog, ClassicMapLevel level, Fallout1NativeMapObject row)
    {
        if (row.InstanceValues.Count != 1) throw new InvalidDataException("Door instance layout is invalid.");
        var pro = catalog.Read(row.Prototype.LogicalPath!, out _);
        var art = Fallout1NativePrototypeReader.ResolveArt(catalog, row.Fid);
        var bytes = catalog.Read(art, out _);
        var frame = Fallout1NativeFrmReader.ReadFrame(bytes, row.Rotation, row.Frame);
        var action = BinaryPrimitives.ReadUInt16BigEndian(bytes.AsSpan(6));
        if (frame.FramesPerDirection < 2 || action >= frame.FramesPerDirection) throw new InvalidDataException("Door FRM action/frame extent is invalid.");
        // Validate the complete source animation before the object can open.
        for (var index = 0; index < frame.FramesPerDirection; index++) _ = Fallout1NativeFrmReader.ReadFrame(bytes, row.Rotation, index);
        string? path = null;
        string? scriptHash = null;
        ClassicIntProgram? program = null;
        if (row.ScriptId != uint.MaxValue)
        {
            var slots = level.BoundScripts.Where(slot => slot.ScriptId == row.ScriptId).ToArray();
            if (slots is not [var slot]) throw new InvalidDataException("Placed door has no live MAP script slot.");
            if (slot.ObjectId != row.ObjectId) throw new InvalidDataException("MAP script owner does not match its door.");
            var names = Fallout1NativeLists.Read(catalog.Read("scripts/scripts.lst", out _));
            if (slot.ScriptProgramIndex < 0 || slot.ScriptProgramIndex >= names.Count) throw new InvalidDataException("Door script index exceeds scripts.lst.");
            path = ClassicMapCatalog.Canonical("scripts/" + Path.ChangeExtension(names[slot.ScriptProgramIndex], ".int"));
            (program, scriptHash) = catalog.Script(path);
        }
        var identity = ClassicPremadeReader.Hash(JsonSerializer.SerializeToUtf8Bytes(new
        { pro = ClassicPremadeReader.Hash(pro), art = ClassicPremadeReader.Hash(bytes), script = scriptHash }));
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
        if (level.Residents.Any(resident => resident.Object.Serial == row.Serial && resident.ScriptIndex >= 0))
            return new(new Dictionary<int, int>(), new Dictionary<int, int>(), new Dictionary<int, int>(), variables, _globals, [], null);
        var slot = level.Map.LiveScripts.Single(item => item.ScriptId == row.ScriptId);
        if (slot.ObjectId != row.ObjectId) throw new InvalidDataException("Scenery script owner differs from its MAP object.");
        var bytes = player.Catalog.Read(level.Path, out _);
        var offset = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 24));
        var count = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 28));
        return new(new Dictionary<int, int>(), new Dictionary<int, int>(), ClassicMapScriptLocals.Read(bytes, offset, count),
            variables, _globals, [], null);
    }

    /// <summary>A program that starts with nothing of its own.</summary>
    internal ClassicIntProcedureState BlankState() => new(new Dictionary<int, int>(), new Dictionary<int, int>(), new Dictionary<int, int>(),
        _mapVariables.TryGetValue(player.MapPath, out var variables) ? variables : new Dictionary<int, int>(), _globals, [], null);

    internal ClassicIntProcedureState InitialSpatialState(ClassicSpatialSite site)
    {
        var source = player.Catalog.Read(player.MapPath, out _);
        var offset = BinaryPrimitives.ReadInt32BigEndian(source.AsSpan(site.Slot.SourceOffset + 32));
        var count = BinaryPrimitives.ReadInt32BigEndian(source.AsSpan(site.Slot.SourceOffset + 36));
        return new(new Dictionary<int, int>(), new Dictionary<int, int>(), ClassicMapScriptLocals.Read(source, offset, count),
            new Dictionary<int, int>(), _globals, [], null);
    }

    internal ClassicIntProcedureResult SpatialEvent(ClassicSpatialSite site, ClassicIntProgram program,
        ClassicIntProcedureState state, bool initialize, Action<int> request, int action = 2, ClassicIntTimerDelivery? timer = null) =>
        WorldScriptEvent(player.Level, null, program, state, action, initialize, player.CombatActive?.Invoke(),
            player.Animations.AcceptEventCommands, fixedParameter: timer?.Event.FixedParameter, sourceObject: timer is null ? int.MaxValue : 0,
            timerState: timer?.State, spatial: site, requestElevator: request);

    internal ClassicIntProcedureResult SceneryEvent(ClassicMapLevel level, Fallout1NativeMapObject row,
        ClassicIntProgram program, ClassicIntProcedureState state, int action, bool initializeModule,
        bool? combatActive, Action<IReadOnlyList<ClassicIntAnimationCommand>> acceptAnimations, ClassicIntTimerDelivery? timer = null, int? fixedParameter = null)
    {
        return WorldScriptEvent(level, row, program, state, action, initializeModule, combatActive, acceptAnimations,
            fixedParameter: timer?.Event.FixedParameter ?? fixedParameter, sourceObject: timer is null ? int.MaxValue : 0, timerState: timer?.State);
    }

    internal ClassicIntProcedureResult MapTimerEvent(ClassicIntProgram program, ClassicIntProcedureState state,
        ClassicIntTimerDelivery timer) => WorldScriptEvent(player.Level, null, program, state, 22, false,
            player.CombatActive?.Invoke(), player.Animations.AcceptEventCommands,
            fixedParameter: timer.Event.FixedParameter, sourceObject: 0, timerState: timer.State);

    internal ClassicIntProcedureResult MapHeaderEvent(ClassicIntProgram program, ClassicIntProcedureState? state,
        int action, Action<IReadOnlyList<ClassicIntAnimationCommand>> acceptAnimations)
    {
        var initial = state ?? new ClassicIntProcedureState(new Dictionary<int, int>(), new Dictionary<int, int>(),
            new Dictionary<int, int>(), new Dictionary<int, int>(), _globals, [], null);
        return WorldScriptEvent(player.Level, null, program, initial, action, state is null,
            player.CombatActive?.Invoke(), acceptAnimations);
    }

    internal IReadOnlyDictionary<int, int> Globals => _globals;
    internal void SetGlobal(int index, int value) => _globals[index] = value;
    /// <summary>What was opened, used or counted on a map nobody comes back to.</summary>
    internal void Forget(string map)
    {
        _mapVariables.Remove(map);
        _inactiveExports.Remove(map);
        foreach (var key in _entries.Keys.Where(key => key.StartsWith(map + ":", StringComparison.Ordinal)).ToArray()) _entries.Remove(key);
    }
    internal ClassicConversation? Conversation { get; private set; }

    /// <summary>Whose event is waiting for an answer, and where its program state belongs.</summary>
    private sealed record Speaker(Fallout1NativeMapObject? Row, ClassicIntProgram Program, ClassicIntProcedureState State, int Action, bool ActorEvent,
        int? FixedParameter, int Source, Action<IReadOnlyList<ClassicIntAnimationCommand>>? Animations, ClassicSpatialSite? Spatial, Action<int>? Elevator,
        (int Target, int Item, int Skill)? Applied)
    { internal Action<ClassicIntProcedureState>? Store { get; set; } }
    private Speaker? _speaker;

    /// <summary>The owner of an event keeps its program's state after every later answer too.</summary>
    internal void Keep(Action<ClassicIntProcedureState> store)
    {
        if (_speaker is { Store: null } speaker) speaker.Store = store;
    }

    internal void Respond(ClassicConversation turn, int? choice)
    {
        if (!ReferenceEquals(turn, Conversation) || _speaker is not { } speaker) throw new InvalidOperationException("This response is no longer active.");
        _ = turn.Selection(choice);
        var applied = Applied;
        Applied = speaker.Applied;
        try
        {
            var result = WorldScriptEvent(player.Level, speaker.Row, speaker.Program, speaker.State, speaker.Action, false, player.CombatActive?.Invoke(),
                speaker.Animations, speaker.ActorEvent, speaker.FixedParameter, speaker.Source, spatial: speaker.Spatial, requestElevator: speaker.Elevator,
                dialogueChoice: choice, answering: true);
            speaker.Store?.Invoke(result.State);
            if (speaker.Store is { } store) Keep(store);
        }
        finally { Applied = applied; }
    }

    /// <summary>Enters any procedure of an object's program the way an answer does. Only the development lab calls it.</summary>
    internal void OpenFor(int serial, int action, int procedure, ClassicIntProgram program, ClassicIntProcedureState state, bool actor, Action<ClassicIntProcedureState> store)
    {
        if (Conversation is not null) throw new InvalidOperationException("Finish the current conversation first.");
        var row = player.Level.Objects.TopLevelObjects.Single(item => item.Serial == serial);
        Conversation = new(serial, action, new(0, serial + 1, 0, -1, -1), true, false, [], [new(new ClassicIntDialogueOption(0, 0, 0, procedure, 0), new("", null))], []);
        _speaker = new(row, program, state, action, actor, null, int.MaxValue, actor ? null : player.Animations.AcceptEventCommands, null, null, Applied) { Store = store };
    }

    internal ClassicIntProcedureResult ActorEvent(ClassicMapLevel level, Fallout1NativeMapObject row,
        ClassicIntProgram program, ClassicIntProcedureState state, int action, bool initializeModule,
        int? fixedParameter, int sourceObject, ClassicIntTimerState? timers, int? hitPoints) =>
        WorldScriptEvent(level, row, program, state, action, initializeModule, player.CombatActive?.Invoke(),
            acceptAnimations: null,
            actorEvent: true, fixedParameter: fixedParameter, sourceObject: sourceObject, timerState: timers, actorHitPoints: hitPoints);

    // Prototypes never change, and every event asks for all of them.
    private readonly Dictionary<string, (int[] Stats, int[]? Skills)> _residentValues = new(StringComparer.Ordinal);
    private (int[] Stats, int[]? Skills) ResidentValues(string prototype)
    {
        if (_residentValues.TryGetValue(prototype, out var known)) return known;
        var bytes = player.Catalog.Read(prototype, out _);
        if (bytes.Length is not (412 or 416)) throw new InvalidDataException("Actor stat source has an unsupported extent.");
        return _residentValues[prototype] = (Enumerable.Range(0, 35).Select(stat => checked(BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(48 + stat * 4)) +
            BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(188 + stat * 4)))).ToArray(), player.ResidentSkills(bytes));
    }

    private ClassicIntProcedureResult WorldScriptEvent(ClassicMapLevel level, Fallout1NativeMapObject? row,
        ClassicIntProgram program, ClassicIntProcedureState state, int action, bool initializeModule,
        bool? combatActive, Action<IReadOnlyList<ClassicIntAnimationCommand>>? acceptAnimations,
        bool actorEvent = false, int? fixedParameter = null, int sourceObject = int.MaxValue, ClassicIntTimerState? timerState = null, int? actorHitPoints = null,
        ClassicSpatialSite? spatial = null, Action<int>? requestElevator = null, int? dialogueChoice = null, bool answering = false)
    {
        if (level.Path != player.MapPath) throw new InvalidOperationException("Script event belongs to an inactive map.");
        level = player.Level;
        const int dude = int.MaxValue;
        var census = Census(level);
        var objects = new Dictionary<int, ClassicIntWorldObject>(census.Objects);
        foreach (var actor in census.Actors.Values) objects[actor.Serial + 1] = objects[actor.Serial + 1] with { Tile = player.ActorMotion.Tile(level.Path, actor) };
        objects.Add(dude, new(dude, 0x01000000, player.Tile, player.Elevation, true));
        // Entry procedures receive whether this is the map's first run.
        if (action == 15) fixedParameter ??= player.FirstVisit ? 1 : 0;
        var self = row is not null ? row.Serial + 1 : spatial is not null ? Tripwire(spatial.Slot.ScriptId) : MapController;
        if (row is null) objects.Add(self, new(self, -1, spatial?.Tile ?? 1, spatial?.Elevation ?? 0, false));
        // Item containers share lock and lid operations with doors.
        var doors = new Dictionary<int, ClassicIntDoorObjectState>(census.Lids);
        foreach (var key in DoorKeys(level.Path))
            if (_entries[key] is var item) doors.Add(item.Definition.Object.Serial + 1, new(item.Pose.Open, item.Pose.Locked));
        var world = ClassicIntWorldObjectState.Empty with { Objects = objects, Doors = doors, Timers = timerState ?? _timers, CombatActive = combatActive };
        if (!_mapVariables.TryGetValue(level.Path, out var variables))
            _mapVariables.Add(level.Path, variables = ClassicCampaignInitialization.MapVariables(player.Catalog.Read(level.Path, out _)));
        state = state with { GlobalVariables = _globals, MapVariables = variables, RandomState = player.CampaignRandom };
        var stats = ScriptStats(census, row?.Serial, actorHitPoints);
        var skills = ScriptSkills(census);
        var critterStates = new ClassicAnswers<int>(handle => handle == dude
            ? ClassicCritterInstance.ScriptState(player.Combat.PlayerResults, player.HitPoints, 0)
            : census.Actors.TryGetValue(handle - 1, out var actor)
                ? ClassicCritterInstance.ScriptState((player.Combat.ActorResults(actor.Serial) ?? ClassicCritterInstance.Read(actor).Results) |
                    player.Combat.Injuries(player.MapPath, actor.Serial), stats[(handle, 35)], (int)((actor.Fid >> 16) & 0xff)) : null);

        var metarules = Metarules(census);
        var use = row is not null && IsDoor(row) ? new UseTransaction(this, level.Path) : new UseTransaction(this, level.Path, self);
        var births = new ClassicMapResidents.EventCreation(player, program, player.Inventory.CreateScriptItems());
        var context = new ClassicIntExpressionContext(state.ProgramVariables, state.LocalVariables, state.ScriptLocalVariables,
            state.MapVariables, state.GlobalVariables, dude, self, NormalDifficulty, NormalDifficulty,
            stats, metarules, new Dictionary<int, int>(), new Dictionary<(int, int), int>(),
            _externals, TimerContract is null ? null : ClassicIntTimerOwner.ScriptTime(_timers.CurrentTick),
            TimerContract is { } clock ? ClassicIntTimerOwner.GameTimeHour(clock, _timers.CurrentTick) : null, Today?.Month,
            births,
            SourceObject: sourceObject, TimerContract: TimerContract, CurrentMapIndex: level.Map.MapIndex,
            FixedParameter: fixedParameter, Traits: ScriptTraits(level), Day: Today?.Day,
            ScriptAction: action, MessageSource: _messages, ObjectUse: use, ExternalOwners: _externalOwners, CritterStates: critterStates,
            PartyMembersByPid: player.PartyMembersByPid,
            RequestElevator: requestElevator,
            ObjectArt: handle =>
            {
                if (handle != dude) return unchecked((int)level.Objects.TopLevelObjects.Single(o => o.Serial == handle - 1).Fid);
                var art = ClassicPlayerAnimation.SourceArt(path => player.Catalog.Read(path, out _),
                    player.Choice.Character.Female, player.Choice.Campaign, player.Inventory);
                return 0x01000000 | (art.Weapon << 12) | art.Index;
            },
            ObjectName: handle => handle == dude ? player.Choice.Character.Name : player.Inventory.HostName(handle - 1),
            Equipment: player.Inventory.ScriptEquipment(), AnimationBusy: AnimationBusy, CanWalk: player.ActorMotion.CanWalk, Metarule: player.Metarule, WorldRule: player.WorldRule, Prototype: player.PrototypeData, DeclaredElsewhere: player.Catalog.SharesVariable,
            ActorQueries: new ClassicSight(player, objects, stats), DaysSinceVisited: player.DaysSinceVisited, CanPlaceActor: player.CanPlaceActor)
        with
        {
            Skills = skills,
            Sneaking = player.Sneaking,
            InterfaceDisabled = player.Progress.InterfaceDisabled,
            Progress = new(player.Experience, player.Progress.UnspentSkillPoints),
            TravelVariable = player.TravelVariable,
            TargetObject = Applied?.Target ?? 0,
            UsedItem = Applied?.Item ?? 0,
            UsedSkill = Applied?.Skill ?? -1,
            Calendar = Calendar,
            CharacterSound = (handle, animation, effect) => ClassicSoundNames.Character(player, handle, animation, effect),
            WeaponSound = (effect, weapon, mode, target) => ClassicSoundNames.Weapon(player, effect, weapon, mode, target),
            TownMapCommand = player.Choice.Campaign == "fallout-1",
        };
        // Any event of any object may open a conversation; while one is open only its answers continue it.
        var talking = answering || Conversation is null;
        ClassicConversation? dialogue = null;
        ClassicIntProcedureResult result;
        if (talking)
            (result, dialogue) = ClassicConversation.Execute(self - 1, player.Choice.Campaign, program, state, context,
                world, player.RandomContract, _messages, stats[(dude, 4)], Conversation, dialogueChoice, action, initializeModule);
        else
            result = ClassicIntEvents.Execute(program, player.Choice.Campaign, action, state, context, world, player.RandomContract,
                initializeModule: initializeModule);
        var changed = result.WorldObjects;
        // A second conversation cannot begin inside one that is still open.
        if (!talking) changed = changed with { DialogueStart = null, DialogueReplies = [], DialogueOptions = [], DialogueReady = false };
        // Words need something to float over, and a colour nobody defined is the ordinary one.
        result = result with
        {
            WorldObjects = changed,
            MessageEffects = [.. result.MessageEffects.Where(row => row.Text is not null && (row.ObjectHandle is not { } handle || changed.Objects.ContainsKey(handle)))
                .Select(row => row.Color is < -2 or > 12 ? row with { Color = 0 } : row)],
        };
        Action? placement = null;
        var movements = changed.Movements;
        // An immediate relocation has a destination floor and no gait.
        foreach (var handle in movements.Where(move => move is { Speed: null, DestinationElevation: not null })
            .Select(move => move.ObjectHandle).Distinct().ToArray())
        {
            // Something created by this event is simply born where it was put.
            if (changed.CreatedObjects.ContainsKey(handle))
            {
                movements = movements.Where(move => move.ObjectHandle != handle).ToArray();
                continue;
            }
            if (player.Actors is not { } actors || !objects.ContainsKey(handle) || !changed.Objects.TryGetValue(handle, out var moved))
                throw new NotSupportedException("A script relocates an object without its runtime owner.");
            placement += handle == dude ? player.PrepareRelocation(moved)
                : actors.PreparePlacement(level.Objects.TopLevelObjects.Single(item => item.Serial == handle - 1), moved);
            objects[handle] = moved;
            movements = movements.Where(move => move.ObjectHandle != handle).ToArray();
        }
        // Any event may show or hide a placed object, including another one, or do away with it wherever it stands.
        foreach (var (handle, live) in changed.Objects.Where(item => objects.TryGetValue(item.Key, out var known) && known != item.Value &&
            (changed.Destroyed.Contains(item.Key) || known with { Visible = item.Value.Visible } == item.Value)).ToArray())
        {
            if (level.Objects.TopLevelObjects.SingleOrDefault(item => item.Serial == handle - 1) is not { } source || player.Actors is not { } owner) continue;
            placement += owner.PreparePlacement(source, live, changed.Destroyed.Contains(handle));
            objects[handle] = live;
        }
        foreach (var (handle, lid) in changed.Doors.Where(item => doors.GetValueOrDefault(item.Key) != item.Value && !_entries.ContainsKey(Key(level.Path, item.Key - 1))))
        {
            if (player.Actors is null) throw new NotSupportedException("A container changed before its runtime owner exists.");
            var container = level.Objects.TopLevelObjects.Single(item => item.Serial == handle - 1);
            placement += player.Actors.PrepareLid(container, lid.Open, lid.Locked);
        }
        var commitResidents = births.Prepare(changed);
        if (changed.Destroyed.Any(handle => objects[handle].Visible || player.Actors is null))
            throw new NotSupportedException("A destroyed object has no runtime owner.");
        var commitItems = player.Inventory.PrepareScriptItems(changed, births.Items, births.Born);
        var commitArrival = changed.MapStartOverride is { } start ? player.PrepareMapStart(start) : null;
        if (changed.LightLevel is { } asked) changed = changed with { LightLevel = Math.Clamp(asked, 0, 100) };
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
                LightLevel = null,
                DialogueSystemEntered = false
            }
        }, level.Path);
        if (changed.CombatActive != combatActive ||
            changed.Objects.Keys.Any(handle => !objects.ContainsKey(handle) && !changed.CreatedObjects.ContainsKey(handle) && context.Equipment?.Find(handle) is null) ||
            objects.Any(item => !changed.Objects.TryGetValue(item.Key, out var live) || live != item.Value) ||
            changed.Timers.CurrentTick < world.Timers.CurrentTick || changed.DialogueReplies.Count != 0 ||
            changed.DialogueOptions.Count != 0 || changed.DialogueReady)
            throw new NotSupportedException("Unbound script effect for " + program.Identity +
                $" objects={objects.Count}/{changed.Objects.Count} differences=" +
                string.Join(", ", objects.Where(entry => !changed.Objects.TryGetValue(entry.Key, out var updated) || entry.Value != updated)
                    .Take(2).Select(entry => $"{entry.Key}: {entry.Value} => {changed.Objects.GetValueOrDefault(entry.Key)}")) +
                $" overrides={changed.ScriptOverrides} doors=[{string.Join(", ", changed.Doors.Where(item => doors.GetValueOrDefault(item.Key) != item.Value).Select(item => item.Key + ":" + item.Value))}]" +
                $" dialogue={changed.DialogueReplies.Count + changed.DialogueOptions.Count} clock={changed.Timers.CurrentTick != world.Timers.CurrentTick}");
        // All effects must validate before either owner changes. The callback
        // prepares the entire command list before publishing its replacement.
        var doorChanges = PrepareDoorChanges(level.Path, result, use.States);
        var sounds = result.SoundEffects.Count == 0 ? null : player.Sounds.Prepare(result.SoundEffects);
        var commitTraits = player.Actors?.PrepareTraits(changed.TraitAssignments,
            born: changed.CreatedObjects.Values.Where(item => item.Source.Pid >> 24 == 1).Select(item => item.ObjectHandle).ToHashSet());
        var ordered = ClassicSequences.Owns(changed.AnimationCommands, movements, actorEvent);
        var commitWalks = ordered ? player.Sequences.Prepare(changed.AnimationCommands, movements)
            : player.ActorMotion.Prepare(movements, actorEvent ? changed.AnimationCommands : []);
        var commitEffects = player.PrepareEffects(changed.Effects, births.Born);
        player.ValidateRandomCommit(result.State.RandomState);
        if (!actorEvent)
            (acceptAnimations ?? throw new InvalidOperationException("Scenery animation owner is missing."))(ordered ? [] : changed.AnimationCommands);
        commitResidents?.Invoke();
        commitArrival?.Invoke();
        commitItems?.Invoke();
        placement?.Invoke();
        commitTraits?.Invoke();
        commitWalks();
        if (sounds is not null) player.Sounds.Commit(sounds);
        doorChanges();
        foreach (var used in use.Later) player.UseLater(used);
        _timers = Owned(level.Path, changed.Timers);
        player.CommitRandom(result.State.RandomState);
        _globals = new(result.State.GlobalVariables);
        _mapVariables[level.Path] = new(result.State.MapVariables);
        _externals = new(result.ExternalVariables, StringComparer.Ordinal);
        _externalOwners = new(result.ExternalOwners, StringComparer.Ordinal);
        if (talking)
        {
            Conversation = dialogue;
            _speaker = dialogue is null ? null : new(row, program, result.State with { RandomState = null }, action, actorEvent, fixedParameter, sourceObject,
                acceptAnimations, spatial, requestElevator, Applied);
        }
        if (changed.DialogueSystemEntered && row is not null && !IsDoor(row)) player.RequestTalk(row.Serial);
        if (row is not null && changed.LightLevel is { } light) player.SetMapLight(light);
        PublishMessages(result.MessageEffects);
        commitEffects?.Invoke();
        foreach (var attack in changed.AttackRequests) player.Combat.RequestAttack(attack.ActorHandle, attack.TargetHandle);
        if (!doors.OrderBy(item => item.Key).SequenceEqual(changed.Doors.OrderBy(item => item.Key)))
            PassageChanged?.Invoke();
        return result with { State = result.State with { RandomState = null } };
    }

    // Source map scripts have an internal system-script object, not a
    // presented actor or hand-placed gameplay entity.
    internal const int MapController = int.MaxValue - 1;
    // What an explosion is to the scripts of whatever it damages.
    internal const int Explosion = int.MaxValue - 2;
    // Every tripwire is an object of its own to its script. Its handle comes from its number on the map, so that a save can name it.
    private const int MostTripwires = 4096;
    internal const int FirstTripwire = Explosion - MostTripwires;
    internal static int Tripwire(uint script) => (script & 0xffffff) is var number && number < MostTripwires ? FirstTripwire + (int)number
        : throw new InvalidDataException($"Tripwire {script:x8} has a number beyond the {MostTripwires} a map can hold.");
    // Both games start on the middle of three settings, and there is no menu to change it yet.
    private const int NormalDifficulty = 1;

    private (int Year, int Month, int Day) Calendar(long tick) => ClassicIntCalendar.Date(player.Choice.Campaign,
        TimerContract ?? throw new NotSupportedException("The campaign clock is unavailable."), tick);

    /// <summary>What is being used on what while a use event runs.</summary>
    internal (int Target, int Item, int Skill)? Applied { get; set; }

    /// <summary>Lets a program answer a blow, told what the blow was made with or, when it struck the blow itself, whom it hit.</summary>
    internal void AnswerBlow(int target, Action answer)
    {
        var applied = Applied;
        Applied = (target, 0, -1);
        try { answer(); }
        finally { Applied = applied; }
    }

    internal void Notify(string message) => _pendingMessages.Enqueue(message);

    /// <summary>What a map holds, kept until something on it is placed, hidden or created.</summary>
    private sealed record Residents(ClassicMapLevel Level, Dictionary<int, ClassicIntWorldObject> Objects, Dictionary<int, Fallout1NativeMapObject> Actors,
        Dictionary<int, ClassicIntDoorObjectState> Lids);
    private Residents? _census;
    private Residents Census(ClassicMapLevel level)
    {
        if (_census is { } known && ReferenceEquals(known.Level, level)) return known;
        var rows = level.Objects.TopLevelObjects;
        return _census = new(level,
            rows.ToDictionary(item => item.Serial + 1, item => new ClassicIntWorldObject(item.Serial + 1, item.Pid, player.ActorMotion.Tile(level.Path, item), item.Elevation, (item.Flags & 1) == 0)),
            rows.Where(item => item.Prototype.ObjectType == 1).ToDictionary(item => item.Serial),
            rows.Where(item => item.Prototype is { ObjectType: 0, Subtype: 1 }).ToDictionary(container => container.Serial + 1,
                container => new ClassicIntDoorObjectState(container.Frame != 0 || (container.InstanceFlags & 1) != 0, (container.InstanceFlags & 0x02000000) != 0)));
    }

    private (string Map, int Count, string[] Keys) _doorKeys = ("", 0, []);
    private string[] DoorKeys(string map)
    {
        if (_doorKeys.Map != map || _doorKeys.Count != _entries.Count)
            _doorKeys = (map, _entries.Count, [.. _entries.Where(row => row.Value.Definition.Level.Path == map).Select(row => row.Key)]);
        return _doorKeys.Keys;
    }

    private ClassicAnswers<(int Object, int Stat)> ScriptStats(Residents census, int? speaker = null, int? proposed = null)
    {
        Dictionary<(int, int), int>? own = null;
        return new(key =>
        {
            if (key.Object == int.MaxValue) return (own ??= player.ScriptStats()).TryGetValue(key, out var mine) ? mine : null;
            if (!census.Actors.TryGetValue(key.Object - 1, out var actor)) return null;
            if (key.Stat == 35) return actor.Serial == speaker && proposed is { } health ? health : player.Combat.ActorHitPoints(actor.Serial) ?? actor.InstanceValues[8];
            // Poison and radiation build up in the player alone.
            if (key.Stat is 36 or 37) return 0;
            var values = ResidentValues(actor.Prototype.LogicalPath!).Stats;
            return key.Stat >= 0 && key.Stat < values.Length ? values[key.Stat] : null;
        });
    }

    private ClassicAnswers<(int Object, int Skill)> ScriptSkills(Residents census)
    {
        int[]? own = null;
        return new(key =>
        {
            var values = key.Object == int.MaxValue ? own ??= player.EffectiveSkills()
                : census.Actors.TryGetValue(key.Object - 1, out var actor) ? ResidentValues(actor.Prototype.LogicalPath!).Skills : null;
            return values is not null && key.Skill >= 0 && key.Skill < values.Length ? values[key.Skill] : null;
        });
    }

    private ClassicAnswers<(int Rule, int Argument)> Metarules(Residents census)
    {
        var known = Metarules();
        // Rule 18 asks whether a drug is still at work. Only the player's drugs last.
        return new(key => known.TryGetValue(key, out var value) ? value : key.Rule == 18 && census.Actors.ContainsKey(key.Argument - 1) ? 0 : null);
    }

    private Dictionary<(int, int), int> Metarules()
    {
        // These events run on a live session. Cold restoration validates the
        // retained prefix without reissuing map-enter, so nothing is loading.
        var rules = new Dictionary<(int, int), int> { [(14, 0)] = player.FirstVisit ? 1 : 0, [(22, 0)] = 0, [(18, int.MaxValue)] = player.Progress.DrugWaves.Length > 0 ? 1 : 0 };
        if (player.WorldPosition is { } at)
        {
            rules[(44, 0)] = at.X;
            rules[(45, 0)] = at.Y;
        }
        return rules;
    }

    private bool AnimationBusy(int handle)
    {
        if (player.Sequences.Busy(handle)) return true;
        if (handle == int.MaxValue) return player.Moving;
        var serial = handle - 1;
        return player.ActorMotion.Moving(serial) || player.Combat.ActorActionPose(serial) is not null && !player.Combat.Dead(serial) ||
            _entries.TryGetValue(Key(player.MapPath, serial), out var door) && door.Pose.Direction != 0 ||
            player.Animations?.Running(serial) == true;
    }

    // Script events are delivered to whichever owner holds the object's program.
    // An event for something without a script has nobody to wake.
    private ClassicIntTimerState Owned(string map, ClassicIntTimerState timers) => timers.Pending.All(row => OwnsTimer(map, row.TargetHandle)) ? timers
        : timers with { Pending = timers.Pending.Where(row => OwnsTimer(map, row.TargetHandle)).ToArray() };

    private bool OwnsTimer(string map, int handle)
    {
        if (handle == MapController) return true;
        var level = player.Level;
        if (level.Path != map) return false;
        if (player.Spatial.Owner(handle) is not null) return true;
        if (!ReferenceEquals(_timerLevel, level))
        {
            var slots = level.BoundScripts.Select(slot => (slot.ScriptId, slot.ObjectId)).ToHashSet();
            _timerOwners = level.Objects.TopLevelObjects.Where(row => slots.Contains((row.ScriptId, row.ObjectId))).Select(row => row.Serial + 1).ToHashSet();
            _timerLevel = level;
        }
        return _timerOwners.Contains(handle);
    }
    private ClassicMapLevel? _timerLevel;
    private HashSet<int> _timerOwners = [];

    private (int Year, int Month, int Day)? Today => TimerContract is { } clock
        ? ClassicIntCalendar.Date(player.Choice.Campaign, clock, _timers.CurrentTick) : null;

    // Every event can ask about any resident or the player. Source MAP words
    // supply the AI packet, team and facing until a script assigns another.
    private ClassicAnswers<(int Type, int Object, int Trait)> ScriptTraits(ClassicMapLevel level)
    {
        var census = Census(level);
        return new(key =>
        {
            if (key.Object == int.MaxValue)
                return key.Type switch
                {
                    0 => player.Progress.Perks.TryGetValue(key.Trait, out var rank) ? rank : null,
                    // The player follows no combat habits and belongs to the first team.
                    1 => key.Trait switch { 10 => player.Rotation, 5 or 6 => 0, _ => null },
                    2 when key.Trait is >= 0 and < 16 => player.Choice.Character.Traits.Contains(key.Trait) ? 1 : 0,
                    _ => null,
                };
            // Doors enter before the actor owner exists; nothing is assigned yet.
            if (key.Type == 1 && player.Actors?.Trait(level.Path, key.Object - 1, key.Trait, int.MinValue) is { } assigned and not int.MinValue) return assigned;
            if (key.Type != 1 || !census.Actors.TryGetValue(key.Object - 1, out var actor) || actor.InstanceValues.Count != 11) return null;
            var instance = ClassicCritterInstance.Read(actor);
            return key.Trait switch
            {
                5 => instance.AiPacket,
                6 => instance.Team,
                ClassicIntScriptEffects.FleeTrait => (instance.Maneuver & 4) != 0 ? 1 : 0,
                10 => player.ActorMotion.Rotation(level.Path, actor),
                _ => null,
            };
        });
    }

    private ClassicIntProcedureState InitialState(ClassicDoorDefinition definition)
    {
        if (!_mapVariables.TryGetValue(definition.Level.Path, out var variables))
            _mapVariables.Add(definition.Level.Path, variables = ClassicCampaignInitialization.MapVariables(player.Catalog.Read(definition.Level.Path, out _)));
        if (definition.Level.Residents.Any(row => row.Object.Serial == definition.Object.Serial)) return InitialSceneryState(definition.Level, definition.Object);
        var slot = definition.Level.Map.LiveScripts.Single(row => row.ScriptId == definition.Object.ScriptId);
        var bytes = player.Catalog.Read(definition.Level.Path, out _);
        var localOffset = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 24));
        var count = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 28));
        var locals = ClassicMapScriptLocals.Read(bytes, localOffset, count);
        return new(new Dictionary<int, int>(), new Dictionary<int, int>(), locals, variables, _globals, [], null);
    }

    /// <summary>Runs one event of a door's own program and publishes everything it did.</summary>
    private ClassicIntProcedureResult Run(Entry entry, int action, ClassicIntTimerState? timerState = null, int? fixedParameter = null, bool initializeModule = false, int source = int.MaxValue)
    {
        var door = entry.Definition.Object;
        var key = Key(entry.Definition.Level.Path, door.Serial);
        var result = WorldScriptEvent(entry.Definition.Level, door, entry.Definition.Program!, entry.State!, action, initializeModule,
            player.CombatActive?.Invoke(), commands =>
            {
                if (commands.Count != 0) (player.Animations ?? throw new NotSupportedException("A door animates scenery before the map is ready.")).AcceptEventCommands(commands);
            }, fixedParameter: fixedParameter, sourceObject: action == 22 ? 0 : source, timerState: timerState);
        _entries[key] = _entries[key] with { State = result.State, Failure = null };
        Keep(state => _entries[key] = _entries[key] with { State = state });
        return result;
    }

    // One script using another object runs that object's program inside its own unpublished event.
    private ClassicIntProcedureResult Invoke(Entry entry, int action, ClassicIntWorldObjectState world,
        IReadOnlyDictionary<string, int> externals, UseTransaction transaction, int? fixedParameter, int sourceObject, int budget,
        IReadOnlyDictionary<string, string> externalOwners, bool initializeModule = false)
    {
        const int dude = int.MaxValue;
        var state = entry.State!;
        var level = entry.Definition.Level;
        var census = Census(level);
        var stats = ScriptStats(census);
        var game = new ClassicIntExpressionContext(state.ProgramVariables, state.LocalVariables, state.ScriptLocalVariables,
            state.MapVariables, state.GlobalVariables, dude, entry.Definition.Object.Serial + 1, NormalDifficulty, NormalDifficulty,
            stats, Metarules(census), new Dictionary<int, int>(),
            new Dictionary<(int, int), int>(), externals, TimerContract is null ? null : ClassicIntTimerOwner.ScriptTime(world.Timers.CurrentTick),
            TimerContract is { } clock ? ClassicIntTimerOwner.GameTimeHour(clock, world.Timers.CurrentTick) : null, Today?.Month,
            new ClassicIntObjectHandleTable(new Dictionary<ClassicIntObjectCreation, int>()), SourceObject: sourceObject,
            TimerContract: TimerContract, FixedParameter: fixedParameter, Traits: ScriptTraits(level), Day: Today?.Day,
            CurrentMapIndex: level.Map.MapIndex, ScriptAction: action, MessageSource: _messages, ObjectUse: transaction, ExternalOwners: externalOwners,
            Equipment: player.Inventory.ScriptEquipment(), AnimationBusy: AnimationBusy, CanWalk: player.ActorMotion.CanWalk, Metarule: player.Metarule, WorldRule: player.WorldRule, Prototype: player.PrototypeData, DeclaredElsewhere: player.Catalog.SharesVariable,
            DaysSinceVisited: player.DaysSinceVisited)
        {
            Skills = ScriptSkills(census),
            Sneaking = player.Sneaking,
            InterfaceDisabled = player.Progress.InterfaceDisabled,
            Progress = new(player.Experience, player.Progress.UnspentSkillPoints),
            TravelVariable = player.TravelVariable,
            TargetObject = Applied?.Target ?? 0,
            UsedItem = Applied?.Item ?? 0,
            UsedSkill = Applied?.Skill ?? -1,
            Calendar = Calendar,
        };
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
            world.Movements.Count != 0 || world.TraitAssignments.Count != 0 ||
            world.HeldItems.Count != 0 || world.CurrencyGrants.Count != 0 || world.Destroyed.Count != 0 ||
            world.DialogueSystemEntered || world.DialogueStart is not null || world.LightLevel is not null)
            throw new NotSupportedException("Source event requires runtime effect owners: " +
                $"animation={world.AnimationCommands.Count}, messages={result.MessageEffects.Count}, sounds={result.SoundEffects.Count}, " +
                $"created={world.CreatedObjects.Count}, inventory={world.Inventory.Count + world.HeldItems.Count + world.CurrencyGrants.Count}, destroyed={world.Destroyed.Count}, mapStart={world.MapStartOverride is not null}, " +
                $"moves=[{string.Join(';', world.Movements.Select(row => row.ObjectHandle + "->" + row.DestinationTile + "/" + row.Speed))}], " +
                $"traits={world.TraitAssignments.Count}, dialogue={world.DialogueSystemEntered || world.DialogueStart is not null}, light={world.LightLevel}.");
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

    internal void DispatchMapUpdate(int serial)
    {
        var entry = Get(serial);
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        if (entry.Definition.Program is null || !ClassicIntEvents.HasHandler(entry.Definition.Program, player.Choice.Campaign, 23)) return;
        if (entry.State is null) throw new NotSupportedException("Door has no completed startup state.");
        _ = Run(entry, 23);
    }

    internal void Use(int serial)
    {
        var entry = Get(serial);
        var source = entry.Definition.Object;
        if (player.Moving || source.Elevation != player.Elevation || ClassicHexGrid.Distance(player.Tile, source.Tile) > 1 || !player.Actors.Visible(player.MapPath, source))
            throw new InvalidOperationException("Move next to the door first.");
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        if (entry.Pose.Direction != 0) throw new InvalidOperationException("The door is moving.");
        if (entry.Definition.Program is not null)
        {
            if (Run(entry, 6).WorldObjects.ScriptOverrides) return;
            entry = Get(serial);
        }
        if (!entry.Definition.CanUse) throw new InvalidOperationException("This door requires its control or another source interaction.");
        if (entry.Pose.Locked) throw new InvalidOperationException("The door is locked.");
        if (entry.Pose.Open) CheckClear(source);
        _entries[Key(player.MapPath, serial)] = entry with { Pose = entry.Pose with { Open = !entry.Pose.Open, Direction = entry.Pose.Open ? -1 : 1, Elapsed = 0 } };
        FrameChanged?.Invoke(serial);
        PassageChanged?.Invoke();
    }

    internal void Examine(int serial)
    {
        var entry = Get(serial);
        var source = entry.Definition.Object;
        if (source.Elevation != player.Elevation || !player.Actors.Visible(player.MapPath, source))
            throw new InvalidOperationException("That door is not visible on this level.");
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        if (entry.Definition.Program is not null)
        {
            if (Run(entry, 3).WorldObjects.ScriptOverrides) return;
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
            var pose = entry.Pose;
            var elapsed = pose.Elapsed + delta;
            var frame = pose.Frame;
            while (elapsed >= 1.0 / entry.Definition.Fps && frame != (pose.Open ? entry.Definition.Frames - 1 : 0))
            {
                elapsed -= 1.0 / entry.Definition.Fps;
                frame += pose.Direction;
            }
            var done = frame == (pose.Open ? entry.Definition.Frames - 1 : 0);
            var next = pose with { Frame = frame, Direction = done ? 0 : pose.Direction, Elapsed = done ? 0 : elapsed };
            _entries[Key(player.MapPath, entry.Definition.Object.Serial)] = entry with { Pose = next };
            if (frame != pose.Frame) FrameChanged?.Invoke(entry.Definition.Object.Serial);
            if (pose.Blocked(entry.Definition) != next.Blocked(entry.Definition)) PassageChanged?.Invoke();
        }
        AdvanceScriptTime(delta);
        player.Actors.Heartbeat(delta);
        player.SettleConsequences();
        player.Sequences.Advance(delta);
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
            var definition = ReadDefinition(player.Catalog, level, source);
            var pose = row.Pose;
            if (definition.Identity != row.Identity || pose.Frame < 0 || pose.Frame >= definition.Frames || pose.Direction is < -1 or > 1 ||
                !double.IsFinite(pose.Elapsed) || pose.Elapsed < 0 || pose.Elapsed >= 1.0 / definition.Fps ||
                pose.Direction == 0 && (pose.Frame != (pose.Open ? definition.Frames - 1 : 0) && pose.Frame != source.Frame || pose.Elapsed != 0) ||
                pose.Direction != 0 && pose.Direction != (pose.Open ? 1 : -1) || row.ScriptState?.ValueStack.Count > 0 ||
                row.ScriptState?.RandomState is not null || (definition.Program is null && row.ScriptState is not null) ||
                (definition.Program is not null && row.ScriptState is null && row.Failure is null) ||
                !restored.TryAdd(Key(row.Map, row.Serial), new(definition, pose, row.ScriptState, row.Failure)))
                throw new InvalidDataException("Saved door/script state no longer matches its source.");
        }
        _entries.Clear();
        foreach (var (key, entry) in restored) _entries.Add(key, entry);
        _externals = new(save.Externals, StringComparer.Ordinal);
        _globals = new(save.Globals);
        _externalOwners = new(owners, StringComparer.Ordinal);
        _mapVariables = save.MapVariables.ToDictionary(row => row.Key, row => new Dictionary<int, int>(row.Value), StringComparer.Ordinal);
        RestoreClock(save.Clock);
        Enter();
        PassageChanged?.Invoke();
    }
}
