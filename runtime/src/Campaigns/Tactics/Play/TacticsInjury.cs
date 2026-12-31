namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>What a bad hit leaves behind besides the harm. The game's own texts name them.</summary>
[Flags]
internal enum TacticsInjury
{
    None = 0,
    RightArm = 1,
    LeftArm = 2,
    RightLeg = 4,
    LeftLeg = 8,
    Blinded = 16,
    Concussed = 32,
    Winded = 64,
    KnockedOut = 128,
    Arms = RightArm | LeftArm,
    Legs = RightLeg | LeftLeg,
    /// <summary>These pass by themselves. For the others it takes a doctor.</summary>
    Passing = Concussed | Winded | KnockedOut,
}

/// <summary>Bad hits, and how people get over them. The manual says what there is; how often and how long is our own.</summary>
internal sealed class TacticsWounds(TacticsPlay play)
{
    // A bad hit rolls up to a hundred. From these numbers on more comes of it, each with all that comes before.
    private const int Injures = 50, KnocksOver = 80, KnocksOut = 92, Kills = 100, BetterCriticals = 20;
    private const double SecondsToRecover = 20, SecondsToWake = 10;

    /// <summary>A bad hit has done harm to somebody who still lives.</summary>
    internal void Strike(TacticsSoldier target, TacticsBodyPart part, TacticsSoldier by)
    {
        if (target.IsDummy) return;
        var roll = play.Dice.Roll(1, 100) + BetterCriticals * by.Sheet.Rank("betterCriticals");
        var isVital = part is TacticsBodyPart.Torso or TacticsBodyPart.Head or TacticsBodyPart.Eyes;
        if (roll >= Kills && isVital)
        {
            play.Fight.Hurt(target, target.HitPoints, by);
            return;
        }
        if (roll < Injures) return;
        var injury = Of(part);
        // Nothing takes a machine's breath away.
        if (target.Sheet.Is("Robot")) injury &= ~TacticsInjury.Passing;
        else if (roll >= KnocksOut) injury |= TacticsInjury.KnockedOut;
        if (roll >= KnocksOver && !(target.Sheet.Rank("stonewall") > 0 && play.Dice.Hits(50))) target.Stance = TacticsStance.Prone;
        if (injury == TacticsInjury.None) return;
        target.Injuries |= injury;
        if ((injury & TacticsInjury.Passing) != 0) target.RecoversAt = play.Seconds + Seconds(target, injury);
        if (!target.CanWalk || !target.IsAwake) target.TakeUp(null);
        play.Tell(new TacticsInjured(target.Slot, part, injury));
    }

    /// <summary>Lets go of what passes by itself once it is time.</summary>
    internal void Recover(TacticsSoldier soldier)
    {
        if (soldier.RecoversAt is not { } moment || play.Seconds < moment) return;
        soldier.Injuries &= ~TacticsInjury.Passing;
        soldier.RecoversAt = null;
    }

    /// <summary>A doctor puts everything right again.</summary>
    internal static void Mend(TacticsSoldier soldier) => (soldier.Injuries, soldier.RecoversAt) = (TacticsInjury.None, null);

    private static double Seconds(TacticsSoldier soldier, TacticsInjury injury)
    {
        var seconds = injury.HasFlag(TacticsInjury.KnockedOut) ? SecondsToWake : SecondsToRecover;
        return soldier.Sheet.Rank("quickRecovery") > 0 ? seconds / 2 : seconds;
    }

    private static TacticsInjury Of(TacticsBodyPart part) => part switch
    {
        TacticsBodyPart.RightArm => TacticsInjury.RightArm,
        TacticsBodyPart.LeftArm => TacticsInjury.LeftArm,
        TacticsBodyPart.RightLeg => TacticsInjury.RightLeg,
        TacticsBodyPart.LeftLeg => TacticsInjury.LeftLeg,
        TacticsBodyPart.Eyes => TacticsInjury.Blinded,
        TacticsBodyPart.Head => TacticsInjury.Concussed,
        _ => TacticsInjury.Winded,
    };
}
