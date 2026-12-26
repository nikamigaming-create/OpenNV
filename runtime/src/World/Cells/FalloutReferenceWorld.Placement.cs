using System.Runtime.InteropServices;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed record FalloutReferencePlacement(FalloutFormKey Cell, float[] Position, float[] RotationRadians)
{
    internal void Validate()
    {
        if (string.IsNullOrWhiteSpace(Cell.OwnerPlugin) || Cell.ObjectId == 0 ||
            Position is not { Length: 3 } || RotationRadians is not { Length: 3 } || !Finite(Position) || !Finite(RotationRadians))
            throw new InvalidDataException("Reference placement is invalid.");
    }

    // Whoever walks is asked where they are many times in every frame.
    private static bool Finite(float[] axes) => float.IsFinite(axes[0]) && float.IsFinite(axes[1]) && float.IsFinite(axes[2]);

    internal FalloutReferencePlacement Copy() => new(Cell, (float[])Position.Clone(), (float[])RotationRadians.Clone());
}

/// <summary>What has changed about who and what is here. Everything else in the place is as it was.</summary>
/// <param name="Scene">The whole place, as it is now.</param>
/// <param name="Placed">Whatever is here and may stand elsewhere than before, or was not here before.</param>
/// <param name="Left">Whatever was here and is no longer.</param>
internal sealed record FalloutResidencyChange(FalloutCellScene Scene, IReadOnlyDictionary<FalloutFormKey, FalloutPlacedReference> Placed,
    IReadOnlySet<FalloutFormKey> Left);

internal sealed partial class FalloutReferenceWorld
{
    // Whoever and whatever may stand elsewhere than its record says: people and creatures, and the few things that were ever moved. It
    // spares every question about places a look at each wall and stone of the land.
    private readonly HashSet<FalloutReferenceInstance> _movable = [];
    private readonly Dictionary<FalloutFormKey, FalloutCellScene> _placementSourceCells = [];
    private readonly Dictionary<FalloutFormKey, FalloutPlacedReference> _placementSourceReferences = [];
    internal long PlacementRevision { get; private set; }

    private FalloutCellScene PlacementSource(FalloutReferenceInstance instance)
    {
        if (FalloutPluginStack.IsPlaced(instance.Reference)) return PlacedScene(instance);
        if (!_placementSourceCells.TryGetValue(instance.Cell, out var scene))
        {
            _placementSourceCells.Add(instance.Cell, scene = FalloutCellSceneReader.Read(records, instance.Cell));
            foreach (var reference in scene.References)
                _placementSourceReferences.TryAdd(reference.FormKey, reference);
        }
        return scene;
    }

    private FalloutPlacedReference PlacementSourceReference(FalloutReferenceInstance instance)
    {
        if (!_placementSourceReferences.TryGetValue(instance.Reference, out var source))
        {
            PlacementSource(instance);
            source = _placementSourceReferences[instance.Reference];
        }
        return source;
    }

    internal FalloutReferencePlacement Placement(FalloutFormKey reference)
    {
        var instance = Get(reference);
        if (instance.Placement is { } retained) return retained.Copy();
        var source = PlacementSourceReference(instance);
        return new(instance.Cell, (float[])source.Position.Clone(), (float[])source.RotationRadians.Clone());
    }

    internal FalloutReferencePlacement EditorPlacement(FalloutFormKey reference)
    {
        var instance = Get(reference);
        var source = PlacementSourceReference(instance);
        return new(instance.Cell, (float[])source.Position.Clone(), (float[])source.RotationRadians.Clone());
    }

    internal (FalloutPlacedReference Reference, FalloutBaseObjectDefinition BaseObject) PlacedSource(FalloutFormKey reference)
    {
        var instance = Get(reference);
        var source = PlacementSourceReference(instance);
        var placement = Placement(reference);
        return (source with { Position = placement.Position, RotationRadians = placement.RotationRadians },
            PlacementSource(instance).BaseObjects[source.Base]);
    }

    internal void MoveTo(FalloutFormKey reference, FalloutFormKey destination, float x = 0, float y = 0, float z = 0)
    {
        if (Gone(reference)) return;
        MoveTo(reference, PlacementNow(destination), x, y, z);
    }

    // The game's own files strike a few people and things out for good; an order to them reaches nobody.
    private bool Gone(FalloutFormKey reference) => Get(reference) is { Deleted: true } or { DeletePending: true };

    internal void MoveTo(FalloutFormKey reference, FalloutReferencePlacement target, float x = 0, float y = 0, float z = 0)
    {
        if (Gone(reference)) return;
        var instance = Get(reference);
        var previous = Placement(reference);
        var moved = new FalloutReferencePlacement(target.Cell,
            [target.Position[0] + x, target.Position[1] + y, target.Position[2] + z], previous.RotationRadians);
        moved.Validate();
        moved = ProjectMovedActor(instance, moved);
        SetPlacement(reference, moved);
    }

    internal void SetPlacement(FalloutFormKey reference, FalloutReferencePlacement placement)
    {
        var instance = Get(reference);
        placement.Validate();
        if (instance.Deleted || instance.DeletePending || records.GetEffective(placement.Cell).Signature != "CELL")
            throw new InvalidDataException("Reference placement target is unavailable.");
        var next = placement.Copy();
        var stopped = instance.SandboxAdmissionFailure;
        if (instance.CanCaptureSandboxAdmissionFailure?.Invoke() == true)
            stopped = instance.CaptureSandboxAdmissionFailure?.Invoke() ??
                throw new InvalidDataException("Stopped Sandbox relocation has no capture owner.");
        else if ((stopped is not null && instance.CaptureSandboxAdmissionFailure is not null) ||
            (stopped is null && instance.ProcedureCaptureBlocker?.StartsWith(FalloutSandboxPackage.CaptureBlockerPrefix, StringComparison.Ordinal) == true))
        {
            // Whatever held them up where they stood is of no matter where they are put now: they begin afresh there.
            stopped = null;
            instance.ProcedureCaptureBlocker = null;
        }
        stopped?.Validate(records, instance);
        var relocated = stopped?.Relocate(next);
        var marker = instance.CaptureSandboxMarker is { } capture ? capture() : instance.SandboxMarker;
        if (marker is not null)
        {
            marker.Validate(records, this, instance, live: true);
            if (marker.Phase != FalloutSandboxMarkerPhase.Approach ||
                !OwnsIdleMarker(marker.Marker, 0, reference) ||
                instance.CaptureSandboxMarker is not null && instance.RetireMarkerApproach is null)
                throw new NotSupportedException("Cannot relocate an actor during a marker request or without its reservation.");
        }
        // All admission and copies precede the authoritative placement commit.
        if (marker is not null)
        {
            instance.RetireMarkerApproach?.Invoke();
            ReleaseIdleMarker(marker.Marker, 0, reference);
            instance.SandboxMarker = null;
            if (instance.ProcedureCaptureBlocker == FalloutActorSandboxMarkerContinuation.CaptureBlocker)
                instance.ProcedureCaptureBlocker = null;
        }
        // Nobody takes their chair along, but whoever is only turned round keeps it. Whoever is put elsewhere is no longer on their way.
        if (instance is not { LeaveSeat: null, FurnitureContinuation: null } && (PlacementNow(reference) is var was && was.Cell != next.Cell || Apart(was, next) > 1))
        {
            instance.LeaveSeat?.Invoke();
            RiseFromSeat(reference);
        }
        ForgetWay(reference);
        _lastLooked.Remove(reference);
        if (!IsResident(reference) && UnloadedPackages is not null) LeaveSight(reference);
        instance.Placement = next;
        instance.RegionCellAttached = false;
        instance.SandboxAdmissionFailure = relocated;
        instance.PackageMotion = null;
        instance.SandboxRescan = null;
        instance.Engagement = null;
        instance.AggroWarning = null;
        instance.Investigation = null;
        instance.HitReaction = null;
        MarkMoved(instance);
    }

    private void MarkMoved(FalloutReferenceInstance instance)
    {
        instance.PlacementRevision = ++PlacementRevision;
        _movable.Add(instance);
    }

    internal void SetPositionAxis(FalloutFormKey reference, int axis, float value)
    {
        if (reference == records.RuntimeFormKey(0x14))
            throw new NotSupportedException("Player SetPos requires its queued player-axis transform owner.");
        if (axis is < 0 or > 2 || !float.IsFinite(value)) throw new InvalidDataException("Reference position axis/value is invalid.");
        var state = Get(reference);
        var placement = Placement(reference);
        if (state.QuerySpatialPlacement is { } live)
        {
            var observed = live();
            observed.Validate();
            if (observed.Cell != placement.Cell) throw new InvalidDataException("SetPos live reference has a different authoritative cell.");
            placement = observed.Copy();
        }
        else if (state.PackageMotion is not null || state.Engagement is not null || state.SandboxAdmissionFailure is not null)
            throw new NotSupportedException("Cached actor SetPos requires its current source-space position owner.");
        var cell = FalloutCellSceneReader.ReadDefinition(records, placement.Cell);
        var crosses = axis < 2 && (cell.Flags & 1) == 0 && cell.Worldspace is not null &&
            MathF.Floor(placement.Position[axis] / 4096) != MathF.Floor(value / 4096);
        placement.Position[axis] = value;
        // Over the edge of its square of land it belongs to the next one, where the land has one.
        if (crosses && FalloutExteriorGrid.CellAt(records, cell.Worldspace!.Value,
            ((int)MathF.Floor(placement.Position[0] / 4096), (int)MathF.Floor(placement.Position[1] / 4096))) is { } next)
            placement = placement with { Cell = next };
        // SetPos is an exact source-space edit. It does not perform MoveTo's
        // authored navigation projection or substitute an editor position.
        SetPlacement(reference, placement);
    }

    internal IReadOnlyList<FalloutReferenceInstance> MovedSince(long revision) =>
        _movable.Where(instance => instance.PlacementRevision > revision).ToArray();

    internal FalloutCellScene ComposeResidency(FalloutCellScene scene, float unitsToMetres,
        IReadOnlyList<FalloutCellDefinition>? exteriorCells = null, long? appliedRevision = null) =>
        CompareResidency(scene, unitsToMetres, exteriorCells, appliedRevision).Scene;

    /// <summary>Holds a place against where everybody and everything that can move is now.</summary>
    /// <param name="appliedRevision">The last change of place that can be seen already. A body does not yet stand where a later one put it.</param>
    internal FalloutResidencyChange CompareResidency(FalloutCellScene scene, float unitsToMetres,
        IReadOnlyList<FalloutCellDefinition>? exteriorCells, long? appliedRevision)
    {
        if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0)
            throw new ArgumentOutOfRangeException(nameof(unitsToMetres));
        var place = new ResidentPlace(records, scene.Cell, exteriorCells);
        var placed = new Dictionary<FalloutFormKey, FalloutPlacedReference>();
        var elsewhere = new HashSet<FalloutFormKey>();
        foreach (var instance in _movable)
        {
            var moving = instance.PackageMotion is not null || instance.Engagement is not null;
            if (instance.Placement is null && !moving) continue;
            // A package can start between a script's MoveTo and presentation
            // consuming it. Even fresh motion in this window describes the old
            // body. Once the revision is applied, normal live motion wins again.
            var pending = instance.Placement is not null && instance.PlacementRevision > appliedRevision;
            var placement = moving && !pending
                ? SpatialPlacement(instance.Reference, null, unitsToMetres, requireFacing: true)
                : instance.Placement!;
            if (place.Holds(placement, instance.RegionCellAttached))
                placed.Add(instance.Reference, PlacementSourceReference(instance) with
                {
                    Position = (float[])placement.Position.Clone(),
                    RotationRadians = (float[])placement.RotationRadians.Clone()
                });
            else elsewhere.Add(instance.Reference);
        }

        var references = new List<FalloutPlacedReference>(scene.References.Count + placed.Count);
        var arriving = new Dictionary<FalloutFormKey, FalloutPlacedReference>(placed);
        var left = new HashSet<FalloutFormKey>();
        foreach (var reference in scene.References)
        {
            if (elsewhere.Contains(reference.FormKey)) left.Add(reference.FormKey);
            else references.Add(arriving.Remove(reference.FormKey, out var now) ? now : reference);
        }
        references.AddRange(arriving.Values);
        return new(scene with { References = references, BaseObjects = WithBases(scene.BaseObjects, arriving.Keys) }, placed, left);
    }

    /// <summary>The base objects of a place, and those of whatever has come there from elsewhere.</summary>
    private IReadOnlyDictionary<FalloutFormKey, FalloutBaseObjectDefinition> WithBases(
        IReadOnlyDictionary<FalloutFormKey, FalloutBaseObjectDefinition> bases, IReadOnlyCollection<FalloutFormKey> arriving)
    {
        var foreign = arriving.Select(Get).Where(instance => !bases.ContainsKey(instance.Base)).ToArray();
        if (foreign.Length == 0) return bases;
        var all = new Dictionary<FalloutFormKey, FalloutBaseObjectDefinition>(bases);
        foreach (var instance in foreign) all.TryAdd(instance.Base, PlacementSource(instance).BaseObjects[instance.Base]);
        return all;
    }

    /// <summary>The stretch of the world that is loaded: one room, or the squares of the land around the player.</summary>
    private sealed class ResidentPlace(FalloutPluginStack records, FalloutCellDefinition cell, IReadOnlyList<FalloutCellDefinition>? exteriorCells)
    {
        private readonly HashSet<(int X, int Y)>? _coordinates = exteriorCells?.Select(square => square.Coordinates!.Value).ToHashSet();
        private readonly HashSet<FalloutFormKey>? _attached = exteriorCells?.Select(square => square.FormKey).ToHashSet();

        internal bool Holds(FalloutReferencePlacement placement, bool regionAttached)
        {
            var at = FalloutCellSceneReader.ReadDefinition(records, placement.Cell);
            if (cell.Worldspace is null) return placement.Cell == cell.FormKey;
            if (at.Worldspace != cell.Worldspace) return false;
            if (regionAttached) return _attached?.Contains(placement.Cell) ?? placement.Cell == cell.FormKey;
            var coordinate = ((int)MathF.Floor(placement.Position[0] / 4096), (int)MathF.Floor(placement.Position[1] / 4096));
            return _coordinates?.Contains(coordinate) ?? coordinate == cell.Coordinates;
        }
    }

    /// <summary>Lets a loaded place keep up with whoever came and left.</summary>
    internal void FollowResidency(FalloutResidencyChange change)
    {
        if (!_residentCells.TryGetValue(change.Scene.Cell.FormKey, out var residents))
            throw new InvalidOperationException("Cannot update an unloaded CELL.");
        foreach (var key in change.Left) if (residents.Remove(Get(key))) _ = Release(key);
        foreach (var reference in change.Placed.Values)
        {
            var instance = Get(reference.FormKey);
            if (instance.Cell != reference.Cell) throw new InvalidDataException("Replacement residency changed source reference identity.");
            if (residents.Add(instance)) Admit(reference.FormKey);
        }
    }

    /// <summary>Everybody and everything a place holds. Exterior residency includes persistent references whose source parent is the world cell;
    /// source ancestry remains unchanged in every instance.</summary>
    private HashSet<FalloutReferenceInstance> Residents(FalloutCellScene scene)
    {
        var residents = new HashSet<FalloutReferenceInstance>(scene.References.Count);
        foreach (var reference in scene.References)
        {
            var instance = Get(reference.FormKey);
            if (instance.Cell != reference.Cell || !residents.Add(instance))
                throw new InvalidDataException("Resident cell has conflicting reference ownership.");
        }
        return residents;
    }

    private void Admit(FalloutFormKey reference)
    {
        ++CollectionsMarshal.GetValueRefOrAddDefault(_residentReferences, reference, out _);
        _residentSnapshot = null;
    }

    /// <summary>Takes something out of one place. True when it is in no loaded place any longer.</summary>
    private bool Release(FalloutFormKey reference)
    {
        var remaining = _residentReferences[reference] - 1;
        if (remaining > 0)
        {
            _residentReferences[reference] = remaining;
            return false;
        }
        _residentReferences.Remove(reference);
        _residentSnapshot = null;
        var instance = _instances[reference];
        if (instance.DeletePending)
        {
            instance.Deleted = true;
            instance.DeletePending = false;
        }
        return true;
    }
}
