namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Attacks, and what comes of them: action points, rounds, hits, harm and death.</summary>
internal sealed class TacticsFight(TacticsPlay play)
{
    // The game fills up action points faster the more somebody has. That it takes everybody this long is our own number.
    private const float SecondsToRest = 8;
    // The manual gives one part in four of harming one's own people.
    private const int FriendlyFire = 25;
    private const int ReloadPoints = 2;
    // What Fallout 2 gives most critical hits on the body.
    private const float CriticalTimes = 1.5f, BetterCriticalTimes = 2;
    // What the manual gives those who have learned something special.
    private const float EachRangedDamage = .15f;
    private const int LivingAnatomy = 5;

    /// <summary>Gives back action points as time goes by.</summary>
    internal static void Rest(TacticsSoldier soldier, float seconds)
    {
        var most = soldier.Sheet.MostActionPoints;
        soldier.ActionPoints = Math.Min(soldier.ActionPoints + most * seconds / SecondsToRest, most);
    }

    /// <summary>How likely somebody hits somebody else right now, in percent.</summary>
    internal int ChanceToHit(TacticsSoldier attacker, TacticsSoldier target, TacticsBodyPart part = TacticsBodyPart.Torso) =>
        attacker.Mode is { } mode ? TacticsFightRules.ChanceToHit(attacker, target, attacker.Weapon!.Kind.Weapon!, mode, Measure(attacker, target, part)) : 0;

    private TacticsChance Measure(TacticsSoldier attacker, TacticsSoldier target, TacticsBodyPart part) =>
        new(attacker.Spot.MetresTo(target.Spot), play.Sight.Shown(attacker, target), attacker.Spot.Y * Formats.Tactics.TacticsPoint.Metres - target.Spot.Y * Formats.Tactics.TacticsPoint.Metres, part, InWay(attacker, target), play.Brightness.At(MiddleOf(target), play));

    /// <summary>How many people stand in the line of fire.</summary>
    private int InWay(TacticsSoldier attacker, TacticsSoldier target) =>
        play.Soldiers.Count(other => other.IsHere && other != attacker && other != target && other.Body.Cuts(attacker.Eyes, MiddleOf(target)));

    private static TacticsSpot MiddleOf(TacticsSoldier soldier) => soldier.Spot.Above(soldier.Bearing.Height / 2f);

    /// <summary>Goes on with an attack: waits for the points it takes, reloads, and strikes.</summary>
    internal void Pursue(TacticsSoldier attacker, TacticsAttack attack)
    {
        if (play.Soldier(attack.Target) is not { IsHere: true } target)
        {
            attacker.Task = null;
            return;
        }
        attacker.Face(target.Spot);
        if (WhyNot(attacker, target) is { } why)
        {
            attacker.Task = null;
            play.Tell(new TacticsRefused(attacker.Slot, why));
            return;
        }
        var (weapon, mode) = (attacker.Weapon!, attacker.Mode!);
        if (!weapon.Kind.Weapon!.IsLoaded(weapon, mode))
        {
            if (attacker.ActionPoints >= ReloadPoints) Reload(attacker);
            return;
        }
        var points = TacticsFightRules.PointsOf(attacker, mode, attack.Part);
        if (attacker.ActionPoints < points) return;
        attacker.ActionPoints -= points;
        // In turns every blow is thought about.
        if (!attack.Repeats || play.Turns.IsOn) attacker.Task = null;
        Strike(attacker, target, weapon, mode, attack.Part);
    }

    private TacticsRefusal? WhyNot(TacticsSoldier attacker, TacticsSoldier target)
    {
        if (attacker.Weapon is not { } weapon || attacker.Mode is not { } mode) return TacticsRefusal.NoWeapon;
        if (!weapon.Kind.Weapon!.IsLoaded(weapon, mode) && Rounds(attacker, weapon) is null) return TacticsRefusal.NoAmmunition;
        if (attacker.Spot.MetresTo(target.Spot) > TacticsFightRules.ReachOf(attacker, mode)) return TacticsRefusal.TooFar;
        return play.Sight.Shown(attacker, target) > 0 ? null : TacticsRefusal.NotSeen;
    }

    private void Strike(TacticsSoldier attacker, TacticsSoldier target, TacticsGear weapon, TacticsArmsMode mode, TacticsBodyPart part)
    {
        var kind = weapon.Kind.Weapon!;
        var chance = Measure(attacker, target, part);
        var percent = TacticsFightRules.ChanceToHit(attacker, target, kind, mode, chance);
        var loaded = weapon.Loaded?.Ammunition;
        if (kind.Calibre.Length > 0) weapon.Left -= mode.Rounds;
        if (weapon.Left == 0 && kind.Calibre.Length > 0) weapon.Loaded = null;
        if (mode.UsedUp) UseUp(attacker, weapon);
        // Each round of a burst has its own luck.
        var tries = mode.Spread == TacticsSpread.Burst ? Math.Max(mode.Rounds, 1) : 1;
        var hits = Enumerable.Range(0, tries).Count(_ => play.Dice.Hits(percent));
        var critical = hits > 0 && play.Dice.Hits(TacticsFightRules.CriticalChance(attacker, target, mode, chance));
        var harm = 0;
        for (var hit = 0; hit < hits; hit++) harm += Harm(attacker, target, kind, mode, loaded, critical && hit == 0);
        // Whatever stops a part of the shots also takes some of their force.
        harm = (int)MathF.Round(harm * (1 + chance.Shown) / 2);
        play.Tell(new TacticsAttacked(attacker.Slot, target.Slot, kind, mode, hits > 0, critical, harm));
        // Whoever attacks shows themselves.
        attacker.Sneaking = false;
        // A shot that goes wide is an attack all the same.
        target.Sleeps = false;
        Blame(target, attacker);
        Hurt(target, harm, attacker);
        if (critical && harm > 0 && target.IsHere) play.Wounds.Strike(target, part, attacker);
        if (kind.BlastMetres > 0) Blast(attacker, target, kind, mode, loaded);
        play.Turns.Attacked(attacker, target);
    }

    private int Harm(TacticsSoldier attacker, TacticsSoldier target, TacticsArms kind, TacticsArmsMode mode, TacticsAmmunition? loaded, bool critical)
    {
        var blow = play.Dice.Roll(kind.Least, Math.Max(kind.Least, kind.Most));
        var byHand = TacticsFightRules.IsByHand(mode);
        if (byHand) blow += play.Dice.Roll(1, attacker.Sheet.MeleeDamage + attacker.Fury);
        var times = mode.DamageTimes;
        if (critical) times *= attacker.Sheet.Rank("betterCriticals") > 0 ? BetterCriticalTimes : CriticalTimes;
        if (!byHand) times *= 1 + EachRangedDamage * attacker.Sheet.Rank("bonusRangedDamage");
        else if (attacker.Sneaking && attacker.Sheet.Rank("silentDeath") > 0 && IsBehind(attacker, target)) times *= 2;
        blow = (int)(blow * times);
        if (attacker.Sheet.Rank("livingAnatomy") > 0 && !target.Sheet.Is("Robot")) blow += LivingAnatomy;
        return TacticsFightRules.Harm(blow, target, loaded?.Harm ?? kind.Harm, loaded?.Variant ?? TacticsWeaponTable.UsualVariant, critical);
    }

    private static bool IsBehind(TacticsSoldier attacker, TacticsSoldier target)
    {
        var way = attacker.Spot - target.Spot;
        return way.X * target.Ahead.X + way.Z * target.Ahead.Z < 0;
    }

    /// <summary>Everybody near what goes off is harmed, less the farther they are. Walls keep it away.</summary>
    private void Blast(TacticsSoldier attacker, TacticsSoldier target, TacticsArms kind, TacticsArmsMode mode, TacticsAmmunition? loaded)
    {
        var middle = MiddleOf(target);
        foreach (var other in play.Soldiers.Where(soldier => soldier.IsHere && soldier != target).ToArray())
        {
            var metres = other.Spot.MetresTo(target.Spot);
            if (metres > kind.BlastMetres || !play.Board.IsClear(middle, other.Eyes)) continue;
            if (other.Sheet.Player == attacker.Sheet.Player && other != attacker && !play.Dice.Hits(FriendlyFire)) continue;
            var harm = (int)(Harm(attacker, other, kind, mode, loaded, critical: false) * (1 - metres / kind.BlastMetres / 2) / (1 + other.Sheet.Rank("hitTheDeck")));
            play.Tell(new TacticsBlasted(attacker.Slot, other.Slot, harm));
            Hurt(other, harm, attacker);
        }
    }

    internal void Hurt(TacticsSoldier target, int harm, TacticsSoldier? by)
    {
        if (target.IsDead || harm <= 0) return;
        target.HitPoints -= harm;
        target.Sleeps = false;
        if (by is not null) Blame(target, by);
        if (!target.IsDead) return;
        if (by is not null) Credit(by, target);
        target.Fall();
        play.Tell(new TacticsDied(target.Slot, by?.Slot));
    }

    /// <summary>Whoever is attacked by strangers takes them for enemies from then on.</summary>
    private void Blame(TacticsSoldier target, TacticsSoldier by)
    {
        target.LastAttacker = by.Slot;
        if (target.Sheet.Player != by.Sheet.Player && !target.Sheet.AlwaysFriendly) play.Feelings.Remember(target.Sheet.Player, by.Sheet.Player);
    }

    private void Credit(TacticsSoldier by, TacticsSoldier target)
    {
        by.Kills++;
        target.Killer = by.Sheet.Player;
        if (by.Sheet.Player == TacticsPlay.Human && target.Sheet.Player != TacticsPlay.Human) play.Growth.Learn(target.Sheet.Experience);
    }

    /// <summary>Takes the strongest weapon from the pack when the one in the hand is none or has no rounds left.</summary>
    internal static void Arm(TacticsSoldier soldier)
    {
        if (soldier.Weapon is { } held && held != soldier.Fist && IsOfUse(soldier, held)) return;
        var best = soldier.Pack.Where(item => item.Kind.Weapon is not null && IsOfUse(soldier, item)).MaxBy(item => item.Kind.Weapon!.Least + item.Kind.Weapon.Most);
        if (best is not null) TacticsHandwork.Equip(soldier, best);
    }

    private static bool IsOfUse(TacticsSoldier soldier, TacticsGear weapon) => weapon.Kind.Weapon!.Calibre.Length == 0 || weapon.Left > 0 || Rounds(soldier, weapon) is not null;

    /// <summary>The rounds in somebody's pack that fit a gun.</summary>
    private static TacticsGear? Rounds(TacticsSoldier soldier, TacticsGear weapon) =>
        soldier.Pack.FirstOrDefault(item => item.Count > 0 && item.Kind.Ammunition is { } rounds && rounds.Calibre == weapon.Kind.Weapon!.Calibre);

    /// <summary>Fills the gun in the hand. Says no when nothing fits it.</summary>
    internal bool Reload(TacticsSoldier soldier)
    {
        if (soldier.Weapon is not { Kind.Weapon: { Calibre.Length: > 0 } gun } weapon || Rounds(soldier, weapon) is not { } rounds)
        {
            play.Tell(new TacticsRefused(soldier.Slot, TacticsRefusal.NoAmmunition));
            return false;
        }
        // A gun holds one kind of round. What is left of another goes back into the pack.
        if (weapon.Loaded is { } old && weapon.Left > 0 && old.Ammunition != rounds.Kind.Ammunition) return false;
        var taken = Math.Min(gun.Magazine - weapon.Left, rounds.Count);
        if (taken == 0) return true;
        if (soldier.ActionPoints < ReloadPoints) return false;
        soldier.ActionPoints -= ReloadPoints;
        (weapon.Left, weapon.Loaded) = (weapon.Left + taken, rounds.Kind);
        rounds.Count -= taken;
        if (rounds.Count == 0) soldier.Pack.Remove(rounds);
        play.Tell(new TacticsReloaded(soldier.Slot));
        return true;
    }

    private static void UseUp(TacticsSoldier soldier, TacticsGear weapon)
    {
        weapon.Count--;
        if (weapon.Count == 0) soldier.Hands[soldier.ActiveHand] = null;
    }
}
