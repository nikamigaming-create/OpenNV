using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed record FalloutCellStandSource(FalloutFormKey Cell, FalloutFormKey? Stand) : IFalloutSourceIndex;

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>
    /// The placed thing a routine is told to go to: the one it names, the one its actor is linked to, a spot to stand in the cell it names, or
    /// the nearest of the kind it names. Nothing when the routine means where the actor is or where the actor belongs.
    /// </summary>
    internal FalloutFormKey? PackagePlace(FalloutFormKey actor, int? type, FalloutFormKey? form) => type switch
    {
        0 => form ?? throw new InvalidDataException("Package location names no reference."),
        1 => CellStand(form ?? throw new InvalidDataException("Package location names no CELL.")),
        4 => NearestOf(actor, form ?? throw new InvalidDataException("Package location names no object.")),
        6 => GetLinkedRef(actor) ?? throw new NotSupportedException("Package location needs a linked reference its actor does not have."),
        null or 2 or 3 => null,
        _ => throw new NotSupportedException($"Package location kind {type} has no owner.")
    };

    // A cell named as a whole has no spot of its own: its first heading or plain marker is where the game puts anyone sent there, else its door.
    private FalloutFormKey CellStand(FalloutFormKey cell)
    {
        if (records.GetEffective(cell).Signature != "CELL") throw new InvalidDataException("Package location cell is not CELL.");
        return records.ReadSourceIndex<FalloutCellStandSource>((owner, _) =>
        {
            var scene = FalloutCellSceneReader.Read(owner, cell);
            int Rank(FalloutPlacedReference reference) => owner.RuntimeFormId(reference.Base) switch
            {
                0x34 => 0,
                0x32 => 1,
                _ => scene.BaseObjects[reference.Base].Signature switch { "DOOR" when reference.Teleport is not null => 2, "FURN" or "IDLM" => 3, _ => 9 }
            };
            var stand = scene.References.Select(reference => (reference, rank: Rank(reference))).Where(row => row.rank < 9).OrderBy(row => row.rank)
                .Select(row => row.reference).FirstOrDefault();
            return new(cell, stand?.FormKey);
        }, scope: cell).Stand ?? throw new NotSupportedException($"CELL {cell} has no marker, door or seat for an actor to go to.");
    }

    /// <summary>What a routine that looks for something finds: the thing itself, or the nearest of its kind around where it is told to look.</summary>
    internal FalloutFormKey FindTarget(FalloutFormKey actor, FalloutFormKey package)
    {
        var find = FalloutFindPackage.Read(records.GetEffective(package)); var target = find.Target;
        if (target.Type == 0) return target.Form ?? throw new InvalidDataException("Find names no reference.");
        if (target.Type == 3) return GetLinkedRef(actor) ?? throw new NotSupportedException("Find needs a linked reference its actor does not have.");
        var around = find.Location(records, this, actor); var radius = (double)find.Source.LocationRadius;
        if (!_placementSourceCells.TryGetValue(around.Cell, out var scene)) _placementSourceCells.Add(around.Cell, scene = FalloutCellSceneReader.Read(records, around.Cell));
        double Away(FalloutFormKey reference) => Enumerable.Range(0, 3).Sum(index => Math.Pow((double)Placement(reference).Position[index] - around.Position[index], 2));
        return scene.References.Where(reference => reference.FormKey != actor && (target.Type == 1 ? reference.Base == target.Form : OfKind(scene.BaseObjects[reference.Base].Signature, target.RawTarget)) &&
                IsEnabled(reference.FormKey) && Placement(reference.FormKey).Cell == around.Cell && (radius == 0 || Away(reference.FormKey) <= radius * radius))
            .OrderBy(reference => Away(reference.FormKey)).Select(reference => (FalloutFormKey?)reference.FormKey).FirstOrDefault() ??
            throw new NotSupportedException("Nothing of what this routine looks for is around.");
    }

    // The kinds of thing a routine can ask for, by the numbers the editor gives them.
    private static bool OfKind(string signature, uint kind) => kind switch
    {
        0 => signature is not ("STAT" or "SCOL" or "LIGH" or "SOUN" or "TREE" or "GRAS" or "MSTT"),
        1 => signature == "ACTI",
        2 or 4 or 19 or 20 => signature == "ARMO",
        3 => signature == "BOOK",
        5 => signature == "CONT",
        6 => signature == "DOOR",
        7 => signature == "INGR",
        8 => signature == "LIGH",
        9 => signature == "MISC",
        10 => signature is "FLOR" or "TREE",
        11 => signature == "FURN",
        12 or (>= 21 and <= 27) => signature == "WEAP",
        13 => signature == "AMMO",
        14 => signature == "NPC_",
        15 => signature == "CREA",
        16 => signature == "KEYM",
        17 or 18 => signature == "ALCH",
        _ => false
    };

    private FalloutFormKey NearestOf(FalloutFormKey actor, FalloutFormKey kind)
    {
        var here = Placement(actor);
        if (!_placementSourceCells.TryGetValue(here.Cell, out var scene))
            _placementSourceCells.Add(here.Cell, scene = FalloutCellSceneReader.Read(records, here.Cell));
        return scene.References.Where(reference => reference.Base == kind && IsEnabled(reference.FormKey) && Placement(reference.FormKey).Cell == here.Cell)
            .OrderBy(reference => Enumerable.Range(0, 3).Sum(index => Math.Pow((double)Placement(reference.FormKey).Position[index] - here.Position[index], 2)))
            .Select(reference => (FalloutFormKey?)reference.FormKey).FirstOrDefault() ??
            throw new NotSupportedException($"No {kind} stands in {here.Cell} for this routine.");
    }
}
