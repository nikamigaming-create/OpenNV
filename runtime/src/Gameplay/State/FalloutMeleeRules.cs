using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>Heavy blows and warding them off. The sizes are the games' own settings; how skill turns into a block is our reading of them.</summary>
internal static class FalloutMeleeRules
{
    /// <summary>The movement of a heavy blow for the way somebody moves: standing, or going forward, back, left or right (x to the right, y ahead).</summary>
    internal static string Direction(float right, float ahead) => MathF.Abs(right) < .1f && MathF.Abs(ahead) < .1f ? "" :
        MathF.Abs(ahead) >= MathF.Abs(right) ? ahead > 0 ? "forward" : "back" : right > 0 ? "right" : "left";

    /// <summary>What a heavy blow makes of the damage.</summary>
    internal static float Heavy(FalloutPluginStack records, string direction) => records.NumericSettings.Float(direction switch
    {
        "forward" => "fDamagePowerAttackForwardBonus",
        "back" => "fDamagePowerAttackBackBonus",
        "left" or "right" => "fDamagePowerAttackSideBonus",
        _ => "fDamagePowerAttackStandBonus",
    });

    /// <summary>The share of a blow that is warded off, from the skill of the one who blocks.</summary>
    internal static float Warded(FalloutPluginStack records, float skill, bool barehanded) => Math.Clamp(
        (records.NumericSettings.Float("fBlockSkillBase") + records.NumericSettings.Float("fBlockSkillMult") * skill) / 100 *
        records.NumericSettings.Float(barehanded ? "fBlockAmountHandToHandMult" : "fBlockAmountWeaponMult"), 0, records.NumericSettings.Float("fBlockMax"));
}
