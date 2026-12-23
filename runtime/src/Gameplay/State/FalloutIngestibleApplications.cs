using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

// Effect declarations distinguish a change that stays from one that is there for as long as the effect works. The latter is added once and
// taken away once, not multiplied by time.
internal static class FalloutIngestibleApplications
{
    // Being unseen, being held and being quick are states: they too end with their effect.
    internal static bool Lasting(FalloutIngestibleEffect effect) => (effect.Flags & 2) != 0 || effect.Archetype is 11 or 12 or 13 or 24 or 36;
    /// <summary>An effect that only tells the player something.</summary>
    internal static bool OnlyWords(FalloutIngestibleEffect effect) => effect.Archetype == 1 && effect.Script is null || effect.Archetype == 0 && effect.ActorValue is < 0 or > 76;

    internal static void Validate(FalloutIngestibleEffect effect)
    {
        if (effect.Archetype is not (0 or 11 or 12 or 13 or 24 or 33 or 34 or 35 or 36))
            throw new NotSupportedException($"Effect {effect.Form} is of kind {effect.Archetype}, which nobody carries out.");
        if (!float.IsFinite(effect.Magnitude)) throw new InvalidDataException("Effect magnitude is not finite.");
    }

    internal static float Magnitude(FalloutPluginStack records, FalloutIngestible source,
        FalloutIngestibleEffect effect, Func<int, float> actorValue, bool player = true)
    {
        var result = (effect.Flags & 0x100) != 0 ? 0 : effect.Magnitude;
        // A state is there or it is not.
        if (result == 0 && effect.Archetype is 11 or 24 or 36) result = 1;
        if ((effect.Flags & 5) == 0)
        {
            // Nobody in the older game knows how to live off the land.
            if ((source.Flags & 2) != 0 && !FalloutNativeTagSkillResolver.UsesFallout3Skills(records)) result *= Scale("Survival", 44);
            if ((source.Flags & 4) != 0) result *= Scale("Medicine", 37);
        }
        if (effect.Resistance is 18 or 19 or 20 or 52 or 58 or 59 or 60 or 61)
        {
            var resistance = actorValue(effect.Resistance);
            var cap = player ? FalloutGameSettingFloats.Read(records, "fPlayerMaxResistance") : 100;
            if (!float.IsFinite(resistance) || !float.IsFinite(cap) || cap is < 0 or > 100)
                throw new InvalidDataException("Effect resistance is invalid.");
            result *= 1 - Math.Clamp(resistance, 0, cap) / 100;
        }
        result *= (effect.Flags & 4) == 0 ? 1 : -1;
        return float.IsFinite(result) ? result : throw new InvalidDataException("Ingestible magnitude is not finite.");

        float Scale(string name, int value)
        {
            var level = actorValue(value);
            if (!float.IsFinite(level) || level < 0) throw new InvalidDataException("Ingestible skill source is invalid.");
            return FalloutGameSettingFloats.Read(records, "fMagic" + name + "SkillBase") +
                FalloutGameSettingFloats.Read(records, "fMagic" + name + "SkillMult") * level / 100;
        }
    }
}
