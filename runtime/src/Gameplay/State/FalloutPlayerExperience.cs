using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

// RewardXP awards the engine-created player's XP even when an object, quest
// or global function invokes it. Vitals remain the sole saved XP value.
internal sealed class FalloutPlayerExperience(FalloutPluginStack records, FalloutPlayerVitals vitals,
    Func<IReadOnlyList<FalloutPerkEntry>> perkEntries)
{
    private Func<FalloutCondition, float>? _perkConditions;
    internal event Action<int, int>? ExperienceChanged;

    internal void BindPerkConditions(Func<FalloutCondition, float> evaluate)
    {
        ArgumentNullException.ThrowIfNull(evaluate);
        if (_perkConditions is not null) throw new InvalidOperationException("XP perk conditions are already bound.");
        _perkConditions = evaluate;
    }

    /// <summary>Puts the player at the start of a level, up or down, at once and with nothing to choose for it, as the test scripts do.</summary>
    internal void SetLevel(int level)
    {
        var cap = FalloutPlayerLevelCap.Read(records);
        vitals.SetLevel(Math.Clamp(level, 1, cap));
    }

    internal int Reward(double operand)
    {
        if (!double.IsFinite(operand) || operand != Math.Truncate(operand) || operand < int.MinValue || operand > int.MaxValue)
            throw new InvalidDataException("RewardXP requires one signed integer.");
        var amount = (int)operand;
        var before = vitals.State;
        var cap = FalloutPlayerLevelCap.Read(records);
        if (cap < 1) throw new InvalidDataException("Source maximum player level is not positive.");
        if (before.Level >= cap) return 0;

        var adjusted = FalloutPlayerPerkNumericEffects.Apply(9, amount, perkEntries(), condition =>
            (_perkConditions ?? throw new NotSupportedException("XP perk conditions have no live actor owner."))(condition));
        var rounded = (double)MathF.Ceiling(adjusted);
        if (rounded < int.MinValue || rounded > int.MaxValue)
            throw new NotSupportedException("RewardXP exceeds admitted signed XP storage.");
        var total = (long)before.ExperiencePoints + (int)rounded;
        if (total is < int.MinValue or > int.MaxValue)
            throw new NotSupportedException("RewardXP requires an unadmitted signed XP overflow policy.");
        var maximum = vitals.ExperienceThreshold(cap);
        // Nobody can owe experience.
        var after = Math.Clamp(total, 0, maximum);
        var published = checked((int)after);
        vitals.Publish(before with { ExperiencePoints = published });
        if (published != before.ExperiencePoints) ExperienceChanged?.Invoke(before.ExperiencePoints, published);
        return checked(published - before.ExperiencePoints);
    }
}
