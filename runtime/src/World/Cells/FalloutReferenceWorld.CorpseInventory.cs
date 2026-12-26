using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    private void BindInventoryRemoval(FalloutReferenceInstance instance)
    {
        if (instance.Inventory is { } inventory)
            inventory.Contents.PrepareChange = (before, after) => PrepareReferenceInventoryRemoval(instance, before, after);
    }

    private FalloutInventoryChangeLease? PrepareReferenceInventoryRemoval(FalloutReferenceInstance instance,
        FalloutOpeningInventoryGrant before, FalloutOpeningInventoryGrant after)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (instance.PrepareNativeInventoryRemoval is { } native) return native(before, after);
        if (instance.Injury?.Dead != true) return null;
        // State-only source inventory contracts have no presented equipment.
        // This does not admit a missing native pose or a complete checkpoint.
        if (instance.CorpseEquipment is null && instance.Ragdoll is null && instance.Engagement?.WeaponHandling is null &&
            instance.CaptureCorpseEquipment is null && instance.CaptureCorpseEquipmentForFiniteWait is null && instance.CanCaptureCorpseEquipment is null &&
            instance.CorpseEquipmentCaptureBlocker is null) return null;
        if (instance.CaptureCorpseEquipment is not null ||
            instance.CaptureCorpseEquipmentForFiniteWait is not null || instance.CanCaptureCorpseEquipment is not null || instance.StoppedRetirement is not null)
            throw new NotSupportedException("Corpse transfer requires its settled current equipment owner, not a pending native or audio-retirement binding.");
        var captured = instance.Capture();
        if (captured.CorpseEquipment is not { } equipment) return null;
        FalloutCorpseEquipmentInventoryChange change;
        // Nobody sees this body. When part of what it wears goes, it is dressed afresh from what is left the next time somebody does.
        try { change = FalloutCorpseEquipmentInventoryChange.Prepare(records, equipment, before, after, FormLists); }
        catch (NotSupportedException)
        {
            var (worn, fought) = (instance.CorpseEquipment, instance.Engagement);
            return new(() =>
            {
                instance.CorpseEquipment = null;
                if (instance.Engagement is { } was) instance.Engagement = was with { WeaponHandling = null };
            },
                () =>
                {
                    instance.CorpseEquipment = worn;
                    instance.RestoreEngagement(fought);
                });
        }
        var oldEquipment = instance.CorpseEquipment;
        var oldEngagement = instance.Engagement;
        return new(() =>
        {
            if (!ReferenceEquals(instance.CorpseEquipment, oldEquipment) || instance.Engagement != oldEngagement ||
                !FalloutPlayerInventory.SameSnapshot(instance.Inventory!.Contents.Capture(), after))
                throw new InvalidOperationException("Corpse inventory or independent equipment owner changed before transfer publication.");
            instance.CorpseEquipment = change.After.Copy();
            if (instance.Engagement is { } engagement)
                instance.Engagement = engagement with { WeaponHandling = change.After.WeaponHandling };
        }, () =>
        {
            instance.CorpseEquipment = oldEquipment;
            instance.RestoreEngagement(oldEngagement);
        });
    }
}
