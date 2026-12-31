using System.Security.Cryptography;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutClimateLighting(FalloutFormKey Form, float SunriseStart, float SunriseEnd,
    float SunsetStart, float SunsetEnd, string SourceSha256)
{
    internal static FalloutClimateLighting Read(FalloutPluginRecord record)
    {
        if (record.Signature != "CLMT") throw new InvalidDataException("Sky climate does not resolve to CLMT.");
        var data = record.ReadSubrecords().Single(field => field.Signature == "TNAM").Data;
        if (data.Length != 6) throw new NotSupportedException("Climate TNAM requires the six-byte time declaration.");
        var times = data.Span;
        // Climate times are encoded in ten-minute units. The native owner stores
        // each converted hour as Float32 before evaluating time-of-day weights.
        return new(record.FormKey, (float)(times[0] / 6.0), (float)(times[1] / 6.0),
            (float)(times[2] / 6.0), (float)(times[3] / 6.0),
            Convert.ToHexString(SHA256.HashData(data.Span)).ToLowerInvariant());
    }
}

internal readonly record struct FalloutWeatherTimeWeights(int First, int Second, float FirstWeight, float SecondWeight)
{
    internal static FalloutWeatherTimeWeights Sample(FalloutClimateLighting climate, float hour, float daytimeExtension, int timeSamples = 6)
    {
        if (timeSamples is not (4 or 6) || !float.IsFinite(hour) || hour < 0 || hour > 24 || !float.IsFinite(daytimeExtension) || daytimeExtension < 0)
            throw new InvalidDataException("Sky time or daytime colour extension is invalid.");
        var start = MathF.Max(0, climate.SunriseStart - daytimeExtension);
        var end = MathF.Min(24, climate.SunsetEnd + daytimeExtension);
        // Noon is the engine's fixed solar midpoint, independent of a CELL.
        const float noon = 12;
        if (!(start < climate.SunriseEnd && climate.SunriseEnd < noon && noon < climate.SunsetStart && climate.SunsetStart < end))
            throw new NotSupportedException("Climate transition times do not define ordered sky intervals.");
        static FalloutWeatherTimeWeights Blend(int first, int second, float firstWeight) =>
            new(first, second, firstWeight, (float)(1.0 - firstWeight));
        if (hour >= start && hour < climate.SunriseEnd)
        {
            var half = (float)((climate.SunriseEnd - (double)start) * 0.5);
            var middle = start + half;
            return hour < middle
                ? Blend(0, 3, (float)(1.0 - (middle - (double)hour) / half))
                : Blend(0, 1, (float)(1.0 - (hour - (double)middle) / half));
        }
        if (timeSamples == 4 && hour >= climate.SunriseEnd && hour <= climate.SunsetStart)
            return Blend(1, 1, 1);
        if (hour >= climate.SunriseEnd && hour <= noon)
            return Blend(4, 1, (float)(1.0 - (noon - (double)hour) / (noon - climate.SunriseEnd)));
        if (hour >= noon && hour <= climate.SunsetStart)
            return Blend(1, 4, (float)(1.0 - (climate.SunsetStart - (double)hour) / (climate.SunsetStart - noon)));
        if (hour >= climate.SunsetStart && hour < end)
        {
            var half = (float)((end - (double)climate.SunsetStart) * 0.5);
            var middle = climate.SunsetStart + half;
            return hour < middle
                ? Blend(2, 1, (float)(1.0 - (middle - (double)hour) / half))
                : Blend(2, 3, (float)(1.0 - (hour - (double)middle) / half));
        }
        return Blend(3, 3, 1);
    }
}

internal sealed record FalloutWeatherLighting(FalloutFormKey Form, byte[] SunlightRgba, string SourceSha256)
{
    internal byte[] Colors { get; init; } = [];
    /// <summary>Whether this is weather that the game counts as rain.</summary>
    internal bool Rains { get; init; }
    /// <summary>Pleasant 1, cloudy 2, rainy 4, snowy 8. Weather that names no kind goes with everything.</summary>
    internal uint Kind { get; init; } = 15;
    internal int TimeSamples => SunlightRgba.Length / 4;
    internal static FalloutWeatherLighting Read(FalloutPluginRecord record)
    {
        if (record.Signature != "WTHR") throw new InvalidDataException("Sky weather does not resolve to WTHR.");
        var data = record.ReadSubrecords().Single(field => field.Signature == "NAM0").Data;
        // FO3 has four authored time samples per class; FNV adds noon/midnight.
        // Preserve the original stride and bytes rather than expanding a palette.
        if (data.Length is not (160 or 240)) throw new NotSupportedException("Weather NAM0 colour layout is unbound.");
        var stride = data.Length / 10;
        return new(record.FormKey, data.Slice(4 * stride, stride).ToArray(),
            Convert.ToHexString(SHA256.HashData(data.Span)).ToLowerInvariant())
        {
            Colors = data.ToArray(),
            Kind = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data is { Length: >= 12 } sort && (sort.Span[11] & 15) is var named and not 0 ? (uint)named : 15,
            Rains = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "DATA").Data is { Length: >= 12 } kind && (kind.Span[11] & 4) != 0
        };
    }

    internal float[] Sample(FalloutWeatherTimeWeights weights)
        => SampleColor(SunlightRgba, weights);

    internal float[] Sample(FalloutWeatherTimeWeights weights, int colorClass)
    {
        if (Colors.Length is not (160 or 240) || colorClass is < 0 or > 9)
            throw new InvalidDataException("Weather colour class is absent or invalid.");
        var stride = Colors.Length / 10;
        return SampleColor(Colors.AsSpan(colorClass * stride, stride), weights);
    }

    internal float[] SampleCloud(ReadOnlySpan<byte> colors, FalloutWeatherTimeWeights weights, int layer)
    {
        // PNAM uses the same time axis as this winning WTHR's NAM0.
        // Both layouts can occur in one installation.
        var stride = TimeSamples * 4;
        if (layer is < 0 or > 3 || colors.Length != 4 * stride)
            throw new InvalidDataException($"Weather {Form} has invalid PNAM length {colors.Length} or layer {layer} for {TimeSamples} samples.");
        return SampleColor(colors.Slice(layer * stride, stride), weights);
    }

    private static float[] SampleColor(ReadOnlySpan<byte> samples, FalloutWeatherTimeWeights weights)
    {
        if (samples.Length is not (16 or 24) || weights.First < 0 || weights.First >= samples.Length / 4 ||
            weights.Second < 0 || weights.Second >= samples.Length / 4 ||
            !float.IsFinite(weights.FirstWeight) || !float.IsFinite(weights.SecondWeight) ||
            weights.FirstWeight < 0 || weights.SecondWeight < 0)
            throw new InvalidDataException("Weather color samples or weights are invalid.");
        var color = new float[3];
        for (var channel = 0; channel < color.Length; channel++)
        {
            // The native accumulator stores after each weighted sample. Its
            // Float64 normalization declaration widens a Float32 reciprocal.
            var first = (float)(samples[weights.First * 4 + channel] * (double)weights.FirstWeight);
            var sum = (float)(first + samples[weights.Second * 4 + channel] * (double)weights.SecondWeight);
            color[channel] = (float)(sum * (double)(1.0f / byte.MaxValue));
        }
        return color;
    }
}
