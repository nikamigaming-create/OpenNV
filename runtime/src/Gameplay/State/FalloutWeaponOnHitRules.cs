using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal enum FalloutLimbFate { Stays, Bursts, ComesOff }

/// <summary>What the perk for a bloody mess knows of the body it is at work on, and the games' own numbers for it.</summary>
internal readonly record struct FalloutBloodyMess(bool LimbCrippled, bool TrunkCrippled, int CrippledBonus, int IntactBonus, int IntactDismemberBonus)
{
    /// <summary>The perk of the player's at work, or nothing without it.</summary>
    internal static FalloutBloodyMess? Read(FalloutPluginStack records, float perk, bool limbCrippled, bool trunkCrippled) => perk <= 0 ? null : new(limbCrippled, trunkCrippled,
        Setting(records, "iMessCrippledLimbExplodeBonus"), Setting(records, "iMessIntactLimbExplodeBonus"), Setting(records, "iMessIntactLimbDismemberChance"));
    private static int Setting(FalloutPluginStack records, string name) => checked((int)FalloutGameSettingIntegers.Read(records, name));
}

internal static class FalloutWeaponOnHitRules
{
    internal const uint Normal = 0;
    internal const uint DismemberOnly = 1;
    internal const uint ExplodeOnly = 2;
    internal const uint NoDismemberOrExplode = 3;
    private const float BurstShare = .7f, CrippledTrunk = 80, WholeTrunk = 20;

    internal static bool AllowsDismember(uint behavior, FalloutBodyPart part) => behavior switch
    {
        Normal or DismemberOnly => (part.Flags & 0x01) != 0,
        ExplodeOnly or NoDismemberOrExplode => false,
        _ => throw new NotSupportedException($"Weapon On Hit behavior {behavior} is unbound.")
    };

    internal static bool AllowsBurst(uint behavior, FalloutBodyPart part) => behavior is Normal or ExplodeOnly && (part.Flags & 0x08) != 0;

    /// <summary>
    /// What a killing hit does to the part it met, on a body of several parts. One roll says whether the part is lost at all and, where it could go
    /// either way, which way it goes. The trunk only ever bursts, and only for whoever makes a bloody mess.
    /// </summary>
    internal static FalloutLimbFate Fate(uint behavior, FalloutBodyPart part, int chancePercent, FalloutBloodyMess? mess, Func<float> random)
    {
        if (behavior > NoDismemberOrExplode) throw new NotSupportedException($"Weapon On Hit behavior {behavior} is unbound.");
        var trunk = part.Type == 0;
        var spares = behavior == NoDismemberOrExplode;
        if (mess is null && (trunk || spares)) return FalloutLimbFate.Stays;
        var bursts = (part.Flags & 8) != 0 && (trunk || behavior != DismemberOnly);
        var comesOff = !trunk && (part.Flags & 1) != 0 && behavior != ExplodeOnly;
        if (!bursts && !comesOff) return FalloutLimbFate.Stays;
        var randomUnit = random();
        if (chancePercent is < 0 or > 100 || !float.IsFinite(randomUnit) || randomUnit is < 0 or >= 1)
            throw new InvalidDataException("Source limb loss chance or random sample is invalid.");
        float chance = chancePercent;
        if (mess is { } worse)
            chance = trunk ? worse.TrunkCrippled ? CrippledTrunk : WholeTrunk : part.Type is 1 or 2 ? 100 :
                chance + (worse.LimbCrippled ? worse.CrippledBonus : bursts ? worse.IntactBonus : worse.IntactDismemberBonus);
        chance = Math.Clamp(chance, 0, 100) * (spares ? .5f : 1);
        if (randomUnit * 100 >= chance) return FalloutLimbFate.Stays;
        return bursts && (!comesOff || randomUnit * 100 < chance * BurstShare) ? FalloutLimbFate.Bursts : FalloutLimbFate.ComesOff;
    }

    /// <summary>
    /// What a death does to the part that was hit. Blasts, and bodies of a single part, keep to the odds that the body itself declares,
    /// one roll for bursting and one for coming off; whoever makes a bloody mess gets another try with a blast.
    /// </summary>
    internal static FalloutLimbFate Fate(uint behavior, FalloutBodyPartData body, FalloutBodyPart part, int burstPercent, int dismemberPercent,
        FalloutBloodyMess? mess, bool blast, Func<float> random)
    {
        var several = body.Parts.Count > 1;
        if (several && !blast) return Fate(behavior, part, burstPercent, mess, random);
        if (ShouldBurst(behavior, part, burstPercent, AllowsBurst(behavior, part) ? random() : 0)) return FalloutLimbFate.Bursts;
        if (ShouldDismember(behavior, part, dismemberPercent, AllowsDismember(behavior, part) ? random() : 0)) return FalloutLimbFate.ComesOff;
        return several && mess is not null ? Fate(behavior, part, burstPercent, mess, random) : FalloutLimbFate.Stays;
    }

    internal static bool ShouldBurst(uint behavior, FalloutBodyPart part, int chancePercent, float randomUnit)
    {
        if (!AllowsBurst(behavior, part)) return false;
        if (chancePercent is < 0 or > 100 || !float.IsFinite(randomUnit) || randomUnit is < 0 or >= 1)
            throw new InvalidDataException("Source limb bursting chance or random sample is invalid.");
        return randomUnit * 100 < (behavior == ExplodeOnly ? chancePercent : part.ExplosionChance);
    }

    internal static bool ShouldDismember(uint behavior, FalloutBodyPart part, int chancePercent, float randomUnit)
    {
        if (!AllowsDismember(behavior, part)) return false;
        if (chancePercent is < 0 or > 100 || !float.IsFinite(randomUnit) || randomUnit is < 0 or >= 1)
            throw new InvalidDataException("Source weapon dismemberment chance or random sample is invalid.");
        return randomUnit * 100 < chancePercent;
    }
}
