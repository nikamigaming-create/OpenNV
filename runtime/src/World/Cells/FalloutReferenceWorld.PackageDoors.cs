using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>
    /// Somebody locks up, or opens, as their routine begins (POBA), has come to its place (PLDT) or is over (POEA, POCA). This concerns the
    /// doors that lead out of the building they own or the routine names, and those that are theirs alone. Only a door that has a lock can be
    /// locked, and one that is somebody else's is left alone. Returns how many were changed.
    /// </summary>
    internal int RequirePackageDoorActions(FalloutFormKey actor, FalloutScriptPackage package, string kind)
    {
        var (locks, unlocks) = kind switch
        {
            "POBA" => (0x08u, 0x40u),
            "PLDT" => (0x20u, 0x100u),
            "POEA" or "POCA" => (0x10u, 0x80u),
            _ => throw new InvalidDataException("Package door actions have no typed lifecycle phase.")
        };
        var opens = (package.Flags & unlocks) != 0;
        if (!opens && (package.Flags & locks) == 0) return 0;
        var here = Placement(actor).Cell;
        var named = PackageCell(actor, package);
        var changed = 0;
        foreach (var cell in new[] { here, named }.OfType<FalloutFormKey>().Distinct())
        {
            if (!_placementSourceCells.TryGetValue(cell, out var scene))
                _placementSourceCells.Add(cell, scene = FalloutCellSceneReader.Read(records, cell));
            if ((scene.Cell.Flags & 1) == 0) continue; // the open land has no door to close behind oneself
            var landlord = LocalOwnership(AccessRecord(cell)).Owner ?? EncounterOwner(CellEncounterZone(cell));
            var doors = scene.References.Where(reference => scene.BaseObjects[reference.Base].Signature == "DOOR")
                .Select(reference => reference.FormKey).Concat(_instances.Values
                    .Where(instance => instance.Placement?.Cell == cell && records.GetEffective(instance.Base).Signature == "DOOR")
                    .Select(instance => instance.Reference)).Distinct().ToArray();
            foreach (var door in doors)
            {
                if (_instances.TryGetValue(door, out var known) && (known is { Deleted: true } or { DeletePending: true } || Placement(door).Cell != cell)) continue;
                if (EffectiveLock(door).State is not { } state || state.Locked != opens) continue;
                var personal = Ownership(door, inheritRank: false).Owner;
                if (personal is null && FalloutCellSceneReader.ReadTeleport(records.GetEffective(door)) is null) continue;
                // Nobody locks a door that would then keep them out themselves.
                if ((personal ?? landlord) is { } owner ? !IsOrBelongsTo(actor, owner) : cell != named || !opens && cell != here) continue;
                if (opens) UnlockReference(door); else LockReference(door, state.Level);
                changed++;
            }
        }
        return changed;
    }

    private bool IsOrBelongsTo(FalloutFormKey actor, FalloutFormKey owner) => owner == actor || owner == ActorBase(actor) ||
        records.GetEffective(owner).Signature == "FACT" && ActorFactions(actor).GetValueOrDefault(owner, (sbyte)-1) >= 0;

    private FalloutFormKey? PackageCell(FalloutFormKey actor, FalloutScriptPackage package)
    {
        try
        {
            return package.LocationDeclaration switch
            {
                null => null,
                { Type: 1, Form: { } cell } => cell,
                { Type: 2 } => Placement(actor).Cell,
                { Type: 3 } => EditorPlacement(actor).Cell,
                { } place => PackagePlace(actor, place.Type, place.Form) is { } reference && records.RuntimeFormId(reference) != 0x14 ? Placement(reference).Cell : null
            };
        }
        catch (Exception error) when (RoutineFault(error)) { return null; }
    }
}
