using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutSandboxPackage(FalloutFormKey Form, uint Flags, int LocationType,
    FalloutFormKey? Reference, int Radius, FalloutSandboxActivities Activities)
{
    internal const string CaptureBlockerPrefix = "Sandbox continuation: ";
    internal bool Running => (Flags & 0x2000) != 0;
    internal bool WeaponDrawn => (Flags & 0x800000) != 0;
    internal bool DefensiveCombat => (Flags & 0x400000) != 0;
    // Pre-combat search is distinct from a positively detected opponent.
    // The active threat path already requires direct detection.
    internal bool NoCombatAlert => (Flags & 0x08000000) != 0;
    internal bool ContinueIfPlayerNear => (Flags & 0x200) != 0;
    internal bool RetainsSelection(bool playerInSameCell, bool forced) =>
        !forced && ContinueIfPlayerNear && playerInSameCell;

    internal static FalloutSandboxPackage Read(FalloutPluginRecord record)
    {
        var source = FalloutScriptPackage.Read(record);
        var activities = FalloutSandboxActivities.Read(record);
        var data = FalloutPackageData.Read(record);
        const uint owned = 2 | 4 | 0x200 | 0x400 | 0x1000 | 0x2000 | 0x400000 | 0x800000 | 0x08000000 | FalloutScriptPackage.HeadTrackingOffFlag |
            FalloutScriptPackage.WeaponsUnequippedFlag;
        FalloutPackageParts.Manners(record, data, owned, source.Procedure == 12 ? (ushort)0x3f : ushort.MaxValue, "PLD2", "PTDT", "PTD2");
        if (source.Idles.Count != 0) FalloutPackageParts.Report(record.FormKey, "own idles while about the place");
        // A whole cell is taken as everything within reach of the spot in it where one stands.
        return new(record.FormKey, data.Flags, source.LocationType ?? 3, source.LocationDeclaration?.Form,
            source.LocationType == 1 ? Math.Max(source.LocationRadius, 8192) : source.LocationRadius, activities);
    }

    internal FalloutTravelProgress Location(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor)
    {
        if (LocationType is 1 or 4 or 6)
        {
            return new FalloutTravelPackage(Form, Flags, 0, world.PackagePlace(actor, LocationType, Reference), Radius).Start(records, world, actor);
        }
        if (LocationType != 2) return new FalloutTravelPackage(Form, Flags, LocationType, Reference, Radius).Start(records, world, actor);
        var start = world.ActorPackageStartLocation(actor) ??
            throw new NotSupportedException("Current-location Sandbox has no retained actor package-start location.");
        start.Validate();
        return new(start.Cell, start.Position, false);
    }

    internal void RequireRetainedStart(FalloutPluginStack records, FalloutReferenceInstance actor)
    {
        if (LocationType != 2) return;
        var start = actor.PackageStartLocation ??
            throw new InvalidDataException("Current-location Sandbox has no retained actor start location.");
        start.Validate();
        if (records.GetEffective(start.Cell).Signature != "CELL")
            throw new InvalidDataException("Current-location Sandbox has no source CELL.");
    }
}
