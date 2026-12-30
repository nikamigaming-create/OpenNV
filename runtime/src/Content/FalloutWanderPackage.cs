using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

// PACK Wander (5) owns a persistent search area. It has no Sandbox task
// chooser, furniture transitions or meal clock.
internal sealed record FalloutWanderPackage(FalloutFormKey Form, uint Flags, FalloutPackageLocation Area)
{
    internal bool Running => (Flags & 0x2000) != 0;
    internal bool WeaponDrawn => (Flags & 0x800000) != 0;
    internal bool DefensiveCombat => (Flags & 0x400000) != 0;

    internal static FalloutWanderPackage Read(FalloutPluginRecord record)
    {
        var source = FalloutScriptPackage.Read(record);
        var data = FalloutPackageData.Read(record);
        if (data.Procedure != 5) throw new InvalidDataException("Wander needs PACK procedure 5.");
        var area = source.LocationDeclaration ?? throw new InvalidDataException("Wander has no location.");
        if (area.Type is not (0 or 2 or 3 or 6) || area.Radius <= 0)
            throw new NotSupportedException($"Wander {record.FormKey} has an unsupported search area {area.Type}/{area.Radius}.");
        const uint supported = 0x1000 | 0x2000 | 0x400000 | 0x800000 | FalloutScriptPackage.HeadTrackingOffFlag |
            FalloutScriptPackage.WeaponsUnequippedFlag;
        if ((data.Flags & ~supported) != 0 || (data.Flags & 0x1000) == 0 && data.BehaviorFlags != 0 ||
            data.SpecificFlags is not (null or 0) || source.Idles.Count != 0 ||
            record.ReadSubrecords().Any(field => field.Signature is "PLD2" or "PTDT" or "PTD2"))
            throw new NotSupportedException($"Wander {record.FormKey} has additional flags, idles or target inputs.");
        return new(record.FormKey, data.Flags, area);
    }

    internal FalloutActorPackageStartLocation Origin(FalloutReferenceWorld world, FalloutFormKey actor)
    {
        if (Area.Type == 2)
        {
            var start = world.ActorPackageStartLocation(actor) ??
                throw new InvalidDataException("Current-location Wander has no retained start.");
            start.Validate();
            return start;
        }
        var pose = Area.Type switch
        {
            3 => world.EditorPlacement(actor),
            0 => world.Placement(Area.Form!.Value),
            6 => world.Placement(world.GetLinkedRef(actor) ??
                throw new NotSupportedException("Linked Wander has no target.")),
            _ => throw new NotSupportedException("Unhandled Wander location.")
        };
        pose.Validate();
        return new(pose.Cell, (float[])pose.Position.Clone());
    }
}
