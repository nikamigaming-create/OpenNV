using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

internal readonly record struct FalloutArmorDefense(float Threshold, float Resistance)
{
    /// <summary>What a piece in this condition is still worth. In New Vegas it is as good as new down to half; in Fallout 3 it loses all along.</summary>
    internal static float ConditionShare(FalloutPluginStack records, float condition)
    {
        if (!float.IsFinite(condition) || condition is < 0 or > 1) throw new InvalidDataException("Armor condition must be a finite fraction.");
        if (!records.IsStandaloneFallout3) return condition >= .5f ? 1 : 1 - (.5f - condition) * .8f;
        var least = FalloutGameSettingFloats.Read(records, "fArmorRatingBase");
        return least + condition * (FalloutGameSettingFloats.Read(records, "fArmorRatingMax") - least);
    }

    internal static FalloutArmorDefense Read(FalloutPluginRecord record)
    {
        if (record.Signature != "ARMO") throw new InvalidDataException("Armor defense requires an ARMO record.");
        var data = record.ReadSubrecords().Single(field => field.Signature == "DNAM").Data.Span;
        if (data.Length is not (4 or 12)) throw new NotSupportedException("Armor defense layout is unbound.");
        var resistance = BinaryPrimitives.ReadInt16LittleEndian(data) / 100f;
        var threshold = data.Length == 12 ? BinaryPrimitives.ReadSingleLittleEndian(data[4..]) : 0;
        if (!float.IsFinite(threshold) || threshold < 0 || resistance < 0)
            throw new InvalidDataException("Armor defense is invalid.");
        return new(threshold, resistance);
    }
}
