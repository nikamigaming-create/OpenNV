using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>How what somebody wears suffers from the blows it meets.</summary>
internal static class FalloutArmorWear
{
    /// <summary>The piece that covers a part of the body as it is after a blow, the strongest where there are several. Nothing when none is the worse for it.</summary>
    internal static FalloutCampaignItem? Struck(FalloutPluginStack records, FalloutPlayerInventory inventory, IEnumerable<FalloutFormKey> worn, byte part, float faced)
    {
        if (!float.IsFinite(faced) || faced < 0) throw new InvalidDataException("A blow that armour meets is invalid.");
        (FalloutCampaignItem Item, float Rating, int Health)? strongest = null;
        foreach (var key in worn)
        {
            var record = records.GetEffective(key);
            var fields = record.ReadSubrecords().ToArray();
            var slots = fields.Single(field => field.Signature == "BMDT").Data;
            var data = fields.Single(field => field.Signature == "DATA").Data;
            if (slots.Length != 8 || data.Length != 12) throw new InvalidDataException("Armor slots or worth have an invalid extent.");
            if (!FalloutHitRules.Covers(BinaryPrimitives.ReadUInt32LittleEndian(slots.Span), part) || inventory.Item(key) is not { } item) continue;
            var full = FalloutArmorDefense.Read(record);
            var rating = (records.IsStandaloneFallout3 ? full.Resistance : full.Threshold) * FalloutArmorDefense.ConditionShare(records, FalloutWeaponCondition.SelectedCondition(item));
            if (strongest is null || rating > strongest.Value.Rating) strongest = (item, rating, BinaryPrimitives.ReadInt32LittleEndian(data.Span[4..]));
        }
        if (strongest is not { Health: > 0 } met) return null;
        var after = FalloutWeaponCondition.AfterLoss(met.Item, met.Health, FalloutHitRules.ArmorWear(records, faced, met.Rating));
        return ReferenceEquals(after, met.Item) ? null : after;
    }
}
