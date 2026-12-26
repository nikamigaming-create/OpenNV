using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Fights the missions in which there is something to fight, several times with different luck.</summary>
internal static class Fights
{
    private const int Tries = 3;
    private const string FirstMission = "core/mission01", Companion = "entities/characters/demo/bos_03_smg.ent";
    private static readonly string SavedInBunker = Path.Combine(AppContext.BaseDirectory, "bunker.json");

    /// <summary>The first mission of the campaign: the leader of the raiders has to die, and whoever lives has to get back to the exit.</summary>
    /// <param name="reloads">Whether the player loads a saved game when somebody has died. Without that whoever dies stays dead.</param>
    internal static void First(TacticsContent content, TacticsFightMode mode = TacticsFightMode.Continuous, bool reloads = true)
    {
        var (won, loads) = (0, 0);
        for (var chance = 1ul; chance <= Tries; chance++)
        {
            var journey = new TacticsJourney(content.Campaign, new(content));
            journey.Begin([Companion]);
            var luck = chance;
            var squad = journey.Squad.ToArray();
            TacticsPlay Begin() => OwnedMissions.Begin(content, FirstMission, luck, squad);
            var first = Begin();
            journey.Arrive(first, OwnedMissions.PathOf(FirstMission));
            var start = first.Squad.First(soldier => soldier.IsHere).Spot;
            first.Turns.Choose(mode);
            var tactician = new Tactician(first, reloads ? Begin : null);
            var isDead = tactician.Fight(tactician.Nearest, () => tactician.Play.Tagged("Leader").Single().IsDead, patience: 3000);
            Console.WriteLine($"  mission01 {mode} {chance}: the leader is {(isDead ? "dead" : "alive")} after {tactician.Play.Seconds:0} s and {tactician.Loads} loads, {tactician.Killed} killed");
            if (!isDead) tactician.Tell();
            if (isDead) tactician.Fight(tactician.Nearest, () => tactician.Play.Story.End is not null, patience: 60);
            var play = tactician.Play;
            loads += tactician.Loads;
            if (play.Story.End is null) tactician.Leave(start);
            if (play.Story.End == "World Map")
            {
                won++;
                Bunker(content, journey, play);
            }
            Tell(FirstMission, chance, play, tactician);
            foreach (var soldier in play.Squad) Console.WriteLine($"     {soldier.Sheet.Name} {soldier.Spot} {soldier.HitPoints} holds {soldier.Weapon?.Kind.Name} {soldier.Weapon?.Left}: {string.Join(", ", soldier.Pack.Select(item => $"{item.Kind.Name}x{item.Count}"))}");
            foreach (var unsupported in play.Story.Unsupported) Console.WriteLine($"  not supported: {unsupported}");
        }
        Console.WriteLine($"mission01 {mode}: won {won} of {Tries}, with {loads} saved games loaded on the way");
        Check.That(won > 0 || !reloads, "the first mission can be won by ordinary orders");
    }

    /// <summary>After the first mission the squad comes to the bunker, where recruits and goods wait for it and the next mission opens.</summary>
    private static void Bunker(TacticsContent content, TacticsJourney journey, TacticsPlay mission)
    {
        const string Name = "core/bunker01";
        var path = OwnedMissions.PathOf(Name);
        journey.Return(mission, OwnedMissions.PathOf(FirstMission));
        Check.That(journey.Open.Any(place => place.IsBunker && place.File.Equals(path, StringComparison.OrdinalIgnoreCase)), "the first bunker is open after the first mission");
        var before = journey.Save();
        var play = OwnedMissions.Begin(content, Name, 1, journey.Squad);
        journey.Arrive(play, path);
        for (var seconds = 0; seconds < 10; seconds++)
        {
            play.Advance(1);
            while (play.Story.Windows.Count > 0) play.CloseWindow();
            journey.Listen(play, path);
        }
        var recruits = journey.Recruits(play);
        var quartermaster = play.Soldiers.Single(soldier => soldier.Sheet.Duty == TacticsDuty.Quartermaster);
        Console.WriteLine($"  bunker01: squad of {play.Squad.Count(soldier => soldier.IsHere)}, {recruits.Count} recruits, {quartermaster.Pack.Count} kinds of goods, open {string.Join(" ", journey.Open.Select(place => place.Name))}, end {play.Story.End ?? "none"}; not supported: {string.Join(", ", play.Story.Unsupported)}");
        Check.That(recruits.Count > 0 && quartermaster.Pack.Count > 0 && journey.Open.Count > 1, "the bunker has recruits, goods and a way on");
        Trade(journey, play, quartermaster);
        while (journey.HasRoom(play)) journey.Enlist(journey.Recruits(play)[0]);
        SaveGame(content, journey, before, play, Name);
        var second = Travel(content, journey, play, path);
        Check.That(second.Squad.Count(soldier => soldier.IsHere) >= TacticsJourney.MostInSquad, "the whole squad arrives at the second mission");
    }

    /// <summary>Leaves the bunker and goes to the mission that is open.</summary>
    private static TacticsPlay Travel(TacticsContent content, TacticsJourney journey, TacticsPlay bunker, string path)
    {
        bunker.Command.Choose(bunker.Command.Members);
        new Tactician(bunker).Leave(bunker.Squad.First(soldier => soldier.IsHere).Spot);
        Check.That(bunker.Story.End == "World Map", $"one can leave the bunker, not {bunker.Story.End ?? "stay in it"}");
        journey.Return(bunker, path);
        Check.That(journey.Squad.Count == TacticsJourney.MostInSquad, "whoever was taken on comes along");
        Console.WriteLine($"  levels {string.Join(" ", journey.Squad.Select(member => $"{member.Sheet.Level} ({member.Sheet.Learned})"))}");
        var next = journey.Open.First(place => !place.IsBunker);
        journey.MoveTo(next.Place!.Value);
        var play = OwnedMissions.Begin(content, "core/" + Path.GetFileNameWithoutExtension(next.File), 1, journey.Squad);
        journey.Arrive(play, next.File);
        Console.WriteLine($"  on to {next.Name}: squad of {play.Squad.Count(soldier => soldier.IsHere)} among {play.Soldiers.Count} people");
        return play;
    }

    /// <summary>The second mission, from the game saved in the bunker before it: an Elder of the Brotherhood has to be found and sent home.</summary>
    internal static void Second(TacticsContent content)
    {
        const string Bunker = "core/bunker01", Mission = "core/mission02";
        var save = TacticsGameSave.Read(SavedInBunker, content);
        var journey = new TacticsJourney(content.Campaign, new(content));
        journey.Restore(save.Journey);
        var bunker = OwnedMissions.Begin(content, Bunker, 1, save.Mission!.Squad);
        bunker.Restore(save.Mission);
        var first = Travel(content, journey, bunker, OwnedMissions.PathOf(Bunker));
        var squad = journey.Squad.ToArray();
        var start = first.Squad.First(soldier => soldier.IsHere).Spot;
        var tactician = new Tactician(first, () => OwnedMissions.Begin(content, Mission, 1, squad));
        TacticsSoldier Elder() => tactician.Play.Tagged("Charon").Single();
        tactician.TalkTo("Cypher");
        tactician.Fight(tactician.Nearest, () => tactician.Nearest() is null, patience: 3000);
        Console.WriteLine($"  mission02: {tactician.Killed} killed after {tactician.Play.Seconds:0} s and {tactician.Loads} loads, the Elder is {(Elder().IsDead ? "dead" : "alive")}");
        // The first time the Elder says who they are, the second time they hear that the way is free.
        tactician.TalkTo("Charon");
        tactician.TalkTo("Charon");
        var isOpen = tactician.Fight(tactician.Nearest, () => tactician.Play.Story.ExitsOpen, patience: 600);
        var play = tactician.Play;
        Console.WriteLine($"  mission02: the Elder is {(Elder().IsAway ? "home" : $"at {Elder().Spot}")} after {play.Seconds:0} s, exits {(isOpen ? "open" : "shut")}");
        if (!isOpen) tactician.Tell();
        tactician.Leave(start);
        journey.Return(play, OwnedMissions.PathOf(Mission));
        Tell(Mission, 1, play, tactician);
        Console.WriteLine($"  done {string.Join(" ", journey.Done.Select(place => place.Name))}, open {string.Join(" ", journey.Open.Select(place => place.Name))}; goods on their way {string.Join(" ", journey.Save().Coming)}; not supported: {string.Join(", ", play.Story.Unsupported)}");
        Check.That(play.Story.End == "World Map", "the second mission can be won by ordinary orders");
        Check.That(journey.Done.Any(place => place.File.Equals(OwnedMissions.PathOf(Mission), StringComparison.OrdinalIgnoreCase)), "the second mission is done once it is won");
    }

    private static void Tell(string name, ulong chance, TacticsPlay play, Tactician tactician)
    {
        var happened = tactician.Seen.GroupBy(happened => happened is TacticsRefused refused ? refused.Why.ToString() : happened.GetType().Name[7..]).Select(kind => $"{kind.Key} {kind.Count()}");
        Console.WriteLine($"  {name} {chance}: {play.Story.End ?? "no end"} after {play.Seconds:0} s and {tactician.Loads} loads, {play.Squad.Count(soldier => soldier.IsHere)} of {play.Squad.Count()} alive, {play.Story.Experience} experience; {string.Join(" ", tactician.Read)}; {string.Join(" | ", happened)}");
        foreach (var death in tactician.Deaths) Console.WriteLine($"     {death}");
    }

    private static void Trade(TacticsJourney journey, TacticsPlay play, TacticsSoldier quartermaster)
    {
        var buyer = play.Squad.Where(soldier => soldier.IsHere).MaxBy(soldier => soldier.Pack.Count)!;
        var trade = journey.Trade(play, buyer, quartermaster);
        foreach (var gear in buyer.Pack.ToArray()) Lay(new TacticsPackShelf(play, buyer), trade.GivenShelf, gear);
        foreach (var gear in quartermaster.Pack.OrderByDescending(gear => gear.Kind.Value).ToArray())
        {
            Lay(new TacticsPackShelf(play, quartermaster), trade.WantedShelf, gear);
            if (trade.Price <= trade.Worth) break;
            Lay(trade.WantedShelf, new TacticsPackShelf(play, quartermaster), gear);
        }
        var (worth, price, bought) = (trade.Worth, trade.Price, trade.Wanted.ToArray());
        Check.That(worth >= price && trade.Offer() && bought.All(buyer.Pack.Contains), "the quartermaster takes what is worth enough");
        Console.WriteLine($"  gave what is worth {worth} for {string.Join(", ", bought.Select(gear => gear.Kind.Name))} at {price}");
    }

    private static void Lay(TacticsShelf from, TacticsShelf on, TacticsGear gear)
    {
        from.Remove(gear);
        on.Put(gear);
    }

    /// <summary>A game saved in the bunker comes back the same.</summary>
    private static void SaveGame(TacticsContent content, TacticsJourney journey, TacticsSavedJourney before, TacticsPlay play, string name)
    {
        var file = SavedInBunker;
        var path = OwnedMissions.PathOf(name);
        new TacticsGameSave(TacticsGameSave.CurrentVersion, before, journey.Save(), play.Save(path, before.Squad)).Write(file);
        var save = TacticsGameSave.Read(file);
        var again = new TacticsJourney(content.Campaign, new(content));
        again.Restore(save.Journey);
        var there = OwnedMissions.Begin(content, name, 1, save.Mission!.Squad);
        there.Restore(save.Mission);
        var copy = file + ".again";
        new TacticsGameSave(TacticsGameSave.CurrentVersion, save.Before, again.Save(), there.Save(path, save.Mission.Squad)).Write(copy);
        Check.That(File.ReadAllBytes(file).AsSpan().SequenceEqual(File.ReadAllBytes(copy)), "a game saved in the bunker comes back the same");
        File.Delete(copy);
    }

    /// <summary>A mission that is saved in the middle and loaded again goes on exactly like the one that was never left.</summary>
    internal static void SaveAndLoad(TacticsContent content)
    {
        foreach (var mode in Enum.GetValues<TacticsFightMode>()) SaveAndLoad(content, mode);
    }

    private static void SaveAndLoad(TacticsContent content, TacticsFightMode mode)
    {
        TacticsTraveller[] squad = [new TacticsOutfitter(content).Recruit(Companion)];
        var play = OwnedMissions.Begin(content, FirstMission, 5, squad);
        play.Turns.Choose(mode);
        var tactician = new Tactician(play);
        tactician.Fight(tactician.Nearest, () => play.Seconds > 45 && (mode == TacticsFightMode.Continuous || play.Turns is { IsOn: true, IsPlayers: false }), patience: 200);
        var file = play.Save(FirstMission, squad).Write();
        var again = OwnedMissions.Begin(content, FirstMission, 1, squad);
        again.Restore(TacticsSave.Read(file));
        Check.That(again.Save(FirstMission, squad).Write().AsSpan().SequenceEqual(file), "a loaded mission saves the same again");
        foreach (var one in new[] { play, again }) one.Advance(30);
        var (here, there) = (play.Save(FirstMission, squad).Write(), again.Save(FirstMission, squad).Write());
        var same = here.AsSpan().CommonPrefixLength(there);
        Check.That(same == here.Length && same == there.Length, $"a loaded mission goes on like the one it was saved from: {Around(here, same)} is not {Around(there, same)}");
        Console.WriteLine($"mission01 {mode} saved after {TacticsSave.Read(file).Seconds:0} s in {file.Length / 1024} KB, and goes on the same after loading");
    }

    private static string Around(byte[] file, int place) => System.Text.Encoding.UTF8.GetString(file.AsSpan(Math.Max(0, place - 150)..Math.Min(file.Length, place + 50)));

    internal static void Training(TacticsContent content, string[] names)
    {
        foreach (var name in names)
        {
            var won = 0;
            for (var chance = 1ul; chance <= Tries; chance++)
            {
                var play = OwnedMissions.Begin(content, "tutorials/" + name, chance);
                var tactician = new Tactician(play);
                tactician.Fight(tactician.Nearest, () => play.Story.End is not null, patience: 600);
                if (play.Story.End == "World Map") won++;
                Tell(name, chance, play, tactician);
            }
            Console.WriteLine($"{name}: won {won} of {Tries}");
            Check.That(won > 0, $"{name} can be won by ordinary orders");
        }
    }
}
