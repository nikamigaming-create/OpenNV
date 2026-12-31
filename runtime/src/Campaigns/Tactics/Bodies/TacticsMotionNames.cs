using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>What the sprites may call a movement, the best name first. A star at the end stands for anything.</summary>
internal static class TacticsMotionNames
{
    internal static string[] Of(TacticsDeed deed, TacticsStance stance, string family) => deed switch
    {
        TacticsDeed.Single => Attack(stance, family, "Single"),
        TacticsDeed.Burst => Attack(stance, family, "Burst"),
        TacticsDeed.Swing => [$"{stance}Attack{family}Swing", $"{stance}Attack{family}Slash", .. Attack(stance, family, "")],
        TacticsDeed.Thrust => Attack(stance, family, "Thrust"),
        TacticsDeed.ThrowSpear => Attack(stance, "Spear", "Throw"),
        TacticsDeed.Throw => [$"{stance}AttackThrow", "StandAttackThrow", .. Attack(stance, family, "Throw")],
        TacticsDeed.Punch => Attack(stance, "Unarmed", "One"),
        TacticsDeed.Kick => Attack(stance, "Unarmed", "Two"),
        TacticsDeed.Reload or TacticsDeed.Use or TacticsDeed.UseLow => Handling(stance, high: deed == TacticsDeed.Use),
        TacticsDeed.PickUp => Usual(stance, "Pickup"),
        TacticsDeed.ClimbUp => ["StandClimbup"],
        TacticsDeed.ClimbDown => ["StandClimbdown", "StandClimbup"],
        TacticsDeed.FallBack => Usual(stance, "Fallback"),
        TacticsDeed.FallForward => Usual(stance, "Fallforward"),
        TacticsDeed.GetUpBack => Usual(stance, "Getupback"),
        TacticsDeed.GetUpForward => Usual(stance, "Getupforward"),
        _ => Usual(stance, deed.ToString()),
    };

    internal static string[] Of(TacticsDeath how, TacticsStance stance) =>
        how == TacticsDeath.Plain ? ["Death", .. Usual(stance, "Fallback"), "Death*"] : [$"Death{how}", "Death", .. Usual(stance, "Fallback"), "Death*"];

    internal static string[] Idle(TacticsStance stance, string family) => [$"{stance}Breathe{family}", $"{stance}Breathe", "StandBreathe", "default"];

    internal static string[] Going(TacticsStance stance, string family, bool runs) => runs && stance == TacticsStance.Stand
        ? ["StandRun", "StandWalk"]
        : [$"{stance}Walk{family}", $"{stance}Walk", "StandWalk"];

    private static string[] Attack(TacticsStance stance, string family, string way) =>
        [$"{stance}Attack{family}{way}", $"StandAttack{family}{way}", $"{stance}Attack{family}*", $"{stance}Attack*", "StandAttack*"];

    private static string[] Handling(TacticsStance stance, bool high) => high
        ? [$"{stance}Magichigh", $"{stance}Magic*", "StandMagic*", .. Usual(stance, "Pickup")]
        : [$"{stance}Magiclow", $"{stance}Magic*", "StandMagic*", .. Usual(stance, "Pickup")];

    private static string[] Usual(TacticsStance stance, string name) => [$"{stance}{name}", $"Stand{name}"];
}
