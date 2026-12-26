using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicActorScriptSave(string Map, string MapSha256, int Serial, string Program,
    string ProgramSha256, ClassicIntProcedureState State, int[] Events, string? Failure, bool Retired = false);
internal sealed record ClassicActorPlacement(string Map, string MapSha256, int Serial, int Pid, bool Visible, int Tile, int Elevation, bool Destroyed = false, bool? Locked = null, int? Lid = null, int? Rotation = null);
internal sealed record ClassicActorScriptsSave(ClassicActorScriptSave[] Entries,
    IReadOnlyDictionary<string, ClassicIntTraitAssignment[]> Traits, ClassicActorWalk[]? Walks = null,
    ClassicResidentBatch[]? Created = null, ClassicActorPlacement[]? Placement = null);

/// <summary>Source actor event prefixes. Shared globals, timers and RNG remain in DoorWorld/session.</summary>
internal sealed class ClassicActorScripts(ClassicPlayerSession player)
{
    private sealed record Entry(ClassicMapLevel Level, Fallout1NativeMapObject Source, ClassicIntProgram Program,
        string Path, string Hash, ClassicIntProcedureState State, int[] Events, string? Failure, bool Retired = false);
    private readonly Dictionary<string, Entry> _entries = new(StringComparer.Ordinal);
    private readonly Dictionary<(string Map, int Serial), ClassicActorPlacement> _placements = [];
    internal event Action<int>? VisibilityChanged;
    internal bool Visible(string map, Fallout1NativeMapObject actor) =>
        _placements.TryGetValue((map, actor.Serial), out var state) ? state.Visible : (actor.Flags & 1) == 0;
    internal int Tile(string map, Fallout1NativeMapObject actor) =>
        _placements.TryGetValue((map, actor.Serial), out var state) ? state.Tile : actor.Tile;
    internal ClassicMapLevel Project(ClassicMapLevel level)
    {
        if (!_placements.Keys.Any(row => row.Map == level.Path)) return level;
        return level with
        {
            Objects = level.Objects with
            {
                TopLevelObjects = level.Objects.TopLevelObjects.Select(actor =>
                    _placements.TryGetValue((level.Path, actor.Serial), out var state)
                        ? actor with
                        {
                            Tile = state.Tile,
                            Rotation = state.Rotation ?? actor.Rotation,
                            Elevation = state.Elevation,
                            Flags = state.Visible ? actor.Flags & ~1u : actor.Flags | 1u,
                            InstanceFlags = Lid(state.Lid, state.Locked is { } locked ? actor.InstanceFlags & ~0x02000000u | (locked ? 0x02000000u : 0) : actor.InstanceFlags),
                            Frame = state.Lid ?? actor.Frame,
                        } : actor).ToArray()
            }
        };
    }

    internal void Turn(int serial, int rotation)
    {
        var key = (player.MapPath, serial);
        var row = player.Level.Objects.TopLevelObjects.Single(item => item.Serial == serial);
        _placements[key] = (_placements.GetValueOrDefault(key) ?? new(key.MapPath, player.Level.Sha256, serial, row.Pid, (row.Flags & 1) == 0, row.Tile, row.Elevation)) with { Rotation = rotation };
        player.RefreshResidents();
    }

    private static uint Lid(int? frame, uint flags) => frame is null ? flags : frame == 0 ? flags & ~1u : flags | 1u;

    internal Action PrepareLid(Fallout1NativeMapObject container, bool open, bool locked)
    {
        if (container.Prototype is not { ObjectType: 0, Subtype: 1 }) throw new NotSupportedException("A script locks an object that has no lock.");
        var key = (player.MapPath, container.Serial);
        var sha256 = player.Level.Sha256;
        // An open container rests on the last picture of its lid.
        var frame = !open ? 0 : Math.Max(1, Fallout1NativeFrmReader.ReadFirstFrame(player.Catalog.Read(
            Fallout1NativePrototypeReader.ResolveArt(player.Catalog, container.Fid), out _)).FramesPerDirection - 1);
        return () =>
        {
            _placements[key] = (_placements.GetValueOrDefault(key) ?? new(key.MapPath, sha256, container.Serial, container.Pid,
                (container.Flags & 1) == 0, container.Tile, container.Elevation)) with
            { Locked = locked, Lid = open == (container.Frame != 0 || (container.InstanceFlags & 1) != 0) ? null : frame };
            player.RefreshResidents();
        };
    }

    // A destroyed object is gone for good: hidden, and deaf to every event.
    internal bool Destroyed(string map, int serial) => _placements.TryGetValue((map, serial), out var state) && state.Destroyed;

    // Characters, crates and scenery can be moved by a script; loose items and doors have their own owners.
    private static bool CanStandElsewhere(Fallout1NativeMapObject thing) => thing.Prototype is not { ObjectType: 0, Subtype: not 1 } && !ClassicDoorWorld.IsDoor(thing);
    /// <summary>Takes somebody met on the road out of the world for good.</summary>
    internal void Discard(ClassicMapLevel level, Fallout1NativeMapObject body) => _placements[(level.Path, body.Serial)] =
        new(level.Path, level.Sha256, body.Serial, body.Pid, false, Math.Clamp(body.Tile, 0, ClassicHexGrid.Count - 1), body.Elevation, true);

    internal Action PreparePlacement(Fallout1NativeMapObject actor, ClassicIntWorldObject target, bool destroyed = false)
    {
        if (actor.Prototype.ObjectType is 0 or 2 or 3 or 5)
        {
            if (target.Handle != actor.Serial + 1 || target.Pid != actor.Pid ||
                (target.Tile != actor.Tile || target.Elevation != actor.Elevation) && !destroyed && (!CanStandElsewhere(actor) ||
                target.Tile is < 0 or >= ClassicHexGrid.Count || !player.Level.Map.Elevations.ContainsKey(target.Elevation)))
                throw new NotSupportedException($"Moving placed object {actor.Pid:x8} from {actor.Tile} to {target.Tile} requires its own world owner.");
            var hidden = new ClassicActorPlacement(player.MapPath, player.Level.Sha256, actor.Serial, actor.Pid, target.Visible, target.Tile, target.Elevation, destroyed);
            return () =>
            {
                _placements[(hidden.Map, actor.Serial)] = _placements.TryGetValue((hidden.Map, actor.Serial), out var known)
                    ? hidden with { Locked = known.Locked, Lid = known.Lid, Rotation = known.Rotation } : hidden;
                player.RefreshResidents();
                VisibilityChanged?.Invoke(actor.Serial);
            };
        }
        if (actor.Prototype.ObjectType != 1) throw new NotSupportedException("A script moves an object of an unknown kind.");
        var map = player.MapPath;
        // A move to a floor or hex the map does not have fails, and whoever it was for stays put.
        if (target.Tile is < 0 or >= ClassicHexGrid.Count || !player.Level.Map.Elevations.ContainsKey(target.Elevation))
            target = target with { Tile = player.ActorMotion.Tile(map, actor), Elevation = actor.Elevation };
        if (target.Tile is < 0 or >= ClassicHexGrid.Count || !player.Level.Map.Elevations.ContainsKey(target.Elevation) ||
            target.Handle != actor.Serial + 1 || target.Pid != actor.Pid)
            throw new NotSupportedException("A script moves a character outside its map.");
        var state = new ClassicActorPlacement(map, player.Level.Sha256, actor.Serial, actor.Pid, target.Visible, target.Tile, target.Elevation, destroyed);
        return () =>
        {
            player.ActorMotion.Halt(actor.Serial);
            player.ActorMotion.Relocate(actor, target.Tile);
            _placements[(map, actor.Serial)] = state;
            player.RefreshResidents();
            VisibilityChanged?.Invoke(actor.Serial);
        };
    }
    private readonly Dictionary<(string Map, int Handle, int Type, int Trait), ClassicIntTraitAssignment> _traits = [];
    private static string Key(string map, int serial) => map + ":" + serial;
    internal IEnumerable<string> Failures => _entries.Values.Where(row => row.Level.Path == player.MapPath && row.Failure is not null).Select(row => row.Failure!).Concat(_missing);
    // Characters whose program the installed game does not contain.
    private readonly HashSet<string> _missing = new(StringComparer.Ordinal);
    internal bool Contains(int serial) => _entries.TryGetValue(Key(player.MapPath, serial), out var entry) && !entry.Retired && !Destroyed(player.MapPath, serial);
    internal void Retire(int serial)
    {
        var key = Key(player.MapPath, serial);
        if (_entries.TryGetValue(key, out var entry)) _entries[key] = entry with { Retired = true };
    }
    internal int Trait(int serial, int trait, int fallback) => Trait(player.MapPath, serial, trait, fallback);
    internal int Trait(string map, int serial, int trait, int fallback) => _traits.TryGetValue((map, serial + 1, 1, trait), out var value) ? value.Amount : fallback;

    private Entry Read(ClassicMapLevel level, Fallout1NativeMapObject source)
    {
        var slot = level.BoundScripts.Single(row => row.ScriptId == source.ScriptId && row.ObjectId == source.ObjectId);
        var path = player.Catalog.ScriptPath(slot.ScriptProgramIndex);
        var (program, hash) = player.Catalog.Script(path);
        return new(level, source, program, path, hash,
            player.Doors.InitialSceneryState(level, source), [], null);
    }

    internal void Enter()
    {
        var sources = player.Level.BoundScripts.Select(slot => player.Level.Objects.TopLevelObjects.SingleOrDefault(row =>
            row.ScriptId == slot.ScriptId && row.ObjectId == slot.ObjectId && row.Prototype.ObjectType == 1)).Where(row => row is not null).ToArray();
        foreach (var source in sources)
        {
            var key = Key(player.MapPath, source!.Serial);
            if (_entries.ContainsKey(key)) continue;
            try { _entries.Add(key, Read(player.Level, source)); }
            catch (FileNotFoundException error) { _missing.Add($"Actor {source.Serial}: {error.Message}"); }
        }
        foreach (var source in sources)
            if (_entries.TryGetValue(Key(player.MapPath, source!.Serial), out var fresh) && fresh.Events.Length == 0) TryDispatch(source.Serial, 1, initialize: true);
        foreach (var source in sources)
            if (_entries.TryGetValue(Key(player.MapPath, source!.Serial), out var ready) && ready is { Failure: null, Retired: false }) TryDispatch(source.Serial, 15);
    }

    /// <summary>Everybody still here hears the player leave.</summary>
    internal void Leave()
    {
        foreach (var serial in player.Level.Objects.TopLevelObjects.Select(row => row.Serial).Where(Contains).ToArray())
            if (_entries.TryGetValue(Key(player.MapPath, serial), out var entry) && entry is { Failure: null, Retired: false } && !player.Combat.Dead(serial)) TryDispatch(serial, 16);
    }

    /// <summary>Starts the scripts of characters that appeared since the map was entered.</summary>
    internal void EnterCreated()
    {
        foreach (var resident in player.Level.Residents.Where(row => row.ScriptIndex >= 0 && row.Object.Prototype.ObjectType == 1 &&
            !_entries.ContainsKey(Key(player.MapPath, row.Object.Serial))).ToArray())
        {
            var source = player.Level.Objects.TopLevelObjects.Single(row => row.Serial == resident.Object.Serial);
            _entries.Add(Key(player.MapPath, source.Serial), Read(player.Level, source));
            TryDispatch(source.Serial, 1, initialize: true);
        }
    }

    private const double HeartbeatSeconds = 1.0 / 30;
    private double _heartbeat;
    private int _nextHeartbeat;

    /// <summary>Residents think in turn, one at each beat, while nobody fights or talks.</summary>
    internal void Heartbeat(double delta)
    {
        if (player.Combat.Active != false || player.Doors.Conversation is not null || player.HitPoints <= 0) return;
        _heartbeat = Math.Min(_heartbeat + delta, 0.25);
        if (_heartbeat < HeartbeatSeconds) return;
        var residents = player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 && row.ScriptId != uint.MaxValue).ToArray();
        for (; _heartbeat >= HeartbeatSeconds; _heartbeat -= HeartbeatSeconds)
        {
            if (residents.Length == 0) continue;
            var serial = residents[_nextHeartbeat++ % residents.Length].Serial;
            if (player.Doors.Conversation is not null || !Contains(serial) || player.Combat.Dead(serial) ||
                _entries[Key(player.MapPath, serial)] is not { Failure: null } entry ||
                !ClassicIntEvents.HasHandler(entry.Program, player.Choice.Campaign, 12)) continue;
            TryDispatch(serial, 12);
        }
    }

    internal void RequireReady(int serial)
    {
        var source = player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        if (source.ScriptId == uint.MaxValue) return;
        if (!_entries.TryGetValue(Key(player.MapPath, serial), out var entry) || entry.Failure is not null || entry.Retired || entry.Events.Length == 0)
            throw new NotSupportedException(entry?.Failure ?? "Actor has not completed source startup/map entry.");
    }

    internal void Talk(int serial, bool called = false)
    {
        if (player.Doors.Conversation is not null) throw new InvalidOperationException("Finish the current conversation first.");
        player.Combat.RequireExploration();
        if (_entries.TryGetValue(Key(player.MapPath, serial), out var known) && known.Retired) throw new InvalidOperationException("There is nobody left to talk to.");
        RequireReady(serial);
        // Legacy modules route script_action through the normal index-one
        // fallback. Requiring a named talk_p_proc drops those conversations.
        if (!_entries.TryGetValue(Key(player.MapPath, serial), out var entry))
            throw new NotSupportedException("This actor has no source script.");
        var actor = entry.Source;
        if (called)
        {
            Dispatch(serial, 11, sourceObject: int.MaxValue);
            return;
        }
        if (player.Moving || !player.ActorMotion.Visible(actor) || actor.Elevation != player.Elevation ||
            !player.Combat.IsLivingTarget(serial) || ClassicHexGrid.Distance(player.Tile, player.ActorMotion.Tile(player.MapPath, actor)) > 1)
            throw new InvalidOperationException("Walk up to the speaker first.");
        Dispatch(serial, 11, sourceObject: int.MaxValue);
    }

    internal void Respond(ClassicConversation turn, int? choice)
    {
        player.Doors.Respond(turn, choice);
    }

    internal bool Dispatch(int serial, int action, int? fixedParameter = null, int sourceObject = 0,
        ClassicIntTimerState? timers = null, bool initialize = false, int? hitPoints = null)
    {
        var key = Key(player.MapPath, serial);
        if (!_entries.TryGetValue(key, out var entry) || entry.Retired || Destroyed(player.MapPath, serial)) return false;
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        try
        {
            var result = player.Doors.ActorEvent(entry.Level, entry.Source, entry.Program, entry.State,
                action, initialize, fixedParameter, sourceObject, timers, hitPoints);
            // A heartbeat repeats for as long as the map is open; one receipt says it ran.
            _entries[key] = entry with { State = result.State, Events = action == 12 && entry.Events.Contains(12) ? entry.Events : [.. entry.Events, action] };
            player.Doors.Keep(state => _entries[key] = _entries[key] with { State = state });
            return result.WorldObjects.ScriptOverrides;
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException)
        {
            if (action != 11) _entries[key] = entry with { Failure = $"Actor {serial} {ClassicIntEvents.Name(player.Choice.Campaign, action)}: {error.Message}" };
            throw;
        }
    }

    internal void ForgetFailure(int serial)
    {
        var key = Key(player.MapPath, serial);
        if (_entries.TryGetValue(key, out var entry)) _entries[key] = entry with { Failure = null };
    }

    internal void Offer(int serial, int action, int procedure)
    {
        var key = Key(player.MapPath, serial);
        var entry = _entries[key];
        player.Doors.OpenFor(serial, action, procedure, entry.Program, entry.State, true, state => _entries[key] = _entries[key] with { State = state });
    }

    /// <summary>A companion's memories and traits go with it, and nobody is left behind in its old place.</summary>
    internal void Succeed(string from, int serial, string to, int arrived, int tile, int elevation)
    {
        if (_entries.TryGetValue(Key(from, serial), out var before))
        {
            var level = player.Residents.Load(to);
            _entries[Key(to, arrived)] = Read(level, level.Objects.TopLevelObjects.Single(row => row.Serial == arrived)) with { State = before.State, Events = before.Events };
            _entries[Key(from, serial)] = before with { Retired = true };
        }
        foreach (var row in _traits.Where(row => row.Key.Map == from && row.Key.Handle == serial + 1).ToArray())
            _traits[(to, arrived + 1, row.Key.Type, row.Key.Trait)] = row.Value with { ObjectHandle = arrived + 1 };
        var old = player.Residents.Load(from);
        var was = old.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        _placements[(from, serial)] = new(from, old.Sha256, serial, was.Pid, false, Tile(from, was), was.Elevation, true);
        _placements[(to, arrived)] = new(to, player.Residents.Load(to).Sha256, arrived, was.Pid, true, tile, elevation);
        player.ActorMotion.Forget(to, arrived);
    }

    /// <summary>One of a character's own remembered values, zero when it has none.</summary>
    /// <summary>What everybody who follows this program remembers.</summary>
    internal IEnumerable<ClassicIntProcedureState> Memories(string program) => _entries.Values.Where(row => row.Program.Identity == program).Select(row => row.State);
    /// <summary>Whether anybody met so far with this program is still alive; nothing when nobody with it was met.</summary>
    internal bool? Living(string program)
    {
        var known = _entries.Where(row => row.Value.Program.Identity == program).ToArray();
        return known.Length == 0 ? null : known.Any(row => !row.Value.Retired && !Destroyed(row.Value.Level.Path, row.Value.Source.Serial) && !player.Combat.Dead(row.Value.Level.Path, row.Value.Source.Serial));
    }
    internal int Local(int serial, int index) => _entries.TryGetValue(Key(player.MapPath, serial), out var entry) ? entry.State.ScriptLocalVariables.GetValueOrDefault(index) : 0;

    /// <summary>Limbs somebody set are whole again.</summary>
    internal void Mend(int serial, int limbs) =>
        PrepareTraits([new(serial + 1, 1, ClassicIntInjury.Trait, Trait(player.MapPath, serial, ClassicIntInjury.Trait, 0) & ~limbs)])();

    internal ClassicIntProgram? Program(int serial) => _entries.TryGetValue(Key(player.MapPath, serial), out var entry) ? entry.Program : null;

    private void TryDispatch(int serial, int action, bool initialize = false)
    {
        try { Dispatch(serial, action, initialize: initialize); }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException) { }
    }

    internal Action PrepareTraits(IReadOnlyList<ClassicIntTraitAssignment> changes, string? map = null, IReadOnlySet<int>? born = null)
    {
        map ??= player.MapPath;
        if (changes.Any(row => row.ObjectHandle == int.MaxValue && row.TraitType == 1 && row.Trait == 10))
        {
            var facing = changes.Last(row => row.ObjectHandle == int.MaxValue && row.Trait == 10).Amount;
            var others = PrepareTraits(changes.Where(row => row.ObjectHandle != int.MaxValue || row.Trait != 10).ToArray(), map, born);
            return () =>
            {
                others();
                player.Face(facing);
            };
        }
        // Whoever is walking keeps looking where they go.
        changes = changes.Where(row => row.Trait != 10 || row.Amount is < 0 or >= 6 || map != player.MapPath || !player.ActorMotion.Moving(row.ObjectHandle - 1)).ToArray();
        foreach (var row in changes)
            if (born?.Contains(row.ObjectHandle) != true && !player.Residents.Load(map).Objects.TopLevelObjects.Any(actor => actor.Serial == row.ObjectHandle - 1 && actor.Prototype.ObjectType == 1) || row.TraitType != 1 || row.Trait is not (5 or 6 or 10 or ClassicIntInjury.Trait or ClassicIntScriptEffects.FleeTrait or ClassicIntScriptEffects.TruceTrait) ||
                row.Amount < 0 && row.Trait != 6 || row.Trait == ClassicIntInjury.Trait && (row.Amount & ~ClassicIntInjury.Mask) != 0 || row.Trait is ClassicIntScriptEffects.FleeTrait or ClassicIntScriptEffects.TruceTrait && row.Amount > 1 || row.Trait == 10 && (row.Amount >= 6 || map == player.MapPath && player.ActorMotion.Moving(row.ObjectHandle - 1)))
                throw new NotSupportedException($"Script changes trait {row.TraitType}/{row.Trait} to {row.Amount} on {row.ObjectHandle}, which has no owner.");
        return () =>
        {
            foreach (var row in changes) _traits[(map, row.ObjectHandle, row.TraitType, row.Trait)] = row;
            foreach (var row in changes.Where(row => row.Trait == 10)) player.ActorMotion.Rotate(map, row.ObjectHandle - 1, row.Amount);
            player.Combat.ApplyActorTraits(map, changes);
        };
    }

    internal ClassicActorScriptsSave Save() => new(_entries.Values.Select(row => new ClassicActorScriptSave(
        row.Level.Path, row.Level.Sha256, row.Source.Serial, row.Path, row.Hash, row.State, row.Events, row.Failure, row.Retired)).ToArray(), _traits.GroupBy(row => row.Key.Map).ToDictionary(group => group.Key, group => group.Select(row => row.Value).ToArray()), player.ActorMotion.Save(), player.Residents.Save(), [.. _placements.Values]);

    internal void Restore(ClassicActorScriptsSave saved)
    {
        foreach (var row in saved.Entries)
        {
            var level = player.Residents.Load(row.Map);
            var entry = Read(level, level.Objects.TopLevelObjects.Single(item => item.Serial == row.Serial));
            if (level.Sha256 != row.MapSha256 || entry.Path != row.Program || entry.Hash != row.ProgramSha256 ||
                row.State.RandomState is not null || row.State.ValueStack.Count != 0 || row.Events.Any(action => action is < 0 or >= 28) ||
                !_entries.TryAdd(Key(row.Map, row.Serial), entry with { State = row.State, Events = row.Events, Failure = row.Failure, Retired = row.Retired }))
                throw new InvalidDataException("Actor script source or consumed prefix changed.");
        }
        foreach (var (map, traits) in saved.Traits) PrepareTraits(traits, map)();
        foreach (var row in saved.Placement ?? [])
        {
            var level = player.Residents.Load(row.Map);
            if (level.Path != row.Map || level.Sha256 != row.MapSha256 ||
                !level.Objects.TopLevelObjects.Any(actor => actor.Serial == row.Serial && actor.Pid == row.Pid &&
                    (row.Destroyed || CanStandElsewhere(actor) || actor.Elevation == row.Elevation && actor.Tile == row.Tile)) || row.Tile is < 0 or >= ClassicHexGrid.Count || !level.Map.Elevations.ContainsKey(row.Elevation) || row.Destroyed && row.Visible ||
                row.Locked is not null && !level.Objects.TopLevelObjects.Any(item => item.Serial == row.Serial && item.Prototype is { ObjectType: 0, Subtype: 1 }) ||
                !_placements.TryAdd((row.Map, row.Serial), row))
                throw new InvalidDataException("A source visibility target changed or is repeated.");
        }
        player.ActorMotion.Restore(saved.Walks ?? []);
    }
}
