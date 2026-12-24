using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>When somebody runs from a fight they are losing.</summary>
internal static class FalloutCourage
{
    internal const byte Cowardly = 0, Foolhardy = 4;

    /// <summary>What one fighter weighs: their level, and how much of their Health is left.</summary>
    internal static double Strength(int level, float health, float fullHealth) => Math.Max(1, level) * (double)Math.Clamp(health / Math.Max(1, fullHealth), 0, 1);

    /// <summary>The share of the other side's strength below which somebody of this confidence runs.</summary>
    internal static float Least(FalloutPluginStack records, byte confidence) => confidence switch
    {
        Cowardly => records.NumericSettings.Float("fConfidenceCowardly"),
        1 => records.NumericSettings.Float("fConfidenceCautious"),
        2 => records.NumericSettings.Float("fConfidenceAverage"),
        3 => records.NumericSettings.Float("fConfidenceBrave"),
        Foolhardy => records.NumericSettings.Float("fConfidenceFoolhardy"),
        _ => throw new InvalidDataException($"Confidence {confidence} is unknown."),
    };

    internal static bool Runs(FalloutPluginStack records, byte confidence, double own, double theirs) =>
        confidence == Cowardly || confidence < Foolhardy && theirs > 0 && own / theirs < Least(records, confidence);
}
