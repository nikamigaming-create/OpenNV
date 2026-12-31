using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

/// <summary>How one kind of water looks, from its WATR record. Distances are in game units.</summary>
internal sealed record FalloutWaterLook(FalloutFormKey Form, string? Noise, float SunPower, float Reflectivity, float Fresnel,
    float FogNear, float FogFar, float[] Shallow, float[] Deep, float[] Reflection, float[] WindDegrees, float[] WindSpeed,
    float FogAmount, float Tile, float UnderAmount, float UnderNear, float UnderFar, float Distortion, float[] LayerAmplitude)
{
    internal const uint DefaultWater = 0x18;
    private const int LookBytes = 184;

    internal static FalloutWaterLook Read(FalloutPluginStack records, FalloutFormKey form)
    {
        var record = records.GetEffective(records.WaterNow(form));
        if (record.Signature != "WATR") throw new InvalidDataException($"Water {form} is not WATR.");
        var fields = record.ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Field(string name) => fields.LastOrDefault(field => field.Signature == name).Data;
        // Older records keep the look in DATA in front of the two damage bytes; newer ones moved it to DNAM and added three amplitudes.
        var look = Field("DNAM");
        if (look.IsEmpty) look = Field("DATA");
        if (look.Length < LookBytes)
            return form == records.RuntimeFormKey(DefaultWater) ? throw new InvalidDataException("The default water has no look.")
                : Read(records, records.RuntimeFormKey(DefaultWater)) with { Form = form };
        float At(int index)
        {
            var value = BinaryPrimitives.ReadSingleLittleEndian(look.Span[(index * 4)..]);
            return float.IsFinite(value) && MathF.Abs(value) < 1e7f ? value : 0;
        }
        float[] Three(int index) => [At(index), At(index + 1), At(index + 2)];
        float[] Colour(int index) => [look.Span[index * 4] / 255f, look.Span[index * 4 + 1] / 255f, look.Span[index * 4 + 2] / 255f];
        var noise = Field("NNAM");
        var name = noise.IsEmpty ? "" : System.Text.Encoding.Latin1.GetString(noise.Span).TrimEnd('\0');
        return new(form, name.Length == 0 ? null : name, Math.Max(1, At(4)), Math.Clamp(At(5), 0, 1), Math.Clamp(At(6), 0, 1), At(8), Math.Max(At(8) + 1, At(9)),
            Colour(10), Colour(11), Colour(12), Three(25), Three(28), Math.Clamp(At(33), 0, 1), At(34) is > 1 and var tile ? tile : 1000,
            Math.Clamp(At(35), 0, 1), At(36), Math.Max(At(36) + 1, At(37)), Math.Max(0, At(38)), look.Length >= LookBytes + 12 ? Three(46) : [1, .5f, .25f]);
    }

    /// <summary>The water a placed pool is filled with.</summary>
    internal static FalloutFormKey Placed(FalloutPluginStack records, FalloutFormKey pool)
    {
        var record = records.GetEffective(pool);
        var data = record.ReadSubrecords().SingleOrDefault(field => field.Signature == "DNAM").Data;
        return data.Length == 8 && record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(data.Span[4..])) is { } water
            ? water : records.RuntimeFormKey(DefaultWater);
    }

    /// <summary>How high the water of a cell stands and what it is, or null where the cell has none.</summary>
    internal static (float Height, FalloutFormKey Water)? InCell(FalloutPluginStack records, FalloutCellDefinition cell)
    {
        if ((cell.Flags & 2) == 0) return null;
        var source = records.GetEffective(cell.FormKey);
        var fields = source.ReadSubrecords().ToArray();
        ReadOnlyMemory<byte> Field(string name) => fields.LastOrDefault(field => field.Signature == name).Data;
        var level = Field("XCLW");
        float? height = level.Length == 4 ? BinaryPrimitives.ReadSingleLittleEndian(level.Span) : null;
        if (height is { } given && (!float.IsFinite(given) || MathF.Abs(given) > 1e30f)) height = null;
        var kind = Field("XCWT");
        var water = kind.Length == 4 ? source.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(kind.Span)) : null;
        if (cell.Worldspace is { } world && (height is null || water is null))
        {
            var (common, commonWater) = InWorld(records, world);
            height ??= common;
            water ??= commonWater;
        }
        return height is { } found ? (found, water ?? records.RuntimeFormKey(DefaultWater)) : null;
    }

    /// <summary>The level and kind of water a whole land shares; a land may take both from its parent.</summary>
    internal static (float? Height, FalloutFormKey? Water) InWorld(FalloutPluginStack records, FalloutFormKey world)
    {
        float? height = null;
        FalloutFormKey? water = null;
        var seen = new HashSet<FalloutFormKey>();
        FalloutFormKey? at = world;
        while (at is { } here && seen.Add(here))
        {
            var record = records.GetEffective(here);
            if (record.Signature != "WRLD") throw new InvalidDataException("Water world is not WRLD.");
            var fields = record.ReadSubrecords().ToArray();
            ReadOnlyMemory<byte> Field(string name) => fields.LastOrDefault(field => field.Signature == name).Data;
            var flags = Field("PNAM");
            var parent = Field("WNAM");
            at = parent.Length == 4 ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(parent.Span)) : null;
            if (at is not null && flags.Length == 2 && (BinaryPrimitives.ReadUInt16LittleEndian(flags.Span) & 8) != 0) continue;
            if (Field("DNAM") is { Length: 8 } levels) height ??= BinaryPrimitives.ReadSingleLittleEndian(levels.Span[4..]);
            if (Field("NAM2") is { Length: 4 } kind) water ??= record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(kind.Span));
            if (height is not null && water is not null) break;
        }
        return (height, water);
    }

    /// <summary>The kind of water shown far away.</summary>
    internal static FalloutFormKey FarAway(FalloutPluginStack records, FalloutFormKey world)
    {
        var record = records.GetEffective(world);
        var kind = record.ReadSubrecords().LastOrDefault(field => field.Signature == "NAM3").Data;
        return (kind.Length == 4 ? record.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(kind.Span)) : null)
            ?? InWorld(records, world).Water ?? records.RuntimeFormKey(DefaultWater);
    }
}
