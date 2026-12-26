namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>In the order the game's own tables use.</summary>
internal enum TacticsBodyPart { Torso, Head, Eyes, RightArm, LeftArm, Groin, LeftLeg, RightLeg }

/// <summary>What stands for and against an attack.</summary>
/// <param name="Metres">How far apart the two are.</param>
/// <param name="Shown">How much of the target can be seen, from nothing to all.</param>
/// <param name="MetresAbove">How much higher the attacker stands.</param>
internal readonly record struct TacticsChance(float Metres, float Shown, float MetresAbove, TacticsBodyPart Part);

/// <summary>
/// The rules of a fight. The manual says what counts for and against a hit; it gives no numbers. Where Fallout 2 has a published one it is
/// used here, and the rest is our own.
/// </summary>
internal static class TacticsFightRules
{
    internal const int BestChance = 95;
    private const float PointBlankMetres = 2;
    private const int PointBlank = 15, EachMetreAbove = 3, MostFromHeight = 15, TooWeak = 20;
    // What the manual gives those who have learned something special.
    private const int EachSharpshooter = 2, EachWeaponHandling = 3, Braced = 2, LuckyShot = 10;
    // Every metre beyond what the eyes are good for takes away that much.
    private const float EachMetreBeyond = 3, ClearMetresEachPerception = 2;

    // Aiming at a small part of the body, as Fallout 2 counts it.
    private static readonly int[] AimedAway = [0, 40, 60, 30, 30, 30, 20, 20];

    /// <summary>How likely an attack hits, in percent. Nothing when it cannot reach.</summary>
    internal static int ChanceToHit(TacticsSoldier attacker, TacticsSoldier target, TacticsArms weapon, TacticsArmsMode mode, TacticsChance chance)
    {
        if (chance.Metres > mode.Metres || chance.Shown <= 0) return 0;
        float percent = attacker.Sheet.Skill(mode.Skill) - target.ArmorClass - AimedAway[(int)chance.Part];
        var isMelee = mode.Metres <= TacticsWeaponTable.ArmsLengthMetres * 2;
        if (!isMelee)
        {
            var clear = (attacker.Sheet[TacticsStat.Perception] + EachSharpshooter * attacker.Sheet.Rank("sharpshooter")) * ClearMetresEachPerception + mode.Metres / 4;
            percent -= Math.Max(chance.Metres - clear, 0) * EachMetreBeyond;
            percent += attacker.Stance switch { TacticsStance.Prone => 20, TacticsStance.Crouch => 10, _ => 0 };
            percent -= target.Stance switch { TacticsStance.Prone => 20, TacticsStance.Crouch => 10, _ => 0 };
            percent += Math.Clamp(chance.MetresAbove * EachMetreAbove, 0, MostFromHeight);
        }
        if (chance.Metres <= PointBlankMetres) percent += PointBlank;
        // A point of strength that is missing costs as much as in Fallout 2.
        percent -= Math.Max(weapon.Strength - Grip(attacker, mode), 0) * TooWeak;
        return Math.Clamp((int)(percent * chance.Shown), 1, BestChance);
    }

    /// <summary>How much strength somebody has for holding a weapon.</summary>
    private static int Grip(TacticsSoldier attacker, TacticsArmsMode mode)
    {
        var strength = attacker.Sheet[TacticsStat.Strength] + attacker.Fury + EachWeaponHandling * attacker.Sheet.Rank("weaponHandling");
        return mode.Skill == TacticsSkill.BigGuns && attacker.Stance == TacticsStance.Stand ? strength + Braced * attacker.Sheet.Rank("bracing") : strength;
    }

    internal static bool IsByHand(TacticsArmsMode mode) => mode.Skill is TacticsSkill.Unarmed or TacticsSkill.MeleeWeapons;

    /// <summary>What an attack costs somebody.</summary>
    internal static int PointsOf(TacticsSoldier attacker, TacticsArmsMode mode, TacticsBodyPart part)
    {
        var points = mode.ActionPoints + (part == TacticsBodyPart.Torso ? 0 : 1) - attacker.Sheet.Rank(IsByHand(mode) ? "bonusHtHAttacks" : "bonusRateofFire");
        if (mode.Spread == TacticsSpread.Burst && attacker.Stance == TacticsStance.Stand) points -= attacker.Sheet.Rank("steadyArm");
        return Math.Max(1, points);
    }

    /// <summary>Fallout 2's sum: what gets through the threshold is lessened by the resistance.</summary>
    internal static int Harm(int blow, TacticsSoldier target, TacticsHarm harm, string rounds, bool throughArmour)
    {
        var (armour, bare) = TacticsWeaponTable.Rounds(rounds);
        if (throughArmour) armour = 0;
        var left = blow * bare - target.ThresholdAgainst(harm) * armour;
        return Math.Max(0, (int)(left * (100 - Math.Min(target.ResistAgainst(harm) * armour, 90)) / 100));
    }

    internal static int CriticalChance(TacticsSoldier attacker, TacticsSoldier target, TacticsArmsMode mode, TacticsChance chance)
    {
        var percent = attacker.Sheet.CriticalChance + mode.Critical + AimedAway[(int)chance.Part] / 2;
        if (attacker.Sneaking) percent += 20;
        if (chance.Metres <= PointBlankMetres && target.Stance == TacticsStance.Prone) percent += 20;
        if (attacker.Sheet.Rank("slayer") > 0 && IsByHand(mode)) return 100;
        // Whoever shoots that well needs only a little luck besides.
        if (attacker.Sheet.Rank("sniper") > 0 && !IsByHand(mode)) percent += (100 - percent) * attacker.Sheet[TacticsStat.Luck] * LuckyShot / 100;
        return percent;
    }
}
