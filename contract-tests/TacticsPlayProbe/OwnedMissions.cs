using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Sets up missions of the player's own game and plays a little in them, by the same orders a player gives.</summary>
internal static class OwnedMissions
{
    private static readonly string[] Names = ["tutorials/tut1", "tutorials/tut2a", "tutorials/tut2b", "tutorials/tut2c", "core/mission01", "core/mission05"];

    internal static void Run(string folder)
    {
        using var install = new TacticsInstall(folder);
        foreach (var name in Names) Begin(install, name);
    }

    private static void Begin(TacticsInstall install, string name)
    {
        var path = $"campaigns/missions/{name}.mis";
        var mission = TacticsMission.Read(install.Read(path), path);
        var gates = TacticsGate.All(install, mission.Entities);
        var board = new TacticsBoard(mission.Map, gates);
        var muster = new TacticsMuster(board, mission.Entities);
        var play = muster.Begin((_, _) => false, chance: 1);
        var hero = play.Squad.First(soldier => !soldier.IsDead);
        Console.WriteLine($"{name}: {play.Soldiers.Count} people, {play.Stores.Count} chests and things, {gates.Count} doors, {board.Ladders.Count} ladders; {hero.Sheet.Name} at {hero.Spot} holds {hero.Weapon?.Kind.Name}, {hero.HitPoints} hit points, {hero.Sheet.MostActionPoints} action points");
        foreach (var missing in muster.Missing) Console.WriteLine($"  missing: {missing}");
        var watch = System.Diagnostics.Stopwatch.StartNew();
        var reached = 0;
        var needs = new TacticsWalkerNeeds(hero.Bearing.Height, _ => true, _ => false);
        foreach (var other in play.Soldiers)
            if (play.Ways.Find(hero.Foothold, other.Spot, 8, needs) is not null) reached++;
            else Console.WriteLine($"  no way to {other.Sheet.Name} {other.Slot} at {other.Spot}");
        Console.WriteLine($"  ways to {reached} of {play.Soldiers.Count} people in {watch.ElapsedMilliseconds} ms");
    }
}
