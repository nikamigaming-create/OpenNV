using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal enum ClassicMapUpdateOrigin { CommittedElevation, CommittedCombatExit, EnteredMap, PassingTime }
internal sealed record ClassicCampaignEventReceipt(long Sequence, ClassicMapUpdateOrigin Origin, string Map,
    string MapSha256, int Elevation, bool HeaderConsumed, uint[] ConsumedScripts, string? Failure,
    long? BlockedBySequence = null);
internal sealed record ClassicCampaignEventSave(string Schema, long NextSequence,
    ClassicCampaignEventReceipt[] Events, IReadOnlyDictionary<string, ClassicIntProcedureState> MapStates,
    IReadOnlyDictionary<string, string> ProgramHashes, IReadOnlyDictionary<string, int>? MapLights = null);

/// <summary>Ordered source update delivery: on arrival, after a fight, and once a minute of game time.</summary>
internal sealed class ClassicCampaignEvents(ClassicPlayerSession player)
{
    private const string Schema = "opennv-classic-campaign-events/v1";
    private readonly List<ClassicCampaignEventReceipt> _events = [];
    private readonly Dictionary<string, ClassicIntProcedureState> _mapStates = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _programHashes = new(StringComparer.Ordinal);
    private readonly Dictionary<string, int> _mapLights = new(StringComparer.Ordinal);
    private long _nextSequence;
    internal int? AmbientPercent => _mapLights.TryGetValue(player.MapPath, out var light)
        ? light : player.Initialization?.Map == player.MapPath ? player.Initialization.Light : null;

    internal void SetLight(int percent) => _mapLights[player.MapPath] = percent;

    internal void EnteredMap()
    {
        if (player.Level.Map.MapScriptIndex > 0)
            Dispatch(ClassicMapUpdateOrigin.EnteredMap);
    }

    /// <summary>The map's own script hears the player leave before anyone on the map does. It cannot hold the player there.</summary>
    internal void LeavingMap()
    {
        var path = player.MapPath;
        if (player.Level.Map.MapScriptIndex <= 0 || !_mapStates.TryGetValue(path, out var state)) return;
        try
        {
            var program = ReadProgram(player.Level.Map.MapScriptIndex - 1);
            if (ClassicIntEvents.HasHandler(program, player.Choice.Campaign, 16))
                _mapStates[path] = player.Doors.MapHeaderEvent(program, state, 16, player.Animations.AcceptEventCommands).State;
        }
        catch (Exception error) when (Fault(error)) { player.Doors.Notify($"{path}: leaving the map: {error.Message}"); }
    }

    internal IReadOnlyList<string> Failures => _events.Where(row => row.Failure is not null).Select(row => row.Failure!).ToArray();

    internal void CommittedElevation(string previousMap, int previousElevation)
    {
        if (previousMap == player.MapPath && previousElevation == player.Elevation) return;
        // The qualified source elevation commit requests update only when the
        // current map has a system script.
        if (player.Level.Map.MapScriptIndex > 0) Dispatch(ClassicMapUpdateOrigin.CommittedElevation);
    }

    internal void CommittedCombatExit()
    {
        if (player.Combat.Active != false) throw new InvalidOperationException("Map update requires the committed combat exit.");
        Dispatch(ClassicMapUpdateOrigin.CommittedCombatExit);
    }

    /// <summary>A minute has gone by on this map. Every script on it looks around.</summary>
    internal void PassedMinute()
    {
        player.Actors.EnterCreated();
        player.Animations.EnterCreated();
        Dispatch(ClassicMapUpdateOrigin.PassingTime);
    }

    private void Dispatch(ClassicMapUpdateOrigin origin)
    {
        var level = player.Level;
        // One visit's uneventful minutes share a single entry in the ledger.
        if (origin == ClassicMapUpdateOrigin.PassingTime && _events is [.., { Origin: ClassicMapUpdateOrigin.PassingTime, Failure: null } last] && last.Map == level.Path)
        {
            _events.RemoveAt(_events.Count - 1);
            _nextSequence--;
        }
        var receipt = new ClassicCampaignEventReceipt(_nextSequence++, origin, level.Path, level.Sha256,
            player.Elevation, false, [], null);
        _events.Add(receipt);
        try
        {
            if (level.Map.MapScriptIndex > 0)
            {
                var program = ReadProgram(level.Map.MapScriptIndex - 1);
                var entering = origin == ClassicMapUpdateOrigin.EnteredMap;
                if (!_mapStates.TryGetValue(level.Path, out var state) &&
                    player.Initialization is { ScriptState: { } initial } entry && entry.Map == level.Path && entry.Program == program.Identity)
                    state = initial;
                if (!entering && state is null)
                    throw new NotSupportedException("Map-update header requires this map's completed source entry state.");
                var result = player.Doors.MapHeaderEvent(program, state, entering ? 15 : 23, player.Animations.AcceptEventCommands);
                _mapStates[level.Path] = result.State;
                player.Doors.Keep(state => _mapStates[level.Path] = state);
                if (result.WorldObjects.LightLevel is { } percent) _mapLights[level.Path] = percent;
            }
            receipt = receipt with { HeaderConsumed = true };
            Publish(receipt);
            if (origin == ClassicMapUpdateOrigin.EnteredMap) return;
            // One script's fault stays its own; the rest of the map still hears the update.
            foreach (var slot in level.BoundScripts)
                try
                {
                    var program = ReadProgram(slot.ScriptProgramIndex);
                    if (!ClassicIntEvents.HasHandler(program, player.Choice.Campaign, 23)) continue;
                    if (slot.ScriptId >> 24 == 1)
                    {
                        player.Spatial.DispatchMapUpdate(slot.ScriptId);
                        receipt = receipt with { ConsumedScripts = [.. receipt.ConsumedScripts, slot.ScriptId] };
                        Publish(receipt);
                        continue;
                    }
                    var source = level.Objects.TopLevelObjects.SingleOrDefault(row => row.ScriptId == slot.ScriptId && row.ObjectId == slot.ObjectId)
                        ?? throw new NotSupportedException($"Map-update script {slot.ScriptId} has no bound source object owner.");
                    if (source.Prototype.ObjectType == 1 && player.Combat.Dead(source.Serial)) continue;
                    if (ClassicDoorWorld.IsDoor(source)) player.Doors.DispatchMapUpdate(source.Serial);
                    else if (player.Actors.Contains(source.Serial)) player.Actors.Dispatch(source.Serial, 23);
                    else if (player.Animations.Contains(source.Serial)) player.Animations.DispatchMapUpdate(source.Serial);
                    else if (source.Prototype.ObjectType != 1) throw new NotSupportedException($"Map-update script {slot.ScriptId} requires its {source.Prototype.ObjectType} object lifecycle owner.");
                    receipt = receipt with { ConsumedScripts = [.. receipt.ConsumedScripts, slot.ScriptId] };
                    Publish(receipt);
                }
                catch (Exception error) when (Fault(error))
                {
                    receipt = receipt with { Failure = receipt.Failure ?? $"{level.Path}: map-update {origin}: {error.Message}" };
                    Publish(receipt);
                }
        }
        catch (Exception error) when (Fault(error))
        {
            Publish(receipt with { Failure = $"{level.Path}: map-update {origin}: {error.Message}" });
        }
    }

    private static bool Fault(Exception error) =>
        error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or OverflowException;

    internal bool DispatchTimer(ClassicIntTimerDelivery timer)
    {
        var path = player.MapPath;
        if (player.Level.Map.MapScriptIndex <= 0 || !_mapStates.TryGetValue(path, out var state))
            throw new NotSupportedException("Map script timer requires this map's completed entry state.");
        var program = ReadProgram(player.Level.Map.MapScriptIndex - 1);
        if (!ClassicIntEvents.HasHandler(program, player.Choice.Campaign, 22)) return false;
        var result = player.Doors.MapTimerEvent(program, state, timer);
        _mapStates[path] = result.State;
        player.Doors.Keep(state => _mapStates[path] = state);
        if (result.WorldObjects.LightLevel is { } percent) _mapLights[path] = percent;
        return true;
    }

    private void Publish(ClassicCampaignEventReceipt receipt) => _events[^1] = receipt;

    private ClassicIntProgram ReadProgram(int index)
    {
        var path = player.Catalog.ScriptPath(index);
        var (program, hash) = player.Catalog.Script(path);
        if (_programHashes.TryGetValue(path, out var previous) && previous != hash)
            throw new InvalidDataException("Campaign event INT changed while its source prefix is retained.");
        _programHashes[path] = hash;
        return program;
    }

    internal void Forget(string map)
    {
        _mapStates.Remove(map);
        _mapLights.Remove(map);
    }

    internal ClassicCampaignEventSave Save() => new(Schema, _nextSequence, _events.ToArray(),
        new Dictionary<string, ClassicIntProcedureState>(_mapStates, StringComparer.Ordinal),
        new Dictionary<string, string>(_programHashes, StringComparer.Ordinal),
        new Dictionary<string, int>(_mapLights, StringComparer.Ordinal));

    internal void Restore(ClassicCampaignEventSave saved)
    {
        if (saved.Schema != Schema || saved.Events is null || saved.MapStates is null || saved.ProgramHashes is null || saved.NextSequence < 0)
            throw new InvalidDataException("Invalid saved campaign event ledger.");
        foreach (var (path, hash) in saved.ProgramHashes)
        {
            if (ClassicMapCatalog.Canonical(path) != path || ClassicPremadeReader.Hash(player.Catalog.Read(path, out _)) != hash)
                throw new InvalidDataException("Saved campaign INT identity changed.");
            _programHashes.Add(path, hash);
        }
        long sequence = 0;
        foreach (var receipt in saved.Events)
        {
            var level = player.Residents.Load(receipt.Map);
            if (receipt.Sequence != sequence++ || !Enum.IsDefined(receipt.Origin) ||
                level.Path != receipt.Map || level.Sha256 != receipt.MapSha256 || !level.Map.Elevations.ContainsKey(receipt.Elevation) ||
                receipt.ConsumedScripts is null || receipt.ConsumedScripts.Distinct().Count() != receipt.ConsumedScripts.Length ||
                (!receipt.HeaderConsumed || receipt.Origin == ClassicMapUpdateOrigin.EnteredMap) && receipt.ConsumedScripts.Length != 0)
                throw new InvalidDataException("Saved campaign source event/prefix is invalid.");
            var order = level.BoundScripts.Select(slot => slot.ScriptId).ToArray();
            var previous = -1;
            foreach (var id in receipt.ConsumedScripts)
            {
                var index = Array.IndexOf(order, id);
                if (index <= previous) throw new InvalidDataException("Saved campaign callback order changed.");
                previous = index;
            }
            _events.Add(receipt);
        }
        if (sequence != saved.NextSequence) throw new InvalidDataException("Saved campaign event cursor is inconsistent.");
        foreach (var (map, state) in saved.MapStates)
        {
            if (state.ValueStack.Count != 0 || !_events.Any(row => row.Map == map && row.HeaderConsumed))
                throw new InvalidDataException("Saved map script has no committed event prefix.");
            _mapStates.Add(map, state);
        }
        if (saved.MapLights is not null)
            foreach (var (map, percent) in saved.MapLights)
            {
                if (percent is < 0 or > 100) throw new InvalidDataException("Saved map light is outside 0 through 100.");
                _mapLights.Add(map, percent);
            }
        _nextSequence = saved.NextSequence;
    }
}
