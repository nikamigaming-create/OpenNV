using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal static class FalloutPlayerPerkNumericEffects
{
    internal static float Apply(byte entryPoint, float operand, IReadOnlyList<FalloutPerkEntry> entries,
        Func<FalloutCondition, float> conditions)
        => ApplyCore(entryPoint, operand, entries, entry =>
        {
            entry.RequireActorConditionScope();
            return FalloutCondition.AllPass(entry.Conditions, conditions, evaluateRunOn: true);
        });

    internal static float ApplyContext(byte entryPoint, float operand, IReadOnlyList<FalloutPerkEntry> entries,
        Func<byte, FalloutCondition, float> conditions) => ApplyCore(entryPoint, operand, entries, entry =>
    {
        var groups = entry.ConditionGroups ?? new Dictionary<byte, IReadOnlyList<FalloutCondition>> { [0] = entry.Conditions };
        return groups.All(group => FalloutCondition.AllPass(group.Value, value => conditions(group.Key, value), evaluateRunOn: true));
    });

    private static float ApplyCore(byte entryPoint, float operand, IReadOnlyList<FalloutPerkEntry> entries,
        Func<FalloutPerkEntry, bool> activeEntry)
    {
        if (!float.IsFinite(operand)) throw new InvalidDataException("Player perk entry operand is not finite.");
        var result = operand;
        foreach (var effect in entries.Where(entry => entry.Entry == entryPoint).Where(activeEntry).OrderBy(entry => entry.Priority))
            result = effect.Function switch
            {
                1 => effect.Value,
                2 => result + effect.Value,
                3 => result * effect.Value,
                _ => throw new NotSupportedException($"Player perk entry {entryPoint} function {effect.Function} is unbound."),
            };
        return float.IsFinite(result) ? result :
            throw new InvalidDataException($"Player perk entry {entryPoint} result is not finite.");
    }
}
