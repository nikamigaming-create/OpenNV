using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

/// <summary>What water does to somebody who drinks it, wades through it or swims in it.</summary>
internal sealed record FalloutWaterDrink(FalloutFormKey Water, FalloutFormKey? Effect, float Rads)
{
    /// <summary>What a kind of water does. Its one spell says what a mouthful heals and how much radiation is in it.</summary>
    internal static FalloutWaterDrink Of(FalloutPluginStack records, FalloutFormKey water)
    {
        water = records.WaterNow(water);
        if (records.GetEffective(water).Signature != "WATR") throw new InvalidDataException($"Water {water} is not WATR.");
        if (Link(records, water, "XNAM") is not { } effect || !records.TryGetEffective(effect, out var spell) || spell.Signature != "SPEL") return new(water, null, 0);
        return new(water, effect, FalloutIngestible.ReadAny(records, effect).Effects.Where(part => part.ActorValue == 54 && (part.Flags & 4) != 0).Sum(part => part.Magnitude));
    }

    /// <summary>The water that comes out of a tap, a pump or a fountain, and the sound of drinking there, or null for anything else.</summary>
    internal static (FalloutFormKey Water, FalloutFormKey? Sound)? From(FalloutPluginStack records, FalloutFormKey spring) =>
        records.GetEffective(spring).Signature == "ACTI" && Link(records, spring, "WNAM") is { } water && records.TryGetEffective(water, out var kind) && kind.Signature == "WATR"
            ? (water, Link(records, spring, "VNAM")) : null;

    private static FalloutFormKey? Link(FalloutPluginStack records, FalloutFormKey form, string field)
    {
        var record = records.GetEffective(form);
        var data = record.ReadSubrecords().LastOrDefault(row => row.Signature == field).Data;
        return data.Length == 4 ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span)) : null;
    }
}
