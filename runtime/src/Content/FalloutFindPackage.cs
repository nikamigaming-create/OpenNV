using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

// This is the source declaration shared by Find consumers. Reading it does not
// admit a target category, package flag, acquisition or movement behavior.
internal sealed record FalloutFindPackage(FalloutScriptPackage Source, FalloutPackageData Data, FalloutPackageTarget Target)
{
    internal bool AllowKilling => (Data.SpecificFlags.GetValueOrDefault() & 0x0200) != 0;
    internal bool AllowFalls => (Data.Flags & FalloutScriptPackage.AllowFallsFlag) != 0;

    /// <summary>Whether what is looked for is a place to sit or lie, which is then used.</summary>
    internal static bool SeeksFurniture(FalloutPluginStack records, FalloutPluginRecord package)
    {
        if (!package.ReadSubrecords().Any(field => field.Signature == "PTDT")) return false;
        var target = FalloutPackageTarget.Read(package);
        return target.Type switch
        {
            0 => target.Form is { } reference && records.TryGetEffective(reference, out var placed) && placed.Signature == "REFR" &&
                records.GetEffective(FalloutDialogueTopic.RequiredForm(placed, "NAME")).Signature == "FURN",
            1 => target.Form is { } kind && records.TryGetEffective(kind, out var form) && form.Signature == "FURN",
            2 => target.RawTarget == 11,
            _ => false
        };
    }

    internal static FalloutFindPackage Read(FalloutPluginRecord record)
    {
        var data = FalloutPackageData.Read(record);
        if (data.Procedure != 0) throw new InvalidDataException("Find source is not a Find procedure.");
        return new(FalloutScriptPackage.Read(record), data, FalloutPackageTarget.Read(record));
    }

    // The actor's retained start is shared with the Sandbox location owner.
    // Other source types are explicit refusals until their search owners exist.
    internal FalloutReferencePlacement Location(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor)
    {
        if (records.GetEffective(world.Get(actor).Base).Signature is not ("NPC_" or "CREA"))
            throw new InvalidDataException("Find caller is not an actor.");
        FalloutReferencePlacement placement;
        if (Source.LocationType == 2)
        {
            if (world.ActorPackageStartLocation(actor) is { } start)
            {
                start.Validate();
                placement = new(start.Cell, (float[])start.Position.Clone(), [0, 0, 0]);
            }
            else placement = world.Placement(actor);
        }
        else if (Source.LocationType == 3) placement = world.EditorPlacement(actor);
        else placement = world.PackagePlace(actor, Source.LocationType, Source.LocationDeclaration?.Form) is { } reference ? world.PlacementNow(reference) : world.Placement(actor);
        placement.Validate();
        if (records.GetEffective(placement.Cell).Signature != "CELL")
            throw new InvalidDataException("Find location has no source CELL.");
        return placement;
    }
}
