using System.Buffers.Binary;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutFindFurniturePackage(FalloutFormKey Form, uint Flags, FalloutFormKey? Location,
    int Radius, int TargetType, FalloutFormKey? Target, FalloutFindPackage Declaration)
{
    internal bool Running => (Flags & 0x2000) != 0;

    internal static FalloutFindFurniturePackage Read(FalloutPluginRecord record)
    {
        var declaration = FalloutFindPackage.Read(record);
        var source = declaration.Source;
        var direct = source.LocationType is null && declaration.Target is { Type: 0, Form: not null };
        var data = declaration.Data;
        var flags = data.Flags;
        const uint owned = 2 | 4 | 0x400 | 0x1000 | 0x2000;
        // An explicit target without PLDT has no object search. Its low
        // search options do not choose a candidate. Retain them in Data and
        // continue refusing additional acquisition / behavior flags.
        FalloutPackageParts.Manners(record, data, owned, direct ? (ushort)0xff : (ushort)0, "PLD2", "PTD2");
        var target = declaration.Target;
        if (target.CountOrDistance != 0)
            FalloutPackageParts.Report(record.FormKey, "finding a set number");
        FalloutFormKey? key = target.Type switch
        {
            0 or 1 => target.Form ?? throw new InvalidDataException("Find Furniture target is absent."),
            2 when target.RawTarget == 11 => null,
            _ => throw new NotSupportedException("Find target requires its non-furniture interaction owner."),
        };
        return new(record.FormKey, flags, direct ? key : source.LocationDeclaration?.Form,
            direct ? 0 : source.LocationRadius, target.Type, key, declaration);
    }

    internal IReadOnlyList<FalloutPlacedReference> Candidates(FalloutPluginStack records, FalloutReferenceWorld world,
        FalloutFormKey actor, FalloutCellScene cell)
    {
        var actorState = world.Get(actor);
        if (records.GetEffective(actorState.Base).Signature is not ("NPC_" or "CREA"))
            throw new InvalidDataException("Find Furniture caller is not an actor.");
        var direct = Declaration.Source.LocationType is null;
        if (direct && (records.GetEffective(Location!.Value).Signature != "REFR" ||
            records.GetEffective(world.Get(Location.Value).Base).Signature != "FURN"))
            throw new NotSupportedException("Direct Find target requires its non-furniture interaction owner.");
        var location = direct ? world.Placement(Location!.Value) : Declaration.Location(records, world, actor);
        // A seat in another cell is looked for once the actor is in it.
        if (location.Cell != cell.Cell.FormKey) return [];
        return cell.References.Where(reference => Eligible(reference)).ToArray();

        bool Eligible(FalloutPlacedReference reference)
        {
            if (cell.BaseObjects[reference.Base].Signature != "FURN" || !world.CanActivate(reference.FormKey) ||
                TargetType == 0 && Target != reference.FormKey || TargetType == 1 && Target != reference.Base) return false;
            var placement = world.Placement(reference.FormKey);
            if (placement.Cell != location.Cell || Enumerable.Range(0, 3).Sum(index =>
                Math.Pow((double)placement.Position[index] - location.Position[index], 2)) > (double)Radius * Radius && Radius > 0) return false;
            var furniture = records.GetEffective(reference.Base);
            var markers = furniture.ReadSubrecords().Single(field => field.Signature == "MNAM").Data;
            if (markers.Length != 4) throw new InvalidDataException("Find Furniture has invalid source marker flags.");
            if ((BinaryPrimitives.ReadUInt32LittleEndian(markers.Span) & 0xc0000000u) != 0x40000000u) return false;
            return world.ActorMayUseFurniture(actor, reference.FormKey);
        }
    }
}
