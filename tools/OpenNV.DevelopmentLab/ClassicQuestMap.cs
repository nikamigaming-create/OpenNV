using System.Collections.Concurrent;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Which programs set and ask about each campaign variable, where they stand, and which of their instructions have run.</summary>
internal sealed class ClassicQuestMap
{
    internal sealed record Setter(string Program, ClassicIntProcedure Procedure, int Offset, int? Value);
    private const ushort Read = 0x80c5, Write = 0x80c6, If = 0x802f, While = 0x8030;
    private readonly Dictionary<string, ClassicIntProgram> _programs = new(StringComparer.Ordinal);
    private readonly Dictionary<int, HashSet<string>> _readers = [];
    private readonly Dictionary<string, HashSet<int>> _reads = new(StringComparer.Ordinal);
    private readonly Dictionary<int, List<Setter>> _setters = [];
    private readonly Dictionary<string, HashSet<string>> _places = new(StringComparer.Ordinal);
    internal string[] Maps { get; }
    internal ClassicQuestPlan Plan { get; }

    internal ClassicQuestMap(ClassicMapCatalog catalog)
    {
        // The unused demo map is broken as shipped.
        Maps = [.. catalog.Maps.Where(map => !map.EndsWith("junkdemo.map", StringComparison.Ordinal) && (catalog.Campaign == "fallout-1" || catalog.MapIndex(map) != int.MaxValue))];
        foreach (var map in Maps)
        {
            var level = catalog.Load(map);
            foreach (var thing in level.Objects.TopLevelObjects) Shelve(thing, map, level);
            var header = level.Map.MapScriptIndex > 0 ? [level.Map.MapScriptIndex - 1] : Array.Empty<int>();
            foreach (var script in level.BoundScripts.Select(row => row.ScriptProgramIndex).Concat(header).Distinct())
            {
                ClassicIntProgram program;
                try { program = catalog.Script(catalog.ScriptPath(script)).Program; }
                catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { continue; }
                if (_programs.TryAdd(program.Identity, program)) Index(program);
                if (!_places.TryGetValue(program.Identity, out var places)) _places.Add(program.Identity, places = []);
                places.Add(map);
            }
        }
        // Programs that arrive with a created character or a carried item stand on no map of their own.
        _present.UnionWith(_places.Keys);
        var standing = _places.Keys.ToArray();
        var arrivals = new Dictionary<int, string>();
        for (var script = 0; script < 2000; script++)
            try
            {
                var program = catalog.Script(catalog.ScriptPath(script)).Program;
                arrivals[script] = program.Identity;
                if (_programs.TryAdd(program.Identity, program))
                {
                    Index(program);
                    _places.Add(program.Identity, []);
                }
            }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException or ArgumentException or IndexOutOfRangeException) { }
        // They stand wherever the program that brings them does.
        for (var grown = true; grown;)
        {
            grown = false;
            foreach (var (script, makers) in _created)
                if (arrivals.TryGetValue(script, out var name))
                    foreach (var maker in makers.Where(_present.Contains).ToArray())
                    {
                        grown |= _present.Add(name);
                        foreach (var map in _places[maker].ToArray()) grown |= _places[name].Add(map);
                    }
        }
        var numbered = new Dictionary<int, string>();
        for (var number = 0; number < 200; number++)
            try { numbered[number] = catalog.ResolveMap(number); }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { }
        Plan = new(_programs, _places, _present, arrivals.GetValueOrDefault) { MapName = numbered.GetValueOrDefault };
        Plan.Standing.UnionWith(standing);
        var definitions = new ClassicItemDefinitions(catalog);
        for (var pid = 1; pid < 600; pid++)
            try
            {
                if (definitions.Read(pid) is { Script: not -1, Subtype: not 1 } kind)
                {
                    if (!_bound.TryGetValue(kind.Script & 0xffffff, out var pids)) _bound.Add(kind.Script & 0xffffff, pids = []);
                    pids.Add(pid);
                }
            }
            catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException or ArgumentException or IndexOutOfRangeException) { }
        foreach (var (script, pids) in _bound) if (arrivals.TryGetValue(script, out var used)) Plan.Bearers[used] = pids;
        foreach (var (pid, maps) in _shelves) Plan.ItemPlaces[pid] = maps;
        foreach (var (variable, value) in ClassicCampaignInitialization.Variables(catalog.Read("data/vault13.gam", out _), "GAME_GLOBAL_VARS")) Plan.Initial[variable] = value;
        // Reputation, kill counts, town standing and the map entry are the engine's to write.
        Plan.Engine.UnionWith(catalog.Campaign == "fallout-1" ? [.. Enumerable.Range(0, 7), 32, 33, 34, 35, 155, 158, 159] : [0, 10, .. Enumerable.Range(1, 9), 27, 28, 29, .. Enumerable.Range(47, 19)]);
    }

    private readonly Dictionary<int, HashSet<string>> _shelves = [];
    private readonly Dictionary<(string Map, int Pid), int> _authored = [];
    /// <summary>How many places on a map hold this item in a new campaign.</summary>
    internal int Authored(string map, int pid) => _authored.GetValueOrDefault((map, pid));
    private readonly Dictionary<int, HashSet<int>> _bound = [];
    private void Shelve(OpenNV.Runtime.Content.Fallout1NativeMapObject thing, string map, ClassicMapLevel level)
    {
        if ((uint)thing.Pid >> 24 == 0 && thing.ScriptId != uint.MaxValue && thing.Prototype.Subtype != 1)
            foreach (var slot in level.BoundScripts.Where(row => row.ScriptId == thing.ScriptId && row.ObjectId == thing.ObjectId))
            {
                if (!_bound.TryGetValue(slot.ScriptProgramIndex, out var pids)) _bound.Add(slot.ScriptProgramIndex, pids = []);
                pids.Add(thing.Pid);
            }
        if ((uint)thing.Pid >> 24 == 0)
        {
            if (!_shelves.TryGetValue(thing.Pid, out var maps)) _shelves.Add(thing.Pid, maps = []);
            maps.Add(map);
            _authored[(map, thing.Pid)] = Authored(map, thing.Pid) + 1;
        }
        foreach (var inside in thing.Inventory) Shelve(inside, map, level);
    }

    // Programs a script brings into the world with a new character or thing.
    private readonly Dictionary<int, HashSet<string>> _created = [];
    private readonly HashSet<string> _present = new(StringComparer.Ordinal);

    /// <summary>The places that can carry a variable to this value in the game as shipped: programs that stand on a map, or that another program brings in.</summary>
    internal IEnumerable<Setter> Finishers(int variable, int wanted) => Setters(variable).Where(row => (row.Value is null || row.Value >= wanted) && _present.Contains(row.Program));

    private readonly ConcurrentDictionary<string, HashSet<int>[]> _calls = new(StringComparer.Ordinal);
    private HashSet<int>[] Calls(ClassicIntProgram program) => _calls.GetOrAdd(program.Identity, _ => [.. program.ProcedureOrder.Select(procedure =>
        procedure.Instructions.Select((_, at) => ClassicQuestPlan.Called(procedure.Instructions, at)).Where(row => row is > 0 && row < program.ProcedureOrder.Count).Select(row => row!.Value).ToHashSet())]);

    /// <summary>Whether a procedure, or one it leads straight to, has never run.</summary>
    internal bool Fresh(string program, int procedure)
    {
        if (!_programs.TryGetValue(program, out var known) || (uint)procedure >= known.ProcedureOrder.Count) return false;
        var seen = Ran(program);
        bool Unseen(int index) => known.ProcedureOrder[index].Instructions is [var first, ..] && seen[first.Offset] == 0;
        return Unseen(procedure) || Calls(known)[procedure].Any(Unseen);
    }

    /// <summary>Every item a program looks for in somebody's hands or pockets.</summary>
    internal HashSet<int> Wanted { get; } = [];

    /// <summary>Whether a character's death is what would set this variable.</summary>
    internal bool SettlesByDeath(int variable, string program) => Setters(variable).Any(row => row.Program == program &&
        (row.Procedure.Name.Equals("destroy_p_proc", StringComparison.OrdinalIgnoreCase) || _dies.Contains(program) && !row.Procedure.Name.StartsWith("Node", StringComparison.OrdinalIgnoreCase)));
    private readonly HashSet<string> _dies = new(StringComparer.Ordinal);

    private void Index(ClassicIntProgram program)
    {
        var reads = _reads[program.Identity] = [];
        foreach (var procedure in program.ProcedureOrder)
            for (var index = 1; index < procedure.Instructions.Count; index++)
            {
                var step = procedure.Instructions[index];
                if (step.Opcode is 0x810d or 0x80ba && procedure.Instructions[index - 1].Operand is > 0 and < 1000 and var sought) Wanted.Add(sought);
                if (step.Operand is > 0 and < 1000 and var compared && procedure.Instructions[index - 1].Opcode == 0x8100) Wanted.Add(compared);
                if (step.Opcode == 0x80b7 && procedure.Instructions[index - 1].Operand is > 0 and var arrives)
                {
                    if (!_created.TryGetValue(arrives - 1, out var makers)) _created.Add(arrives - 1, makers = []);
                    makers.Add(program.Identity);
                }
                if (step.Operand == 18 && procedure.Instructions[index - 1].Opcode == 0x80c7) _dies.Add(program.Identity);
                if (step.Opcode == Read && procedure.Instructions[index - 1].Operand is { } asked)
                {
                    reads.Add(asked);
                    if (!_readers.TryGetValue(asked, out var readers)) _readers.Add(asked, readers = []);
                    readers.Add(program.Identity);
                }
                if (step.Opcode != Write) continue;
                // Walk back over whatever computes the value; the variable is the number just before it.
                var at = index - 1;
                for (var need = 1; at >= 0 && need > 0; at--)
                {
                    var row = procedure.Instructions[at];
                    if (row.Operand is not null)
                    {
                        need--;
                        continue;
                    }
                    var (takes, gives) = row.Opcode switch
                    {
                        0x80c1 or 0x80c3 or 0x80c5 or 0x8012 or 0x8032 or 0x8045 or 0x8046 => (1, 1),
                        >= 0x8033 and <= 0x8043 or 0x80b4 or 0x80ca or 0x80aa or 0x810b or 0x80ba => (2, 1),
                        0x80bf or 0x80bc or 0x80f6 or 0x80ea or 0x80bd => (0, 1),
                        _ => (0, -1),
                    };
                    if (gives < 0)
                    {
                        at = -1;
                        break;
                    }
                    need += takes - gives;
                }
                if (at < 0 || procedure.Instructions[at].Operand is not { } name) continue;
                if (!_setters.TryGetValue(name, out var setters)) _setters.Add(name, setters = []);
                setters.Add(new(program.Identity, procedure, step.Offset, at == index - 2 ? procedure.Instructions[index - 1].Operand : null));
            }
    }

    internal IReadOnlyList<Setter> Setters(int variable) => _setters.GetValueOrDefault(variable) ?? [];
    internal IEnumerable<string> SettingMaps(int variable) => Setters(variable).SelectMany(row => _places[row.Program]).Distinct();
    internal IEnumerable<string> AskingMaps(int variable) => (_readers.GetValueOrDefault(variable) ?? []).SelectMany(row => _places[row]).Distinct();

    /// <summary>The variables a quest's own programs ask about, and those the programs that set them ask about.</summary>
    internal HashSet<int> Related(int variable)
    {
        var first = Setters(variable).SelectMany(row => _reads[row.Program]).ToHashSet();
        first.UnionWith(first.ToArray().SelectMany(Setters).Where(row => _reads[row.Program].Count < 12).SelectMany(row => _reads[row.Program]).ToArray());
        first.Add(variable);
        return first;
    }

    // What ran, one byte for each program offset: 1 ran, 2 a condition held, 4 it did not.
    private readonly ConcurrentDictionary<string, byte[]> _ran = new(StringComparer.Ordinal);
    private byte[] Ran(string program) => _ran.GetOrAdd(program, name => new byte[(_programs.TryGetValue(name, out var known) ? known.Instructions.Keys.Max() : 200000) + 8]);

    internal ClassicIntExplorer Watch() => new Watcher(this);
    private sealed class Watcher(ClassicQuestMap map) : ClassicIntExplorer
    {
        private string _name = "";
        private byte[] _seen = [];
        private byte[] Seen(string program)
        {
            if (!ReferenceEquals(program, _name))
            {
                _name = program;
                _seen = map.Ran(program);
            }
            return _seen;
        }
        internal override void Visit(string program, int offset)
        {
            var seen = Seen(program);
            if (offset < seen.Length) seen[offset] |= 1;
        }
        internal override bool Decide(string program, int offset, bool condition)
        {
            var seen = Seen(program);
            if (offset < seen.Length) seen[offset] |= (byte)(condition ? 2 : 4);
            return condition;
        }
    }

    internal void Load(string path)
    {
        if (!File.Exists(path)) return;
        foreach (var line in File.ReadLines(path))
            if (line.Split('\t') is [var name, var text])
            {
                var known = Ran(name);
                var earlier = Convert.FromBase64String(text);
                for (var index = 0; index < Math.Min(known.Length, earlier.Length); index++) known[index] |= earlier[index];
            }
    }
    internal void Save(string path) => File.WriteAllLines(path, _ran.Select(row => row.Key + "\t" + Convert.ToBase64String(row.Value)));

    /// <summary>For each place that would set this variable to the wanted value, the condition that has never let a run through.</summary>
    internal IEnumerable<string> Blocked(int variable, int wanted)
    {
        foreach (var site in Setters(variable).OrderByDescending(row => row.Value ?? wanted))
        {
            var seen = Ran(site.Program);
            var where = $"{Path.GetFileName(site.Program)}:{site.Procedure.Name}@{site.Offset:x}={site.Value?.ToString() ?? "?"} on {string.Join(',', _places[site.Program].Take(3).Select(Path.GetFileNameWithoutExtension))}";
            if (seen[site.Offset] != 0)
            {
                yield return where + " ran";
                continue;
            }
            var steps = site.Procedure.Instructions;
            if (steps.All(row => seen[row.Offset] == 0))
            {
                yield return where + " never entered";
                foreach (var line in Edge(site)) yield return "    " + line;
                continue;
            }
            var gate = -1;
            for (var index = 0; index < steps.Count && steps[index].Offset < site.Offset; index++)
                if (steps[index].Opcode is If or While && (seen[steps[index].Offset] & 1) != 0 && (seen[steps[index].Offset] & 6) is 2 or 4) gate = index;
            yield return where + (gate < 0 ? " entered, no single condition" : $" waits on [{((seen[steps[gate].Offset] & 2) == 0 ? "never true" : "never false")}] {Condition(steps, gate)}");
        }
    }

    // Where the way to a procedure nobody ever entered begins: the last lines that ran, and what held them back.
    private IEnumerable<string> Edge(Setter site)
    {
        var program = _programs[site.Program];
        var order = program.ProcedureOrder.ToList();
        var seen = Ran(site.Program);
        var known = new HashSet<int> { order.IndexOf(site.Procedure) };
        var wave = new Queue<int>(known);
        var told = 0;
        while (wave.TryDequeue(out var index) && told < 6)
            for (var from = 0; from < order.Count; from++)
            {
                var steps = order[from].Instructions;
                for (var at = 0; at < steps.Count; at++)
                {
                    if (ClassicQuestPlan.Called(steps, at) != index) continue;
                    if (seen[steps[at].Offset] != 0)
                    {
                        told++;
                        yield return $"{order[from].Name}@{steps[at].Offset:x} offered {order[index].Name}, never taken";
                        continue;
                    }
                    if (seen[steps[0].Offset] == 0)
                    {
                        if (known.Add(from)) wave.Enqueue(from);
                        continue;
                    }
                    var gate = -1;
                    for (var step = 0; step < at; step++)
                        if (steps[step].Opcode is If or While && (seen[steps[step].Offset] & 1) != 0 && (seen[steps[step].Offset] & 6) is 2 or 4) gate = step;
                    told++;
                    yield return $"{order[from].Name}@{steps[at].Offset:x} to {order[index].Name} waits on " + (gate < 0 ? "?" : $"[{((seen[steps[gate].Offset] & 2) == 0 ? "never true" : "never false")}] {Condition(steps, gate)}");
                }
            }
        if (told == 0) yield return "nothing that ran leads there";
    }

    private static readonly Dictionary<int, string> Names = new()
    {
        [0x80c1] = "lvar",
        [0x80c3] = "mvar",
        [0x80c5] = "gvar",
        [0x80bf] = "dude",
        [0x80bc] = "self",
        [0x80ca] = "stat",
        [0x80aa] = "skill",
        [0x8106] = "inven",
        [0x80f3] = "trait",
        [0x80ba] = "carries",
        [0x810d] = "carries",
        [0x8108] = "count",
        [0x80fa] = "action_skill",
        [0x80c0] = "used",
        [0x8100] = "pid",
        [0x80d3] = "distance",
        [0x80dc] = "sees",
        [0x80ac] = "roll",
        [0x80af] = "success",
        [0x80b0] = "critical",
        [0x80fb] = "state",
        [0x8101] = "map",
        [0x80f6] = "hour",
        [0x80ec] = "elevation",
        [0x80d4] = "tile",
        [0x8033] = "==",
        [0x8034] = "!=",
        [0x8035] = "<=",
        [0x8036] = ">=",
        [0x8037] = "<",
        [0x8038] = ">",
        [0x803e] = "and",
        [0x803f] = "or",
        [0x8040] = "&",
        [0x8041] = "|",
        [0x8045] = "not",
        [0x8012] = "var",
        [0x8032] = "local",
        [0x810b] = "rule",
        [0x8151] = "caps",
        [0x8147] = "caps",
        [0x80f7] = "param",
        [0x80bd] = "source",
    };
    private static string Condition(IReadOnlyList<ClassicIntInstruction> steps, int gate) =>
        string.Join(' ', steps.Skip(Math.Max(0, gate - 14)).Take(Math.Min(14, gate)).Select(row => row.Operand?.ToString() ?? Names.GetValueOrDefault(row.Opcode, row.Opcode.ToString("x"))));
}
