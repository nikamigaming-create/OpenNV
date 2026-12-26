using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Fights the missions in which there is something to fight, several times with different luck.</summary>
internal static class Fights
{
    private const int Tries = 3;

    /// <summary>The first mission of the campaign: the leader of the raiders has to die, and whoever lives has to get back to the exit.</summary>
    internal static void First(TacticsInstall install)
    {
        var won = 0;
        for (var chance = 1ul; chance <= Tries; chance++)
        {
            var play = OwnedMissions.Begin(install, "core/mission01", chance, ["entities/characters/demo/bos_03_smg.ent"]);
            var start = play.Squad.First(soldier => soldier.IsHere).Spot;
            var tactician = new Tactician(play);
            var leader = play.Tagged("Leader").Single();
            var isDead = tactician.Fight(tactician.Nearest, () => leader.IsDead, patience: 3000);
            Console.WriteLine($"  mission01 {chance}: the leader is {(isDead ? "dead" : "alive")} after {play.Seconds:0} s, {play.Soldiers.Count(soldier => soldier.IsDead && soldier.Killer == TacticsPlay.Human)} killed, exits {(play.Story.ExitsOpen ? "open" : "shut")}");
            if (isDead) tactician.Fight(tactician.Nearest, () => play.Story.End is not null, patience: 60);
            if (play.Story.End is null) tactician.Leave();
            if (play.Story.End == "World Map") won++;
            Console.WriteLine($"  mission01 {chance}: {play.Story.End ?? "no end"} after {play.Seconds:0} s, {play.Squad.Count(soldier => soldier.IsHere)} of {play.Squad.Count()} alive, {play.Story.Experience} experience; {string.Join(" ", tactician.Read)}; {string.Join(" | ", tactician.Seen.GroupBy(happened => happened is TacticsRefused refused ? refused.Why.ToString() : happened.GetType().Name[7..]).Select(kind => $"{kind.Key} {kind.Count()}"))}");
            foreach (var death in tactician.Deaths) Console.WriteLine($"     {death}");
            foreach (var soldier in play.Squad) Console.WriteLine($"     {soldier.Sheet.Name} {soldier.Spot} {soldier.HitPoints} holds {soldier.Weapon?.Kind.Name} {soldier.Weapon?.Left}: {string.Join(", ", soldier.Pack.Select(item => $"{item.Kind.Name}x{item.Count}"))}");
            foreach (var unsupported in play.Story.Unsupported) Console.WriteLine($"  not supported: {unsupported}");
        }
        Console.WriteLine($"mission01: won {won} of {Tries}");
    }

    /// <summary>A mission that is saved in the middle and loaded again goes on exactly like the one that was never left.</summary>
    internal static void SaveAndLoad(TacticsInstall install)
    {
        string[] squad = ["entities/characters/demo/bos_03_smg.ent"];
        var play = OwnedMissions.Begin(install, "core/mission01", 5, squad);
        var tactician = new Tactician(play);
        tactician.Fight(tactician.Nearest, () => play.Seconds > 45, patience: 60);
        var file = play.Save("core/mission01", squad).Write();
        var again = OwnedMissions.Begin(install, "core/mission01", 1, squad);
        again.Restore(TacticsSave.Read(file));
        Check.That(again.Save("core/mission01", squad).Write().AsSpan().SequenceEqual(file), "a loaded mission saves the same again");
        foreach (var one in new[] { play, again }) one.Advance(30);
        var (here, there) = (play.Save("core/mission01", squad).Write(), again.Save("core/mission01", squad).Write());
        var same = here.AsSpan().CommonPrefixLength(there);
        Check.That(same == here.Length && same == there.Length, $"a loaded mission goes on like the one it was saved from: {Around(here, same)} is not {Around(there, same)}");
        Console.WriteLine($"mission01 saved after {TacticsSave.Read(file).Seconds:0} s in {file.Length / 1024} KB, and goes on the same after loading");
    }

    private static string Around(byte[] file, int place) => System.Text.Encoding.UTF8.GetString(file.AsSpan(Math.Max(0, place - 150)..Math.Min(file.Length, place + 50)));

    internal static void Training(TacticsInstall install, string[] names)
    {
        foreach (var name in names)
        {
            var won = 0;
            for (var chance = 1ul; chance <= Tries; chance++)
            {
                var play = OwnedMissions.Begin(install, "tutorials/" + name, chance);
                var tactician = new Tactician(play);
                tactician.Fight(tactician.Nearest, () => play.Story.End is not null, patience: 600);
                if (play.Story.End == "World Map") won++;
                Console.WriteLine($"  {name} {chance}: {play.Story.End ?? "no end"} after {play.Seconds:0} s, {play.Squad.Count(soldier => soldier.IsHere)} of {play.Squad.Count()} alive, {play.Story.Experience} experience; {string.Join(" ", tactician.Read)}; {string.Join(" | ", tactician.Seen.GroupBy(happened => happened is TacticsRefused refused ? refused.Why.ToString() : happened.GetType().Name[7..]).Select(kind => $"{kind.Key} {kind.Count()}"))}");
            }
            Console.WriteLine($"{name}: won {won} of {Tries}");
            Check.That(won > 0, $"{name} can be won by ordinary orders");
        }
    }
}
