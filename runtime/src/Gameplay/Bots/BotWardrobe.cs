using System.Buffers.Binary;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Gameplay.Bots;

/// <summary>Which of the carried suits of armour a player going into danger puts on.</summary>
internal static class BotWardrobe
{
    private const uint Body = 2;
    private const byte PowerArmor = 0x20;

    /// <summary>A suit that keeps out more than the one worn, or nothing when none does.</summary>
    internal static FalloutFormKey? Better(FalloutPluginStack records, FalloutPlayerInventory inventory)
    {
        var worn = inventory.EquippedObject(records, Body);
        if (worn is { } dressed && HasScript(records.GetEffective(dressed))) return null;
        var protection = worn is { } suit ? Protection(records, inventory.Item(suit)!) : 0;
        return inventory.Items.Where(item => item.RecordType == "ARMO" && item.FormKey != worn && Wearable(records.GetEffective(item.FormKey)))
            .Select(item => (item.FormKey, Protection: Protection(records, item))).Where(candidate => candidate.Protection > protection)
            .OrderByDescending(candidate => candidate.Protection).ThenBy(candidate => candidate.FormKey.ToString(), StringComparer.Ordinal)
            .Select(candidate => (FalloutFormKey?)candidate.FormKey).FirstOrDefault();
    }

    private static bool Wearable(FalloutPluginRecord armor)
    {
        var slots = armor.ReadSubrecords().Single(field => field.Signature == "BMDT").Data.Span;
        return (BinaryPrimitives.ReadUInt32LittleEndian(slots) & 1u << (int)Body) != 0 && (slots[4] & PowerArmor) == 0 && !HasScript(armor);
    }

    // A suit with a script is a disguise or a quest's own: wearing it does more than protect.
    private static bool HasScript(FalloutPluginRecord armor) => armor.ReadSubrecords().Any(field => field.Signature == "SCRI");

    private static float Protection(FalloutPluginStack records, FalloutCampaignItem item)
    {
        var full = FalloutArmorDefense.Read(records.GetEffective(item.FormKey));
        return (records.IsStandaloneFallout3 ? full.Resistance : full.Threshold) *
            FalloutArmorDefense.ConditionShare(records, FalloutWeaponCondition.SelectedCondition(item));
    }
}
