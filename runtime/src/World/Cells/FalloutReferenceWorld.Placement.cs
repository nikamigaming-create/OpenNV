using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed record FalloutReferencePlacement(FalloutFormKey Cell, float[] Position, float[] RotationRadians)
{
    internal void Validate()
    {
        if (string.IsNullOrWhiteSpace(Cell.OwnerPlugin) || Cell.ObjectId == 0 ||
            Position is not { Length: 3 } || RotationRadians is not { Length: 3 } ||
            Position.Concat(RotationRadians).Any(value => !float.IsFinite(value)))
            throw new InvalidDataException("Reference placement is invalid.");
    }
    internal FalloutReferencePlacement Copy() => new(Cell, (float[])Position.Clone(), (float[])RotationRadians.Clone());
}

internal sealed partial class FalloutReferenceWorld
{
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
            stopped = null; instance.ProcedureCaptureBlocker = null;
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
        if (instance is not { LeaveSeat: null, FurnitureContinuation: null } && (PlacementNow(reference) is var was && was.Cell != next.Cell || Apart(was, next) > 1)) { instance.LeaveSeat?.Invoke(); RiseFromSeat(reference); }
        ForgetWay(reference); _lastLooked.Remove(reference); if (!IsResident(reference) && UnloadedPackages is not null) LeaveSight(reference);
        instance.Placement = next;
        instance.RegionCellAttached = false;
        instance.SandboxAdmissionFailure = relocated;
        instance.PackageMotion = null;
        instance.SandboxRescan = null;
        instance.Engagement = null;
        instance.AggroWarning = null; instance.Investigation = null;
        instance.HitReaction = null;
        instance.PlacementRevision = ++PlacementRevision;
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
            var observed = live(); observed.Validate();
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
        _instances.Values.Where(instance => instance.PlacementRevision > revision).ToArray();

    internal FalloutCellScene ComposeResidency(FalloutCellScene scene, float unitsToMetres,
        IReadOnlyList<FalloutCellDefinition>? exteriorCells = null, long? appliedRevision = null)
    {
        if (!float.IsFinite(unitsToMetres) || unitsToMetres <= 0)
            throw new ArgumentOutOfRangeException(nameof(unitsToMetres));
        var coordinates = exteriorCells?.Select(cell => cell.Coordinates!.Value).ToHashSet();
        bool Resident(FalloutReferencePlacement placement, bool regionAttached)
        {
            var cell = FalloutCellSceneReader.ReadDefinition(records, placement.Cell);
            if (scene.Cell.Worldspace is null) return placement.Cell == scene.Cell.FormKey;
            if (cell.Worldspace != scene.Cell.Worldspace) return false;
            if (regionAttached)
                return exteriorCells?.Any(value => value.FormKey == placement.Cell) ?? placement.Cell == scene.Cell.FormKey;
            var coordinate = ((int)MathF.Floor(placement.Position[0] / 4096), (int)MathF.Floor(placement.Position[1] / 4096));
            return coordinates?.Contains(coordinate) ?? coordinate == scene.Cell.Coordinates;
        }
        var references = scene.References.ToDictionary(reference => reference.FormKey);
        var bases = scene.BaseObjects.ToDictionary(pair => pair.Key, pair => pair.Value);
        foreach (var instance in _instances.Values.Where(value => value.Placement is not null ||
            value.PackageMotion is not null || value.Engagement is not null))
        {
            // A package can start between a script's MoveTo and presentation
            // consuming it. Even fresh motion in this window describes the old
            // body. Once the revision is applied, normal live motion wins again.
            bool pending = appliedRevision.HasValue && instance.PlacementRevision > appliedRevision.Value &&
                instance.Placement is not null;
            var placement = !pending && (instance.PackageMotion is not null || instance.Engagement is not null)
                ? SpatialPlacement(instance.Reference, null, unitsToMetres, requireFacing: true)
                : Placement(instance.Reference);
            if (!Resident(placement, instance.RegionCellAttached)) { references.Remove(instance.Reference); continue; }
            var source = PlacementSource(instance);
            var reference = source.References.Single(value => value.FormKey == instance.Reference);
            references[instance.Reference] = reference with
            {
                Position = (float[])placement.Position.Clone(),
                RotationRadians = (float[])placement.RotationRadians.Clone()
            };
            bases.TryAdd(instance.Base, source.BaseObjects[instance.Base]);
        }
        return scene with { References = references.Values.ToArray(), BaseObjects = bases };
    }

    internal void ReplaceResidentCell(FalloutCellScene scene)
    {
        if (!_residentCells.TryGetValue(scene.Cell.FormKey, out var previous))
            throw new InvalidOperationException("Cannot update an unloaded CELL.");
        var next = scene.References.Select(reference => Get(reference.FormKey)).ToArray();
        if (next.Select(instance => instance.Reference).Distinct().Count() != next.Length ||
            next.Where((instance, index) => instance.Cell != scene.References[index].Cell).Any())
            throw new InvalidDataException("Replacement residency changed source reference identity.");
        var oldKeys = previous.Select(instance => instance.Reference).ToHashSet();
        var newKeys = next.Select(instance => instance.Reference).ToHashSet();
        _residentSnapshot = null;
        foreach (var key in oldKeys.Except(newKeys))
        {
            var remaining = _residentReferences[key] - 1;
            if (remaining > 0) _residentReferences[key] = remaining;
            else
            {
                _residentReferences.Remove(key);
                var instance = _instances[key];
                if (instance.DeletePending) { instance.Deleted = true; instance.DeletePending = false; }
            }
        }
        foreach (var key in newKeys.Except(oldKeys)) _residentReferences[key] = _residentReferences.GetValueOrDefault(key) + 1;
        _residentCells[scene.Cell.FormKey] = next;
        _residentSnapshot = null;
    }
}
