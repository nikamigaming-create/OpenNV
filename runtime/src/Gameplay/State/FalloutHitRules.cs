using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>The sums of a hit that ask nothing of the world: what an arm is still good for, what a resistance leaves, how armour wears and what a blast does to limbs.</summary>
internal static class FalloutHitRules
{
    internal const int WeaponArm = 28;
    private const float TorsoShare = 1 / 30f, LegShare = .12f;

    /// <summary>What is left of a blow struck with an arm in this condition, out of a hundred.</summary>
    internal static float Arm(FalloutPluginStack records, float condition) => Math.Max(0,
        records.NumericSettings.Float("fDamageArmConditionBase") + records.NumericSettings.Float("fDamageArmConditionMult") * Math.Clamp(condition, 0, 100) / 100);

    /// <summary>The value that stands against what a weapon does: energy, fire, poison, electricity, frost or a pulse. Nothing for ordinary weapons.</summary>
    internal static int? ResistedBy(FalloutPluginRecord weapon)
    {
        if (weapon.Signature != "WEAP") return null;
        var data = weapon.ReadSubrecords().SingleOrDefault(field => field.Signature == "DNAM").Data;
        return data.Length < 124 ? null : BinaryPrimitives.ReadInt32LittleEndian(data.Span[120..]) is var value && value is 19 or 52 or >= 58 and <= 61 ? value : null;
    }

    /// <summary>What a resistance out of a hundred lets through.</summary>
    internal static float Resisted(float damage, float resistance) => damage * (1 - Math.Clamp(resistance, 0, 100) / 100);

    /// <summary>What a piece of armour loses of its own health when a blow meets it.</summary>
    internal static float ArmorWear(FalloutPluginStack records, float faced, float rating) =>
        records.NumericSettings.Float("fDamageToArmorPercentage") * Math.Max(0, Math.Min(faced, rating));

    /// <summary>Whether a piece worn in these places covers a part of the body: headgear the head, what is worn on the body all the rest.</summary>
    internal static bool Covers(uint slots, byte part) => (slots & (part is 1 or 2 ? 0x4e03u : 4u)) != 0;

    /// <summary>What a blast does to each part of a body, as a share of the health it takes. A leg of several parts takes its share once.</summary>
    internal static IReadOnlyDictionary<byte, float> BlastShares(FalloutBodyPartData body)
    {
        var shares = new Dictionary<byte, float>();
        foreach (var limb in body.Parts.Where(part => part.ActorValue is 26 or 29 or 30 && part.HealthPercent > 0).GroupBy(part => part.ActorValue))
            foreach (var part in limb) shares[part.Type] = (limb.Key == 26 ? TorsoShare : LegShare) / limb.Count();
        return shares;
    }

    /// <summary>What the player loses to so much damage in one part of the body, or to a blast that took all of it. The part decides about health; limbs have a measure of their own.</summary>
    internal static (float Health, IReadOnlyDictionary<byte, float> Limbs) PlayerSuffers(FalloutPluginStack records, FalloutBodyPartData body, float damage, byte? part, float limbMultiplier)
    {
        var limbs = damage * limbMultiplier * records.NumericSettings.Float("fCombatPlayerLimbDamageMult");
        if (part is not { } struck) return (damage, BlastShares(body).ToDictionary(share => share.Key, share => share.Value * limbs));
        return (damage * (body.Parts.SingleOrDefault(value => value.Type == struck)?.DamageMultiplier ?? 1), new Dictionary<byte, float> { [struck] = limbs });
    }

    /// <summary>How fast something is thrown, by how much of the wind-up its thrower held.</summary>
    internal static float Throw(double held, double windUp) => windUp <= 0 ? 1 : .5f + .5f * (float)Math.Clamp(held / windUp, 0, 1);
}
