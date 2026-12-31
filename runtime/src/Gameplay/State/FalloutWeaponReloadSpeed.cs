using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal static class FalloutWeaponReloadSpeed
{
    internal static float FromSource(FalloutPluginStack records, Func<int, float> actorValue,
        IReadOnlyList<FalloutPerkEntry> perks, Func<FalloutCondition, float> conditions)
    {
        // Standalone Fallout 3 has no Agility reload settings. Its source
        // animation starts at its native rate before entry point modifiers.
        if (records.IsStandaloneFallout3) return ApplyPerks(1, perks, conditions);
        return Calculate(actorValue(10), records.NumericSettings.Float("fAgilityReloadBase"),
            records.NumericSettings.Float("fAgilityReloadModifier"), perks, conditions);
    }

    internal static float Calculate(float agility, float sourceBase, float sourceModifier,
        IReadOnlyList<FalloutPerkEntry> perks, Func<FalloutCondition, float> conditions)
    {
        if (!float.IsFinite(agility) || !float.IsFinite(sourceBase) || !float.IsFinite(sourceModifier))
            throw new InvalidDataException("Reload speed has non-finite source actor values or settings.");
        var adjusted = agility - sourceBase;
        var rate = (float)(1d + (double)adjusted * sourceModifier);
        return ApplyPerks(rate, perks, conditions);
    }

    private static float ApplyPerks(float rate, IReadOnlyList<FalloutPerkEntry> perks, Func<FalloutCondition, float> conditions)
    {
        rate = FalloutPlayerPerkNumericEffects.Apply(37, rate, perks, conditions);
        if (!float.IsFinite(rate) || rate <= 0)
            throw new NotSupportedException("Reload requires its positive source clock; reverse/frozen playback is unbound.");
        return rate;
    }
}
