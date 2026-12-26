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
        Fights.Training(install, ["tut2a", "tut2b", "tut2c"]);
        Fights.SaveAndLoad(install);
        Fights.First(install);
    }

    /// <summary>For whoever works on one of them: "list" with a mission, or "fight" with training missions.</summary>
    internal static void One(string folder, string what, string[] names)
    {
        using var install = new TacticsInstall(folder);
        if (what == "list") List(install, names[0]);
        else if (what == "survey") Survey(Begin(install, names[0]), names[0]);
        else if (what == "save") Fights.SaveAndLoad(install);
        else if (what == "first") Fights.First(install);
        else Fights.Training(install, names);
    }

    /// <summary>Writes down who and what a mission holds, for whoever wants to play it by hand.</summary>
    private static void List(TacticsInstall install, string name)
    {
        var play = Begin(install, name);
        foreach (var soldier in play.Soldiers.OrderBy(soldier => soldier.Sheet.Player))
            Console.WriteLine($"{soldier.Slot} player {soldier.Sheet.Player} {soldier.Sheet.Name} [{soldier.Sheet.Tag}] {soldier.Spot} {soldier.HitPoints} hit points, {soldier.Sheet.Nature}, enemy {play.Feelings.Hates(TacticsPlay.Human, soldier.Sheet.Player)}/{play.Feelings.Hates(soldier.Sheet.Player, TacticsPlay.Human)}: {Things(soldier.Carried)}");
        foreach (var store in play.Stores) Console.WriteLine($"{store.Slot} [{store.Tag}] {store.Spot} locked {store.IsLocked}: {Things(store.Items)}");
        foreach (var ladder in play.Board.Ladders)
            Console.WriteLine($"ladder {ladder}");
        foreach (var gate in play.Board.Gates) Console.WriteLine($"door {gate.Slot} [{gate.Tag}] locked {gate.IsLocked} {gate.Difficulty} {gate.Box.From} {gate.Box.To}");
    }

    private static string Things(IEnumerable<TacticsGear> things) => string.Join(", ", things.Select(item => $"{item.Kind.Name}[{item.Kind.Tag}]x{item.Count}"));

    internal static TacticsPlay Begin(TacticsInstall install, string name, ulong chance = 1, string[]? squad = null)
    {
        var path = $"campaigns/missions/{name}.mis";
        var content = TacticsMissionContent.Read(TacticsMission.Read(install.Read(path), path), name);
        var fist = Alone(install, TacticsMuster.PlainPunch, TacticsItem.Read);
        var muster = new TacticsMuster(content, new(content.File.Map, TacticsGate.All(install, content.File.Entities)), fist);
        var play = muster.Begin(chance, [.. (squad ?? []).Select(file => Alone(install, file, TacticsActor.Read))]);
        foreach (var missing in muster.Missing) Console.WriteLine($"  {name}: {missing}");
        return play;
    }

    /// <summary>Somebody or something from a file of its own.</summary>
    private static T Alone<T>(TacticsInstall install, string file, Func<TacticsEntity, TacticsEntityReader, T> read) =>
        read(TacticsEntity.ReadFile(install.Read(file), file), new(new Dictionary<int, TacticsEntity>()));

    /// <summary>Says what is there, and who cannot be reached although every door would open.</summary>
    private static void Survey(TacticsPlay play, string name)
    {
        var hero = play.Squad.First(soldier => soldier.IsHere);
        play.Command.Choose([hero]);
        foreach (var other in play.Soldiers.Where(other => other != hero))
        {
            var watch = System.Diagnostics.Stopwatch.StartNew();
            play.Command.MoveTo(other.Spot, false);
            if (watch.ElapsedMilliseconds > 30) Console.WriteLine($"  way to {other.Sheet.Name} at {other.Spot.MetresTo(hero.Spot):0} m: {watch.ElapsedMilliseconds} ms, {(hero.Task is null ? "none" : "found")}");
        }
        play.Command.Stop();
        Console.WriteLine($"{name}: {play.Soldiers.Count} people, {play.Stores.Count} chests and things, {play.Board.Gates.Count} doors, {play.Board.Ladders.Count} ladders; {hero.Sheet.Name} holds {hero.Weapon?.Kind.Name}, {hero.HitPoints} hit points, {hero.Sheet.MostActionPoints} action points");
        var needs = new TacticsWalkerNeeds(TacticsBearing.Of(TacticsStance.Prone).Height, _ => true, new([]));
        var away = play.Soldiers.Where(other => play.Ways.Find(hero.Foothold, other.Spot, 8, needs) is null).ToArray();
        foreach (var (one, other) in play.Squad.SelectMany(one => play.Soldiers.Where(other => play.AreEnemies(one, other)).Take(8), (one, other) => (one, other)))
            if (play.Soldiers.Count < 9) Console.WriteLine($"  {one.Sheet.Name} hits {other.Sheet.Name} at {one.Spot.MetresTo(other.Spot):0} m with {play.Fight.ChanceToHit(one, other)} %, shown {play.Sight.Shown(one, other)}");
        Console.WriteLine($"  no way to {away.Length}: {string.Join(", ", away.Select(other => $"{other.Sheet.Name} {other.Slot}"))}");
        play.Advance(60);
        while (play.Story.Windows.Count > 0) play.CloseWindow();
        play.Advance(60);
        Console.WriteLine($"  after two minutes: {play.Soldiers.Count(soldier => soldier.IsDead)} dead, end {play.Story.End ?? "none"}; {string.Join(" | ", play.TakeHappenings().GroupBy(happened => happened.GetType().Name).Select(kind => $"{kind.Key} {kind.Count()}"))}");
        foreach (var unsupported in play.Story.Unsupported) Console.WriteLine($"  not supported: {unsupported}");
    }
}
