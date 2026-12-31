using System.Collections.Concurrent;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>
/// Walks a whole installation from the start of a campaign: every hex a player can get to on foot, through doors, exits,
/// stairs, ladders, lifts, trap hexes and the world map. Names the people and containers no such walk comes near,
/// and from how far those can be seen.
/// </summary>
internal static class ClassicReach
{
    private readonly record struct Arrival(string Map, int Floor, int Tile, string From);
    private static readonly ConcurrentDictionary<(string Map, int Floor), HashSet<int>> Reached = [];
    private static readonly ConcurrentDictionary<string, string> Way = [];
    private static readonly ConcurrentDictionary<string, bool> Stops = [];
    private const int Earshot = 8;

    internal static int Run(string install, string campaign, string contractPath, string[] told)
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes(contractPath));
        var contract = ClassicRetailRandomContract.Parse(document.RootElement);
        ClassicCombatContracts? rules = null;
        if (campaign == "fallout-2")
            using (var skill = JsonDocument.Parse(File.ReadAllBytes("runtime/config/classic-skill-fo2-1.02-v1.json")))
                rules = new(ClassicSkillContract.Parse(skill.RootElement));
        IFalloutClassicOwnedSource Open() => campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        var next = new ConcurrentBag<Arrival>();
        string[] maps;
        using (var source = Open()) using (var catalog = new ClassicMapCatalog(source, campaign))
        {
            maps = [.. catalog.Maps];
            var start = catalog.Load(catalog.StartingMap).Map;
            next.Add(new(catalog.StartingMap, start.EnteringElevation, start.EnteringTile, "start"));
            foreach (var stop in catalog.Destinations)
                try
                {
                    var exit = stop.Resolve(catalog);
                    next.Add(new(exit.MapPath, exit.Elevation, exit.Tile, "world map"));
                }
                catch (Exception error) when (Expected(error)) { Stops.TryAdd($"world map {stop.Area}/{stop.Name}: {error.Message}", true); }
        }
        var people = new ConcurrentDictionary<(string Map, int Serial), string>();
        for (var wave = 0; !next.IsEmpty && wave < 60; wave++)
        {
            var work = new ConcurrentQueue<IGrouping<string, Arrival>>(next.Distinct().GroupBy(row => row.Map));
            next = [];
            Task.WaitAll(Enumerable.Range(0, Math.Min(14, work.Count)).Select(_ => Task.Factory.StartNew(() =>
            {
                using var source = Open();
                using var catalog = new ClassicMapCatalog(source, campaign);
                var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
                var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId,
                    premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
                while (work.TryDequeue(out var group))
                    foreach (var row in Visit(() => ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: rules), group.Key, [.. group], people)) next.Add(row);
            }, TaskCreationOptions.LongRunning)).ToArray());
        }
        foreach (var stop in Stops.Keys.Order()) Console.WriteLine("  stop " + stop);
        var never = maps.Where(map => !Reached.Keys.Any(row => row.Map == map)).ToArray();
        Console.WriteLine($"  never entered: {string.Join(' ', never.Select(Path.GetFileNameWithoutExtension))}");
        int met = 0, missed = 0;
        foreach (var group in people.GroupBy(row => row.Key.Map).OrderBy(row => row.Key))
        {
            var away = group.Where(row => row.Value.Length != 0).Select(row => row.Value).Order().ToArray();
            met += group.Count() - away.Length;
            missed += away.Length;
            if (away.Length != 0) Console.WriteLine($"  {Path.GetFileNameWithoutExtension(group.Key)}: {string.Join(' ', away)}");
        }
        foreach (var row in Pockets.OrderBy(row => row.Key)) Console.WriteLine($"  pocket {Path.GetFileNameWithoutExtension(row.Key.Map)}/{row.Key.Floor}@{row.Key.Tile} {row.Value}");
        foreach (var name in told)
            foreach (var row in Way.Where(row => row.Key.StartsWith("maps/" + name + ".map", StringComparison.Ordinal)).OrderBy(row => row.Key)) Console.WriteLine($"  way {row.Key} from {row.Value}");
        Console.WriteLine($"OPENNV_CLASSIC_REACH campaign={campaign} maps={maps.Length} entered={maps.Length - never.Length} reachable={met} unreachable={missed} stops={Stops.Count}");
        return 0;
    }

    private static bool Expected(Exception error) => error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException or
        ArgumentException or OverflowException or KeyNotFoundException or IndexOutOfRangeException or FormatException;

    private static List<Arrival> Visit(Func<ClassicPlayerSession> begin, string map, Arrival[] arrivals, ConcurrentDictionary<(string, int), string> people)
    {
        var found = new List<Arrival>();
        ClassicPlayerSession? player = null;
        var from = arrivals[0];
        bool Ready()
        {
            if (player is { HitPoints: > 0 } && player.MapPath == map && player.Combat.Active != true && player.Doors.Conversation is null) return true;
            try
            {
                player = begin();
                if (player.MapPath != map) player.ChangeLevel(map, from.Floor, Math.Clamp(from.Tile, 0, ClassicHexGrid.Count - 1), 0);
                _ = player.TakeTravel();
                _ = player.TakeWorldMap();
                player.Doors.AbandonConversation();
                if (player.Combat.Active == true) player.Combat.EndByScript();
                return true;
            }
            catch (Exception error) when (Expected(error))
            {
                Stops.TryAdd($"{map}: {error.Message}", true);
                player = null;
                return false;
            }
        }
        if (!Ready()) return found;
        IReadOnlySet<int> Open(int floor) => new ClassicMapNavigation(player!.Level.Map, player.Level.Objects, floor,
            row => row.Prototype.ObjectType == 1 || ClassicDoorWorld.IsDoor(row) || row.Prototype.ObjectType == 2 && row.ScriptId != uint.MaxValue ? false : null).Walkable;
        bool Spread(int floor, int tile, string way)
        {
            if (!player!.Level.Map.Elevations.ContainsKey(floor) || (uint)tile >= ClassicHexGrid.Count) return false;
            var reached = Reached.GetOrAdd((map, floor), _ => []);
            var open = Open(floor);
            var fresh = false;
            var edge = new Queue<int>();
            // Arrivals can share their hex with scenery; the nearest free ground is where the player walks off.
            for (IEnumerable<int> ring = [tile]; edge.Count == 0 && ring.Count() < 60; ring = ring.SelectMany(ClassicHexGrid.Neighbors).Concat(ring).Distinct().ToArray())
                foreach (var spot in ring.Where(open.Contains)) if (reached.Add(spot))
                {
                    edge.Enqueue(spot);
                    fresh = true;
                }
                else if (!edge.Contains(spot)) edge.Enqueue(spot);
            var seen = edge.ToHashSet();
            while (edge.TryDequeue(out var spot))
                foreach (var near in ClassicHexGrid.Neighbors(spot)) if (open.Contains(near) && seen.Add(near))
                {
                    fresh |= reached.Add(near);
                    edge.Enqueue(near);
                }
            if (fresh) Way.TryAdd($"{map}/{floor}@{tile}", way);
            return fresh;
        }
        var again = true;
        var used = new HashSet<string>();
        IEnumerable<ClassicIntProgram> Minds(int floor, HashSet<int> reached)
        {
            foreach (var row in player!.Level.Objects.TopLevelObjects.Where(row => row.Elevation == floor && row.Tile >= 0 && ClassicHexGrid.Neighbors(row.Tile).Append(row.Tile).Any(reached.Contains)).ToArray())
                if ((player.Actors.Program(row.Serial) ?? player.Animations.Program(row.Serial) ?? player.Doors.Program(row.Serial)) is { } program) yield return program;
            foreach (var site in player.Spatial.Current.Where(site => site.Elevation == floor && (reached.Contains(site.Tile) || ClassicHexGrid.Neighbors(site.Tile).Any(reached.Contains))).ToArray())
            {
                ClassicIntProgram? program = null;
                try
                {
                    program = player.Catalog.Script(player.Catalog.ScriptPath(site.Slot.ScriptProgramIndex)).Program;
                }
                catch (Exception error) when (Expected(error)) { }
                if (program is not null) yield return program;
            }
        }
        var any = false;
        foreach (var arrival in arrivals)
        {
            var floor = player!.Level.Map.Elevations.ContainsKey(arrival.Floor) ? arrival.Floor : player.Level.Map.Elevations.Keys.Min();
            any |= Spread(floor, arrival.Tile, arrival.From);
        }
        if (!any) return found;
        void Follow(string way)
        {
            if (player!.TakeTravel() is { } exit) Go(exit, way);
            if (player.Spatial.Elevator is { } lift)
            {
                foreach (var stop in lift.Stops) Go(stop, way);
                player.Spatial.Select(null);
            }
            _ = player.TakeWorldMap();
            _ = player.TakeBarter();
            _ = player.TakeTalk();
            player.PendingFilms.Clear();
            player.Doors.AbandonConversation();
            if (player.Combat.Active == true && player.Combat.PendingStrike is null) player.Combat.EndByScript();
            player.SettleConsequences();
        }
        void Go(ClassicMapExit exit, string way)
        {
            if (exit.MapPath == map) again |= Spread(exit.Elevation, exit.Tile, way); else found.Add(new(exit.MapPath, exit.Elevation, exit.Tile, way));
        }
        void Try(string what, int tile, int floor, Action act)
        {
            if (!used.Add(what) || !Ready()) return;
            try
            {
                player!.PrepareRelocation(new(ClassicFighter.Player, -1, tile, floor, true)).Invoke();
                _ = player.TakeTravel();
                if (player.Elevation != floor) player.ChangeLevel(map, floor, tile, 0);
                act();
                Follow($"{map} {what}");
            }
            catch (Exception error) when (Expected(error))
            {
                Stops.TryAdd($"{map} {what}: {error.Message}", true);
                player!.Doors.AbandonConversation();
                _ = player.TakeTravel();
            }
        }
        while (again)
        {
            again = false;
            foreach (var (key, reached) in Reached.Where(row => row.Key.Map == map).ToArray())
            {
                if (!Ready()) return found;
                foreach (var row in player!.Level.Objects.TopLevelObjects.Where(row => row.Elevation == key.Floor && row.Tile >= 0 && (row.Flags & 1) == 0).ToArray())
                {
                    if (Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype))
                    {
                        if (!reached.Contains(row.Tile) || (player.Progress.ExitGrids.GetValueOrDefault($"{map}:{key.Floor}") ?? [.. row.InstanceValues]) is not [var to, var tile, var floor, _] || to is ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex || !used.Add($"exit {to}/{floor}@{tile}")) continue;
                        try { Go(new(player.Catalog.ResolveMap(to), floor, tile, 0), $"{map} exit"); }
                        catch (Exception error) when (Expected(error)) { Stops.TryAdd($"{map} exit {to}: {error.Message}", true); }
                        continue;
                    }
                    if (row.Prototype.ObjectType != 2 || ClassicDoorWorld.IsDoor(row)) continue;
                    var beside = ClassicHexGrid.Neighbors(row.Tile).Append(row.Tile).Where(reached.Contains).ToArray();
                    if (beside.Length != 0) Try($"use {row.Serial}@{row.Tile}", beside[0], key.Floor, () =>
                    {
                        if (player.Animations.Interactive(row.Serial)) player.Animations.Interact(row.Serial);
                    });
                }
                if (!Ready()) return found;
                foreach (var stop in player.Catalog.Elevators.Stops.Where(stop => stop.Map == map && stop.Elevation == key.Floor && ClassicHexGrid.Neighbors(stop.Tile).Append(stop.Tile).Any(reached.Contains)).ToArray())
                    if (used.Add($"lift {stop.Type}"))
                        foreach (var other in player.Catalog.Elevators.Line(stop.Type)) Go(new(other.Map, other.Elevation, other.Arrival, 0), $"{map} lift {stop.Type}");
                // Whatever condition a script puts on it, a passage written into it exists.
                foreach (var mind in Minds(key.Floor, reached))
                    if (used.Add("script " + mind.Identity))
                        foreach (var (to, name, floor, tile) in Moves(mind))
                            if (to is null && name is null) again |= Spread(floor, tile, $"{map} {mind.Identity}");
                            else
                                try
                                {
                                    var path = name is null ? player.Catalog.ResolveMap(to!.Value) : player.Catalog.Maps.First(row => Path.GetFileNameWithoutExtension(row).Equals(Path.GetFileNameWithoutExtension(name.Trim()), StringComparison.OrdinalIgnoreCase));
                                    var level = player.Catalog.Load(path).Map;
                                    Go(new(path, level.EnteringElevation, level.EnteringTile, 0), $"{map} {mind.Identity}");
                                }
                                catch (Exception error) when (Expected(error))
                                {
                                    Stops.TryAdd($"{map} {mind.Identity} leads to {to}{name}: {error.Message}", true);
                                }
                foreach (var site in player.Spatial.Current.Where(site => site.Elevation == key.Floor).ToArray())
                    if (reached.Contains(site.Tile)) Try($"step {site.Slot.ScriptId:x}@{site.Tile}", site.Tile, key.Floor, () => player.Spatial.Step());
                // What was moved or removed may have opened more ground.
                if (Ready() && reached.Count != 0) again |= Spread(key.Floor, reached.First(), $"{map} opened");
            }
        }
        if (!Ready()) return found;
        foreach (var row in player!.Level.Objects.TopLevelObjects.Where(row => row.Tile >= 0 && (row.Flags & 1) == 0 && (row.Prototype.ObjectType == 1 && row.ScriptId != uint.MaxValue || row.Prototype is { ObjectType: 0, Subtype: 1 })))
        {
            var near = Reached.TryGetValue((map, row.Elevation), out var reached) && player.ActorMotion.Beside(row).Append(player.ActorMotion.CurrentTile(row)).Any(reached.Contains);
            var at = player.ActorMotion.CurrentTile(row);
            // Somebody behind bars or a counter can still be seen and spoken to from where the player gets to.
            var across = near || reached is null ? 0 : reached.Select(tile => (Tile: tile, Away: ClassicHexGrid.Distance(tile, at))).Where(spot => spot.Away <= Earshot && !player.Combat.Sheltered(spot.Tile, at, row.Elevation))
                .Select(spot => spot.Away).DefaultIfEmpty(0).Min();
            var name = player.Actors.Program(row.Serial)?.Identity is { } mind ? Path.GetFileNameWithoutExtension(mind) : row.Prototype.ObjectType == 1 ? "actor" : "box";
            people[(map, row.Serial)] = near ? "" : $"{name}:{row.Serial}@{row.Elevation}/{row.Tile}" + (across > 0 ? $"(seen from {across})" : "");
        }
        // Each piece of ground nobody gets to, with what stands between it and the ground they do get to.
        foreach (var floor in player.Level.Map.Elevations.Keys)
        {
            var open = Open(floor);
            var reached = Reached.GetValueOrDefault((map, floor)) ?? [];
            var left = open.Where(tile => !reached.Contains(tile)).ToHashSet();
            var things = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == floor && row.Tile >= 0 && (row.Flags & 1) == 0).ToArray();
            foreach (var key in Pockets.Keys.Where(key => key.Map == map && key.Floor == floor).ToArray()) Pockets.TryRemove(key, out _);
            while (left.Count != 0)
            {
                var pocket = new HashSet<int>();
                var edge = new Queue<int>([left.First()]);
                left.Remove(edge.Peek());
                while (edge.TryDequeue(out var spot))
                {
                    pocket.Add(spot);
                    foreach (var near in ClassicHexGrid.Neighbors(spot)) if (left.Remove(near)) edge.Enqueue(near);
                }
                var rim = pocket.SelectMany(ClassicHexGrid.Neighbors).Where(tile => !pocket.Contains(tile)).ToHashSet();
                var inside = things.Where(row => pocket.Contains(row.Tile) || rim.Contains(row.Tile) && row.Prototype.ObjectType == 0).ToArray();
                var minds = inside.Where(row => row.Prototype.ObjectType == 1).Select(row => player.Actors.Program(row.Serial)?.Identity is { } mind ? Path.GetFileNameWithoutExtension(mind) : "?").GroupBy(row => row).Select(row => row.Count() > 1 ? $"{row.Key}x{row.Count()}" : row.Key).ToArray();
                var boxes = inside.Count(row => row.Prototype is { ObjectType: 0, Subtype: 1 });
                if (minds.Length == 0 && boxes == 0) continue;
                var gate = rim.Where(tile => ClassicHexGrid.Neighbors(tile).Any(reached.Contains)).ToHashSet();
                var bare = gate.Count(tile => things.All(row => row.Tile != tile));
                var between = things.Where(row => gate.Contains(row.Tile) && row.Prototype.ObjectType is 2 or 3).GroupBy(row => (row.Pid, player.Animations.Program(row.Serial)?.Identity)).OrderByDescending(row => row.Key.Identity is not null)
                    .Take(5).Select(row => $"{row.Key.Pid:x}{(row.Key.Identity is { } mind ? ":" + Path.GetFileNameWithoutExtension(mind) : "")}@{row.First().Tile}");
                Pockets[(map, floor, pocket.Min())] = $"hexes={pocket.Count} people=[{string.Join(' ', minds)}] boxes={boxes} void={bare} between=[{string.Join(' ', between)}]";
            }
        }
        return found;
    }
    private static readonly ConcurrentDictionary<(string Map, int Floor, int Tile), string> Pockets = [];

    // The maps and hexes a program names outright when it moves the player.
    private static IEnumerable<(int? Map, string? Name, int Floor, int Tile)> Moves(ClassicIntProgram program)
    {
        foreach (var procedure in program.ProcedureOrder)
        {
            var steps = procedure.Instructions.ToArray();
            for (var at = 0; at < steps.Length; at++)
            {
                int? Back(int by) => at >= by ? steps[at - by].Operand : null;
                if (steps[at].Opcode == 0x80e4 && Back(2) is { } map && map is >= 0 and < 400) yield return (map, null, 0, 0);
                if (steps[at].Opcode == 0x80e4 && at >= 2 && steps[at - 2] is { Opcode: 0x9001, Operand: { } word } && program.StringReferences.TryGetValue(word, out var named)) yield return (null, named, 0, 0);
                if (steps[at].Opcode is 0x80b6 or 0x80ff && at >= 3 && steps[at - 3].Opcode == 0x80bf && Back(2) is { } tile && Back(1) is >= 0 and <= 2 and { } floor && tile is > 0 and < ClassicHexGrid.Count) yield return (null, null, floor, tile);
            }
        }
    }
}
