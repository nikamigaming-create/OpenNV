using System.Globalization;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>What the list for a new level says about a perk, and in which order it stands there.</summary>
internal static class FalloutPerkWords
{
    /// <summary>Those that can be taken come first; within each half the easier ones, and those of one level by name.</summary>
    internal static IReadOnlyList<FalloutLevelUpPerkSource> Sort(IEnumerable<FalloutLevelUpPerkSource> perks, Func<FalloutFormKey, bool> ready) =>
        [.. perks.OrderBy(perk => ready(perk.Form) ? 0 : 1).ThenBy(perk => perk.MinimumLevel).ThenBy(perk => perk.Name ?? perk.EditorId, StringComparer.OrdinalIgnoreCase)];

    /// <summary>How often a perk can be taken, what it asks for, and what it does.</summary>
    internal static string Text(FalloutPluginStack records, FalloutLevelUpPerkSource perk)
    {
        var level = FalloutGameSettingStrings.Read(records, "sLevelAbbrev");
        var asks = new List<string>();
        if (perk.MinimumLevel != 0) asks.Add(level + " " + perk.MinimumLevel.ToString(CultureInfo.InvariantCulture));
        var together = false;
        foreach (var condition in perk.Conditions)
        {
            if (Ask(records, condition, level) is { } ask)
            {
                if (together) asks[^1] += " / " + ask; else asks.Add(ask);
                together = (condition.Flags & 1) != 0;
            }
            else together = false;
        }
        return $"{FalloutGameSettingStrings.Read(records, "sRanksText")}: {perk.MaximumRank}\n{(asks.Count == 0 ? "" : FalloutGameSettingStrings.Read(records, "sRequirementsText") + ": " + string.Join(", ", asks))}\n\n{perk.Description}";
    }

    // Only what a player can read something into is written; anything else still decides whether the perk can be taken.
    private static string? Ask(FalloutPluginStack records, FalloutCondition condition, string level)
    {
        if ((condition.Flags & 4) != 0) return null;
        var wanted = condition.Comparison.ToString("0.##", CultureInfo.InvariantCulture);
        var sign = (condition.Flags >> 5) switch { 0 => "= ", 1 => "not ", 2 => "> ", 3 => "", 4 => "< ", 5 => "at most ", _ => null };
        if (sign is null) return null;
        switch (condition.Kind)
        {
            case FalloutConditionFunction.GetActorValue or FalloutConditionFunction.GetPermanentActorValue:
                return FalloutEffectWords.Value(records, (int)condition.Argument1) is { } value ? $"{value} {sign}{wanted}" : null;
            case FalloutConditionFunction.GetLevel:
                return $"{level} {sign}{wanted}";
            case FalloutConditionFunction.GetIsSex when condition.Argument1 <= 1 && (condition.Flags >> 5) is 0 or 3:
                return FalloutGameSettingStrings.Read(records, condition.Argument1 == 0 == (condition.Comparison != 0) ? "sMale" : "sFemale");
            case FalloutConditionFunction.HasPerk when condition.Comparison != 0:
                return FalloutRecordDisplayName.ReadOrMissing(records, records.GetEffective(condition.FormArgument1));
            default: return null;
        }
    }
}
