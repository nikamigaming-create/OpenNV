namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicInventory
{
    private readonly Dictionary<string, ClassicIntProcedureState> _programs = new(StringComparer.Ordinal);

    // One particular thing may run a program its kind does not: the map or the script that made it says so.
    private readonly Dictionary<ClassicItemOrigin, int> _bound = [];
    private int ProgramIndex(ClassicInventoryEntry entry)
    {
        if (_bound.TryGetValue(entry.Origin, out var known)) return known;
        var kind = entry.Definition.Script == -1 ? -1 : entry.Definition.Script & 0xffffff;
        var own = entry.Origin.Serial < 0 ? _grants.FirstOrDefault(grant => grant.Origin == entry.Origin)?.Program
            : entry.Object.ScriptId == uint.MaxValue || !player.Catalog.Maps.Contains(entry.Origin.Map) ? null
            : player.Catalog.Load(entry.Origin.Map).BoundScripts.Where(row => row.ScriptId == entry.Object.ScriptId && row.ObjectId == entry.Object.ObjectId).Select(row => (int?)row.ScriptProgramIndex).FirstOrDefault();
        return _bound[entry.Origin] = own ?? kind;
    }
    private ClassicIntProgram? ItemProgram(ClassicInventoryEntry entry) => ProgramIndex(entry) is >= 0 and var index ? player.Catalog.Script(player.Catalog.ScriptPath(index)).Program : null;

    /// <summary>Whether using this carried item does anything: its own program answers, or it is medicine.</summary>
    internal bool Usable(ClassicInventoryEntry entry) => entry.Definition.Drug is not null ||
        ItemProgram(entry) is { } program && ClassicIntEvents.HasHandler(program, player.Choice.Campaign, 6);

    /// <summary>Uses a carried item on the player. Its own program decides first.</summary>
    internal void Use(string id)
    {
        player.Combat.RequireExploration();
        var entry = Carried.Single(row => row.Id == id);
        if (!Usable(entry)) throw new InvalidOperationException("That does nothing.");
        var handle = StackHandle(entry.Id);
        if (Ask(entry, 6)) return;
        if (entry.Definition.Drug is not null && Carried.Any(row => row.Id == id)) player.UseItemOn(handle, entry.Object.Pid, int.MaxValue, int.MaxValue);
    }

    /// <summary>Lets an item's own program decide what comes of an event. True means it settled the matter.</summary>
    private bool Ask(ClassicInventoryEntry entry, int action, ClassicIntTimerDelivery? timer = null)
    {
        if (ItemProgram(entry) is not { } program || !ClassicIntEvents.HasHandler(program, player.Choice.Campaign, action)) return false;
        var id = entry.Id;
        var row = entry.Object with { Serial = StackHandle(id) - 1, Tile = player.Tile, Elevation = player.Elevation };
        var first = !_programs.TryGetValue(id, out var state);
        state ??= player.Doors.BlankState();
        if (first) state = _programs[id] = player.Doors.SceneryEvent(player.Level, row, program, state, 1, true, player.CombatActive?.Invoke(), player.Animations.AcceptEventCommands).State;
        var result = player.Doors.SceneryEvent(player.Level, row, program, state, action, false, player.CombatActive?.Invoke(), player.Animations.AcceptEventCommands, timer);
        _programs[id] = result.State;
        player.Doors.Keep(later => _programs[id] = later);
        return result.WorldObjects.ScriptOverrides;
    }

    /// <summary>Wakes an item that asked to be woken, wherever it is now. False when it is gone or has nothing to say.</summary>
    internal bool Wake(ClassicIntTimerDelivery timer)
    {
        var id = _programs.Keys.FirstOrDefault(key => StackHandle(key) == timer.Event.TargetHandle);
        if (id is null || Whereabouts(id) is not { } entry || ItemProgram(entry) is not { } program || !ClassicIntEvents.HasHandler(program, player.Choice.Campaign, 22)) return false;
        Ask(entry, 22, timer);
        return true;
    }

    /// <summary>Lets an item the player carries decide what using it on something does, before that something is asked.</summary>
    internal bool Applies(int handle) => Carried.FirstOrDefault(row => StackHandle(row.Id) == handle) is { } entry && Ask(entry, 7);

    /// <summary>How many of the items of one kind a map started with are no longer on it.</summary>
    internal int Moved(string map, int pid) => _changes.Values.Count(row => row.Origin.Pid == pid && row.Origin.Map == map && row.Origin.Serial >= 0 && row.Stacks.All(stack => stack.Location.Map != map));

    internal ClassicInventoryEntry? CarriedAs(int handle) => Carried.FirstOrDefault(row => StackHandle(row.Id) == handle);

    /// <summary>The name of the program a carried item runs, if it has one.</summary>
    internal string? ProgramOf(int handle) => Carried.FirstOrDefault(row => StackHandle(row.Id) == handle) is { } entry ? ItemProgram(entry)?.Identity : null;

    /// <summary>Uses a carried item on something else in the world. False when nothing came of it.</summary>
    internal bool UseOn(string id, int serial)
    {
        var entry = Carried.Single(row => row.Id == id);
        var answers = player.Actors.Program(serial) ?? player.Animations.Program(serial) ?? player.Doors.Program(serial);
        return player.UseItemOn(StackHandle(entry.Id), entry.Object.Pid, serial + 1, int.MaxValue) || answers is not null && ClassicIntEvents.HasHandler(answers, player.Choice.Campaign, 7);
    }

    /// <summary>Lets a placed container's own program answer first. False means the program kept it shut.</summary>
    internal bool Open(string id)
    {
        var entry = CheckContainerAccess(id);
        return entry.Location.Kind != "ground" || entry.Origin.Map != player.MapPath || !player.Animations.UseOn(entry.Origin.Serial, 6);
    }

    /// <summary>Tells a placed item it is being picked up. True means its program settled the matter itself.</summary>
    private bool PickUp(ClassicInventoryEntry entry) => entry.Location.Kind == "ground" && entry.Origin.Map == player.MapPath &&
        (player.Animations.UseOn(entry.Origin.Serial, 4) || At(entry.Location).All(row => row.Id != entry.Id));
}
