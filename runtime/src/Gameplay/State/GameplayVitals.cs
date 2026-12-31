using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record GameplayVitals(
    int Level,
    int HitPoints,
    int MaximumHitPoints,
    int ActionPoints,
    int MaximumActionPoints,
    int ExperiencePoints,
    int NextLevelExperiencePoints, float HitPointFraction = 0,
    IReadOnlyDictionary<byte, float>? LimbDamage = null, float RadiationRads = 0, float ActionPointFraction = 0,
    IReadOnlyDictionary<int, FalloutActorValue>? LimbValues = null)
{
    /// <summary>How whole a limb is, out of a hundred: what scripts have made of it for good, less its wounds.</summary>
    internal float LimbCondition(FalloutBodyPartData body, int limb) =>
        body.LimbCondition(limb, MaximumHitPoints, LimbDamage, LimbValues?.GetValueOrDefault(limb));

    internal float ExactHitPoints => HitPoints - HitPointFraction;
    internal float ExactActionPoints => ActionPoints - ActionPointFraction;

    // A derived maximum is not a healing command. Preserve the authoritative
    // damage/AP deficits and the independent injury/radiation owners.
    internal GameplayVitals WithDerivedMaximums(GameplayVitals derived)
    {
        ArgumentNullException.ThrowIfNull(derived);
        var health = ExactHitPoints == 0 ? 0 :
            Math.Clamp(derived.MaximumHitPoints - (MaximumHitPoints - ExactHitPoints), 0, derived.MaximumHitPoints);
        var displayed = checked((int)MathF.Ceiling(health));
        var actionPoints = Math.Clamp(derived.MaximumActionPoints - (MaximumActionPoints - ExactActionPoints), 0, derived.MaximumActionPoints);
        var displayedActionPoints = checked((int)MathF.Ceiling(actionPoints));
        var result = derived with
        {
            HitPoints = displayed,
            HitPointFraction = displayed - health,
            ActionPoints = displayedActionPoints,
            ActionPointFraction = displayedActionPoints - actionPoints,
            LimbDamage = LimbDamage is null ? null : new Dictionary<byte, float>(LimbDamage),
            RadiationRads = RadiationRads,
            LimbValues = LimbValues
        };
        result.Validate();
        return result;
    }
    internal GameplayVitals Damage(float amount)
    {
        if (!float.IsFinite(amount) || amount < 0) throw new ArgumentOutOfRangeException(nameof(amount));
        var remaining = Math.Max(0, ExactHitPoints - amount);
        var displayed = (int)MathF.Ceiling(remaining);
        return this with { HitPoints = displayed, HitPointFraction = displayed - remaining };
    }
    internal GameplayVitals Damage(float amount, byte part, float limbMultiplier) => Damage(amount, new Dictionary<byte, float> { [part] = amount * limbMultiplier });

    /// <summary>A hit that costs so much health, and each part of the body its own.</summary>
    internal GameplayVitals Damage(float amount, IReadOnlyDictionary<byte, float> parts)
    {
        var state = Damage(amount);
        var limbs = new Dictionary<byte, float>(LimbDamage ?? new Dictionary<byte, float>());
        foreach (var (part, loss) in parts)
        {
            if (part > 14 || float.IsNaN(loss) || loss < 0) throw new ArgumentOutOfRangeException(nameof(parts));
            limbs[part] = limbs.GetValueOrDefault(part) + loss;
            if (!float.IsFinite(limbs[part])) throw new InvalidDataException("Player limb damage exceeds finite storage.");
        }
        return state with { LimbDamage = limbs };
    }
    internal static GameplayVitals Derive(double baseHealth, int level, double endurance, double agility,
        double healthEndurance, double healthLevel, double apBase, double apAgility,
        int experience, double xpBase, double xpBump)
    {
        static int Exact(double value)
        {
            if (!double.IsFinite(value) || value != Math.Truncate(value) || value <= 0 || value > int.MaxValue)
                throw new InvalidDataException("Owned vitals derivation requires a positive integral result.");
            return (int)value;
        }
        var hp = Exact(baseHealth + endurance * healthEndurance + (level - 1) * healthLevel);
        var ap = Exact(apBase + agility * apAgility);
        var next = Exact(level * ((level - 1) * xpBump / 2 + xpBase));
        var state = new GameplayVitals(level, hp, hp, ap, ap, experience, next);
        state.Validate();
        return state;
    }

    internal void Validate()
    {
        if (Level <= 0 || MaximumHitPoints <= 0 || HitPoints < 0 ||
            HitPoints > MaximumHitPoints || MaximumActionPoints <= 0 ||
            ActionPoints < 0 || ActionPoints > MaximumActionPoints ||
            !float.IsFinite(ActionPointFraction) || ActionPointFraction is < 0 or >= 1 || ExactActionPoints < 0 ||
            ExperiencePoints < 0 || NextLevelExperiencePoints <= 0 ||
            !float.IsFinite(HitPointFraction) || HitPointFraction is < 0 or >= 1 || ExactHitPoints < 0 ||
            !float.IsFinite(RadiationRads) || RadiationRads < 0 ||
            LimbValues is { } whole && whole.Any(pair => pair.Key is < 25 or > 31 || pair.Value is not { IsFinite: true }) ||
            LimbDamage is { } limbs && limbs.Any(pair => pair.Key > 14 || !float.IsFinite(pair.Value) || pair.Value < 0))
            throw new InvalidOperationException("Saved gameplay vitals are invalid.");
    }
}
