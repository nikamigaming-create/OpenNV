using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

// Anatomical AV units are percentages of the source BPTD health threshold,
// not raw HP and not independent generic modifier pools.
internal static class FalloutAnatomicalActorValues
{
    internal static IReadOnlyDictionary<byte, float>? Change(FalloutBodyPartData anatomy, int actorValue,
        float maximumHealth, IReadOnlyDictionary<byte, float>? damage,
        FalloutActorValueOperation operation, float amount)
    {
        if (operation is not (FalloutActorValueOperation.Damage or FalloutActorValueOperation.Restore))
            throw new ArgumentOutOfRangeException(nameof(operation));
        if (!float.IsFinite(maximumHealth) || maximumHealth <= 0 || !float.IsFinite(amount) || amount < 0)
            throw new InvalidDataException("Anatomical mutation requires finite health and a nonnegative amount.");
        var parts = anatomy.Parts.Where(part => part.ActorValue == actorValue && part.HealthPercent > 0).ToArray();
        if (parts.Length == 0) return damage;
        // Two parts of a body may share one condition, as the two halves of an arm do; both are hurt and mended together.
        var result = new Dictionary<byte, float>(damage ?? new Dictionary<byte, float>());
        foreach (var part in parts)
        {
            var previous = result.GetValueOrDefault(part.Type);
            var delta = amount * maximumHealth * part.HealthPercent / 10000;
            var next = operation == FalloutActorValueOperation.Restore ? Math.Max(0, previous - delta) : previous + delta;
            if (!float.IsFinite(previous) || previous < 0 || !float.IsFinite(next))
                throw new InvalidDataException("Anatomical mutation exceeds finite injury storage.");
            result[part.Type] = next;
        }
        return result;
    }

    /// <summary>What a limb is worth unhurt. Only a script that sets or shifts it for good makes it other than a hundred; wounds are kept by the part of the body.</summary>
    internal static readonly FalloutActorValue Whole = new(100);

    internal static FalloutActorValue Set(FalloutActorValue? previous, FalloutActorValueOperation operation, float amount, float current) =>
        operation is FalloutActorValueOperation.Damage or FalloutActorValueOperation.Restore ? throw new ArgumentOutOfRangeException(nameof(operation)) :
            FalloutActorValueCommands.Apply(previous ?? Whole, operation, amount, current);
}
