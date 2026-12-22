using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicActorScriptSave(string Map, string MapSha256, int Serial, string Program,
    string ProgramSha256, ClassicIntProcedureState State, int[] Events, string? Failure, bool Retired = false);
internal sealed record ClassicActorPlacement(string Map, string MapSha256, int Serial, int Pid, bool Visible, int Tile, int Elevation, bool Destroyed = false, bool? Locked = null);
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
                            Elevation = state.Elevation,
                            Flags = state.Visible ? actor.Flags & ~1u : actor.Flags | 1u,
                            InstanceFlags = state.Locked is { } locked ? actor.InstanceFlags & ~0x02000000u | (locked ? 0x02000000u : 0) : actor.InstanceFlags
                        } : actor).ToArray()
            }
        };
    }

    internal Action PrepareLock(Fallout1NativeMapObject container, bool locked)
    {
        if (container.Prototype is not { ObjectType: 0, Subtype: 1 }) throw new NotSupportedException("A script locks an object that has no lock.");
        var key = (player.MapPath, container.Serial);
        var sha256 = player.Level.Sha256;
        return () =>
        {
            _placements[key] = (_placements.GetValueOrDefault(key) ?? new(key.MapPath, sha256, container.Serial, container.Pid,
                (container.Flags & 1) == 0, container.Tile, container.Elevation)) with
            { Locked = locked };
            player.RefreshResidents();
        };
    }

    // A destroyed object is gone for good: hidden, and deaf to every event.
    internal bool Destroyed(string map, int serial) => _placements.TryGetValue((map, serial), out var state) && state.Destroyed;

    internal Action PreparePlacement(Fallout1NativeMapObject actor, ClassicIntWorldObject target, bool destroyed = false)
    {
        if (actor.Prototype.ObjectType is 0 or 2 or 3 or 5)
        {
            if (target.Handle != actor.Serial + 1 || target.Pid != actor.Pid || target.Tile != actor.Tile || target.Elevation != actor.Elevation)
                throw new NotSupportedException("Moving a placed object requires its own world owner.");
            var hidden = new ClassicActorPlacement(player.MapPath, player.Level.Sha256, actor.Serial, actor.Pid, target.Visible, target.Tile, target.Elevation, destroyed);
            return () =>
            {
                _placements[(hidden.Map, actor.Serial)] = hidden with { Locked = _placements.GetValueOrDefault((hidden.Map, actor.Serial))?.Locked };
                player.RefreshResidents();
                VisibilityChanged?.Invoke(actor.Serial);
            };
        }
        if (actor.Prototype.ObjectType != 1 || player.ActorMotion.Moving(actor.Serial))
            throw new NotSupportedException("A scripted placement during an active walk requires animation cancellation.");
        var map = player.MapPath;
        if (target.Tile is < 0 or >= ClassicHexGrid.Count || !player.Level.Map.Elevations.ContainsKey(target.Elevation) ||
            target.Elevation != actor.Elevation || target.Handle != actor.Serial + 1 || target.Pid != actor.Pid)
            throw new NotSupportedException("Actor placement must stay on the source elevation.");
        var state = new ClassicActorPlacement(map, player.Level.Sha256, actor.Serial, actor.Pid, target.Visible, target.Tile, target.Elevation, destroyed);
        if (target.Visible && target.Elevation == player.Elevation && target.Tile == player.Tile)
            throw new InvalidOperationException("Cannot reveal an actor on the player hex.");
        return () =>
        {
            player.ActorMotion.Relocate(actor, target.Tile);
            _placements[(map, actor.Serial)] = state;
            player.RefreshResidents();
            VisibilityChanged?.Invoke(actor.Serial);
        };
    }
    private readonly Dictionary<(string Map, int Handle, int Type, int Trait), ClassicIntTraitAssignment> _traits = [];
    private static string Key(string map, int serial) => map + ":" + serial;
    internal IEnumerable<string> Failures => _entries.Values.Where(row => row.Level.Path == player.MapPath && row.Failure is not null).Select(row => row.Failure!);
    internal bool Contains(int serial) => _entries.TryGetValue(Key(player.MapPath, serial), out var entry) && !entry.Retired && !Destroyed(player.MapPath, serial);
    internal void Retire(int serial)
    { var key = Key(player.MapPath, serial); if (_entries.TryGetValue(key, out var entry)) _entries[key] = entry with { Retired = true }; }
    internal int Trait(int serial, int trait, int fallback) => Trait(player.MapPath, serial, trait, fallback);
    internal int Trait(string map, int serial, int trait, int fallback) => _traits.TryGetValue((map, serial + 1, 1, trait), out var value) ? value.Amount : fallback;
    internal IReadOnlyDictionary<(int, int, int), int> TraitValues => _traits.Where(row => row.Key.Map == player.MapPath).ToDictionary(row => (row.Key.Handle, row.Key.Type, row.Key.Trait), row => row.Value.Amount);

    private Entry Read(ClassicMapLevel level, Fallout1NativeMapObject source)
    {
        var slot = level.BoundScripts.Single(row => row.ScriptId == source.ScriptId && row.ObjectId == source.ObjectId);
        var names = Fallout1NativeLists.Read(player.Catalog.Read("scripts/scripts.lst", out _));
        var path = ClassicMapCatalog.Canonical("scripts/" + Path.ChangeExtension(names[slot.ScriptProgramIndex], ".int"));
        var bytes = player.Catalog.Read(path, out _);
        return new(level, source, ClassicNativeIntReader.Read(bytes, path), path, ClassicPremadeReader.Hash(bytes),
            player.Doors.InitialSceneryState(level, source), [], null);
    }

    internal void Enter()
    {
        var sources = player.Level.BoundScripts.Select(slot => player.Level.Objects.TopLevelObjects.SingleOrDefault(row =>
            row.ScriptId == slot.ScriptId && row.ObjectId == slot.ObjectId && row.Prototype.ObjectType == 1)).Where(row => row is not null).ToArray();
        foreach (var source in sources)
        {
            var key = Key(player.MapPath, source!.Serial);
            if (!_entries.ContainsKey(key)) _entries.Add(key, Read(player.Level, source));
        }
        foreach (var source in sources)
            if (_entries[Key(player.MapPath, source!.Serial)].Events.Length == 0) TryDispatch(source.Serial, 1, initialize: true);
        foreach (var source in sources)
            if (_entries[Key(player.MapPath, source!.Serial)] is { Failure: null, Retired: false }) TryDispatch(source.Serial, 15);
    }

    internal void RequireReady(int serial)
    {
        var source = player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
        if (source.ScriptId == uint.MaxValue) return;
        if (!_entries.TryGetValue(Key(player.MapPath, serial), out var entry) || entry.Failure is not null || entry.Retired || !entry.Events.Contains(15))
            throw new NotSupportedException(entry?.Failure ?? "Actor has not completed source startup/map entry.");
    }

    internal void Talk(int serial)
    {
        if (player.Doors.Conversation is not null) throw new InvalidOperationException("Finish the current conversation first.");
        player.Combat.RequireExploration();
        RequireReady(serial);
        // Legacy modules route script_action through the normal index-one
        // fallback. Requiring a named talk_p_proc drops those conversations.
        if (!_entries.TryGetValue(Key(player.MapPath, serial), out var entry))
            throw new NotSupportedException("This actor has no source script.");
        var actor = entry.Source;
        if (player.Moving || !player.ActorMotion.Visible(actor) || actor.Elevation != player.Elevation ||
            !player.Combat.IsLivingTarget(serial) || ClassicHexGrid.Distance(player.Tile, player.ActorMotion.Tile(player.MapPath, actor)) > 1)
            throw new InvalidOperationException("Walk up to the speaker first.");
        Dispatch(serial, 11, sourceObject: int.MaxValue);
    }

    internal void Respond(ClassicConversation turn, int? choice)
    {
        if (!ReferenceEquals(turn, player.Doors.Conversation)) throw new InvalidOperationException("This response is no longer active.");
        _ = turn.Selection(choice);
        Dispatch(turn.Serial, 11, sourceObject: int.MaxValue, choice: choice);
    }

    internal bool Dispatch(int serial, int action, int? fixedParameter = null, int sourceObject = 0,
        ClassicIntTimerState? timers = null, bool initialize = false, int? hitPoints = null, int? choice = null)
    {
        var key = Key(player.MapPath, serial);
        if (!_entries.TryGetValue(key, out var entry) || entry.Retired || Destroyed(player.MapPath, serial)) return false;
        if (entry.Failure is not null) throw new NotSupportedException(entry.Failure);
        try
        {
            var result = player.Doors.ActorEvent(entry.Level, entry.Source, entry.Program, entry.State,
                action, initialize, fixedParameter, sourceObject, timers, hitPoints, choice);
            _entries[key] = entry with { State = result.State, Events = [.. entry.Events, action] };
            return result.WorldObjects.ScriptOverrides;
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException)
        {
            if (action != 11) _entries[key] = entry with { Failure = $"Actor {serial} {ClassicIntEvents.Name(player.Choice.Campaign, action)}: {error.Message}" };
            throw;
        }
    }

    private void TryDispatch(int serial, int action, bool initialize = false)
    {
        try { Dispatch(serial, action, initialize: initialize); }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException) { }
    }

    internal Action PrepareTraits(IReadOnlyList<ClassicIntTraitAssignment> changes, string? map = null, IReadOnlySet<int>? born = null)
    {
        map ??= player.MapPath;
        foreach (var row in changes)
            if (born?.Contains(row.ObjectHandle) != true && !player.Residents.Load(map).Objects.TopLevelObjects.Any(actor => actor.Serial == row.ObjectHandle - 1 && actor.Prototype.ObjectType == 1) || row.TraitType != 1 || row.Trait is not (5 or 6 or 10 or ClassicIntInjury.Trait) ||
                row.Amount < 0 || row.Trait == ClassicIntInjury.Trait && (row.Amount & ~ClassicIntInjury.Mask) != 0 || row.Trait == 10 && (row.Amount >= 6 || map == player.MapPath && player.ActorMotion.Moving(row.ObjectHandle - 1)))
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
                row.Retired && row.Events.LastOrDefault() != 18 || row.State.RandomState is not null || row.State.ValueStack.Count != 0 || row.Events.Any(action => action is < 0 or >= 28) ||
                !_entries.TryAdd(Key(row.Map, row.Serial), entry with { State = row.State, Events = row.Events, Failure = row.Failure, Retired = row.Retired }))
                throw new InvalidDataException("Actor script source or consumed prefix changed.");
        }
        foreach (var (map, traits) in saved.Traits) PrepareTraits(traits, map)();
        foreach (var row in saved.Placement ?? [])
        {
            var level = player.Residents.Load(row.Map);
            if (level.Path != row.Map || level.Sha256 != row.MapSha256 ||
                !level.Objects.TopLevelObjects.Any(actor => actor.Serial == row.Serial && actor.Pid == row.Pid &&
                    actor.Elevation == row.Elevation && (actor.Prototype.ObjectType == 1 || actor.Tile == row.Tile)) || row.Tile is < 0 or >= ClassicHexGrid.Count || !level.Map.Elevations.ContainsKey(row.Elevation) || row.Destroyed && row.Visible ||
                row.Locked is not null && !level.Objects.TopLevelObjects.Any(item => item.Serial == row.Serial && item.Prototype is { ObjectType: 0, Subtype: 1 }) ||
                !_placements.TryAdd((row.Map, row.Serial), row))
                throw new InvalidDataException("A source visibility target changed or is repeated.");
        }
        player.ActorMotion.Restore(saved.Walks ?? []);
    }
}
