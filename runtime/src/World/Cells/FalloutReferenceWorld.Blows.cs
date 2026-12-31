using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    /// <summary>Wears what somebody has on where a blow met them.</summary>
    internal void WearArmor(FalloutFormKey reference, byte part, float faced, int level, FalloutGlobalState? globals)
    {
        var worn = EquippedArmor(reference, level, globals);
        var inventory = Inventory(reference, level, globals).Contents;
        if (FalloutArmorWear.Struck(records, inventory, worn, part, faced) is not { } piece) return;
        inventory.Publish([piece]);
        // What has fallen to pieces is worn no longer.
        if (FalloutWeaponCondition.SelectedCondition(piece) <= 0 && inventory.Unequip(records, piece.FormKey)) InventoryChanged(reference);
    }

    /// <summary>Somebody lets go of a weapon, which then lies in the world like anything dropped. False when it cannot be parted from them.</summary>
    internal bool LetGo(FalloutFormKey reference, FalloutFormKey weapon, FalloutReferencePlacement placement, int level, FalloutGlobalState? globals)
    {
        var inventory = Inventory(reference, level, globals).Contents;
        if (inventory.Item(weapon) is not { UnequipLocked: false } || !FalloutInventoryAccess.CanTransfer(records, records.GetEffective(weapon), true)) return false;
        var item = PrepareDroppedItem(inventory, weapon, 0, 1, placement, reference);
        using var publication = PrepareDroppedPublication(item);
        inventory.DropInstance(records, weapon, 0, 1, inventory.Revision, publication);
        InventoryChanged(reference);
        return true;
    }
}
