using System.Globalization;
using System.Collections.Concurrent;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>
/// Plays whole campaigns from a new game with real conditions only and watches every quest variable. A quest is
/// proven when one unbroken run of the engine's own events carried it to its finished value. The player is moved
/// between places instead of walking there, takes what lies open, and is granted the kills a fight would win.
/// A quest this does not finish is unproven, not proven broken.
/// </summary>
internal static class ClassicQuestRun
{
    private sealed record Proof(string Where, int Value, int Events, string Style);

    private static readonly ConcurrentDictionary<int, ConcurrentDictionary<int, Proof>> Reached = [];
    private static readonly ConcurrentDictionary<string, int> Stops = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<string, int> Answers = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<object, int> Pursued = [];
    private static int _worlds, _events, _visits, _bought;
    private static readonly ConcurrentDictionary<string, (long Ticks, int Count)> Times = new(StringComparer.Ordinal);
    private static void Timed(string kind, Action action)
    {
        var start = System.Diagnostics.Stopwatch.GetTimestamp();
        try { action(); }
        finally
        {
            var spent = System.Diagnostics.Stopwatch.GetTimestamp() - start;
            Times.AddOrUpdate(kind, (spent, 1), (_, row) => (row.Ticks + spent, row.Count + 1));
        }
    }

    internal static int Run(string install, string campaign, string contractPath, double seconds, string[] options)
    {
        var memory = options.FirstOrDefault(row => row.StartsWith("state=", StringComparison.Ordinal))?[6..];
        if (memory is not null && File.Exists(memory))
            foreach (var line in File.ReadLines(memory))
                if (line.Split('\t') is [var variable, var value, var where, var events, var style])
                    Reached.GetOrAdd(int.Parse(variable), _ => []).TryAdd(int.Parse(value), new(where, int.Parse(value), int.Parse(events), style));
        using var document = JsonDocument.Parse(File.ReadAllBytes(contractPath));
        var contract = ClassicRetailRandomContract.Parse(document.RootElement);
        ClassicCombatContracts? rules = null;
        if (campaign == "fallout-2")
            using (var skill = JsonDocument.Parse(File.ReadAllBytes("runtime/config/classic-skill-fo2-1.02-v1.json")))
                rules = new(ClassicSkillContract.Parse(skill.RootElement));
        ClassicQuest[] journal;
        using (var source = Open(install, campaign)) using (var catalog = new ClassicMapCatalog(source, campaign))
        {
            journal = [.. ClassicJournal.Read(catalog), new ClassicQuest("See the campaign's ending", ClassicQuestPlan.Ending, 0, 1)];
            _map = new(catalog);
        }
        if (memory is not null)
        {
            _keep = Directory.CreateDirectory(memory + ".d").FullName;
            _map.Load(Path.Combine(_keep, "ran.txt"));
            var list = Path.Combine(_keep, "kept.txt");
            var fronts = Path.Combine(_keep, "front.txt");
            if (File.Exists(fronts))
                foreach (var line in File.ReadLines(fronts))
                    if (line.Split('\t') is [var variable, var cost, var file, var events, var style])
                        Front[int.Parse(variable)] = (double.Parse(cost, CultureInfo.InvariantCulture), new(int.Parse(variable), 0, file, int.Parse(events), style));
            if (File.Exists(list))
                foreach (var line in File.ReadLines(list))
                    if (line.Split('\t') is [var variable, var value, var file, var events, var style])
                        Archive[(int.Parse(variable), int.Parse(value))] = new(int.Parse(variable), int.Parse(value), file, int.Parse(events), style);
        }
        var only = options.FirstOrDefault(row => row.StartsWith("only=", StringComparison.Ordinal))?[5..].Split(',').Select(int.Parse).ToHashSet();
        _told = options.Contains("tell");
        var related = journal.Select(quest => quest.Variable).Distinct().ToDictionary(variable => variable, _map.Related);
        var tries = new ConcurrentDictionary<ClassicQuest, int>();
        var workers = options.FirstOrDefault(row => row.StartsWith("workers=", StringComparison.Ordinal)) is { } asked ? int.Parse(asked[8..]) : Math.Clamp(Environment.ProcessorCount / 3, 1, 9);
        // way=<variable>:<value>,...: the order somebody with a walkthrough would go in. Every step is played on from the one before it.
        // <variable>:<value>+<variable>&<flag> also wants that flag set, for what a later step will ask about; +<program>.<local>^<flag> wants it clear in that person's memory, who will still have to talk.
        var steps = options.FirstOrDefault(row => row.StartsWith("way=", StringComparison.Ordinal))?[4..].Split(',').Select(row => row.Split('+')).ToArray();
        var besides = steps?.Select(row => row.Skip(1).ToArray()).ToArray();
        var way = steps?.Select(row => row[0].Split(':')).Select(row => (Variable: int.Parse(row[0]), Value: int.Parse(row[1]))).ToArray();
        var told = new ConcurrentDictionary<int, bool>();
        var walked = way?.Select(_ => new ConcurrentBag<Kept>()).ToArray();
        // Steps an earlier run already stood on are not walked again.
        if (way is not null) for (var step = 0; step < way.Length; step++) if (Archive.TryGetValue(way[step], out var stood)) walked![step].Add(stood);
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var seed = Environment.TickCount;
        Task.WaitAll(Enumerable.Range(0, workers).Select(worker => Task.Factory.StartNew(() =>
        {
            using var source = Open(install, campaign);
            using var catalog = new ClassicMapCatalog(source, campaign);
            var premades = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out _));
            var random = new Random(seed + worker);
            ClassicIntExplorer.Current = _map.Watch();
            for (var round = worker; clock.Elapsed.TotalSeconds < seconds; round++)
            {
                var premade = premades[round % premades.Count];
                // Half the campaigns are played by characters anybody could make: a talker and a tinkerer.
                var made = Made[round % Made.Length];
                var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId,
                    premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
                if (made is not null) choice = new(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, null, null, null, null, made, null);
                Interlocked.Increment(ref _worlds);
                if (way is not null)
                {
                    if (_keep is null) throw new ArgumentException("way= needs state=<file>.");
                    var step = Array.FindLastIndex(walked!, row => !row.IsEmpty) + 1;
                    if (step == way.Length) return;
                    if (step > 0 && random.Next(6) == 0)
                    {
                        var earlier = random.Next(step + 1);
                        if (earlier == 0 || !walked![earlier - 1].IsEmpty) step = earlier;
                    }
                    var begun = step == 0 ? null : walked![step - 1].ToArray() is var held ? held[random.Next(held.Length)] : null;
                    var (variable, value) = way[step];
                    var toward = journal.FirstOrDefault(quest => quest.Variable == variable && quest.Done == value) ?? new ClassicQuest($"step {step + 1}", variable, 0, value);
                    var session = begun is null ? ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: rules) : ClassicPlayerSession.Restore(catalog, Path.Combine(_keep, begun.File), contract, combatContracts: rules);
                    var walk = new World(session, random, begun?.Style ?? made?.Name ?? premade.Id, journal, toward, begun?.Events ?? 0, file => ClassicPlayerSession.Restore(catalog, Path.Combine(_keep, file), contract, combatContracts: rules)) { Enough = row => row.Holds(variable, value) && besides![step].All(row.Has), Calm = random.Next(4) != 0 };
                    if (_told) Console.WriteLine($"  walk step {step + 1} of {way.Length}: {variable}={value}");
                    if (begun is not null && !walk.Holds(way[step - 1].Variable, begun.Value))
                    {
                        walked![step - 1] = [.. walked[step - 1].Where(row => row != begun)];
                        continue;
                    }
                    // A dead end is told once and not walked into again.
                    if (walk.Hopeless())
                    {
                        if (told.TryAdd(step, true))
                        {
                            Console.WriteLine($"  no way from here to step {step + 1}: {variable}={value}");
                            walk.Tell();
                        }
                        if (step > 0) walked![step - 1] = [.. walked[step - 1].Where(row => row != begun)];
                        continue;
                    }
                    walk.Play(() => clock.Elapsed.TotalSeconds >= seconds);
                    // The step holds if it is there exactly, or if the same visit already went on along the way.
                    var stands = Enumerable.Range(step, way.Length - step).LastOrDefault(row => way[row].Variable == variable && walk.Holds(variable, way[row].Value) && besides![row].All(walk.Has), -1);
                    if (stands >= 0 && walk.Put(variable, way[stands].Value) is { } reached)
                    {
                        // What spoils a later step is no step.
                        var spoiled = Enumerable.Range(stands + 1, way.Length - stands - 1).Select(row => (int?)row).FirstOrDefault(row => new World(ClassicPlayerSession.Restore(catalog, Path.Combine(_keep, reached.File), contract, combatContracts: rules), random, reached.Style, journal,
                            new ClassicQuest("", way[row!.Value].Variable, 0, way[row.Value].Value), 0, _ => throw new NotSupportedException()).Hopeless());
                        Console.WriteLine($"  {(spoiled is null ? "walked" : $"spoiled {spoiled + 1} by")} step {stands + 1} of {way.Length}: {variable}={way[stands].Value} after {reached.Events} events");
                        if (spoiled is null)
                        {
                            walked![stands].Add(reached);
                            continue;
                        }
                        if (_told && told.TryAdd(100 + stands, true)) new World(ClassicPlayerSession.Restore(catalog, Path.Combine(_keep, reached.File), contract, combatContracts: rules), random, reached.Style, journal, new ClassicQuest("", way[spoiled.Value].Variable, 0, way[spoiled.Value].Value), 0, _ => throw new NotSupportedException()).Tell();
                    }
                    // Whoever leads nowhere eight times over is left behind.
                    if (begun is not null && ++begun.Used > 8) walked![step - 1] = [.. walked[step - 1].Where(row => row != begun)];
                    continue;
                }
                // Each world pursues the unfinished quest that has had the fewest attempts.
                var target = journal.Where(quest => (only is null || only.Contains(quest.Variable)) && _map.Plan.Possible(quest.Variable, quest.Done) && Reached.GetValueOrDefault(quest.Variable)?.Keys.Any(value => value >= quest.Done) != true)
                    .OrderBy(quest => tries.GetValueOrDefault(quest)).ThenBy(_ => random.Next()).FirstOrDefault() ?? journal[random.Next(journal.Length)];
                if (only is not null && !only.Contains(target.Variable)) return;
                tries.AddOrUpdate(target, 1, (_, count) => count + 1);
                // Most worlds carry on from a kept campaign that already met something the quest's plan asks for, the least used first.
                var needs = _map.Plan.Next(target.Variable, target.Done, _ => null).Select(row => row.Goal).Where(row => row.Kind == 'g' && !row.Met(0)).Distinct().ToArray();
                Kept? from = null;
                Timed("choose", () => from = random.Next(5) == 0 ? null : Choose());
                ClassicPlayerSession Reload(string file) => ClassicPlayerSession.Restore(catalog, Path.Combine(_keep!, file), contract, combatContracts: rules);
                Kept? Choose() => random.Next(3) != 0 && Front.TryGetValue(target.Variable, out var front) && front.Kept.Used < 40 ? front.Kept : Archive.Values
                    .OrderBy(row => needs.Any(need => need.Index == row.Variable && need.Met(row.Value)) ? random.Next(200) : 100 + random.Next(400)).Take(30)
                    .OrderBy(row => row.Cost(target) + row.Used * .5).ThenBy(_ => random.Next()).FirstOrDefault();
                World? world = null;
                for (var attempt = 0; attempt < 5 && world is null && from is not null && clock.Elapsed.TotalSeconds < seconds; attempt++)
                {
                    var kept = from;
                    try
                    {
                        kept.Used++;
                        Timed("reload", () => world = new(Reload(kept.File), random, kept.Style, journal, target, kept.Events, Reload));
                        if (!world!.Hopeless()) break;
                        kept.Rule(target);
                    }
                    catch (Exception error) when (Expected(error))
                    {
                        Stops.AddOrUpdate("[reload] " + error.Message, 1, (_, count) => count + 1);
                        Archive.TryRemove((kept.Variable, kept.Value), out _);
                        if (Front.TryGetValue(target.Variable, out var broken) && broken.Kept == kept) Front.TryRemove(target.Variable, out _);
                    }
                    world = null;
                    Timed("choose", () => from = Choose());
                }
                if (world is null) from = null;
                if (_told) Console.WriteLine($"  world {target.Variable} from {(from is null ? "new" : $"{from.Variable}={from.Value} at {from.Cost(target):0.0}")}");
                world ??= new World(ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: rules), random, made?.Name ?? premade.Id, journal, target, 0, Reload);
                world
                    .Play(() => clock.Elapsed.TotalSeconds >= seconds);
            }
        }, TaskCreationOptions.LongRunning)).ToArray());
        if (_keep is not null)
        {
            _map.Save(Path.Combine(_keep, "ran.txt"));
            File.WriteAllLines(Path.Combine(_keep, "kept.txt"), Archive.Values.Select(row => $"{row.Variable}\t{row.Value}\t{row.File}\t{row.Events}\t{row.Style}"));
            File.WriteAllLines(Path.Combine(_keep, "front.txt"), Front.Select(row => string.Create(CultureInfo.InvariantCulture, $"{row.Key}\t{row.Value.Cost}\t{row.Value.Kept.File}\t{row.Value.Kept.Events}\t{row.Value.Kept.Style}")));
            var named = Archive.Values.Concat(Front.Values.Select(row => row.Kept)).Select(row => row.File).ToHashSet(StringComparer.Ordinal);
            foreach (var file in Directory.GetFiles(_keep, "*.json").Where(file => !named.Contains(Path.GetFileName(file)))) File.Delete(file);
        }
        if (memory is not null)
            File.WriteAllLines(memory, Reached.SelectMany(row => row.Value.Select(item => $"{row.Key}\t{item.Key}\t{item.Value.Where}\t{item.Value.Events}\t{item.Value.Style}")));
        var finished = 0;
        var impossible = 0;
        foreach (var quest in journal)
        {
            var values = Reached.GetValueOrDefault(quest.Variable);
            var best = values?.Values.Where(row => row.Value >= quest.Done).OrderBy(row => row.Events).FirstOrDefault();
            if (best is not null) finished++;
            if (best is null && !_map.Plan.Possible(quest.Variable, quest.Done))
            {
                impossible++;
                Console.WriteLine($"  no-script  {quest.Name} [{quest.Variable}>={quest.Done}] no order of the shipped scripts can set this: {string.Join("; ", _map.Plan.Barred(quest.Variable, quest.Done))}");
                continue;
            }
            Console.WriteLine(best is not null ? $"  finished   {quest.Name} [{quest.Variable}>={quest.Done}] {best.Where} after {best.Events} events as {best.Style}"
                : $"  unfinished {quest.Name} [{quest.Variable}>={quest.Done}] reached {(values is null ? "nothing" : string.Join(',', values.Keys.Order()))}");
            if (best is not null) continue;
            if (Front.TryGetValue(quest.Variable, out var front) && _told)
            {
                using var source = Open(install, campaign);
                using var catalog = new ClassicMapCatalog(source, campaign);
                try
                {
                    var world = new World(ClassicPlayerSession.Restore(catalog, Path.Combine(_keep!, front.Kept.File), contract, combatContracts: rules), new(1), front.Kept.Style, journal, quest, 0, _ => throw new NotSupportedException());
                    world.Tell();
                }
                catch (Exception error) when (Expected(error)) { Console.WriteLine("      nearest: " + error.Message); }
            }
            foreach (var line in _map.Blocked(quest.Variable, quest.Done).Distinct().Take(14)) Console.WriteLine("      " + line);
            foreach (var step in _map.Plan.Cheapest(quest.Variable, quest.Done, need => need.Kind == 'g' && need.Met(0) ? true : null, null, line => Console.WriteLine("        no way: " + line)).Open.Take(12)) Console.WriteLine("        " + ClassicQuestPlan.Describe(step));
        }
        foreach (var (stop, count) in Stops.OrderByDescending(row => row.Value).Take(25)) Console.WriteLine($"  stop {count,5} {stop}");
        foreach (var (kind, (ticks, count)) in Times.OrderByDescending(row => row.Value.Ticks)) Console.WriteLine($"  time {kind}: {ticks / (double)System.Diagnostics.Stopwatch.Frequency:0.0}s for {count}");
        if (_told) foreach (var row in _map.Plan.Unread) Console.WriteLine("  computed item kind " + row);
        Console.WriteLine($"OPENNV_CLASSIC_QUESTS campaign={campaign} quests={journal.Length} finished={finished} noScriptFinishes={impossible} worlds={_worlds} visits={_visits} bought={_bought} events={_events} seconds={clock.Elapsed.TotalSeconds:0}");
        return finished == journal.Length ? 0 : 2;
    }

    private static readonly ClassicCharacterProfile?[] Made =
    [
        null, new("Talker", 25, false, [4, 6, 4, 8, 9, 5, 4], [14, 15, 12], [15], new int[18]),
        null, new("Tinker", 25, true, [5, 7, 4, 5, 9, 6, 4], [7, 9, 13], [15], new int[18]),
        null, new("Charmer", 21, true, [4, 6, 5, 9, 8, 5, 3], [14, 10, 8], [10], new int[18]),
        null, new("Thief", 23, true, [4, 7, 4, 5, 8, 9, 3], [8, 9, 10], [15], new int[18]),
        null, new("Fighter", 28, false, [9, 5, 7, 4, 4, 7, 4], [3, 4, 14], [15], new int[18]),
    ];
    private static bool _told;
    private static ClassicQuestMap _map = null!;

    // Campaigns kept at the moment something first happened in them. Later runs continue from there, so one unbroken
    // chain of events grows across runs instead of starting over.
    private sealed class Kept(int variable, int value, string file, int events, string style)
    {
        internal int Variable => variable;
        internal int Value => value;
        internal string File => file;
        internal int Events => events;
        internal string Style => style;
        internal int Used;
        // How far this campaign still is from finishing a quest, by its own variables.
        private readonly ConcurrentDictionary<int, double> _costs = [];
        // This campaign's people remember something that shuts the quest for good.
        internal void Rule(ClassicQuest quest) => _costs[quest.Variable] = 1e6;
        internal double Cost(ClassicQuest quest) => _costs.GetOrAdd(quest.Variable, _ =>
        {
            var globals = _globals.Value;
            return _map.Plan.Cheapest(quest.Variable, quest.Done, need => need.Kind == 'g' ? need.Met(globals.GetValueOrDefault(need.Index)) : null).Cost;
        });
        private readonly Lazy<Dictionary<int, int>> _globals = new(() =>
        {
            using var saved = JsonDocument.Parse(System.IO.File.ReadAllBytes(Path.Combine(_keep!, file)));
            return saved.RootElement.GetProperty("Doors").GetProperty("Globals").EnumerateObject().ToDictionary(row => int.Parse(row.Name), row => row.Value.GetInt32());
        });
    }
    private static readonly ConcurrentDictionary<(int Variable, int Value), Kept> Archive = [];
    // The nearest any campaign came to each quest.
    private static readonly ConcurrentDictionary<int, (double Cost, Kept Kept)> Front = [];
    private static string? _keep;

    private sealed class World(ClassicPlayerSession player, Random random, string style, ClassicQuest[] journal, ClassicQuest target, int events, Func<string, ClassicPlayerSession> restore)
    {
        private const int Dude = ClassicFighter.Player;
        private Dictionary<int, int> _known = new(player.Doors.Globals);
        private readonly HashSet<int> _tracked = [.. journal.Select(quest => quest.Variable)];
        private readonly HashSet<string> _faults = new(StringComparer.Ordinal);
        private int _events = events;
        private readonly List<(int Variable, int Value)> _new = [];
        private Func<bool> _over = () => false;

        // What the quest needs next, worked back from its end, and how near each answer of the open program leads to it.
        private ClassicQuestPlan.Site[] _goals = [];
        private string _stepsOf = "";
        private int[]? _steps;

        private bool? Met(ClassicNeed need) => need.Kind switch
        {
            'g' => need.Met(player.Doors.Globals.GetValueOrDefault(need.Index)),
            'i' => Carries(need.Index) >= need.Amount == need.Holds,
            's' => need.Met(player.SkillOf(need.Index)),
            't' => need.Met(new ClassicFighter(player, Dude).Stat(need.Index)),
            'w' => need.Met(player.WorldRule(105, need.Index / 10000, need.Index % 10000) ?? 0),
            'd' => need.Met(ClassicHexGrid.Distance(player.Tile, need.Index)),
            'x' => player.Doors.External(need.Scope) is { } shared ? need.Met(shared) : null,
            'f' => _map.Plan.Places(need.Scope).Any(map => need.Met(player.Visited(map) ? 0 : 1)),
            'l' => Remembered(need, state => state.ScriptLocalVariables),
            'v' => Remembered(need, state => state.ProgramVariables),
            'm' => _map.Plan.Places(need.Scope).OrderBy(map => map == player.MapPath ? 0 : 1).Select(map => player.Doors.MapVariable(map, need.Index)).FirstOrDefault(value => value is not null) is { } held ? need.Met(held) : null,
            'h' => need.Met(player.Level.Map.MapIndex),
            'a' => player.Metarule(17, need.Index) is { } known ? need.Met(known) : null,
            'b' when need.Index > 0 && _map.Plan.MapName(need.Index - 1) != player.MapPath => null,
            'b' => player.Actors.Memories(need.Scope).Concat(player.Animations.Memories(need.Scope)).Concat(player.Doors.Memories(need.Scope)).Any() ? true : null,
            'n' => player.Actors.Living(need.Scope) == false && _map.Plan.Places(need.Scope).All(player.Visited) ? false : true,
            '!' => false,
            _ => null,
        };

        // What the characters or things with this program really remember. Nobody met yet remembers nothing.
        private bool? Remembered(ClassicNeed need, Func<ClassicIntProcedureState, IReadOnlyDictionary<int, int>> part)
        {
            var minds = player.Actors.Memories(need.Scope).Concat(player.Animations.Memories(need.Scope)).Concat(player.Doors.Memories(need.Scope)).ToArray();
            return minds.Length == 0 ? null : minds.Any(state => need.Met(part(state).GetValueOrDefault(need.Index)));
        }

        /// <summary>Whether the scripts still leave this campaign any way to its quest.</summary>
        internal bool Hopeless() => Cost() >= 1e6;

        // Shelves this campaign has already emptied. The player's own ledger says where each authored thing went.
        private bool Bare(int pid, string map) => player.Visited(map) && player.Inventory.Moved(map, pid) >= _map.Authored(map, pid);
        private int Carries(int pid) => player.Inventory.Carried.Where(row => row.Object.Pid == pid).Sum(row => row.Amount);
        private int Short(int pid) => Math.Max(1, _wanted.GetValueOrDefault(pid)) - Carries(pid);

        private string[] Aim()
        {
            (double Cost, List<ClassicQuestPlan.Step> Open, List<ClassicQuestPlan.Site> Way, HashSet<(string Program, string Event)> Roots) plan = (0, [], [], []);
            Timed("plan", () => plan = _map.Plan.Cheapest(target.Variable, target.Done, Met, step => Pursued.GetValueOrDefault(step) * .4, bare: Bare));
            var (_, steps, way, roots) = plan;
            _roots = roots;
            _haunts = [.. steps.Where(step => step.Goal.Kind == 'd').Select(step => step.Goal.Index)];
            // Squares of the world map to walk through.
            foreach (var step in steps.Where(step => step.Goal.Kind == 'w'))
                try { player.WalkWorld(step.Goal.Index / 10000, step.Goal.Index % 10000); }
                catch (Exception error) when (Expected(error)) { Stop("walk", error); }
            _goals = [.. way];
            _stepsOf = "";
            foreach (var step in steps)
                if (step.Goal.Kind == 'i') _wanted[step.Goal.Index] = Math.Max(step.Goal.Amount, _wanted.GetValueOrDefault(step.Goal.Index));
                else if (step.Goal is { Kind: 's', Holds: true }) _practice.Add(step.Goal.Index);
            var open = steps.Where(row => row.Maps.Length > 0).ToArray();
            if (open.Length == 0) return [];
            var chosen = open.OrderBy(row => Pursued.GetValueOrDefault(row.Site ?? (object)row.Goal)).ThenBy(_ => random.Next()).First();
            Pursued.AddOrUpdate(chosen.Site ?? (object)chosen.Goal, 1, (_, count) => count + 1);
            _doing = ClassicQuestPlan.Describe(chosen).Trim();
            return chosen.Maps;
        }
        private string _doing = "", _last = "";
        // The events the plan starts from: a blow, a death, a tool, a word.
        private HashSet<(string Program, string Event)> _roots = [];
        private bool Asked(string program, string name) => _roots.Any(row => row.Program == program && row.Event.Equals(name, StringComparison.OrdinalIgnoreCase));
        private int[] _haunts = [];
        private readonly Dictionary<int, int> _wanted = [];
        private readonly HashSet<int> _practice = [];

        internal void Play(Func<bool> over)
        {
            _over = over;
            // The maps that settle the quest come round again and again, with others that mention it or set what it asks about.
            var near = target.Variable == ClassicQuestPlan.Ending ? _map.Plan.EndingMaps : _map.SettingMaps(target.Variable).ToArray();
            var around = _map.AskingMaps(target.Variable).Concat(_map.Related(target.Variable).SelectMany(_map.SettingMaps)).Except(near).Distinct().ToArray();
            // Like anybody who saves before a talk: whatever brings the quest no nearer is played again from the nearest point so far.
            _best = Cost();
            Mark(_best);
            var idle = 0;
            for (var visit = 0; visit < 60 && !_over() && idle < 10; visit++)
            {
                if (player.Doors.Globals.GetValueOrDefault(target.Variable) >= target.Done || _best >= 1e6) return;
                // Three visits in four go where the plan says something can happen now.
                var map = Aim() is { Length: > 0 } maps && random.Next(4) != 0 ? maps[random.Next(maps.Length)] : random.Next(3) != 0 || around.Length == 0 ? near[random.Next(near.Length)] : around[random.Next(around.Length)];
                var there = false;
                Timed("travel", () => there = Travel(map));
                // Leaving the last place may have undone what was gained there. Then that was never the nearest point.
                if (there && !Ended && _keep is not null && Cost() is var honest && honest > _best + .01 && _mark is { } false_ && _lost.AddOrUpdate(false_, 1, (_, count) => count + 1) >= 3)
                {
                    if (Front.TryGetValue(target.Variable, out var front) && front.Kept.File == false_) Front.TryRemove(target.Variable, out _);
                    if (honest >= 1e6) return;
                    _best = honest;
                    Mark(honest);
                }
                if (there)
                {
                    if (_told) Console.WriteLine($"  {target.Variable} at {Path.GetFileNameWithoutExtension(map)} day {player.Doors.CurrentGameTime / 864000} cost {_best:0.0} for {_doing}");
                    Interlocked.Increment(ref _visits);
                    // Now and then things are settled by force.
                    Visit(!Calm && idle > 3 && random.Next(3) == 0);
                    if (_told) Console.WriteLine($"    leaves {target.Variable} {Path.GetFileNameWithoutExtension(map)} for {Path.GetFileNameWithoutExtension(player.MapPath)} health {player.HitPoints} phase {player.Combat.Phase} after {_last}");
                    Keep();
                }
                if (_over()) return;
                if (player.Doors.Globals.GetValueOrDefault(target.Variable) >= target.Done) return;
                var now = there && !Ended ? Cost() : 1e6;
                if (_nearer || now < _best - .01)
                {
                    _nearer = false;
                    idle = 0;
                    if (now < _best - .01)
                    {
                        _best = now;
                        Mark(_best);
                    } else if (!Again()) return;
                }
                else if (++idle % 2 == 0 || now > _best + .01)
                {
                    if (!Again()) return;
                }
            }
        }

        /// <summary>Raises a hand against nobody the quest does not want dead.</summary>
        internal bool Calm { get; init; }
        internal bool Has(string want)
        {
            if (want.Split('&') is [var variable, var flag]) return (player.Doors.Globals.GetValueOrDefault(int.Parse(variable)) & int.Parse(flag)) != 0;
            if (want.Split('.', '^') is not [var program, var local, var clear]) throw new ArgumentException("Unknown wish: " + want);
            var people = player.Level.Objects.TopLevelObjects.Where(row => player.Actors.Program(row.Serial)?.Identity.Contains(program, StringComparison.OrdinalIgnoreCase) == true).ToArray();
            // Somebody who is not here cannot be asked; nothing speaks against them then.
            return people.All(row => (player.Actors.Local(row.Serial, int.Parse(local)) & int.Parse(clear)) == 0);
        }
        internal bool Holds(int variable, int value) => player.Doors.Globals.GetValueOrDefault(variable) == value;
        internal Kept? Put(int variable, int value)
        {
            if (player.HitPoints <= 0) return null;
            var file = $"{Guid.NewGuid():N}.json";
            try { player.Save(Path.Combine(_keep!, file)); }
            catch (Exception error) when (Expected(error))
            {
                Stop("put", error);
                return null;
            }
            var kept = new Kept(variable, value, file, _events, style);
            Archive[(variable, value)] = kept;
            return kept;
        }

        internal void Tell()
        {
            Console.WriteLine($"      nearest campaign stands on {Path.GetFileNameWithoutExtension(player.MapPath)} day {player.Doors.CurrentGameTime / 864000}");
            _map.Plan.Cheapest(target.Variable, target.Done, Met, null, line => Console.WriteLine("      :" + line), Bare);
        }

        private double Cost()
        {
            var cost = 0d;
            Timed("plan", () =>
            {
                var plan = _map.Plan.Cheapest(target.Variable, target.Done, Met, bare: Bare);
                // Every one of many things to gather is a step nearer.
                cost = plan.Cost + plan.Open.Where(step => step.Goal is { Kind: 'i', Holds: true, Amount: > 1 })
                    .Sum(step => .4 * Math.Max(0, step.Goal.Amount - Carries(step.Goal.Index)) / step.Goal.Amount);
            });
            return cost;
        }

        private double _best;
        private bool _nearer, _doomed;
        // Says once which deed ended all hope.
        private void Doom(string after)
        {
            if (!_told || _doomed || !Calm || Cost() < 1e6) return;
            _doomed = true;
            Console.WriteLine($"    doomed {target.Variable} on {Path.GetFileNameWithoutExtension(player.MapPath)} by {after} ({_last})");
            Tell();
        }
        // Saves as soon as something is gained, before anybody can take it back.
        private void Gain()
        {
            if (Ended || _wanted.Keys.All(pid => Short(pid) == 1 && Carries(pid) == 0)) return;
            if (Cost() is var now && now < _best - .01)
            {
                _best = now;
                _nearer = true;
                Mark(now);
            }
        }

        private static readonly ConcurrentDictionary<string, int> _lost = new(StringComparer.Ordinal);
        private string? _mark;
        private void Mark(double cost)
        {
            if (_keep is null || Ended || cost >= 1e6) return;
            var file = $"{Guid.NewGuid():N}.json";
            try { player.Save(Path.Combine(_keep, file)); }
            catch (Exception error) when (Expected(error))
            {
                Stop("mark", error);
                return;
            }
            _mark = file;
            var kept = new Kept(target.Variable, 0, file, _events, style);
            Front.AddOrUpdate(target.Variable, (cost, kept), (_, known) => cost < known.Cost - .01 ? (cost, kept) : known);
        }

        private bool Again()
        {
            if (_mark is null) return true;
            try
            {
                Timed("reload", () => player = restore(_mark));
                _known.Clear();
                _wanted.Clear();
                return true;
            }
            catch (Exception error) when (Expected(error))
            {
                Stop("again", error);
                return false;
            }
        }

        private void Keep()
        {
            if (_new.Count == 0 || _keep is null || Ended) return;
            var fresh = _new.Where(row => !Archive.ContainsKey(row)).ToArray();
            _new.Clear();
            if (fresh.Length == 0) return;
            var file = $"{Guid.NewGuid():N}.json";
            try { player.Save(Path.Combine(_keep, file)); }
            catch (Exception error) when (Expected(error))
            {
                Stop("keep", error);
                return;
            }
            foreach (var row in fresh) Archive.TryAdd(row, new(row.Variable, row.Value, file, _events, style));
        }

        /// <summary>What was wanted of this visit. Once it is so nobody hangs about: people grow tired of being asked again.</summary>
        internal Func<World, bool>? Enough { get; init; }
        private bool Ended => _over() || Enough is { } enough && player.Doors.Conversation is null && enough(this) || player.HitPoints <= 0 || player.Combat.Phase == ClassicCombatPhase.Defeated;

        private bool Travel(string map)
        {
            try
            {
                var level = player.Residents.Load(map).Map;
                // Half a day on the road, now and then three, arriving at any hour since some people keep hours, while the first campaign's water lasts.
                if (player.Doors.CurrentGameTime < (player.Choice.Campaign == "fallout-1" ? 90L : 700L) * 864000) player.Road((random.Next(3) == 0 ? 2592000 : 432000) + 36000 * random.Next(24));
                // The car, when it stands here, takes the player along now and then.
                if (map != player.MapPath && player.Metarule(30, 0) is >= 0 and var town && town == player.WorldRule(111, 0, 0) && random.Next(2) == 0 &&
                    player.Level.Objects.TopLevelObjects.FirstOrDefault(row => row.Pid == 0x020003f1 && player.Animations.Program(row.Serial) is not null) is { } car)
                {
                    Act("drive", () => player.Animations.UseOn(car.Serial, 6));
                    if (_told) Console.WriteLine($"    drives {target.Variable} from {Path.GetFileNameWithoutExtension(player.MapPath)} to {Path.GetFileNameWithoutExtension(map)}: {player.Progress.Driving} car {string.Join('/', player.Progress.Car)} fuelled 18={player.Doors.Globals.GetValueOrDefault(18)}");
                }
                if (map != player.MapPath) player.ChangeLevel(map, level.EnteringElevation, level.EnteringTile, level.EnteringRotation);
                Settle();
                return true;
            }
            catch (Exception error) when (Expected(error))
            {
                Stop("travel to " + map, error);
                return false;
            }
        }

        private void Visit(bool violent)
        {
            var map = player.MapPath;
            Timed("collect", Collect);
            Gain();
            if (_told) Console.WriteLine($"    visits {target.Variable} {Path.GetFileNameWithoutExtension(map)} floor {player.Elevation} now {Path.GetFileNameWithoutExtension(player.MapPath)} phase {player.Combat.Phase} 88={player.Doors.Globals.GetValueOrDefault(88)} 82={player.Doors.Globals.GetValueOrDefault(82)} 210={player.Doors.Globals.GetValueOrDefault(210)} 209={player.Doors.Globals.GetValueOrDefault(209)} 373={player.Doors.Globals.GetValueOrDefault(373)} 377={player.Doors.Globals.GetValueOrDefault(377)} 401={player.Doors.Globals.GetValueOrDefault(401)} 495={player.Doors.Globals.GetValueOrDefault(495):x} 18={player.Doors.Globals.GetValueOrDefault(18)} car {string.Join('/', player.Progress.Car)} roots {string.Join(' ', _roots.Select(row => Path.GetFileNameWithoutExtension(row.Program) + "." + row.Event))}");
            // Some meetings only go well when nobody meddles, so every other time the player just watches first.
            if (random.Next(2) == 0 && _roots.Any(row => row.Event.Equals("timed_event_p_proc", StringComparison.OrdinalIgnoreCase) && _map.Plan.Places(row.Program).Contains(map)))
                for (var spell = 0; spell < 60 && !Ended && player.MapPath == map; spell++) Act("watch", () => player.Doors.PassTime(100));
            Doom("watching");
            foreach (var site in player.Spatial.Current.ToArray())
            {
                if (Ended || player.MapPath != map) break;
                // Where somebody died before, others walk around, and nobody walks on badly hurt.
                if (Mines.ContainsKey((map, site.Tile, site.Elevation)) && random.Next(6) != 0) continue;
                Mend();
                Act("step", () =>
                {
                    Approach(site.Tile, site.Elevation);
                    if (site.Elevation == player.Elevation) player.Spatial.Step();
                    Ride();
                });
                if (player.HitPoints <= 0) Mines.TryAdd((map, site.Tile, site.Elevation), true);
            }
            // Whoever the plan needs always gets a visit; the rest of the town only now and then.
            string? Mind(int serial) => (player.Actors.Program(serial) ?? player.Animations.Program(serial) ?? player.Doors.Program(serial))?.Identity;
            var needed = _goals.Select(row => row.Program).Concat(_map.Finishers(target.Variable, target.Done).Select(row => row.Program)).ToHashSet(StringComparer.Ordinal);
            var share = violent ? 1 : random.Next(4) == 0 ? 1 : .12;
            var rows = player.Level.Objects.TopLevelObjects.Where(row => row.ScriptId != uint.MaxValue).Select(row => row.Serial)
                .Where(serial => Mind(serial) is not { } mind || needed.Contains(mind) || random.NextDouble() < share).OrderBy(_ => random.Next()).ToArray();
            // One floor after the other: every change of floor enters the map again.
            var floors = player.Level.Objects.TopLevelObjects.ToDictionary(row => row.Serial, row => row.Elevation);
            rows = [.. rows.OrderBy(serial => floors[serial] == player.Elevation ? -1 : floors[serial])];
            for (var pass = 0; pass < 2; pass++)
            {
                Mend();
                foreach (var serial in rows)
                {
                    if (Ended || player.MapPath != map) return;
                    var there = player.Level.Objects.TopLevelObjects.First(row => row.Serial == serial);
                    Act("approach", () => Approach(player.ActorMotion.Tile(map, there), there.Elevation));
                    if (_told && Mind(serial) is { } sought && _goals.Any(row => row.Program == sought))
                        Console.WriteLine($"    meets {target.Variable} {sought} {serial} on {Path.GetFileNameWithoutExtension(player.MapPath)}: tile {player.ActorMotion.Tile(map, there)}/{there.Elevation} player {player.Tile}/{player.Elevation} flags {there.Flags:x} phase {player.Combat.Phase} dead {player.Combat.Dead(serial)} ended {Ended}");
                    if (Ended || player.MapPath != map) return;
                    if (player.Actors.Contains(serial))
                    {
                        Meet(serial);
                        Doom("meeting " + Mind(serial));
                    }
                    else if (player.Animations.Program(serial) is not null) Handle(serial, action => player.Animations.UseOn(serial, action));
                    else if (player.Doors.Program(serial) is not null) Handle(serial, action =>
                    {
                        player.Doors.Send(serial, action);
                        return true;
                    });
                }
                Collect();
                Doom("things and doors");
                Gain();
                Act("wait", () => player.Doors.PassTime(600));
                Doom("waiting");
                foreach (var fault in player.Doors.Failures.Concat(player.Actors.Failures).Concat(player.Animations.Failures).Concat(player.CampaignEvents.Failures).Where(_faults.Add)) Stop("fault", new InvalidDataException(fault));
            }
            // Some programs only notice the player from another floor.
            if (_roots.Any(row => row.Event.StartsWith("map_", StringComparison.OrdinalIgnoreCase) && _map.Plan.Places(row.Program).Contains(map)))
                foreach (var floor in player.Level.Objects.TopLevelObjects.Where(row => row.Tile >= 0 && row.Elevation != player.Elevation && row.Prototype.ObjectType is 1 or 2).GroupBy(row => row.Elevation).Select(row => row.First()).ToArray())
                {
                    if (Ended || player.MapPath != map) return;
                    Act("floor", () =>
                    {
                        Approach(floor.Tile, floor.Elevation);
                        player.Doors.PassTime(700);
                    });
                }
            // Places the plan wants somebody led to.
            foreach (var hex in _haunts)
            {
                if (Ended || player.MapPath != map) return;
                Act("haunt", () => Approach(hex, player.Elevation));
                foreach (var serial in rows)
                    if (!Ended && player.MapPath == map && player.Actors.Contains(serial) && Mind(serial) is { } led && needed.Contains(led)) Act("see", () => player.Actors.Dispatch(serial, 12, sourceObject: Dude));
            }
            // A thing the plan wants used on somebody.
            foreach (var item in player.Inventory.ScriptEquipment().Everything(Dude).Where(item => _roots.Any(row => row.Event.Equals("use_obj_on_p_proc", StringComparison.OrdinalIgnoreCase) && player.Inventory.ProgramOf(item.ObjectHandle) == row.Program)).ToArray())
                foreach (var body in player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 && !player.Combat.Dead(row.Serial)).GroupBy(row => row.Pid).Select(row => row.First()).ToArray())
                    if (!Ended && player.MapPath == map && player.Inventory.ScriptEquipment().Find(item.ObjectHandle) is { Pid: { } pid }) Act("give", () => player.UseItemOn(item.ObjectHandle, pid, body.Serial + 1, Dude));
            // A meeting takes its time.
            if (_roots.Any(row => row.Event.Equals("timed_event_p_proc", StringComparison.OrdinalIgnoreCase) && _map.Plan.Places(row.Program).Contains(map)))
                for (var spell = 0; spell < 30 && !Ended && player.MapPath == map; spell++) Act("wait", () => player.Doors.PassTime(100));
            // A blow that leaves its mark, where the plan asks for one.
            foreach (var serial in rows)
                if (!Ended && player.MapPath == map && Mind(serial) is { } struck && Asked(struck, "damage_p_proc") && player.Actors.Contains(serial) && !player.Combat.Dead(serial))
                    Act("hit", () =>
                    {
                        var left = player.Combat.HitPointsOf(serial + 1);
                        if (left > 1) player.Combat.RecordHealth(map, serial, null, left - 1, 0);
                        player.Actors.Dispatch(serial, 14, 1, sourceObject: Dude);
                    });
            if (_told) Console.WriteLine($"    fights {target.Variable} on {Path.GetFileNameWithoutExtension(player.MapPath)} 373={player.Doors.Globals.GetValueOrDefault(373)} 377={player.Doors.Globals.GetValueOrDefault(377)} alive {string.Join(' ', player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1).Select(row => $"{Path.GetFileNameWithoutExtension(player.Actors.Program(row.Serial)?.Identity)}{(player.Combat.Dead(row.Serial) ? "-" : "+")}{(player.Actors.Contains(row.Serial) ? "" : "?")}"))}");
            // A gang that is counted down by its deaths falls together.
            var crowd = _roots.Where(row => row.Event.Equals("destroy_p_proc", StringComparison.OrdinalIgnoreCase)).SelectMany(row => _map.Plan.Tolls(row.Program)).ToHashSet();
            foreach (var serial in crowd.Count == 0 ? rows : [.. rows, .. player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1).Select(row => row.Serial).Except(rows)])
                {
                    if (Ended || player.MapPath != map) return;
                    if (!player.Actors.Contains(serial))
                    {
                        if (!Calm && (violent || random.Next(3) == 0)) Damage(serial);
                        continue;
                    }
                    if (player.Combat.Dead(serial) || player.Actors.Program(serial) is not { } mind) continue;
                    // Early rounds only take on whoever the quest wants dead.
                    if (!Asked(mind.Identity, "destroy_p_proc") && !crowd.Overlaps(_map.Plan.Tolls(mind.Identity)) && (Calm || violent ? Calm || random.Next(3) == 0 : random.Next(3) != 0 || !_map.SettlesByDeath(target.Variable, mind.Identity))) continue;
                    Act("kill", () =>
                    {
                        player.Combat.RecordHealth(map, serial, null, 0, 20);
                        player.Actors.Dispatch(serial, 18, sourceObject: Dude);
                    });
                    Collect();
                }
            if (_told) Console.WriteLine($"    fought {target.Variable} on {Path.GetFileNameWithoutExtension(player.MapPath)} 373={player.Doors.Globals.GetValueOrDefault(373)} 377={player.Doors.Globals.GetValueOrDefault(377)} cost {Cost():0.0} best {_best:0.0}");
            Collect();
            // Somebody is waiting for this to be left here.
            if (_leave.Count > 0)
                foreach (var item in player.Inventory.Carried.Where(row => _leave.Contains(row.Object.Pid)).ToArray()) Act("leave", () => player.Inventory.Drop(item.Id));
        }
        private readonly HashSet<int> _leave = [];

        // Charges are lit and dropped beside whatever answers damage; a scripted object also hears a plain blow.
        private void Damage(int serial)
        {
            var program = player.Animations.Program(serial) ?? player.Doors.Program(serial);
            if (program is null || !ClassicIntEvents.HasHandler(program, player.Choice.Campaign, 14)) return;
            var there = player.Level.Objects.TopLevelObjects.First(row => row.Serial == serial);
            if (player.Inventory.Carried.FirstOrDefault(row => ClassicPlayerSession.IsExplosive(row.Object.Pid)) is { } charge)
                Act("charge", () =>
                {
                    Approach(there.Tile, there.Elevation);
                    player.Light(charge.Id, 10);
                    foreach (var lit in player.Inventory.Carried.Where(row => row.Object.Pid is 206 or 209).ToArray()) player.Inventory.Drop(lit.Id);
                    Approach(player.Level.Map.EnteringTile, player.Level.Map.EnteringElevation);
                    player.Doors.PassTime(200);
                    player.SettleConsequences();
                });
        }

        private const int Savings = 5000;

        // Buys what programs ask for, with whatever can be spared.
        private void Shop()
        {
            if (player.Merchant is not { } merchant) return;
            foreach (var item in player.Pockets(merchant).Where(row => (_wanted.ContainsKey(row.Object.Pid) || _map.Wanted.Contains(row.Object.Pid)) && Short(row.Object.Pid) > 0).OrderBy(row => _wanted.ContainsKey(row.Object.Pid) ? 0 : 1).ThenBy(_ => random.Next()).Take(4).ToArray())
            {
                (string, int)[] wanted = [(item.Id, item.Definition.Ammo?.PackSize is { } pack ? Math.Min(pack, item.Amount) : Math.Min(item.Amount, Short(item.Object.Pid)))];
                if (wanted[0].Item2 <= 0) continue; // The last one bought was enough.
                var price = player.Price(merchant, [(item, wanted[0].Item2)]);
                var offer = new List<(string, int)>();
                foreach (var mine in player.Inventory.Carried.OrderBy(row => row.Object.Pid == ClassicInventory.CurrencyPid ? 0 : _map.Wanted.Contains(row.Object.Pid) ? 2 : 1))
                {
                    if (price <= 0) break;
                    var each = player.Worth(mine, 1);
                    if (each <= 0 || _map.Wanted.Contains(mine.Object.Pid) && mine.Object.Pid != ClassicInventory.CurrencyPid) continue;
                    var count = Math.Min(mine.Amount, (price + each - 1) / each);
                    offer.Add((mine.Id, count));
                    price -= count * each;
                }
                if (price <= 0 && player.Trade(wanted, offer) is null) Interlocked.Increment(ref _bought);
            }
            // Many a door opens for cash. What nobody asks for is sold for as much of it as the trader has.
            if (player.Pockets(merchant).FirstOrDefault(row => row.Object.Pid == ClassicInventory.CurrencyPid) is not { } till) return;
            var sum = Math.Min(till.Amount, Savings - Carries(ClassicInventory.CurrencyPid));
            if (sum <= 0) return;
            var sold = new List<(string, int)>();
            var worth = 0;
            foreach (var mine in player.Inventory.Carried.Where(row => row.Object.Pid != ClassicInventory.CurrencyPid && !_wanted.ContainsKey(row.Object.Pid) && !_map.Wanted.Contains(row.Object.Pid)).OrderByDescending(row => player.Worth(row, 1)))
            {
                if (worth >= sum) break;
                var each = player.Worth(mine, 1);
                if (each <= 0) continue;
                var count = Math.Min(mine.Amount, (sum - worth + each - 1) / each);
                sold.Add((mine.Id, count));
                worth += count * each;
            }
            if (worth > 0) player.Trade([(till.Id, Math.Min(sum, worth))], sold);
        }

        // Enough practice at one craft to be good at it, again in place of the fights along the road.
        private void Master(int skill, int level)
        {
            for (var lesson = 0; lesson < 60 && player.SkillOf(skill) < level && !Ended && !_over(); lesson++)
            {
                if (player.Experience < 3000000) player.AwardCombatExperience(4000 + player.Experience / 5);
                while (player.Progress.UnspentSkillPoints > 0 && player.SkillOf(skill) < level && player.SpendSkillPoint(skill)) { }
            }
        }

        // Points earned go where the campaign's character is already strongest, or anywhere.
        private void Learn()
        {
            // Stands in for the fights along the road: enough experience for one craft the quest asks for.
            if (_practice.Count > 0 && player.Experience < 150000 && !Ended) player.AwardCombatExperience(3000);
            for (var spent = 0; player.Progress.UnspentSkillPoints > 0 && spent < 40; spent++)
                if (!player.SpendSkillPoint(_practice.Count > 0 && random.Next(4) != 0 ? _practice.ElementAt(random.Next(_practice.Count)) : new[] { 14, 14, 9, 12, 13, 6, 7, 10, 15, 17, 8, 11, 16 }[random.Next(13)])) break;
        }

        // A lift is ridden now and then, and left the rest of the time.
        private void Ride()
        {
            if (player.Spatial.Elevator is not { } lift) return;
            var exit = player.Spatial.Select(random.Next(2) == 0 ? random.Next(lift.Stops.Length) : null);
            if (exit is not null) player.ChangeLevel(exit.MapPath, exit.Elevation, exit.Tile, exit.Rotation);
        }

        // Things look at who stands in front of them, so stand there.
        private void Approach(int tile, int elevation)
        {
            if (tile < 0) return;
            if (elevation == player.Elevation && ClassicHexGrid.Distance(tile, player.Tile) <= 1) return;
            player.PrepareRelocation(new(Dude, -1, tile, elevation, true)).Invoke();
            _travelled();
        }

        private void Meet(int serial)
        {
            if (player.Combat.Dead(serial) || player.Actors.Destroyed(player.MapPath, serial)) return;
            for (var talk = 0; talk < 3; talk++) Act("talk", () =>
            {
                player.Actors.Talk(serial, called: true);
                if (_told && player.Actors.Program(serial) is { } mind && _goals.Any(row => row.Program == mind.Identity)) Console.WriteLine($"    hears {target.Variable} {mind.Identity}: open {player.Doors.Conversation is not null} replies {player.Doors.Conversation?.Replies.Length} locals {string.Join(',', Enumerable.Range(0, 12).Select(index => player.Actors.Local(serial, index)))} holds {string.Join(',', player.Pockets(serial).Select(row => row.Object.Pid))} faults {string.Join(" | ", player.Actors.Failures.TakeLast(2))}");
            });
            Handle(serial, action => player.Actors.Dispatch(serial, action, sourceObject: Dude));
            Act("see", () => player.Actors.Dispatch(serial, 12, sourceObject: Dude));
            if (!Calm) Act("steal", () => Rob(serial));
        }

        // The numbers a program names. An item outside them can only get its general answer.
        private static readonly ConcurrentDictionary<string, HashSet<int>> Numbers = new(StringComparer.Ordinal);
        private static HashSet<int> Known(ClassicIntProgram program) => Numbers.GetOrAdd(program.Identity, _ =>
            [.. program.Instructions.Values.Where(row => row.Operand is > 0 and < 1000).Select(row => row.Operand!.Value)]);

        private void Handle(int serial, Func<int, bool> send)
        {
            var program = player.Actors.Program(serial) ?? player.Animations.Program(serial) ?? player.Doors.Program(serial);
            // What only has to be walked away from is left alone.
            if (program is null || Asked(program.Identity, "map_exit_p_proc") && random.Next(5) != 0) return;
            if (_told && _goals.Any(row => row.Program == program.Identity)) Console.WriteLine($"    handles {target.Variable} {program.Identity}: events {string.Join(',', Enumerable.Range(1, 22).Where(action => ClassicIntEvents.HasHandler(program, player.Choice.Campaign, action)))} caller {player.Actors.Contains(serial)}/{player.Animations.Program(serial) is not null}/{player.Doors.Program(serial) is not null}");
            bool Answers(int action) => ClassicIntEvents.HasHandler(program, player.Choice.Campaign, action);
            foreach (var action in new[] { 6, 4, 21, 3 }) if (Answers(action) && !(action == 4 && player.Actors.Contains(serial))) Act("use", () => send(action));
            var central = _goals.Any(row => row.Program == program.Identity) || random.Next(5) == 0;
            if (Answers(8) && central)
                foreach (var skill in new[] { 6, 7, 9, 11, 12, 13, 17 }.SelectMany(skill => Enumerable.Repeat(skill, _practice.Contains(skill) ? 6 : 1)))
                    Act("skill", () =>
                    {
                        player.Doors.Applied = (serial + 1, 0, skill);
                        try { send(8); } finally { player.Doors.Applied = null; }
                    });
            if (Answers(7) && central && (!Calm || Asked(program.Identity, "use_obj_on_p_proc")))
                foreach (var item in player.Inventory.ScriptEquipment().Everything(Dude)
                    .Where(item => player.Inventory.ScriptEquipment().Find(item.ObjectHandle) is { } carried && Known(program).Contains(carried.Pid ?? 0)).OrderBy(_ => random.Next()).Take(12).ToArray())
                    Act("item", () =>
                    {
                        if (player.Inventory.ScriptEquipment().Find(item.ObjectHandle) is null) return;
                        player.Doors.Applied = (serial + 1, item.ObjectHandle, -1);
                        try { send(7); } finally { player.Doors.Applied = null; }
                    });
        }

        // Puts down what no program asks for, heaviest first, so that what the quest needs can be carried.
        private void Lighten()
        {
            // What some program asks for goes last, what this quest asks for never.
            foreach (var item in player.Inventory.Carried.Where(row => !_wanted.ContainsKey(row.Object.Pid)).OrderBy(row => _map.Wanted.Contains(row.Object.Pid) ? 1 : 0).ThenByDescending(row => row.Definition.Weight * row.Amount).ToArray())
            {
                if (player.Inventory.Capacity - player.Inventory.Weight > 40) return;
                player.Inventory.Drop(item.Id);
            }
        }

        // Lifts what the quest needs from whoever carries it and will not sell.
        private void Rob(int serial)
        {
            if (_wanted.Count == 0 || player.Combat.Dead(serial)) return;
            for (var attempt = 0; attempt < 4; attempt++)
            {
                if (player.Pockets(serial).FirstOrDefault(row => _wanted.ContainsKey(row.Object.Pid) && Short(row.Object.Pid) > 0) is not { } item) return;
                _practice.Add(ClassicPlayerSession.Steal);
                Lighten();
                player.PickPocket(serial, item.Id, 1);
            }
        }

        // Takes whatever lies open, lightest first. Weapons and their rounds stay: nothing here fights with them.
        private void Collect()
        {
            foreach (var host in player.Level.Objects.TopLevelObjects.Where(row => ClassicInventory.IsLootHost(row) || row.Prototype.ObjectType == 1 && player.Combat.Dead(row.Serial)).ToArray())
            {
                if (_over()) return;
                bool Holds(Fallout1NativeMapObject row) => _wanted.ContainsKey(row.Pid) || row.Inventory.Any(Holds);
                void Say(string why)
                {
                    if (_told && Holds(host)) Console.WriteLine($"    kept {target.Variable} {host.Serial} pid {host.Pid} on {Path.GetFileNameWithoutExtension(player.MapPath)}: {why}");
                }
                try
                {
                    player.PrepareRelocation(new(Dude, -1, host.Tile, host.Elevation, true)).Invoke();
                    if (_travelled())
                    {
                        Say("led away");
                        continue;
                    }
                    if (host.Elevation != player.Elevation || (host.Flags & 1) != 0 || player.Inventory.Taken(player.MapPath, host.Serial))
                    {
                        Say($"player on {player.Elevation}, flags {host.Flags:x}");
                        continue;
                    }
                    var answered = false;
                    if (host.Prototype is { ObjectType: 0, Subtype: 1 } && player.Animations.Contains(host.Serial))
                    {
                        // An owner keeps watch over some of these. Unseen is the way in.
                        answered = player.Animations.UseOn(host.Serial, 6);
                        if (answered && Holds(host))
                        {
                            Master(ClassicPlayerSession.Sneak, 140);
                            if (!player.Sneaking) player.ApplySkill(ClassicPlayerSession.Sneak, 0);
                            for (var attempt = 0; attempt < 25 && answered; attempt++) answered = player.Animations.UseOn(host.Serial, 6);
                        }
                    }
                    // A trap goes first, then the lock. A jammed one is left until the next day.
                    if (Holds(host))
                    {
                        Lighten();
                        bool Shut() => player.Level.Objects.TopLevelObjects.First(row => row.Serial == host.Serial) is { InstanceFlags: var lid } && (lid & 0x02000000) != 0;
                        foreach (var skill in new[] { ClassicPlayerSession.Lockpick, 11, ClassicPlayerSession.Lockpick })
                        {
                            if (Shut()) Master(skill, skill == 11 ? 110 : 160);
                            for (var attempt = 0; attempt < 24 && Shut() && !Ended && !_over(); attempt++)
                            { _ = player.UseSkillOn(skill, host.Serial + 1); }
                        }
                        for (var attempt = 0; attempt < 25 && answered && !Shut(); attempt++) answered = player.Animations.UseOn(host.Serial, 6);
                    }
                    if (answered)
                    {
                        if (player.Sneaking) player.ApplySkill(ClassicPlayerSession.Sneak, 0);
                        Say($"{player.Animations.Program(host.Serial)?.Identity} answered");
                        Settle();
                        continue;
                    }
                    if (Holds(host))
                    {
                        foreach (var skill in new[] { ClassicPlayerSession.Lockpick, 11 })
                        {
                            _practice.Add(skill);
                            for (var attempt = 0; attempt < 25 && player.Level.Objects.TopLevelObjects.First(row => row.Serial == host.Serial) is { InstanceFlags: var lid } && (lid & 0x02000000) != 0; attempt++) _ = player.UseSkillOn(skill, host.Serial + 1);
                        }
                        if (player.Sneaking) player.ApplySkill(ClassicPlayerSession.Sneak, 0);
                    }
                    foreach (var item in player.Inventory.Contents(host.Serial).OrderBy(item => _wanted.ContainsKey(item.Object.Pid) ? 0 : 1).ToArray())
                        if ((item.Definition is { Weapon: null, Ammo: null, Armor: null, Weight: <= 12, Subtype: not 1 } || (_map.Wanted.Contains(item.Object.Pid) || _wanted.ContainsKey(item.Object.Pid)) && item.Definition.Subtype != 1) && player.Inventory.At(ClassicItemLocation.Player).Count(row => row.Object.Pid == item.Object.Pid) < 3 || Short(item.Object.Pid) > 0 && _wanted.ContainsKey(item.Object.Pid))
                            player.Inventory.Take(host.Serial, item.Id);
                }
                catch (InvalidOperationException error) // Locked, or too heavy to carry.
                {
                    Say($"{error.Message} sneak {player.SkillOf(8)} locks {player.SkillOf(9)} hidden {player.Sneaking} lid {player.Level.Objects.TopLevelObjects.First(row => row.Serial == host.Serial).InstanceFlags:x} doors {player.Doors.External("quarters")}");
                }
                catch (Exception error) when (Expected(error)) { Stop("take", error); }
            }
            // What scripts and people have left lying about.
            foreach (var item in player.Inventory.GroundItems.Where(row => _wanted.ContainsKey(row.Object.Pid) && row.Location.Tile is >= 0).ToArray())
                try
                {
                    player.PrepareRelocation(new(Dude, -1, item.Location.Tile!.Value, item.Location.Elevation ?? player.Elevation, true)).Invoke();
                    if (_travelled()) continue;
                    Lighten();
                    player.Inventory.TakeGround(item.Id);
                }
                catch (InvalidOperationException) { } // Too heavy to carry.
                catch (Exception error) when (Expected(error)) { Stop("lift", error); }
            Settle();
            if (!_told) return;
            void Look(Fallout1NativeMapObject row, Fallout1NativeMapObject host)
            {
                if (_wanted.ContainsKey(row.Pid) && Short(row.Pid) > 0) Console.WriteLine($"    left {target.Variable} item {row.Pid} short {Short(row.Pid)} with {host.Serial} pid {host.Pid} holds {(host.Prototype.ObjectType is 0 or 1 ? player.Inventory.At(ClassicItemLocation.Container(player.MapPath, host.Serial)).Count(inside => inside.Object.Pid == row.Pid) : -1)} lid {player.Level.Objects.TopLevelObjects.First(same => same.Serial == host.Serial).InstanceFlags:x} 427={player.Doors.Globals.GetValueOrDefault(427)} type {host.Prototype.ObjectType} at {host.Tile}/{host.Elevation} flags {host.Flags:x} {host.InstanceFlags:x} on {Path.GetFileNameWithoutExtension(player.MapPath)}");
                foreach (var inside in row.Inventory) Look(inside, host);
            }
            foreach (var host in player.Level.Objects.TopLevelObjects) Look(host, host);
        }

        private bool _travelled()
        {
            if (player.TakeTravel() is not { } travel) return false;
            // The player steps to the other floor of the same map.
            if (travel.MapPath == player.MapPath) player.ChangeLevel(travel.MapPath, travel.Elevation, travel.Tile, travel.Rotation);
            return travel.MapPath != player.MapPath;
        }

        private static readonly ConcurrentDictionary<(string Map, int Tile, int Elevation), bool> Mines = [];
        private void Mend()
        {
            try
            {
                for (var day = 0; day < 4 && !Ended && player.Combat.Active != true && player.HitPoints * 5 < player.Combat.MaximumHitPoints(Dude) * 3; day++) player.Road(864000);
            }
            catch (Exception error) when (Expected(error)) { Stop("rest", error); }
        }

        private void Act(string kind, Action action)
        {
            if (Ended) return;
            Interlocked.Increment(ref ClassicQuestRun._events);
            _events++;
            _last = kind;
            try
            {
                Timed(kind, action);
                Timed("answers", Converse);
            }
            catch (Exception error) when (Expected(error)) { Stop(kind, error); }
            Timed("settle", Settle);
        }

        private void Converse()
        {
            _stepsOf = "";
            for (var turn = 0; turn < 80 && player.Doors.Conversation is { } open; turn++)
            {
                var at = $"{open.Serial}:{string.Join('/', open.Replies.Select(row => row.Id))}:";
                // Two times in three the answer is the one that leads nearest to what the quest needs, or into something never heard.
                var program = open.Frames.Length == 0 ? "" : open.Frames[0].Program.Identity;
                if (program != _stepsOf) (_stepsOf, _steps) = (program, _map.Plan.Steps(program, _goals, Met));
                int Rank(ClassicResponse row)
                {
                    var next = row.Source.TargetProcedureIndex;
                    var steps = _steps is { } way && (uint)next < way.Length ? way[next] : int.MaxValue;
                    return steps < 90 ? steps : _map.Fresh(program, next) ? 90 : 100;
                }
                int? pick = open.Options.Length == 0 ? null : random.Next(6) != 0 && program.Length > 0 && Enumerable.Range(0, open.Options.Length).Select(index => (index, Rank: Rank(open.Options[index]))).Where(row => row.Rank < 100).ToArray() is { Length: > 0 } leads
                    ? leads.OrderBy(row => row.Rank + random.Next(2) + Math.Min(40, Answers.GetValueOrDefault(at + open.Options[row.index].Source.MessageId) / 8)).ThenBy(_ => random.Next()).First().index : random.Next(3) == 0 ? random.Next(open.Options.Length)
                    : Enumerable.Range(0, open.Options.Length).OrderBy(index => Answers.GetValueOrDefault(at + open.Options[index].Source.MessageId)).ThenBy(_ => random.Next()).First();
                if (pick is { } index) Answers.AddOrUpdate(at + open.Options[index].Source.MessageId, 1, (_, count) => count + 1);
                if (_told && _goals.Any(row => row.Program == program)) Console.WriteLine($"    talk {target.Variable} {Path.GetFileNameWithoutExtension(program)}: {string.Join(' ', open.Options.Select((row, index) => $"{(index == pick ? "*" : "")}{row.Source.MessageId}>{row.Source.TargetProcedureIndex}:{Rank(row)}"))}");
                player.Doors.Respond(open, pick);
                if (player.TakeBarter()) Shop();
            }
            Learn();
        }

        private void Settle()
        {
            try
            {
                player.Doors.AbandonConversation();
                if (player.TakeTalk() is { } caller && !Ended && player.Combat.Active != true)
                {
                    if (player.Actors.Contains(caller)) player.Actors.Talk(caller, called: true); else player.Animations.UseOn(caller, 11);
                    if (_told) Console.WriteLine($"    calls {target.Variable} {(player.Actors.Program(caller) ?? player.Animations.Program(caller))?.Identity}: open {player.Doors.Conversation is not null}");
                    Converse();
                }
                _ = player.TakeWorldMap();
                _ = player.TakeBarter();
                _ = player.TakeTravel();
                player.PendingFilms.Clear();
                if (player.Combat.Active == true && player.Combat.PendingStrike is null) player.Combat.EndByScript();
                player.SettleConsequences();
            }
            catch (Exception error) when (Expected(error)) { Stop("settle", error); }
            if (player.Concluded) Reached.GetOrAdd(ClassicQuestPlan.Ending, _ => []).TryAdd(1, new(Path.GetFileNameWithoutExtension(player.MapPath), 1, _events, style));
            foreach (var (variable, value) in player.Doors.Globals)
            {
                if (_known.TryGetValue(variable, out var before) && before == value) continue;
                _known[variable] = value;
                if (value is > 0 and <= 20 && !Archive.ContainsKey((variable, value))) _new.Add((variable, value));
                if (_tracked.Contains(variable)) Reached.GetOrAdd(variable, _ => []).TryAdd(value, new(Path.GetFileNameWithoutExtension(player.MapPath), value, _events, style));
            }
        }

        private void Stop(string kind, Exception error)
        {
            if (error.Message.StartsWith("There is nobody left", StringComparison.Ordinal)) return;
            if (error.Message.StartsWith("Specified method") || error.Message.StartsWith("Arithmetic") || error.Message.StartsWith("Sequence contains")) error = new NotSupportedException(string.Join(' ', error.StackTrace!.Split('\n').Take(7).Select(line => line.Trim())));
            Stops.AddOrUpdate($"[{kind}] {Path.GetFileNameWithoutExtension(player.MapPath)}: {error.Message}"[..Math.Min(430, $"[{kind}] {Path.GetFileNameWithoutExtension(player.MapPath)}: {error.Message}".Length)], 1, (_, count) => count + 1);
        }
    }

    private static bool Expected(Exception error) => error is InvalidDataException or InvalidOperationException or NotSupportedException or
        FileNotFoundException or OverflowException or KeyNotFoundException or ArgumentException;
    private static IFalloutClassicOwnedSource Open(string install, string campaign) => campaign == "fallout-1"
        ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
}
