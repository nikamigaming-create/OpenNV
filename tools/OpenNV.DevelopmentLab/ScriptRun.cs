using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

/// <summary>
/// Runs every line of every script of the owned game: object, quest and effect scripts, conversation results, quest stages, terminals and
/// packages. Each command is carried out and each condition worked out by itself, whichever branch it sits in, on the game's own world with
/// nobody at the keyboard. What refuses is named with the reason. Bodies, menus and sounds are answered for, so this proves the script side.
/// </summary>
internal static class ScriptRun
{
    private sealed class Engine(HashSet<string> known) : IFalloutScriptEngine
    {
        public double? Ask(string question, FalloutFormKey target, FalloutFormKey? form, double number) => known.Contains(question) ? 0 : null;
        public bool Do(string operation, FalloutFormKey target, IReadOnlyList<FalloutFormKey> forms, IReadOnlyList<double> numbers) => known.Contains(operation);
    }

    internal static int Run(FalloutPluginStack records, string root, string executable, int part, int parts)
    {
        HashSet<string> Known(params string[] files) => [.. files.SelectMany(file => Directory.GetFiles(Path.Combine(root, "runtime", "src"), file, SearchOption.AllDirectories))
            .Where(file => Path.GetFileName(file) != "FalloutCompiledScriptCommands.cs").SelectMany(file => Regex.Matches(File.ReadAllText(file), "\"([A-Za-z_0-9]+)\"").Select(match => match.Groups[1].Value.ToLowerInvariant()))];
        var driver = Known("RuntimeNativeOpeningStageDriver.Commands.cs");
        var engine = new Engine(Known("RuntimeNativeOpeningStageDriver.Engine.cs", "RuntimeCoordinator.ScriptEngine.cs"));
        var player = records.RuntimeFormKey(0x14);
        FalloutFormKey? somebody = null;
        // The first thing of each kind that stands somewhere in the world speaks for its kind.
        var placed = new Dictionary<FalloutFormKey, FalloutFormKey>();
        foreach (var record in records.EffectiveRecords())
        {
            if (record.Signature is not ("REFR" or "ACHR" or "ACRE") || (record.Flags & 0x20) != 0) continue;
            if (record.ReadSubrecords().FirstOrDefault(field => field.Signature == "NAME").Data is { Length: 4 } basis)
                placed.TryAdd(record.Plugin.AdjustFormId(BitConverter.ToUInt32(basis.Span)), record.FormKey);
            if (record.Signature == "ACHR") somebody ??= record.FormKey;
        }
        var bearers = new Dictionary<FalloutFormKey, FalloutPluginRecord>();
        var carried = new Dictionary<FalloutFormKey, FalloutFormKey>();
        var effects = new HashSet<FalloutFormKey>();
        foreach (var record in records.EffectiveRecords())
        {
            if (record.Signature is "REFR" or "ACHR" or "ACRE" or "CELL" or "LAND" or "NAVM" or "INFO") continue;
            foreach (var field in record.ReadSubrecords().Where(field => field.Signature == "SCRI" && field.Data.Length == 4))
                if (record.Plugin.AdjustOptionalFormId(BitConverter.ToUInt32(field.Data.Span)) is { } script)
                    if (record.Signature == "QUST") bearers[script] = record;
                    else if (record.Signature == "MGEF") effects.Add(script);
                    else if (placed.TryGetValue(record.FormKey, out var stands)) bearers.TryAdd(script, records.GetEffective(stands));
                    else carried.TryAdd(script, record.FormKey);
        }
        var refusals = new Dictionary<string, (int Lines, HashSet<FalloutFormKey> Scripts, List<string> Examples)>();
        int scripts = 0, lines = 0, refused = 0, unplaced = 0, filled = 0, empty = 0;
        var globals = FalloutGlobalState.Read(records);
        var clock = new FalloutGameTime(globals, FalloutGameTimeBindings.Read(records), FalloutCalendar.Read(executable));
        clock.InitializeNewGame();

        var skills = FalloutNativeTagSkillResolver.ResolveSkills(records);
        var index = 0;
        var conditions = false;
        foreach (var record in records.EffectiveRecords())
        {
            if (record.Signature is not ("SCPT" or "INFO" or "QUST" or "TERM" or "PACK" or "PERK" or "IDLE")) continue;
            var fields = record.ReadSubrecords().ToArray();
            if (!fields.Any(field => field.Signature == "SCTX")) continue;
            if (index++ % parts != part) continue;
            var owner = record.Signature switch
            {
                "SCPT" => bearers.GetValueOrDefault(record.FormKey),
                "QUST" => record,
                _ => records.GetEffective(somebody!.Value),
            };
            using var world = new FalloutReferenceWorld(records);
            // Something no map holds is put beside somebody, as a script or a hand would.
            if (owner is null && carried.TryGetValue(record.FormKey, out var item))
                try { owner = records.GetEffective(records.RuntimeFormKey(world.Place(item, world.PlacementNow(somebody!.Value)))); }
                catch (Exception error) when (error is NotSupportedException or InvalidDataException) { }
            if (owner is null)
            {
                unplaced++;
                owner = records.GetEffective(somebody!.Value);
            }
            var inventory = new FalloutPlayerInventory(1);
            var quests = new FalloutQuestState(records);
            var notices = inventory.Notifications;
            double Zero(FalloutFormKey _, string name) => 1;
            var questScripts = new FalloutQuestScripts(records, quests, new HashSet<FalloutFormKey>(), inventory, globals, references: world);
            var stages = new FalloutQuestStages(records, quests, (_, _, _) => [], _ => 0);
            world.InventoryAcquisition = new(records, world, inventory, quests, questScripts, () => stages, () => 5, globals);
            world.BindPlayerInventory(inventory);
            world.Selecting = (() => 5, globals);
            using var sounds = world.Sounds.Bind(sound => ["sound.wav"], request => new(new("sound.wav", "check", new string('0', 64), 1), () => { }, _ => { }, () => { }), true);
            var here = world.PlacementNow(somebody!.Value);
            world.BindPlayerAppearance(() => new(false, null, null, null));
            world.Detection.Bind(_ => here, _ => FalloutDetectionProcessLevel.High);
            world.BindTalking(_ => false);
            world.TransientExplosions.Prepare = request => new(here, (_, done, _) => done(), () => { });
            world.TransientExplosions.Standing = _ => here;
            var executor = new FalloutReferenceScripts(records, world, quests, new((_, _) => false, _ => { }, _ => 0, _ => false, Zero, _ => false, globals,
                (source, bindings, command, arguments) =>
                {
                    if (!driver.Contains(command.Split('.')[^1].ToLowerInvariant())) throw new NotSupportedException($"{command.Split('.')[^1]} has no owner.");
                }, _ => false, (_, _) => false, new(), (_, _) => 1000, _ => false, (_, _, _) => { }, (_, _) => false, () => 5, () => false, () => false, _ => 0,
                (actor, name, _) => 1, (_, _, _, _) => { }, new(records, world, inventory, () => 5, globals), new(records, notices), (_, _) => 0, () => { }, _ => null, _ => 0,
                new(records, skills), (_, _) => false, () => false, _ => { }, clock, _ => false, _ => 1, _ => 0, _ => false, RewardKarma: _ => { }, Engine: engine,
                CountStatistic: _ => { }, PlayerPlacement: () => here, UnitsToMetres: () => 1f / 70))
            { RefuseNobody = true };
            if (!conditions)
            {
                conditions = true;
                executor.AnswerConditions();
                var foe = placed.Values.First(key => key != somebody && records.GetEffective(key).Signature == "ACHR");
                world.Get(somebody!.Value).Engagement = new(foe);
                if (part == 0) ConditionRun.Run(records, new(records, quests, world)
                {
                    Globals = globals,
                    Hour = () => 12,
                    RandomPercent = () => 50,
                    ActorValue = (_, _) => 1,
                    ItemCount = (_, _) => 0,
                    Equipped = (_, _) => false,
                    WeaponInList = (_, _) => false,
                    HasPerk = (_, _) => false,
                    CurrentPackage = _ => null,
                    IsDead = _ => false,
                    Distance = (_, _) => 0,
                    HeadingAngle = (_, _) => 0,
                    HealthPercentage = _ => 1,
                    Sitting = _ => 0,
                    Sleeping = _ => 0,
                    SameCell = (_, _) => false,
                    InCell = (_, _) => false,
                    Interior = _ => false,
                    InCombat = _ => false,
                    Sneaking = _ => false,
                    WeaponOut = _ => false,
                    WeaponAnimationType = _ => 0,
                    OpenState = _ => 0,
                    InZone = (_, _) => false,
                    PlayerPlacement = () => here,
                    UnitsToMetres = () => 1f / 70,
                    Vampire = () => 0,
                    PlayerFemale = () => false,
                }, world, somebody.Value, foe);
                world.Get(somebody.Value).Engagement = null;
                // Everybody with a lasting place takes their hourly turn twice, all in one world.
                if (part == 0)
                {
                    var thinkers = FalloutRoutineIndex.Read(records, default).Thinkers;
                    int turns = 0, lost = 0;
                    var clockwork = System.Diagnostics.Stopwatch.StartNew();
                    double longest = 0;
                    foreach (var actor in thinkers.Concat(thinkers))
                    {
                        var before = clockwork.Elapsed.TotalMilliseconds;
                        try
                        {
                            if (world.IsEnabled(actor))
                            {
                                turns++;
                                executor.ThinkUnseen(actor, 1 / 60d);
                            }
                        }
                        catch (FalloutScriptNoReferenceException) { /* in the game such a turn simply ends */ }
                        catch (Exception error) when (FalloutReferenceWorld.RoutineFault(error))
                        {
                            lost++;
                            Console.WriteLine($"FAR LOST {actor} {error.Message}");
                        }
                        longest = Math.Max(longest, clockwork.Elapsed.TotalMilliseconds - before);
                    }
                    Console.WriteLine($"FAR thinkers={thinkers.Count} turns={turns} lost={lost} milliseconds={clockwork.Elapsed.TotalMilliseconds:f0} longest={longest:f1}");
                    if (Environment.GetEnvironmentVariable("OPENNV_ONLY_FAR") == "1") return 0;
                }
            }
            FalloutScriptEffectLocals? locals = null;
            // A script that nothing in the game bears keeps its variables to itself here.
            var strays = record.Signature == "SCPT" && FalloutScriptLocals.AttachedScript(records, records.GetEffective(owner.Signature == "QUST" ? owner.FormKey : world.Get(owner.FormKey).Base))?.FormKey != record.FormKey;
            foreach (var (own, source) in Pieces(record.Signature, fields))
            {
                scripts++;
                foreach (var line in Lines(source))
                {
                    lines++;
                    for (var tries = 0; ; tries++) try
                        {
                            if (strays || effects.Contains(record.FormKey))
                                executor.ExecuteActiveEffect(owner.FormKey, record, FalloutGameModeProgram.Read("begin Result\n" + line + "\nend", "Result"), locals ??= new(record));
                            else executor.ExecutePiece(owner, record, own, line);
                            break;
                        }
                        // Nobody is in the variable when a line runs by itself; put somebody there and try again.
                        catch (FalloutScriptNoReferenceException nobody) when (tries < 3)
                        {
                            filled++;
                            try { executor.ExecutePiece(owner, record, own, $"set {nobody.Variable} to {(tries == 0 ? "GetSelf" : "player")}"); }
                            catch (Exception error) when (error is not OutOfMemoryException)
                            {
                                empty++;
                                break;
                            }
                        }
                        catch (Exception error) when (error is not OutOfMemoryException)
                        {
                            refused++;
                            var deepest = error;
                            while (deepest.InnerException is { } inner) deepest = inner;
                            var reason = error.GetType().Name + ": " + Regex.Replace(Regex.Replace(deepest.Message, "\\w+\\.es[mp]:[0-9a-f]{6}|\\(placed\\):[0-9a-f]+", "#"), "\\d+", "n");
                            if (!refusals.TryGetValue(reason, out var row)) refusals.Add(reason, row = (0, [], []));
                            // Where it was refused, for whoever goes to mend it.
                            if (row.Examples.Count == 0 && Environment.GetEnvironmentVariable("OPENNV_RUN_STACK") is not null)
                                row.Examples.Add(string.Join(" < ", (deepest.StackTrace ?? "").Split('\n').Take(7).Select(frame => Regex.Match(frame, @"(\w+\.\w+)\(.*?(:line \d+)?\r?$") is { Success: true } at ? at.Groups[1].Value + at.Groups[2].Value.Replace(":line ", ":") : "?")));
                            row.Scripts.Add(record.FormKey);
                            if (row.Examples.Count < 4) row.Examples.Add($"{record.Signature} {record.FormKey} {line.Replace("\n", " / ")}");
                            refusals[reason] = row with { Lines = row.Lines + 1 };
                            break;
                        }
                }
            }
        }
        foreach (var (reason, row) in refusals.OrderByDescending(row => row.Value.Lines))
        {
            Console.WriteLine($"REFUSED\t{row.Lines}\t{row.Scripts.Count}\t{reason}");
            foreach (var example in row.Examples) Console.WriteLine($"    {example}");
        }
        Console.WriteLine($"RUN\tscripts={scripts}\tlines={lines}\trefused={refused}\treasons={refusals.Count}\tunplaced={unplaced}\tfilled={filled}\tempty={empty}");
        return 0;
    }

    // Each text with the references that stand beside it. A record may hold several: a stage's log entries, a terminal's choices.
    private static IEnumerable<(IReadOnlyList<FalloutPluginSubrecord> Fields, string Source)> Pieces(string signature, FalloutPluginSubrecord[] fields)
    {
        var start = 0;
        for (var index = 0; index < fields.Length; index++)
        {
            if (fields[index].Signature == "SCHR") start = index;
            if (fields[index].Signature != "SCTX") continue;
            var end = index + 1;
            while (end < fields.Length && fields[end].Signature is "SCRO" or "SCRV" or "SLSD" or "SCVR") end++;
            var own = signature == "SCPT" ? fields : fields[start..end];
            yield return (own, FalloutDialogueTopic.ScriptText(fields[index].Data.Span));
        }
    }

    // Every command by itself, and every condition with nothing inside it.
    private static IEnumerable<string> Lines(string source)
    {
        foreach (var raw in source.Split('\n'))
        {
            var line = FalloutGameModeProgram.StripComment(raw).Trim();
            if (line.Length == 0) continue;
            var word = Regex.Match(line, "^[A-Za-z_]+").Value.ToLowerInvariant();
            if (word is "scn" or "scriptname" or "begin" or "end" or "endif" or "else" or "short" or "long" or "int" or "float" or "ref" or "reference" or "return" or "loop") continue;
            if (word is "if" or "elseif") yield return "if " + line[(word.Length)..].Trim() + "\nendif";
            else if (word == "while") yield return "if " + line[5..].Trim() + "\nendif";
            else yield return line;
        }
    }
}
