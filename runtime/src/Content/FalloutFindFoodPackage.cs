using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Content;

// This adapter owns quota completion and a genuinely empty resident search.
// A food source is not permission to execute an unowned acquisition action.
internal sealed record FalloutFindFoodPackage(FalloutFindPackage Declaration)
{
    internal FalloutFormKey Form => Declaration.Source.Form;
    internal bool Running => (Declaration.Data.Flags & 0x2000) != 0;
    internal bool WeaponDrawn => (Declaration.Data.Flags & 0x800000) != 0;
    internal int Count => Declaration.Target.CountOrDistance;

    internal bool QuotaSatisfied(FalloutPlayerInventory inventory, Func<FalloutFormKey, bool> isFood) =>
        inventory.Items.Where(item => item.Count > 0 && isFood(item.FormKey)).Sum(item => (long)item.Count) >= Count;

    /// <summary>The meal hunt that is owned here: so many meals, once a day, from around where the creature is.</summary>
    internal static bool Qualifies(FalloutPluginRecord record)
    {
        var data = FalloutPackageData.Read(record);
        return FalloutPackageLocation.Read(record) is { Type: 2, Radius: > 0 } && record.ReadSubrecords().Any(field => field.Signature == "PTDT") &&
            FalloutPackageTarget.Read(record) is { Type: 2, RawTarget: 18, CountOrDistance: > 0 } && (data.Flags & 0x400) != 0;
    }

    internal static FalloutFindFoodPackage Read(FalloutPluginRecord record)
    {
        var declaration = FalloutFindPackage.Read(record);
        const uint owned = 0x400 | 0x1000 | 0x2000 | 0x800000 | FalloutScriptPackage.HeadTrackingOffFlag | FalloutScriptPackage.WeaponsUnequippedFlag;
        if (!Qualifies(record)) throw new NotSupportedException("Find Food requires its current-location once-per-day quota/empty-search owner.");
        FalloutPackageParts.Manners(record, declaration.Data, owned, 0x200, "PLD2", "PTD2");
        if (declaration.Source.Idles.Count != 0) FalloutPackageParts.Report(record.FormKey, "idles while looking for food");
        return new(declaration);
    }

    internal void Validate(FalloutPluginStack records, FalloutReferenceWorld world, FalloutFormKey actor, FalloutFindFoodProgress progress)
    {
        progress.Validate();
        if (records.GetEffective(world.Get(actor).Base).Signature != "CREA" ||
            Declaration.Location(records, world, actor).Cell != progress.Cell)
            throw new InvalidDataException("Find Food continuation differs from its Creature or retained source region.");
    }
}
