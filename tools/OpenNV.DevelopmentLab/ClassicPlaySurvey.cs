using System.Collections.Concurrent;
using System.Text.Json;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>
/// First sends every source event to every scripted object of every MAP and walks the conversations, with real
/// conditions. Then enters every procedure not yet covered and takes the less travelled side of each branch.
/// It proves which instructions the engine has executed. Forced branches reach states play may never reach, so
/// their stops are listed apart, and none of this says how a scene unfolds.
/// </summary>
internal static partial class ClassicPlaySurvey
{
    private sealed class Explorer : ClassicIntExplorer
    {
        internal static readonly ConcurrentDictionary<(string Program, int Offset), int> Seen = [];
        private static readonly ConcurrentDictionary<(string Program, int Offset, bool Side), int> Sides = [];
        internal bool Forced;
        internal int Fresh;
        internal override void Visit(string program, int offset)
        {
            if (Seen.AddOrUpdate((program, offset), 1, (_, count) => count + 1) == 1) Fresh++;
        }
        internal override bool Decide(string program, int offset, bool condition)
        {
            var side = !Forced ? condition
                : Sides.GetValueOrDefault((program, offset, true)) is var yes && Sides.GetValueOrDefault((program, offset, false)) is var no && yes != no ? yes < no : condition;
            Sides.AddOrUpdate((program, offset, side), 1, (_, count) => count + 1);
            return side;
        }
    }

    private static readonly ConcurrentDictionary<string, (int Count, string Example)> Stops = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<string, (int Count, string Example)> ForcedStops = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<string, ClassicIntProgram> Programs = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<string, int> Replies = new(StringComparer.Ordinal);
    // A procedure that stopped gaining ground, and how often each handler has met real conditions.
    private static readonly ConcurrentDictionary<(string Program, int Procedure), byte> Exhausted = [];
    private static readonly ConcurrentDictionary<(string Program, int Action), int> Natural = [];
    private static int _events, _turns, _sessions;
    private static long _begin, _arrive;

    internal static int Run(string install, string campaign, string contractPath, double seconds, string[] only)
    {
        // Coverage can continue from an earlier run of the same build: state=<file>.
        var memory = only.FirstOrDefault(row => row.StartsWith("state=", StringComparison.Ordinal))?[6..];
        only = only.Where(row => !row.StartsWith("state=", StringComparison.Ordinal)).ToArray();
        if (memory is not null && File.Exists(memory))
            foreach (var line in File.ReadLines(memory))
                switch (line.Split('\t'))
                {
                    case ["seen", var program, var offset]:
                        Explorer.Seen[(program, int.Parse(offset))] = 1;
                        break;
                    case ["dry", var program, var procedure]:
                        Exhausted[(program, int.Parse(procedure))] = 0;
                        break;
                    case ["event", var program, var action, var count]:
                        Natural[(program, int.Parse(action))] = int.Parse(count);
                        break;
                }
        using var document = JsonDocument.Parse(File.ReadAllBytes(contractPath));
        var contract = ClassicRetailRandomContract.Parse(document.RootElement);
        ClassicCombatContracts? rules = null;
        if (campaign == "fallout-2")
            using (var skill = JsonDocument.Parse(File.ReadAllBytes("runtime/config/classic-skill-fo2-1.02-v1.json")))
                rules = new(ClassicSkillContract.Parse(skill.RootElement));
        string[] maps;
        using (var source = Open(install, campaign)) using (var catalog = new ClassicMapCatalog(source, campaign))
            maps = catalog.Maps.Where(map => only.Length == 0 || only.Contains(Path.GetFileNameWithoutExtension(map))).ToArray();
        // Rounds revisit every map, so late rounds build on branches other maps already covered.
        var workers = Math.Clamp(Environment.ProcessorCount / 3, 1, 9);
        var deadline = System.Diagnostics.Stopwatch.StartNew();
        // An unfinished map goes to the back of the line, so every map is met before any is met twice.
        const double slice = 1.2;
        var pending = new ConcurrentQueue<string>(maps);
        var unfinished = maps.Length;
        Task.WaitAll(Enumerable.Range(0, workers).Select(worker => Task.Factory.StartNew(() =>
        {
            using var source = Open(install, campaign);
            using var catalog = new ClassicMapCatalog(source, campaign);
            var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out _))[0];
            var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId,
                premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null);
            var explorer = new Explorer();
            ClassicIntExplorer.Current = explorer;
            while (deadline.Elapsed.TotalSeconds < seconds && pending.TryDequeue(out var next))
                if (Visit(() => ClassicPlayerSession.Begin(catalog, choice, contract, combatContracts: rules), next, slice, explorer)) Interlocked.Decrement(ref unfinished);
                else pending.Enqueue(next);
        }, TaskCreationOptions.LongRunning)).ToArray());
        if (memory is not null)
            File.WriteAllLines(memory, [.. Explorer.Seen.Keys.Select(row => $"seen\t{row.Program}\t{row.Offset}"), .. Exhausted.Keys.Select(row => $"dry\t{row.Program}\t{row.Procedure}"),
                .. Natural.Select(row => $"event\t{row.Key.Program}\t{row.Key.Action}\t{row.Value}")]);
        foreach (var (shape, (count, example)) in Stops.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"{count,6} {shape} :: {example}");
        foreach (var (shape, (count, example)) in ForcedStops.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"  forced {count,6} {shape} :: {example}");
        var total = Programs.Values.Sum(program => program.ProcedureOrder.Sum(row => row.Instructions.Count));
        var seen = Programs.Values.Sum(program => program.ProcedureOrder.SelectMany(row => row.Instructions).Count(row => Explorer.Seen.ContainsKey((program.Identity, row.Offset))));
        foreach (var program in Programs.Values.Select(program => (program.Identity, Missed: program.ProcedureOrder.Select(row => (row.Name,
                Count: row.Instructions.Count(step => !Explorer.Seen.ContainsKey((program.Identity, step.Offset))))).Where(row => row.Count > 0).OrderByDescending(row => row.Count).ToArray()))
            .OrderByDescending(row => row.Missed.Sum(part => part.Count)).Take(12))
            Console.WriteLine($"  least run {program.Identity}: {string.Join(' ', program.Missed.Take(6).Select(row => $"{row.Name}={row.Count}"))}");
        Console.WriteLine($"  time starting={_begin / (double)System.Diagnostics.Stopwatch.Frequency:0}s arriving={_arrive / (double)System.Diagnostics.Stopwatch.Frequency:0}s of {seconds * workers:0}s");
        Console.WriteLine($"OPENNV_CLASSIC_PLAY campaign={campaign} maps={maps.Length} unfinished={unfinished} programs={Programs.Count} instructions={total} executed={seen} share={100.0 * seen / Math.Max(1, total):0.0}% " +
            $"events={_events} turns={_turns} sessions={_sessions} stops={Stops.Values.Sum(row => row.Count)} kinds={Stops.Count} forcedKinds={ForcedStops.Count}");
        return Stops.IsEmpty ? 0 : 2;
    }

    private static bool Visit(Func<ClassicPlayerSession> begin, string map, double seconds, Explorer explorer)
    {
        var clock = System.Diagnostics.Stopwatch.StartNew();
        ClassicPlayerSession player;
        bool Restart()
        {
            // Startup and arrival always follow the real conditions.
            explorer.Forced = false;
            try
            {
                player = Enter(begin, map);
                return true;
            }
            catch (Exception error) when (Expected(error))
            {
                Stop(map, "entry", error, false);
                return false;
            }
        }
        player = null!;
        if (!Restart()) return true;
        var rows = player.Level.Objects.TopLevelObjects.Where(row => row.ScriptId != uint.MaxValue).Select(row => row.Serial).ToArray();
        // Real conditions first: every handler a few times, on different objects and maps.
        foreach (var serial in rows)
            foreach (var action in Order(player.Choice.Campaign, player.Actors.Contains(serial)))
            {
                if (Program(player, serial) is not { } program || action != 11 && !ClassicIntEvents.HasHandler(program, player.Choice.Campaign, action)) continue;
                if (Natural.GetValueOrDefault((program.Identity, action)) >= (action == 11 ? 6 : 3)) continue;
                if (clock.Elapsed.TotalSeconds >= seconds) return false;
                Natural.AddOrUpdate((program.Identity, action), 1, (_, count) => count + 1);
                Play(player, map, serial, action, program, null, explorer);
                if (Over(player) && !Restart()) return true;
            }
        // Two objects with one program are the same proof.
        var done = new HashSet<string>(StringComparer.Ordinal);
        var used = 0;
        foreach (var serial in rows)
        {
            if (Program(player, serial) is not { } program || !done.Add(program.Identity)) continue;
            for (var index = 1; index < program.ProcedureOrder.Count; index++)
            {
                var procedure = program.ProcedureOrder[index];
                if (procedure.ArgumentCount > 0 || Exhausted.ContainsKey((program.Identity, index))) continue;
                var action = Enumerable.Range(1, player.Choice.Campaign == "fallout-2" ? 27 : 23).FirstOrDefault(value => ClassicIntExportNames.Equal(ClassicIntEvents.Name(player.Choice.Campaign, value), procedure.Name), 11);
                var dry = 0;
                while (procedure.Instructions.Any(step => !Explorer.Seen.ContainsKey((program.Identity, step.Offset))))
                {
                    if (clock.Elapsed.TotalSeconds >= seconds) return false;
                    var before = explorer.Fresh;
                    explorer.Forced = true;
                    Play(player, map, serial, action, program, index, explorer);
                    explorer.Forced = false;
                    if ((Over(player) || ++used % 300 == 0 || Program(player, serial) is null) && !Restart()) return true;
                    if (explorer.Fresh == before)
                    {
                        if (++dry == 4)
                        {
                            Exhausted[(program.Identity, index)] = 0;
                            break;
                        }
                    }
                    else dry = 0;
                }
            }
        }
        return true;
    }

    private static bool Over(ClassicPlayerSession player) => player.HitPoints <= 0 || player.Combat.Phase == ClassicCombatPhase.Defeated;

    private static ClassicIntProgram? Program(ClassicPlayerSession player, int serial)
    {
        if (player.Actors.Destroyed(player.MapPath, serial)) return null;
        if (player.Actors.Program(serial) is not null && !player.Actors.Contains(serial)) return null;
        var program = player.Actors.Program(serial) ?? player.Animations.Program(serial) ?? player.Doors.Program(serial);
        if (program is not null) Programs.TryAdd(program.Identity, program);
        return program;
    }

    private static ClassicPlayerSession Enter(Func<ClassicPlayerSession> begin, string map)
    {
        Interlocked.Increment(ref _sessions);
        var clock = System.Diagnostics.Stopwatch.GetTimestamp();
        var player = begin();
        Interlocked.Add(ref _begin, System.Diagnostics.Stopwatch.GetTimestamp() - clock);
        clock = System.Diagnostics.Stopwatch.GetTimestamp();
        if (map != player.MapPath)
        {
            var level = player.Residents.Load(map).Map;
            player.ChangeLevel(map, level.EnteringElevation, level.EnteringTile, level.EnteringRotation);
        }
        player.SettleConsequences();
        Interlocked.Add(ref _arrive, System.Diagnostics.Stopwatch.GetTimestamp() - clock);
        return player;
    }

    // Death comes last: it retires the script.
    private static IEnumerable<int> Order(string campaign, bool actor)
    {
        int[] shared = [21, 3, 6, 7, 8, 4, 23, 22, 14];
        return actor ? [.. shared, 11, 12, 13, .. campaign == "fallout-2" ? new[] { 24, 26, 27 } : [], 18] : [.. shared, 18];
    }

    private static void Play(ClassicPlayerSession player, string map, int serial, int action, ClassicIntProgram program, int? procedure, Explorer explorer)
    {
        Interlocked.Increment(ref _events);
        var actor = player.Actors.Contains(serial);
        try
        {
            // What is used on what only matters to its two events.
            player.Doors.Applied = action switch { 7 => (serial + 1, Held(player, serial), -1), 8 => (serial + 1, 0, serial % 18), _ => null };
            if (procedure is { } index)
            {
                if (actor) player.Actors.Offer(serial, action, index);
                else if (!player.Animations.Offer(serial, action, index) && !player.Doors.Offer(serial, action, index)) return;
                player.Doors.Respond(player.Doors.Conversation!, 0);
            }
            else if (action == 11)
            {
                if (!actor || player.Combat.Dead(serial)) return;
                player.Actors.Talk(serial, called: true);
            }
            else if (actor) player.Actors.Dispatch(serial, action, fixedParameter: action is 22 or 13 ? serial % 9 : null, sourceObject: ClassicFighter.Player);
            else if (player.Animations.Contains(serial)) player.Animations.UseOn(serial, action);
            else player.Doors.Send(serial, action);
            Converse(player, program);
        }
        catch (Exception error) when (Expected(error))
        {
            Stop(map + " " + program.Identity, procedure is { } at ? program.ProcedureOrder[at].Name : ClassicIntEvents.Name(player.Choice.Campaign, action), error, explorer.Forced);
        }
        finally { player.Doors.Applied = null; }
        var forced = explorer.Forced;
        explorer.Forced = false;
        player.Doors.AbandonConversation();
        player.Actors.ForgetFailure(serial);
        player.Animations.ForgetFailure(serial);
        _ = player.TakeTravel();
        _ = player.TakeWorldMap();
        _ = player.TakeBarter();
        _ = player.TakeTalk();
        player.PendingFilms.Clear();
        try
        {
            if (player.Combat.Active == true && player.Combat.PendingStrike is null) player.Combat.EndByScript();
            player.SettleConsequences();
        }
        catch (Exception error) when (Expected(error)) { Stop(map, "consequence", error, forced); }
    }

    private static int Held(ClassicPlayerSession player, int serial) =>
        player.Inventory.ScriptEquipment().Everything(ClassicFighter.Player) is { Count: > 0 } carried ? carried[serial % carried.Count].ObjectHandle : 0;

    private static void Converse(ClassicPlayerSession player, ClassicIntProgram program)
    {
        for (var turn = 0; turn < 80 && player.Doors.Conversation is { } open; turn++)
        {
            Interlocked.Increment(ref _turns);
            var at = $"{program.Identity}:{string.Join('/', open.Replies.Select(row => row.Id))}:";
            // The least used answer comes next, so every answer gets its turn.
            int? pick = open.Options.Length == 0 ? null : Enumerable.Range(0, open.Options.Length)
                .OrderBy(index => Replies.GetValueOrDefault(at + open.Options[index].Source.MessageId)).First();
            if (pick is { } index) Replies.AddOrUpdate(at + open.Options[index].Source.MessageId, 1, (_, count) => count + 1);
            player.Doors.Respond(open, pick);
        }
    }

    private static void Stop(string map, string lane, Exception error, bool forced)
    {
        if (error is NotSupportedException && error.Message.StartsWith("Specified method")) error = new NotSupportedException(string.Join(' ', error.StackTrace!.Split('\n').Take(4).Select(line => line.Trim())));
        var reason = Reason().Match(error.Message) is { Success: true } match ? match.Groups[1].Value : Numbers().Replace(Names().Replace(error.Message, "*"), "#");
        if (forced) lane = "";
        (forced ? ForcedStops : Stops).AddOrUpdate($"[{lane}] {reason}", (1, $"{map} {error.Message} {(error.Message.Contains("scripts/") ? "" : error.StackTrace!.Split('\n')[0].Trim())}"), (_, row) => (row.Count + 1, row.Example));
    }

    private static bool Expected(Exception error) => error is InvalidDataException or InvalidOperationException or NotSupportedException or
        FileNotFoundException or OverflowException or KeyNotFoundException or ArgumentException;
    private static IFalloutClassicOwnedSource Open(string install, string campaign) => campaign == "fallout-1"
        ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
    [GeneratedRegex(@"failed: .*:0x[0-9a-fA-F]+:(.+?)\.?$")] private static partial Regex Reason();
    [GeneratedRegex(@"maps/\w+\.map|(?:scripts|art|sound)[/\\][\w/\\]+\.\w+")] private static partial Regex Names();
    [GeneratedRegex(@"-?\d+")] private static partial Regex Numbers();
}
