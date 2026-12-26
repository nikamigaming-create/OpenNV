using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    private Lazy<FalloutCampaignPortalGraph>? _travelPortals;
    private FalloutCampaignPortalGraph TravelPortals => LazyInitializer.EnsureInitialized(ref _travelPortals, () => new(() => new(records))).Value;
    /// <summary>Reads every door of the game that leads elsewhere, on another thread, before anyone asks for one.</summary>
    internal void ReadPortalsAhead() => _ = Task.Run(() =>
    {
        try
        {
            _ = TravelPortals;
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException or IOException or ObjectDisposedException) { }
    });
    internal bool PortalsRead
    {
        get
        {
            if (_travelPortals?.IsValueCreated == true) return true;
            ReadPortalsAhead();
            return false;
        }
    }
    private readonly Dictionary<FalloutFormKey, CellNavigationGraph> _travelNavigation = [];
    private readonly Dictionary<FalloutFormKey, Task> _travelReads = [];
    private Func<FalloutFormKey, FalloutFormKey>? _travelRegionOf;

    private readonly Dictionary<FalloutFormKey, FalloutFormKey> _travelRegions = [];

    internal FalloutFormKey TravelRegion(FalloutFormKey cell)
    {
        if (_travelRegions.TryGetValue(cell, out var region)) return region;
        var definition = FalloutCellSceneReader.ReadDefinition(records, cell);
        region = (definition.Flags & 1) == 0 ? definition.Worldspace ?? cell : cell;
        _travelRegions[cell] = region;
        return region;
    }

    internal bool SameTravelRegion(FalloutFormKey first, FalloutFormKey second) =>
        FalloutFormKeyComparer.Instance.Equals(TravelRegion(first), TravelRegion(second));

    internal CellNavigationGraph TravelNavigation(FalloutFormKey cell)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        var region = TravelRegion(cell);
        if (_travelNavigation.TryGetValue(region, out var navigation)) return navigation;
        _travelNavigation.Add(region, navigation = FalloutNavigationSources.Region(records, cell));
        return navigation;
    }

    internal FalloutFormKey? TravelPortal(FalloutFormKey actor, FalloutFormKey destination)
    {
        var origin = Placement(actor).Cell;
        if (TravelRegion(origin) == TravelRegion(destination)) return null;
        // The walking map of a building is read only when the way really leads through one of its doors. A door whose map is
        // broken is left out and the next best way is taken.
        HashSet<FalloutFormKey>? broken = null;
        Exception? fault = null;
        while (true)
        {
            IReadOnlyList<FalloutFormKey> route;
            try { route = TravelRoute(actor, origin, destination, broken); }
            catch (FalloutCampaignPortalUnavailableException error) when (fault is not null)
            {
                throw new NotSupportedException(error.Message, fault);
            }
            var refused = false;
            foreach (var door in route)
                try
                {
                    TravelNavigation(Placement(door).Cell).RequireDoorAssociations(door);
                    if (FalloutCellSceneReader.ReadTeleport(records.GetEffective(door)) is { Door: var arrival }) TravelNavigation(Placement(arrival).Cell).RequireDoorAssociations(arrival);
                }
                catch (Exception error) when (error is InvalidDataException or NotSupportedException or KeyNotFoundException)
                {
                    fault ??= error;
                    (broken ??= []).Add(door);
                    refused = true;
                }
            if (!refused) return route.Count == 0 ? null : route[0];
        }
    }

    private IReadOnlyList<FalloutFormKey> TravelRoute(FalloutFormKey actor, FalloutFormKey origin, FalloutFormKey destination, HashSet<FalloutFormKey>? without = null) =>
        TravelPortals.Find(origin, destination, door => without?.Contains(door) != true && TravelPortalOpens(actor, door), _travelRegionOf ??= TravelRegion);

    /// <summary>The doors a player goes through from one place to another. A lock is no hindrance to look for the way.</summary>
    internal IReadOnlyList<FalloutFormKey> PlayerDoors(FalloutFormKey origin, FalloutFormKey destination, Func<FalloutFormKey, bool>? open = null) => TravelRegion(origin) == TravelRegion(destination) ? [] :
        TravelPortals.Find(origin, destination, door => CanActivate(door) && open?.Invoke(door) != false, _travelRegionOf ??= TravelRegion);

    /// <summary>
    /// Whether every walking map on the way there has been read. Those that have not are read on other threads, and whoever
    /// wants to leave waits a moment instead of holding up the game.
    /// </summary>
    internal bool TravelPrepared(FalloutFormKey actor, FalloutFormKey destination)
    {
        var origin = Placement(actor).Cell;
        IEnumerable<FalloutFormKey> cells = [origin];
        if (TravelRegion(origin) != TravelRegion(destination))
        {
            if (!PortalsRead) return false;
            // Without a way there is nothing to wait for; whoever asks for the way is told why.
            try
            {
                cells = [origin, destination, .. TravelRoute(actor, origin, destination).SelectMany(door => new[] { Placement(door).Cell, FalloutCellSceneReader.ReadTeleport(records.GetEffective(door)) is { Door: var arrival } ? Placement(arrival).Cell : origin })];
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FalloutCampaignPortalUnavailableException or KeyNotFoundException)
            {
                return true;
            }
        }
        var ready = true;
        foreach (var cell in cells.Distinct())
        {
            var region = TravelRegion(cell);
            if (_travelNavigation.ContainsKey(region)) continue;
            if (!_travelReads.TryGetValue(region, out var read)) _travelReads.Add(region, read = Task.Run(() => FalloutNavigationSources.Region(records, cell)));
            if (!read.IsCompleted) ready = false; else _ = read.Exception;
        }
        return ready;
    }

    internal bool CanUseTravelPortal(FalloutFormKey actor, FalloutFormKey door)
    {
        if (!TravelPortalOpens(actor, door)) return false;
        TravelNavigation(Placement(door).Cell).RequireDoorAssociations(door);
        return true;
    }

    private bool TravelPortalOpens(FalloutFormKey actor, FalloutFormKey door)
    {
        var source = records.GetEffective(door);
        if (!CanActivate(door) || (source.Flags & 0x100) != 0 || !CanNpcOpenDoor(door, actor)) return false;
        if (Get(door).ScriptError is { } error) throw new NotSupportedException($"Travel door {door} retains a source failure: {error}");
        return !FalloutActivationParents.ParentOnly(source);
    }

    internal FalloutReferencePlacement TravelPortalArrival(FalloutFormKey door, out FalloutFormKey destination)
    {
        var source = records.GetEffective(door);
        if (source.Signature != "REFR" || records.GetEffective(Get(door).Base).Signature != "DOOR")
            throw new InvalidDataException("Travel portal is not a winning placed door.");
        var teleport = FalloutCellSceneReader.ReadTeleport(source) ?? throw new InvalidDataException("Travel portal has no XTEL.");
        if ((teleport.Flags & ~1u) != 0) throw new NotSupportedException("Travel portal has unowned XTEL flags.");
        destination = teleport.Door;
        if (records.GetEffective(Get(destination).Base).Signature != "DOOR")
            throw new InvalidDataException("Travel portal destination is not a placed door.");
        var placement = new FalloutReferencePlacement(Placement(destination).Cell,
            (float[])teleport.Position.Clone(), (float[])teleport.RotationRadians.Clone());
        placement.Validate();
        return placement;
    }

    internal void ValidateTravelPortalArrival(FalloutFormKey actor, FalloutTravelProgress progress)
    {
        var receipt = progress.PortalArrival ?? throw new InvalidDataException("Travel has no committed portal receipt.");
        ValidateCommittedPortalPlacement(actor, receipt.SourceDoor, receipt.DestinationDoor);
        ValidateRemainingTravelRoute(Placement(actor).Cell, progress.Cell);
    }

    internal void ValidateCommittedPortalPlacement(FalloutFormKey actor, FalloutFormKey door, FalloutFormKey destinationDoor)
    {
        var expected = TravelPortalArrival(door, out var destination);
        var actual = Placement(actor);
        if (destination != destinationDoor || actual.Cell != expected.Cell ||
            !actual.Position.SequenceEqual(expected.Position) || !actual.RotationRadians.SequenceEqual(expected.RotationRadians))
            throw new InvalidDataException("Saved Travel portal arrival differs from its accepted source XTEL placement.");
    }

    internal void ValidateTravelPortalLeg(FalloutFormKey actor, FalloutFormKey door, FalloutFormKey target)
    {
        if (TravelRegion(Placement(door).Cell) != TravelRegion(Placement(actor).Cell))
            throw new InvalidDataException("Saved Travel portal is outside the actor's current region.");
        var arrival = TravelPortalArrival(door, out _);
        ValidateRemainingTravelRoute(arrival.Cell, target);
    }

    private void ValidateRemainingTravelRoute(FalloutFormKey origin, FalloutFormKey destination)
    {
        if (TravelRegion(origin) == TravelRegion(destination)) return;
        // Locks can change after the preceding event. Persistence validates
        // topology; the next resident approach rechecks current admission.
        _ = TravelPortals.Find(origin, destination, _ => true, TravelRegion);
    }
}
