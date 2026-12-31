using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>What the game writes about something that has happened.</summary>
/// <param name="Log">What the display of the bar says. Empty when it says nothing.</param>
/// <param name="Above">What rises over somebody's head. Empty when nothing does.</param>
/// <param name="Soldier">Over whose.</param>
internal readonly record struct TacticsTold(string Log, string Above = "", int Soldier = 0);

/// <summary>Puts what happens into the game's own words.</summary>
internal sealed class TacticsChronicle(TacticsSetup setup)
{
    /// <summary>Null for what the game says nothing about.</summary>
    internal TacticsTold? Of(TacticsPlay play, TacticsHappening happening) => happening switch
    {
        TacticsAttacked attack => OfAttack(play, attack),
        TacticsInjured hurt => new("", Text("combat", hurt.Injury.HasFlag(TacticsInjury.KnockedOut) ? "POPUP_knockOut" : $"POPUP_injury{hurt.Part}"), hurt.Soldier),
        TacticsBlasted blast => new(Reason("log_tookDamage", ("thing", NameOf(play, blast.Target)), ("amount", blast.Harm.ToString())), $"<Cr>-{blast.Harm}", blast.Target),
        TacticsDied died => new(Filled(Text("combat", "ExtraHumanoidDeath"), ("person", NameOf(play, died.Soldier)))),
        // What the others mutter to themselves is not for the player.
        TacticsRefused refused when IsOurs(play, refused.Soldier) => OfReason(play, KeyOf(refused.Why), refused.Soldier, null),
        TacticsSkillUsed used when IsOurs(play, used.Soldier) => OfReason(play, KeyOf(used), used.Soldier, used.Slot),
        _ => null,
    };

    /// <summary>A line of the display out of the reasons the game gives.</summary>
    internal string Reason(string key, params (string Sign, string Value)[] values) => Filled(Text("reason", key), values);

    private TacticsTold OfAttack(TacticsPlay play, TacticsAttacked attack)
    {
        var key = attack switch
        {
            { Hit: false } => "CombatMissTarget",
            { Critical: true } => "CombatCriticalHitTarget",
            _ => "CombatHitTarget_" + Hardness(play.Soldier(attack.Target)!, attack.Harm),
        };
        var amount = attack.Harm switch { 0 => "CombatAmountNoDamage", 1 => "CombatAmountSingleDamage", _ => "CombatAmountMultipleDamage" };
        var log = Filled(Text("combat", key), ("attacker", NameOf(play, attack.Attacker)), ("target", NameOf(play, attack.Target)),
            ("amount_string", Filled(Text("combat", amount), ("amount", attack.Harm.ToString()))), ("critical_string", ""));
        return new(log, attack.Hit ? $"<Cr>-{attack.Harm}" : "", attack.Target);
    }

    /// <summary>The game has three ways to say it, from a blow to a heavy one.</summary>
    private static int Hardness(TacticsSoldier hurt, int harm) => 1 + Math.Min(2, 3 * harm / hurt.Sheet.MostHitPoints);

    /// <summary>What goes wrong and what works stands in one file, once for the display and once for over the head.</summary>
    private TacticsTold OfReason(TacticsPlay play, string key, int soldier, int? thing)
    {
        (string, string)[] values = [("user", NameOf(play, soldier)), ("thing", thing is { } slot ? NameOf(play, slot) : "")];
        var above = setup.Content.Texts["reason"]["ent_" + key];
        return new(Reason("log_" + key, values), above is null ? "" : Filled(above, values), soldier);
    }

    private static string KeyOf(TacticsRefusal why) => why switch
    {
        TacticsRefusal.NoWay => "badReachRange",
        TacticsRefusal.Locked => "isLocked",
        TacticsRefusal.NoWeapon => "cannotAttack",
        TacticsRefusal.NoAmmunition => "noAmmoLeft",
        TacticsRefusal.TooFar => "outOfRange",
        TacticsRefusal.NotSeen => "invalidTarget",
        TacticsRefusal.TooHeavy => "tooHeavy",
        TacticsRefusal.NoKit => "healRequiresFirstAid",
        TacticsRefusal.NoPoints => "badAP",
        TacticsRefusal.Crippled => "legBroken",
        _ => "cannotDoThat",
    };

    private static string KeyOf(TacticsSkillUsed used) => (used.Skill, used.Worked) switch
    {
        (TacticsSkill.Lockpick, true) => "lockpickUnlocked",
        (TacticsSkill.Lockpick, false) => "lockpickFail",
        (TacticsSkill.FirstAid or TacticsSkill.Doctor, true) => "feelBetter2",
        (TacticsSkill.FirstAid or TacticsSkill.Doctor, false) => "healFail",
        (TacticsSkill.Science, true) => "usedScience",
        (TacticsSkill.Science, false) => "failedScience",
        (TacticsSkill.Traps, true) => "trapDisarm",
        (TacticsSkill.Traps, false) => "trapFailDisarm",
        (TacticsSkill.Repair, false) => "repairFail",
        (_, true) => "alreadyDone",
        _ => "fail",
    };

    private static bool IsOurs(TacticsPlay play, int slot) => play.Soldier(slot) is { Sheet.Player: TacticsPlay.Human };

    private string NameOf(TacticsPlay play, int slot) => play.Soldier(slot) is { } soldier ? setup.NameOf(soldier.Sheet.Name) : "";

    private string Text(string file, string key) => setup.Content.Texts[file][key] ?? key;

    private static string Filled(string text, params (string Sign, string Value)[] values)
    {
        foreach (var (sign, value) in values) text = text.Replace($"<{sign}>", value, StringComparison.Ordinal);
        return text;
    }
}
