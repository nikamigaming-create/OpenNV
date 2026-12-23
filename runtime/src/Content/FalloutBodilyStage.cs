using System.Buffers.Binary;
using System.Runtime.CompilerServices;

namespace OpenNV.Runtime.Content;

/// <summary>From how much radiation, thirst, hunger or tiredness on something is wrong with one, and what.</summary>
internal sealed record FalloutBodilyStage(FalloutFormKey Form, uint Threshold, FalloutFormKey? Spell)
{
    private static readonly ConditionalWeakTable<FalloutPluginStack, Dictionary<string, FalloutBodilyStage[]>> Stages = new();
    /// <summary>The stages of one kind, the worst first.</summary>
    internal static IReadOnlyList<FalloutBodilyStage> Read(FalloutPluginStack records, string kind)
    {
        var known = Stages.GetValue(records, _ => []);
        lock (known)
        {
            if (!known.TryGetValue(kind, out var stages))
                known.Add(kind, stages = records.EffectiveRecords(kind).Select(record =>
                {
                    var data = record.ReadSubrecords().Single(field => field.Signature == "DATA").Data;
                    if (data.Length != 8) throw new InvalidDataException(kind + " DATA extent is not eight bytes.");
                    var threshold = BinaryPrimitives.ReadUInt32LittleEndian(data.Span);
                    var spell = BinaryPrimitives.ReadUInt32LittleEndian(data.Span[4..]);
                    return new FalloutBodilyStage(record.FormKey, threshold, spell == 0 ? null : record.Plugin.AdjustFormId(spell));
                }).OrderByDescending(stage => stage.Threshold).ToArray());
            return stages;
        }
    }
    internal static FalloutBodilyStage? At(FalloutPluginStack records, string kind, float level) => Read(records, kind).FirstOrDefault(stage => level >= stage.Threshold);
    internal static FalloutBodilyStage? Last(FalloutPluginStack records, string kind) => Read(records, kind).FirstOrDefault();

    internal static float MenuMaximum(FalloutPluginStack records)
    {
        var maximum = Last(records, "RADS")?.Threshold ?? 1000u;
        if (maximum == 0 || maximum > int.MaxValue)
            throw new NotSupportedException("Radiation menu scale has no positive signed threshold.");
        return maximum;
    }

    internal static float DisplayRads(float rads)
    {
        if (!float.IsFinite(rads)) throw new InvalidDataException("Radiation is not finite.");
        rads = Math.Max(0, rads);
        return rads is > 0 and < 1 ? 1 : (float)Math.Floor((double)rads + .5);
    }
}
