using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Sets up missions of the player's own game and plays in them, by the same orders a player gives.</summary>
internal static class OwnedMissions
{
    private static readonly string[] Names = ["tutorials/tut1", "tutorials/tut2a", "tutorials/tut2b", "tutorials/tut2c", "core/mission01"];

    internal static void Run(string folder)
    {
        using var install = new TacticsInstall(folder);
        foreach (var name in Names) Survey(Begin(install, name), name);
        FirstTutorial.Play(Begin(install, "tutorials/tut1"));
    }

    internal static TacticsPlay Begin(TacticsInstall install, string name)
    {
        var path = $"campaigns/missions/{name}.mis";
        var content = TacticsMissionContent.Read(TacticsMission.Read(install.Read(path), path), name);
        var muster = new TacticsMuster(content, new(content.File.Map, TacticsGate.All(install, content.File.Entities)));
        var play = muster.Begin(chance: 1);
        foreach (var missing in muster.Missing) Console.WriteLine($"  {name}: {missing}");
        return play;
    }

    /// <summary>Says what is there, and who cannot be reached although every door would open.</summary>
    private static void Survey(TacticsPlay play, string name)
    {
        var hero = play.Squad.First(soldier => soldier.IsHere);
        Console.WriteLine($"{name}: {play.Soldiers.Count} people, {play.Stores.Count} chests and things, {play.Board.Gates.Count} doors, {play.Board.Ladders.Count} ladders; {hero.Sheet.Name} holds {hero.Weapon?.Kind.Name}, {hero.HitPoints} hit points, {hero.Sheet.MostActionPoints} action points");
        var needs = new TacticsWalkerNeeds(TacticsBearing.Of(TacticsStance.Prone).Height, _ => true, _ => false);
        var away = play.Soldiers.Where(other => play.Ways.Find(hero.Foothold, other.Spot, 8, needs) is null).ToArray();
        Console.WriteLine($"  no way to {away.Length}: {string.Join(", ", away.Select(other => $"{other.Sheet.Name} {other.Slot}"))}");
        play.Advance(60);
        while (play.Story.Windows.Count > 0) play.CloseWindow();
        play.Advance(60);
        Console.WriteLine($"  after two minutes: {play.Soldiers.Count(soldier => soldier.IsDead)} dead, end {play.Story.End ?? "none"}; {string.Join(" | ", play.TakeHappenings().GroupBy(happened => happened.GetType().Name).Select(kind => $"{kind.Key} {kind.Count()}"))}");
        foreach (var unsupported in play.Story.Unsupported) Console.WriteLine($"  not supported: {unsupported}");
    }
}
