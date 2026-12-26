using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Writes down how a duel stands between the squad and each kind of enemy, so that the rules of a fight can be held against the files of the game.</summary>
internal static class Odds
{
    private static readonly int[] Metres = [5, 10, 15, 20, 30];

    internal static void Tell(TacticsPlay play)
    {
        var squad = play.Squad.ToArray();
        foreach (var soldier in squad) TacticsFight.Arm(soldier);
        var light = play.Soldiers.Where(soldier => soldier.IsHere).Select(soldier => play.Brightness.At(soldier.Spot.Above(4), play)).Order().ToArray();
        Console.WriteLine($"light {play.Brightness.Everywhere:0.00} everywhere and {play.Brightness.Gleams.Count} lamps; people stand in {light[0]:0.00}, {light[light.Length / 2]:0.00} and {light[^1]:0.00}; {play.Soldiers.Count(soldier => soldier.Sheet.TakesCover)} take cover");
        var enemies = play.Soldiers.Where(other => play.AreEnemies(squad[0], other)).DistinctBy(other => (other.Sheet.MostHitPoints, other.Weapon?.Kind.Name, other.ArmorClass)).ToArray();
        foreach (var somebody in squad.Concat(enemies))
        {
            Console.WriteLine($"{somebody.Sheet.Name} {somebody.Slot}: {somebody.HitPoints} hit points, armour {somebody.Armour?.Kind.Name ?? "none"}, class {somebody.ArmorClass}, threshold {somebody.ThresholdAgainst(TacticsHarm.Normal)}, resistance {somebody.ResistAgainst(TacticsHarm.Normal)}, {somebody.Sheet.MostActionPoints} points, perception {somebody.Perception}");
            foreach (var other in squad.Contains(somebody) ? enemies : squad) Duel(somebody, other);
        }
    }

    private static void Duel(TacticsSoldier attacker, TacticsSoldier target)
    {
        if (attacker.Mode is not { } mode || attacker.Weapon!.Kind.Weapon is not { } weapon) return;
        var chances = Metres.Select(metres => TacticsFightRules.ChanceToHit(attacker, target, weapon, mode, new(metres, 1, 0, TacticsBodyPart.Torso)));
        var blows = Enumerable.Range(weapon.Least, weapon.Most - weapon.Least + 1).Select(blow => TacticsFightRules.Harm((int)(blow * mode.DamageTimes), target, weapon.Harm, attacker.Weapon.Loaded?.Ammunition?.Variant ?? TacticsWeaponTable.UsualVariant, throughArmour: false)).ToArray();
        var critical = TacticsFightRules.CriticalChance(attacker, target, mode, new(10, 1, 0, TacticsBodyPart.Torso));
        Console.WriteLine($"    {attacker.Weapon.Kind.Name} {mode.Name} at {target.Sheet.Name} {target.Slot}: {string.Join("/", chances)} % at {string.Join("/", Metres)} m, harm {blows.Min()} to {blows.Max()}, {(blows.Average() > 0 ? target.HitPoints / blows.Average() : 0):0.0} hits to kill, critical {critical} %, {mode.ActionPoints} points");
    }
}
