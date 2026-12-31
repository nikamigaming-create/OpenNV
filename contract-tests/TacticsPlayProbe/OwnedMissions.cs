using OpenNV.Runtime.Campaigns.Tactics;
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
        var content = new TacticsContent(install);
        FixtureTests.Owned(content);
        foreach (var name in Names) Survey(Begin(content, name), name);
        FirstTutorial.Play(Begin(content, "tutorials/tut1"));
        Fights.Training(content, ["tut2a", "tut2b", "tut2c"]);
        Fights.SaveAndLoad(content);
        Fights.First(content);
    }

    /// <summary>For whoever works on one of them: "list" with a mission, or "fight" with training missions.</summary>
    internal static void One(string folder, string what, string[] names)
    {
        using var install = new TacticsInstall(folder);
        var content = new TacticsContent(install);
        if (what == "list") List(content, names[0], names.ElementAtOrDefault(1));
        else if (what == "fixtures") FixtureTests.Owned(content);
        else if (what == "standing") Standing(content, names);
        else if (what == "survey") Survey(Begin(content, names[0]), names[0]);
        else if (what == "save") Fights.SaveAndLoad(content);
        else if (what == "first") Fights.First(content, names.Length > 0 ? Enum.Parse<TacticsFightMode>(names[0]) : default, reloads: !names.Contains("without"));
        else if (what == "second") Fights.Second(content);
        else if (what == "places") Places(content, names[0]);
        else if (what == "odds") Odds.Tell(Begin(content, names[0]));
        else Fights.Training(content, names);
    }

    private static void Standing(TacticsContent content, string[] names)
    {
        var total = 0;
        var blocked = 0;
        var sizes = new Dictionary<(string? Race, int? Height, bool Asleep), int>();
        var maps = names.Length != 0 ? names.AsEnumerable() : content.Install.Files(".mis")
            .Where(file => file.StartsWith("campaigns/missions/", StringComparison.OrdinalIgnoreCase))
            .Select(file => file["campaigns/missions/".Length..^4]).Order(StringComparer.OrdinalIgnoreCase);
        foreach (var name in maps)
        {
            var mission = content.Mission(PathOf(name));
            var map = mission.File.Map;
            foreach (var fixture in mission.Fixtures.Where(f => f.Part is TacticsWaypoint))
                if (fixture.Part is TacticsWaypoint { Next: { } written } point && written.Contains('.'))
                    Console.WriteLine($"{name} waypoint {fixture.Placed.Tag} {point.Number} -> {written}");
            var board = new TacticsBoard(map, TacticsGate.All(content.Install, mission.File.Entities));
            var muster = new TacticsMuster(mission, board, content.Item(TacticsMuster.PlainPunch), new TacticsGround(map).UnderSky);
            var play = muster.Begin(1);
            foreach (var soldier in play.Soldiers.Where(person => person.IsHere))
            {
                var actor = mission.Actors.Single(actor => actor.Placed.Slot == soldier.Slot);
                if (actor.Placed.Stand is not { } stand) continue;
                total++;
                var key = (actor.Race, actor.State.StandHeight, soldier.Sleeps);
                sizes[key] = sizes.GetValueOrDefault(key) + 1;
                var at = TacticsSpot.OfMetres((stand.Place.X, stand.Place.Y, stand.Place.Z));
                if (board.TryLand(at, soldier.Bearing.Height, out var ground)) continue;
                blocked++;
                Console.WriteLine($"{actor.Race} stance={soldier.Stance} asleep={soldier.Sleeps} start={actor.State.StartHeight} height={actor.State.StandHeight} posture={actor.State.Posture} animation={actor.Placed.Sequence}");
                Console.WriteLine($"{name} {soldier.Slot} {soldier.Sheet.Name} source={at.X:0.00},{at.Y:0.00},{at.Z:0.00} below={ground.Y} high={soldier.Bearing.Height} sprite={actor.Placed.Sprite}");
                foreach (var tile in map.Placements.Where(tile => !tile.Traits.HasFlag(TacticsTraits.Ethereal)
                    && tile.From.X < ground.X + 1 && tile.To.X > ground.X - 1 && tile.From.Z < ground.Z + 1 && tile.To.Z > ground.Z - 1
                    && tile.To.Y >= at.Y - 4 && tile.From.Y < at.Y + soldier.Bearing.Height))
                    Console.WriteLine($"  {map.Names[tile.Tile]} {tile.Traits} horizontal={tile.From.X - ground.X},{tile.From.Z - ground.Z}..{tile.To.X - ground.X},{tile.To.Z - ground.Z} vertical={tile.From.Y}..{tile.To.Y}");
            }
        }
        foreach (var pair in sizes.OrderByDescending(pair => pair.Value)) Console.WriteLine($"size {pair.Key} count={pair.Value}");
        Console.WriteLine($"standing people={total} blocked={blocked}");
    }

    /// <summary>Writes down who and what a mission holds, for whoever wants to play it by hand.</summary>
    /// <param name="from">The number of somebody whose ways to all others are wanted.</param>
    private static void List(TacticsContent content, string name, string? from)
    {
        var play = Begin(content, name);
        foreach (var soldier in play.Soldiers.OrderBy(soldier => soldier.Sheet.Player))
            Console.WriteLine($"{soldier.Slot} player {soldier.Sheet.Player} {soldier.Sheet.Name} [{soldier.Sheet.Tag}] {soldier.Spot} {soldier.HitPoints} hit points, {soldier.Sheet.Nature}, enemy {play.Feelings.Hates(TacticsPlay.Human, soldier.Sheet.Player)}/{play.Feelings.Hates(soldier.Sheet.Player, TacticsPlay.Human)}: {Things(soldier.Carried)}");
        foreach (var store in play.Stores) Console.WriteLine($"{store.Slot} [{store.Tag}] {store.Spot} locked {store.IsLocked}: {Things(store.Items)}");
        foreach (var ladder in play.Board.Ladders)
            Console.WriteLine($"ladder {ladder}");
        foreach (var gate in play.Board.Gates) Console.WriteLine($"door {gate.Slot} [{gate.Tag}] locked {gate.IsLocked} {gate.Difficulty} {gate.Box.From} {gate.Box.To}");
        if (from is not null && play.Soldier(int.Parse(from)) is { } walker)
            foreach (var other in play.Soldiers)
            {
                var way = play.Ways.Find(walker.Foothold, other.Spot, 8, new(TacticsBearing.Of(TacticsStance.Stand).Height, _ => true, new([])));
                Console.WriteLine($"way to {other.Slot} [{other.Sheet.Tag}] at {other.Spot}: {way?.Count.ToString() ?? "none"}");
            }
        if (play.Squad.FirstOrDefault(soldier => soldier.IsHere) is not { } hero) return;
        foreach (var part in play.Board.Exits.GroupBy(exit => ((int)exit.X / 20, (int)exit.Z / 20)))
        {
            var reached = part.Count(exit => play.Ways.Find(hero.Foothold, exit, 0, new(hero.Bearing.Height, _ => true, new([]))) is not null);
            Console.WriteLine($"exits around {part.First()}: {part.Count()}, of which {reached} can be reached from {hero.Spot}");
        }
    }

    private static void Places(TacticsContent content, string name)
    {
        var mission = content.Mission(PathOf(name));
        foreach (var start in mission.Fixtures.Where(fixture => fixture.Part is TacticsStart)) Console.WriteLine($"{start.Placed.Slot} {start.Placed.Name} player {start.Placed.Player} {start.Part} {start.Placed.Stand?.Place} ahead {start.Placed.Stand?.Ahead}");
        foreach (var player in mission.File.Players) Console.WriteLine($"player {player}");
        foreach (var team in mission.File.Teams) Console.WriteLine($"team {team}");
        for (var one = 0; one < mission.File.Players.Count; one++) Console.WriteLine(string.Join(" ", Enumerable.Range(0, mission.File.Players.Count).Select(other => mission.File.Alliances[mission.File.Players[one].Team, mission.File.Players[other].Team])));
        Console.WriteLine($"light {mission.File.Map.Shine}, under the sky {new TacticsGround(mission.File.Map).UnderSky}, {mission.Actors.Count(actor => actor.Mind?.TakesCover == true)} of {mission.Actors.Count} take cover");
        foreach (var rule in mission.Rules) Console.WriteLine($"rule {rule.Name}: {string.Join("; ", rule.Actions)}");
        foreach (var member in content.Campaign.File.Forces.SelectMany(force => force.Members).Select(member => member.Entity).Distinct(StringComparer.OrdinalIgnoreCase))
        {
            if (!content.Install.Has(member)) Console.WriteLine($"missing {member}");
            else if (member.Contains("/actors/", StringComparison.OrdinalIgnoreCase) && content.Actor(member) is { } actor) Console.WriteLine($"{Path.GetFileName(member)} {actor.Race} level {actor.Level} learned {actor.Abilities["experience"]} {actor.Mind?.Nature} {actor.Mind?.Tactic} always friend {actor.Role.AlwaysFriend} dead {actor.State.Dead} reward {actor.Reward} hit points {actor.Abilities["maxHitPoints"]} EN {actor.Abilities["endurance"]} smallGuns {actor.Abilities["smallGuns"]} cover {actor.Mind?.TakesCover} holds {actor.Hands.First?.Placed.Name} {actor.Things.Count} things");
        }
    }

    private static string Things(IEnumerable<TacticsGear> things) => string.Join(", ", things.Select(item => $"{item.Kind.Name}[{item.Kind.Tag}]x{item.Count}"));

    /// <param name="squad">Those who come along.</param>
    internal static TacticsPlay Begin(TacticsContent content, string name, ulong chance = 1, params IReadOnlyList<TacticsTraveller> squad)
    {
        var mission = content.Mission(PathOf(name));
        var muster = new TacticsMuster(mission, new(mission.File.Map, TacticsGate.All(content.Install, mission.File.Entities)), content.Item(TacticsMuster.PlainPunch), new TacticsGround(mission.File.Map).UnderSky);
        var play = muster.Begin(chance, squad);
        foreach (var missing in muster.Missing) Console.WriteLine($"  {name}: {missing}");
        return play;
    }

    internal static string PathOf(string name) => $"campaigns/missions/{name}.mis";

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
        foreach (var stance in Enum.GetValues<TacticsStance>())
            foreach (var opens in new[] { false, true })
                foreach (var isCrowded in new[] { false, true })
                {
                    var way = new TacticsWalkerNeeds(TacticsBearing.Of(stance).Height, gate => opens || !gate.IsLocked, new(play.Soldiers.Where(other => isCrowded && other.IsHere && other.Sheet.Player != TacticsPlay.Human)));
                    var lost = play.Soldiers.Where(other => play.Ways.Find(hero.Foothold, other.Spot, 8, way) is null).ToArray();
                    Console.WriteLine($"  {stance}, locked doors {(opens ? "open" : "shut")}, others {(isCrowded ? "in the way" : "away")}: no way to {lost.Length}: {string.Join(", ", lost.Select(other => $"{other.Slot}"))}");
                }
        play.Advance(60);
        while (play.Story.Windows.Count > 0) play.CloseWindow();
        play.Advance(60);
        Console.WriteLine($"  after two minutes: {play.Soldiers.Count(soldier => soldier.IsDead)} dead, end {play.Story.End ?? "none"}; {string.Join(" | ", play.TakeHappenings().GroupBy(happened => happened.GetType().Name).Select(kind => $"{kind.Key} {kind.Count()}"))}");
        foreach (var unsupported in play.Story.Unsupported) Console.WriteLine($"  not supported: {unsupported}");
    }
}
