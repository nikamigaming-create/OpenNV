using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Gameplay.State;

// The part of a hit's effects that is one lasting change to SPECIAL or fatigue. The caller supplies actual target/caster CTDA context and
// commits the entire prepared pool set once.
internal static class FalloutInstantTouchEffects
{
    internal static bool Owns(FalloutIngestibleEffect effect) => effect is { Archetype: 0, EffectiveDuration: 0, Resistance: -1, ActorValue: >= 5 and <= 11 or 22 } && (effect.Flags & 2) == 0;

    internal static IReadOnlyDictionary<int, FalloutActorValue> Prepare(FalloutPluginStack records,
        FalloutIngestible source, Func<int, FalloutActorValue> read, Func<FalloutCondition, float> condition,
        Func<int, float>? readCurrent = null)
    {
        if (source.Effects.Count == 0 || source.Effects.Any(effect => !Owns(effect) || !float.IsFinite(effect.Magnitude) || effect.Magnitude < 0))
            throw new NotSupportedException("A hit's lasting change differs from what its owner carries out.");
        var after = new Dictionary<int, FalloutActorValue>();
        var currentOffsets = new Dictionary<int, float>();
        foreach (var effect in source.Effects.Where(effect => FalloutCondition.AllPass(effect.Conditions, condition, evaluateRunOn: true)))
        {
            var before = after.TryGetValue(effect.ActorValue, out var staged) ? staged : read(effect.ActorValue);
            if (!currentOffsets.ContainsKey(effect.ActorValue))
                currentOffsets.Add(effect.ActorValue, (readCurrent?.Invoke(effect.ActorValue) ?? before.Current) - before.Current);
            var magnitude = (effect.Flags & 0x100) != 0 ? 0 : effect.Magnitude;
            var detrimental = (effect.Flags & 4) != 0;
            after[effect.ActorValue] = detrimental && effect.ActorValue == 22
                ? FalloutFatigue.Damage(records, before, magnitude, before.Current + currentOffsets[effect.ActorValue])
                : FalloutActorValueCommands.Apply(before, detrimental ? FalloutActorValueOperation.Damage : FalloutActorValueOperation.Restore,
                    magnitude, before.Current);
        }
        return after;
    }
}
