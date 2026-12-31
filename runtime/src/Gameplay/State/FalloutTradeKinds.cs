using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>The kinds of goods somebody trades in, as their record or their calling says.</summary>
[Flags]
internal enum FalloutTradeKinds : uint
{
    None = 0, Weapons = 1, Armor = 2, Alcohol = 4, Books = 8, Food = 0x10, Chems = 0x20, Stimpaks = 0x40, Miscellaneous = 0x400,
    Consumables = Alcohol | Food | Chems | Stimpaks,
    All = Weapons | Armor | Alcohol | Books | Food | Chems | Stimpaks | Miscellaneous,
}

internal static class FalloutTrades
{
    /// <summary>What they trade in. One whose own record names nothing goes by their class, and one whose class names nothing sells whatever they have.</summary>
    internal static FalloutTradeKinds Of(FalloutPluginStack records, FalloutPluginRecord ai, FalloutPluginRecord traits)
    {
        var data = ai.ReadSubrecords().FirstOrDefault(field => field.Signature == "AIDT").Data;
        var own = data.Length < 12 ? 0 : BinaryPrimitives.ReadUInt32LittleEndian(data.Span[8..]) & (uint)FalloutTradeKinds.All;
        if (own == 0 && traits.Signature == "NPC_" && traits.ReadSubrecords().FirstOrDefault(field => field.Signature == "CNAM").Data is { Length: 4 } link &&
            traits.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(link.Span)) is { } calling && records.TryGetEffective(calling, out var type) &&
            type.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data is { Length: >= 24 } declared)
            own = BinaryPrimitives.ReadUInt32LittleEndian(declared.Span[20..]) & (uint)FalloutTradeKinds.All;
        return own == 0 ? FalloutTradeKinds.All : (FalloutTradeKinds)own;
    }

    /// <summary>The kinds a thing counts as. Any one of them is enough to sell it.</summary>
    internal static FalloutTradeKinds Kind(FalloutPluginStack records, FalloutPluginRecord thing) => thing.Signature switch
    {
        "WEAP" or "AMMO" => FalloutTradeKinds.Weapons,
        "IMOD" => FalloutTradeKinds.Weapons | FalloutTradeKinds.Miscellaneous,
        "ARMO" or "ARMA" => FalloutTradeKinds.Armor,
        "BOOK" => FalloutTradeKinds.Books,
        "INGR" => FalloutTradeKinds.Food,
        "ALCH" => Consumed(FalloutIngestible.Read(records, thing.FormKey)),
        // Foreign money is no ware of any trade, so nobody keeps it back.
        "CMNY" => FalloutTradeKinds.All,
        _ => FalloutTradeKinds.Miscellaneous,
    };

    // What one gets hooked on is drink where it is food and a chem where it is not. A bottle of soda is neither, and all who sell such things have it.
    private static FalloutTradeKinds Consumed(FalloutIngestible thing) => (Food: (thing.Flags & 2) != 0, Hooks: thing.Withdrawal is not null) switch
    {
        (true, true) => FalloutTradeKinds.Alcohol,
        (true, false) => FalloutTradeKinds.Food,
        _ when (thing.Flags & 4) != 0 => FalloutTradeKinds.Stimpaks | FalloutTradeKinds.Chems,
        (false, true) => FalloutTradeKinds.Chems,
        _ => FalloutTradeKinds.Consumables | FalloutTradeKinds.Miscellaneous,
    };
}
