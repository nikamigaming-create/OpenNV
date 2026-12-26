using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutRadioStationsSnapshot(IReadOnlyList<FalloutFormKey> Discovered,
    FalloutPipBoyRadioSnapshot? PipBoy = null, bool ChildWorldReception = false)
{
    internal void Validate()
    {
        if (Discovered is null || Discovered.Distinct().Count() != Discovered.Count ||
            Discovered.Any(key => key.ObjectId == 0 || string.IsNullOrWhiteSpace(key.OwnerPlugin)))
            throw new InvalidDataException("Saved radio discovery is absent, invalid or duplicated.");
        PipBoy?.Validate();
    }
}
internal sealed record FalloutRadioReception(FalloutRadioStation Station, bool Enabled, bool Available,
    float? Distance, string? Error);

// Availability is derived from the winning graph and applied world state.
// Discovery history is persistent; a cold load cannot rediscover a signal.
internal sealed class FalloutRadioStations(FalloutPluginStack records, FalloutReferenceWorld world,
    FalloutHudNotifications notifications)
{
    private IReadOnlyDictionary<FalloutFormKey, FalloutRadioStation> _stations = new Dictionary<FalloutFormKey, FalloutRadioStation>();
    private IReadOnlyDictionary<FalloutFormKey, string> _sourceErrors = new Dictionary<FalloutFormKey, string>();
    private readonly Dictionary<FalloutFormKey, FalloutCellDefinition> _cells = [];
    private Dictionary<FalloutFormKey, HashSet<FalloutFormKey>> _links = [];
    private readonly HashSet<FalloutFormKey> _discovered = [];
    private bool _indexed, _linked, _initialRefresh = true;
    private FalloutRadioStation[] _orderedStations = [];
    private readonly Dictionary<FalloutFormKey, (ReceptionInput Input, FalloutRadioReception Reception)> _evaluated = [];
    private readonly record struct ReceptionInput(FalloutFormKey Cell, float X, float Y, float Z,
        long PlacementRevision, bool Enabled);
    private IReadOnlyList<FalloutRadioReception> _reception = [];
    internal IReadOnlyList<FalloutRadioReception> Reception => _reception;
    internal IReadOnlyDictionary<FalloutFormKey, string> SourceErrors => _sourceErrors;
    internal IReadOnlyList<FalloutRadioStation> Available => _reception.Where(value => value.Available && value.Station.PipBoy)
        .Select(value => value.Station).ToArray();
    internal bool Hears(FalloutFormKey station) => _evaluated.TryGetValue(station, out var known) && known.Reception.Available;
    internal long Revision { get; private set; }
    internal long ForcedUpdates { get; private set; }
    private bool _childWorldReception;
    internal void SetChildWorldReception(double flag)
    {
        if (flag is not (0 or 1)) throw new InvalidDataException("TTW_EnableRadioFix requires zero or one.");
        if (_childWorldReception == (flag == 1)) return;
        _childWorldReception = flag == 1;
        _evaluated.Clear();
    }
    internal Action? SignalDiscovered { get; set; }
    internal object State => new
    {
        Revision,
        ForcedUpdates,
        childWorldReception = _childWorldReception,
        stations = _reception.Select(value => new
        {
            reference = value.Station.Reference.ToString(),
            source = value.Station.Base.ToString(),
            range = value.Station.Range.ToString(),
            value.Station.Radius,
            value.Station.StaticPercent,
            value.Station.PipBoy,
            value.Station.Continuous,
            continuousBroadcast = world.GetBroadcastState(value.Station.Reference),
            value.Enabled,
            value.Available,
            value.Distance,
            value.Error
        }),
        unbound = _sourceErrors.Select(value => new { reference = value.Key.ToString(), error = value.Value }),
        discovered = _discovered.Select(value => value.ToString()).ToArray(),
        pipBoy = world.PipBoyRadio.State,
        playback = "unbound-radio-conversations-static-and-physical-listeners",
        scheduling = "shared-frame-refresh;matched-retail-update-cadence-unverified"
    };

    private void Index()
    {
        if (_indexed) return;
        var source = records.ReadRadioStationIndex();
        _stations = source.Stations;
        _sourceErrors = source.Errors;
        _orderedStations = _stations.Values.OrderBy(value => records.RuntimeFormId(value.Reference)).ToArray();
        _indexed = true;
    }

    private FalloutCellDefinition Cell(FalloutFormKey key)
    {
        if (!_cells.TryGetValue(key, out var cell)) _cells.Add(key, cell = FalloutCellSceneReader.ReadDefinition(records, key));
        return cell;
    }
    private bool Interior(FalloutFormKey key) => (Cell(key).Flags & FalloutCellSceneReader.InteriorCellFlag) != 0;

    private bool SameCell(FalloutReferencePlacement from, FalloutReferencePlacement to)
    {
        if (Interior(from.Cell) || Interior(to.Cell)) return from.Cell == to.Cell;
        return Cell(from.Cell).Worldspace == Cell(to.Cell).Worldspace &&
            MathF.Floor(from.Position[0] / 4096) == MathF.Floor(to.Position[0] / 4096) &&
            MathF.Floor(from.Position[1] / 4096) == MathF.Floor(to.Position[1] / 4096);
    }

    private readonly System.Collections.Concurrent.ConcurrentDictionary<FalloutFormKey, FalloutReferencePlacement> _outside = [];
    private readonly Dictionary<FalloutFormKey, FalloutReferencePlacement?> _exits = [];
    private Task<Dictionary<FalloutFormKey, HashSet<FalloutFormKey>>>? _linksRead;
    /// <summary>Reads which rooms lead to which, on another thread, before a station asks.</summary>
    internal void ReadLinksAhead() => _linksRead ??= Task.Run(ReadLinks);

    private void LinkCells()
    {
        if (_linked) return;
        ReadLinksAhead();
        _links = _linksRead!.GetAwaiter().GetResult();
        _linked = true;
    }

    private Dictionary<FalloutFormKey, HashSet<FalloutFormKey>> ReadLinks()
    {
        var links = new Dictionary<FalloutFormKey, HashSet<FalloutFormKey>>();
        foreach (var door in records.EffectiveRecords("REFR"))
        {
            var fields = door.ReadSubrecords().Where(field => field.Signature == "XTEL").ToArray();
            if (fields.Length == 0) continue;
            if (fields.Length != 1 || fields[0].Data.Length != 32)
                throw new NotSupportedException($"Radio cell-link XTEL layout is unbound at {door.FormKey}.");
            var target = records.GetEffective(door.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(fields[0].Data.Span)));
            var from = FalloutCellSceneReader.ParentCell(door) ?? throw new InvalidDataException("Radio portal has no source CELL.");
            var to = FalloutCellSceneReader.ParentCell(target) ?? throw new InvalidDataException("Radio portal target has no source CELL.");
            if (!links.TryGetValue(from, out var neighbors)) links.Add(from, neighbors = []);
            neighbors.Add(to);
            var exit = FalloutCellSceneReader.ReadTeleport(door)!;
            if (Outdoors(to) && !Outdoors(from)) _outside.TryAdd(from, new(to, exit.Position, [0, 0, 0]));
        }
        return links;
        bool Outdoors(FalloutFormKey cell) => (FalloutCellSceneReader.ReadDefinition(records, cell).Flags & FalloutCellSceneReader.InteriorCellFlag) == 0;
    }

    // Rooms lie nowhere on the map. How far a mast is counts from where one
    // comes out, through as few doors as it takes.
    private FalloutReferencePlacement Outside(FalloutReferencePlacement at)
    {
        if (!Interior(at.Cell)) return at;
        if (_exits.TryGetValue(at.Cell, out var known)) return known ?? at;
        LinkCells();
        FalloutReferencePlacement? found = null;
        var visited = new HashSet<FalloutFormKey> { at.Cell };
        var pending = new Queue<FalloutFormKey>();
        pending.Enqueue(at.Cell);
        while (found is null && pending.TryDequeue(out var current))
            if (_outside.TryGetValue(current, out var exit)) found = exit;
            else foreach (var next in _links.GetValueOrDefault(current) ?? []) if (visited.Add(next)) pending.Enqueue(next);
        _exits[at.Cell] = found;
        return found ?? at;
    }

    private bool InteriorLink(FalloutFormKey from, FalloutFormKey to)
    {
        if (!Interior(from) || !Interior(to)) return false;
        LinkCells();
        var visited = new HashSet<FalloutFormKey> { from };
        var pending = new Queue<FalloutFormKey>();
        pending.Enqueue(from);
        while (pending.TryDequeue(out var current))
        {
            if (current == to) return true;
            foreach (var next in _links.GetValueOrDefault(current) ?? [])
                if (Interior(next) && visited.Add(next)) pending.Enqueue(next);
        }
        return false;
    }

    private bool ReceivesWorld(FalloutFormKey? listener, FalloutFormKey transmitter, bool sameMap = false)
    {
        if (listener == transmitter) return true;
        if (!_childWorldReception && !sameMap || listener is not { } current) return false;
        var visited = new HashSet<FalloutFormKey>();
        while (visited.Add(current))
        {
            var record = records.GetEffective(current);
            if (record.Signature != "WRLD") throw new InvalidDataException("Radio parent is not a worldspace.");
            if (current == transmitter) return true;
            if (!record.ReadSubrecords().Any(field => field.Signature == "WNAM")) return false;
            current = FalloutDialogueTopic.RequiredForm(record, "WNAM");
        }
        throw new InvalidDataException("Radio worldspace ancestry contains a cycle.");
    }

    private bool LinkedWorld(FalloutFormKey interior, FalloutFormKey worldspace)
    {
        if (!Interior(interior)) return ReceivesWorld(Cell(interior).Worldspace, worldspace);
        LinkCells();
        var visited = new HashSet<FalloutFormKey> { interior };
        var pending = new Queue<FalloutFormKey>();
        pending.Enqueue(interior);
        while (pending.TryDequeue(out var current))
            foreach (var next in _links.GetValueOrDefault(current) ?? [])
            {
                if (Interior(next))
                {
                    if (visited.Add(next)) pending.Enqueue(next);
                }
                else if (ReceivesWorld(Cell(next).Worldspace, worldspace)) return true;
            }
        return false;
    }

    private FalloutRadioReception Evaluate(FalloutRadioStation station, FalloutReferencePlacement player, bool enabled)
    {
        if (!enabled) return new(station, false, false, null, null);
        try
        {
            var placement = world.Placement(station.Reference);
            bool available;
            float? distance = null;
            switch (station.Range)
            {
                case FalloutRadioRange.Everywhere:
                    available = true;
                    break;
                case FalloutRadioRange.CurrentCell:
                    available = SameCell(placement, player);
                    break;
                case FalloutRadioRange.LinkedInteriors:
                    available = InteriorLink(placement.Cell, player.Cell);
                    break;
                case FalloutRadioRange.WorldspaceAndLinkedInteriors:
                    var sourceWorld = Cell(placement.Cell).Worldspace ??
                        throw new NotSupportedException("Worldspace radio transmitter has no source worldspace.");
                    available = LinkedWorld(player.Cell, sourceWorld);
                    break;
                case FalloutRadioRange.Radius:
                    var anchor = world.Placement(station.PositionReference ?? station.Reference);
                    var here = player;
                    if (anchor.Cell != player.Cell)
                    {
                        anchor = Outside(anchor);
                        here = Outside(player);
                    }
                    var from = Cell(anchor.Cell);
                    var to = Cell(here.Cell);
                    // A walled town is a land of its own on the same map as the one around it.
                    if (anchor.Cell != here.Cell && (from.Worldspace is not { } sender || to.Worldspace is not { } listener ||
                        !ReceivesWorld(listener, sender, true) && !ReceivesWorld(sender, listener, true)))
                    {
                        available = false;
                        break;
                    }
                    var dx = (double)anchor.Position[0] - here.Position[0];
                    var dy = (double)anchor.Position[1] - here.Position[1];
                    var dz = (double)anchor.Position[2] - here.Position[2];
                    distance = (float)Math.Sqrt(dx * dx + dy * dy + dz * dz);
                    available = distance < station.Radius;
                    break;
                default: throw new NotSupportedException("Radio range has no owner.");
            }
            return new(station, true, available, distance, null);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
        { return new(station, true, false, null, error.Message); }
    }

    internal void Refresh(FalloutReferencePlacement player, bool force = false, bool notify = true)
    {
        player.Validate();
        _ = Cell(player.Cell);
        Index();
        // Applied enable state is observed each refresh, including parent chains.
        // Movement invalidates exact distances immediately; no time-based throttling.
        FalloutRadioReception[]? changed = null;
        for (var index = 0; index < _orderedStations.Length; ++index)
        {
            var station = _orderedStations[index];
            var input = new ReceptionInput(player.Cell, player.Position[0], player.Position[1], player.Position[2],
                world.PlacementRevision, world.IsEnabled(station.Reference));
            if (!_evaluated.TryGetValue(station.Reference, out var cached) || cached.Input != input || cached.Reception.Error is not null)
            {
                cached = (input, Evaluate(station, player, input.Enabled));
                _evaluated[station.Reference] = cached;
            }
            if (index < _reception.Count && _reception[index] == cached.Reception) continue;
            if (changed is null)
            {
                changed = new FalloutRadioReception[_orderedStations.Length];
                for (var previous = 0; previous < index; ++previous) changed[previous] = _reception[previous];
            }
            changed[index] = cached.Reception;
        }
        // Fill unchanged entries following the first changed station.
        if (changed is not null)
            for (var index = 0; index < changed.Length; ++index)
                changed[index] ??= _evaluated[_orderedStations[index].Reference].Reception;
        IReadOnlyList<FalloutRadioReception> reception = changed ?? _reception;
        var discovered = reception.Where(value => value.Available && value.Station.PipBoy && !_discovered.Contains(value.Station.Reference))
            .Select(value => value.Station.Reference).ToArray();
        foreach (var reference in discovered)
        {
            if (notify && !_initialRefresh)
            {
                (SignalDiscovered ?? throw new NotSupportedException("Radio discovery has no source sound owner."))();
                notifications.Publish([new(FalloutHudEventKind.RadioDiscovered, reference, 0)]);
            }
            _discovered.Add(reference);
        }
        _initialRefresh = false;
        if (!_reception.SequenceEqual(reception))
        {
            _reception = reception;
            ++Revision;
        }
        world.PipBoyRadio.Resume(_reception);
        if (force) ++ForcedUpdates;
    }

    internal void SelectPipBoy(FalloutFormKey reference)
    {
        var station = Available.SingleOrDefault(value => value.Reference == reference) ??
            throw new InvalidOperationException("Pip-Boy station is disabled, unavailable or not a source receiver station.");
        world.PipBoyRadio.Select(station);
    }

    internal FalloutRadioStationsSnapshot Capture() => new(_discovered.OrderBy(value => records.RuntimeFormId(value)).ToArray(),
        world.PipBoyRadio.Capture(), _childWorldReception);
    internal void Restore(FalloutRadioStationsSnapshot? snapshot)
    {
        if (_discovered.Count != 0 || _reception.Count != 0 || ForcedUpdates != 0)
            throw new InvalidOperationException("Radio restoration requires a fresh owner.");
        if (snapshot is null) return;
        snapshot.Validate();
        Index();
        if (snapshot.Discovered is null || snapshot.Discovered.Distinct().Count() != snapshot.Discovered.Count ||
            snapshot.Discovered.Any(key => !_stations.TryGetValue(key, out var station) || !station.PipBoy))
            throw new InvalidDataException("Saved radio discovery has no unique winning station owner.");
        world.PipBoyRadio.Restore(snapshot.PipBoy);
        _childWorldReception = snapshot.ChildWorldReception;
        foreach (var key in snapshot.Discovered) _discovered.Add(key);
    }
}
