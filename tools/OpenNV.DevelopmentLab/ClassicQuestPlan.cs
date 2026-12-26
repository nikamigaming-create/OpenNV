using System.Collections.Concurrent;
using OpenNV.Runtime.Campaigns.Classic;

/// <summary>One thing a program's condition asks for: a remembered value or one flag of it, items in the player's pockets, or a skill or trait of the player's.</summary>
internal sealed record ClassicNeed(char Kind, string Scope, int Index, ushort Compare, int Amount, bool Holds)
{
    internal bool Met(int value) => Holds == Compare switch
    {
        0x8033 => value == Amount,
        0x8034 => value != Amount,
        0x8035 => value <= Amount,
        0x8036 => value >= Amount,
        0x8037 => value < Amount,
        0x8038 => value > Amount,
        Flag => (value & Amount) != 0,
        _ => value != 0,
    };
    // The search compares these all the time.
    private readonly int _hash = HashCode.Combine(Kind, Scope, Index, Compare, Amount, Holds);
    public override int GetHashCode() => _hash;
    public bool Equals(ClassicNeed? other) => ReferenceEquals(this, other) || other is not null && _hash == other._hash && Kind == other.Kind && Index == other.Index
        && Compare == other.Compare && Amount == other.Amount && Holds == other.Holds && Scope == other.Scope;
    internal const ushort Flag = 0x8040;
    /// <summary>Whether this is about the campaign or a pocket rather than something one program keeps for itself.</summary>
    internal bool Shared => Kind is 'g' or 'i' or 'b';
    /// <summary>What a condition between two fixed numbers asks for when it never holds.</summary>
    internal static readonly ClassicNeed Impossible = new('!', "", 0, 0x8033, 1, true);
    /// <summary>Whether the player's own ability decides this. No program can set it.</summary>
    internal bool Ability => Kind is 's' or 't';
    /// <summary>Whether it is the player who has to be somewhere: on a square of the world map, or near a hex.</summary>
    internal bool Going => Kind is 'w' or 'd' or 'h';
    /// <summary>Whether this is about arriving somewhere for the first time, which happens in every new campaign but only once.</summary>
    internal bool Arrival => Kind == 'f';
    private static readonly string[] Signs = ["==", "!=", "<=", ">=", "<", ">"];
    public override string ToString() => Kind == 'i' ? $"{(Holds ? "" : "not ")}carry {(Amount > 1 ? Amount + " of " : "")}{Index}" :
        $"{(Kind == 'g' ? "" : Kind + ":" + Path.GetFileNameWithoutExtension(Scope) + ".")}{Index}{(Holds ? "" : " not")} {(Compare is >= 0x8033 and <= 0x8038 ? Signs[Compare - 0x8033] + " " + Amount : Compare == Flag ? $"has {Amount:x}" : "set")}";
}

/// <summary>
/// Works backwards from a finished quest: which assignments would finish it, which conditions stand in front of each,
/// and which earlier assignments would meet those. Built from the shipped programs alone.
/// </summary>
internal sealed class ClassicQuestPlan
{
    // Flags are what an assignment adds to a value it otherwise keeps, and Clears what it takes away.
    internal sealed record Site(string Program, int Procedure, int Offset, int? Value, int Flags = 0, int Clears = 0)
    {
        private readonly int _hash = HashCode.Combine(Program, Offset);
        public override int GetHashCode() => _hash;
        public bool Equals(Site? other) => ReferenceEquals(this, other) || other is not null && _hash == other._hash && Offset == other.Offset && Value == other.Value && Program == other.Program;
        internal bool Meets(ClassicNeed need) => Value is { } value ? need.Met(value) : need.Compare != ClassicNeed.Flag || Flags == 0 && Clears == 0 || ((need.Holds ? Flags : Clears) & need.Amount) != 0;
    }
    private sealed record Node(ushort Op, int Constant, Node[] Parts);

    private readonly Dictionary<string, ClassicIntProgram> _programs;
    private readonly Dictionary<string, HashSet<string>> _places;
    private readonly IReadOnlySet<string> _present;
    private readonly Dictionary<(char Kind, string Scope, int Index), List<Site>> _sites = [];
    private readonly Dictionary<string, List<(int From, int Offset)>[]> _callers = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<(string, int), ClassicNeed[][]> _gates = [];
    internal Dictionary<int, HashSet<string>> ItemPlaces { get; } = [];
    /// <summary>The items that run a program when used, by program.</summary>
    internal Dictionary<string, HashSet<int>> Bearers { get; } = [];
    /// <summary>Programs some map starts with. Any other has to be brought in by a script first.</summary>
    internal HashSet<string> Standing { get; } = [];
    /// <summary>The campaign variables this program changes when its owner dies, apart from the player's own record.</summary>
    internal HashSet<int> Tolls(string program) => _tolls.GetOrAdd(program, name => !_programs.TryGetValue(name, out var code) ? [] :
        [.. _sites.Where(row => row.Key is { Kind: 'g', Index: > 47 }).Where(row => row.Value.Any(site => site.Program == name && code.ProcedureOrder[site.Procedure].Name.Equals("destroy_p_proc", StringComparison.OrdinalIgnoreCase))).Select(row => row.Key.Index)]);
    private readonly ConcurrentDictionary<string, HashSet<int>> _tolls = [];
    /// <summary>The map a script calls by this number.</summary>
    internal Func<int, string?> MapName { get; init; } = _ => null;
    private readonly Dictionary<int, List<Site>> _makers = [];
    // Some program makes an item whose kind it works out as it goes.
    private bool _loose;

    // How many values each question takes from the stack. Every one of them leaves one answer.
    private static int? Takes(ushort op) => op switch
    {
        0x80bf or 0x80bc or 0x80bd or 0x80be or 0x80c7 or 0x80f6 or 0x80ea or 0x80f7 or 0x80fa or 0x811b or 0x8128 or 0x8118 or 0x8119 or 0x8101 or 0x80c0 => 0,
        0x80c1 or 0x80c3 or 0x80c5 or 0x8012 or 0x8032 or 0x8014 or 0x8045 or 0x8046 or 0x80a4 or 0x80af or 0x80b0 or 0x80fb or 0x8100 or 0x80d4 or 0x80ec or 0x814b or 0x8147 or 0x8138 or 0x80c8 or 0x80c9 => 1,
        >= 0x8033 and <= 0x8043 or 0x8105 or 0x80ca or 0x80aa or 0x80b4 or 0x80ba or 0x810d or 0x80d3 or 0x80d2 or 0x80dc or 0x8106 or 0x810b => 2,
        0x80ac or 0x80ab or 0x80f3 or 0x80a7 or 0x80d5 => 3,
        0x80e1 => 4,
        _ => null,
    };

    internal ClassicQuestPlan(Dictionary<string, ClassicIntProgram> programs, Dictionary<string, HashSet<string>> places, IReadOnlySet<string> present, Func<int, string?> arrival)
    {
        void Note((char, string, int) key, Site site)
        {
            if (!_sites.TryGetValue(key, out var known)) _sites.Add(key, known = []);
            known.Add(site);
        }
        (_programs, _places, _present) = (programs, places, present);
        var timers = new List<(string Owner, Site Site)>();
        var bearers = new Dictionary<string, HashSet<string>>();
        var computed = new List<(string Program, int Procedure, int Offset, Node? Pid)>();
        foreach (var (name, program) in programs)
        {
            var order = program.ProcedureOrder;
            var callers = _callers[name] = [.. order.Select(_ => new List<(int, int)>())];
            for (var procedure = 0; procedure < order.Count; procedure++)
            {
                var steps = order[procedure].Instructions;
                for (var at = 0; at < steps.Count; at++)
                {
                    if (Called(steps, at) is > 0 and var called && called < order.Count) callers[called].Add((procedure, steps[at].Offset));
                    if (steps[at].Opcode switch { 0x8005 => 1, 0x811f or 0x8121 => 2, _ => 0 } is > 0 and var before && (at < before || steps[at - before].Operand is null)) _opaque.Add(name);
                    if (steps[at].Opcode == 0x80b7)
                    {
                        // create_object(pid, hex, floor, script)
                        var made = at - 1;
                        Node? pid = null;
                        for (var part = 0; part < 4; part++)
                        {
                            pid = Parse(steps, ref made);
                            if (part == 0 && pid is { Op: 0, Constant: > 0 and var script } && arrival(script - 1) is { } brought) Note(('b', brought, 0), new(name, procedure, steps[at].Offset, 1));
                        }
                        if (pid is { Op: 0 })
                        {
                            if (!_makers.TryGetValue(pid.Constant, out var makers)) _makers.Add(pid.Constant, makers = []);
                            makers.Add(new(name, procedure, steps[at].Offset, pid.Constant));
                        }
                        else if (present.Contains(name)) computed.Add((name, procedure, steps[at].Offset, pid));
                    }
                    if (steps[at].Opcode == 0x80f0)
                    {
                        // add_timer_event(object, delay, number): its own program hears of it, or somebody else's.
                        var set = at - 1;
                        if (Parse(steps, ref set) is { } number && Parse(steps, ref set) is not null && Parse(steps, ref set) is { } owner)
                            timers.Add((owner.Op == 0x80bc ? name : owner is { Op: 0x8014, Parts: [{ Op: 0 } shared] } ? "x" + External(name, shared.Constant) : "*", new(name, procedure, steps[at].Offset, number.Op == 0 ? number.Constant : null)));
                    }
                    if (steps[at].Opcode == 0x8146)
                    {
                        if (!_sites.TryGetValue(('g', "", Ending), out var endings)) _sites.Add(('g', "", Ending), endings = []);
                        endings.Add(new(name, procedure, steps[at].Offset, 1));
                    }
                    if (steps[at].Opcode is not (0x80c2 or 0x80c4 or 0x80c6 or 0x8013 or 0x8015)) continue;
                    var back = at - 1;
                    var last = Parse(steps, ref back);
                    var first = last is null ? null : Parse(steps, ref back);
                    if (first is null)
                    {
                        // Unreadable arithmetic: any number just before it may be the variable, and it may get any value.
                        if (steps[at].Opcode == 0x80c6)
                            foreach (var row in steps.Skip(Math.Max(0, at - 16)).Take(Math.Min(16, at)).Where(row => row.Operand is >= 0 and < 3000))
                            {
                                if (!_sites.TryGetValue(('g', "", row.Operand!.Value), out var guesses)) _sites.Add(('g', "", row.Operand.Value), guesses = []);
                                guesses.Add(new(name, procedure, steps[at].Offset, null));
                            }
                        continue;
                    }
                    // A program's own variable is named after its value, the others before it.
                    var (index, value) = steps[at].Opcode is 0x8013 or 0x8015 ? (last!, first) : (first, last!);
                    if (steps[at].Opcode == 0x8015 && index.Op == 0 && value.Op == 0x80bc)
                    {
                        var known = "x" + External(name, index.Constant);
                        if (!bearers.TryGetValue(known, out var selves)) bearers.Add(known, selves = []);
                        selves.Add(name);
                    }
                    if (index.Op != 0)
                    {
                        if (present.Contains(name)) Unread.Add($"variable {name}:{order[procedure].Name}@{steps[at].Offset:x}");
                        continue;
                    }
                    var key = steps[at].Opcode switch { 0x80c6 => ('g', "", index.Constant), 0x80c4 => ('m', "", index.Constant), 0x80c2 => ('l', name, index.Constant), 0x8015 => ('x', External(name, index.Constant), 0), _ => ('v', name, index.Constant) };
                    if (!_sites.TryGetValue(key, out var sites)) _sites.Add(key, sites = []);
                    sites.Add(new(name, procedure, steps[at].Offset, value.Op == 0 ? value.Constant : value.Op == 0x80bc ? 1 : null,
                        value.Op == 0x8041 ? value.Parts.FirstOrDefault(part => part.Op == 0)?.Constant ?? 0 : 0,
                        // Scripts write everything but a flag as minus one less that flag.
                        value.Op == 0x8040 ? value.Parts.Select(part => part is { Op: 0x803a, Parts: [{ Op: 0 } all, { Op: 0 } flag] } ? ~(all.Constant - flag.Constant) : part.Op == 0 ? ~part.Constant : 0).FirstOrDefault(bits => bits != 0) : 0));
                }
            }
        }
        // A shared name stands for whoever put itself there.
        foreach (var (owner, site) in timers)
            foreach (var hearer in bearers.TryGetValue(owner, out var selves) ? [.. selves] : new[] { owner.StartsWith('x') && !programs.ContainsKey(owner) ? "*" : owner }) Note(('p', hearer, 0), site);
        if (_opaque.Count > 0) Console.WriteLine($"  computed calls: {string.Join(' ', _opaque.Select(Path.GetFileNameWithoutExtension))}");
        foreach (var (name, procedure, offset, node) in computed)
        {
            if ((node is null ? null : Values(name, procedure, node)) is not { } kinds)
            {
                _loose = true;
                Unread.Add($"{name}:{programs[name].ProcedureOrder[procedure].Name}@{offset:x}");
                continue;
            }
            foreach (var kind in kinds)
            {
                if (!_makers.TryGetValue(kind, out var makers)) _makers.Add(kind, makers = []);
                makers.Add(new(name, procedure, offset, kind));
            }
        }
    }

    // Programs on one map share these by name.
    private string External(string program, int reference) => _programs[program].IdentifierReferences.TryGetValue(reference, out var name) ? name.ToLowerInvariant() : program + reference;

    // Every item a worked-out kind can come to, or null when that cannot be told.
    private HashSet<int>? Values(string name, int procedure, Node node, int depth = 0)
    {
        if (depth > 6) return null;
        // Another of something that is already in the world is no new kind.
        if (node.Op == 0x8100) return [];
        if (node.Op == 0x8032 && node.Parts[0].Op == 0)
        {
            var steps = _programs[name].ProcedureOrder[procedure].Instructions;
            HashSet<int> found = [];
            var stored = false;
            for (var at = 1; at < steps.Count; at++)
            {
                if (steps[at].Opcode != 0x8031 || steps[at - 1].Operand != node.Parts[0].Constant) continue;
                var back = at - 2;
                stored = true;
                if ((Parse(steps, ref back) is { } value ? Values(name, procedure, value, depth + 1) : null) is not { } kinds) return null;
                found.UnionWith(kinds);
            }
            // Handed over by whoever called it, or listed at the start: some number written in this program.
            if (!stored || _callers[name][procedure].Count > 0) found.UnionWith(_programs[name].ProcedureOrder.SelectMany(row => row.Instructions).Where(row => row.Operand is not null).Select(row => row.Operand!.Value));
            return found;
        }
        if (node.Op == 0) return [node.Constant];
        if (node.Op is 0x8012 or 0x80c5 or 0x80c1 && node.Parts[0].Op == 0)
        {
            var key = node.Op switch { 0x8012 => ('v', name, node.Parts[0].Constant), 0x80c5 => ('g', "", node.Parts[0].Constant), _ => ('l', name, node.Parts[0].Constant) };
            var sites = _sites.GetValueOrDefault(key) ?? [];
            return sites.Any(row => row.Value is null) ? null : [0, .. sites.Select(row => row.Value!.Value)];
        }
        if (node.Op == 0x80b4 && node.Parts is [{ Op: 0 } low, { Op: 0 } high] && high.Constant - low.Constant is >= 0 and < 1000) return [.. Enumerable.Range(low.Constant, high.Constant - low.Constant + 1)];
        if (node.Op is 0x8039 or 0x803a && Values(name, procedure, node.Parts[0], depth + 1) is { } left && Values(name, procedure, node.Parts[1], depth + 1) is { } right)
            return [.. left.SelectMany(first => right.Select(second => node.Op == 0x8039 ? first + second : first - second))];
        return null;
    }
    internal List<string> Unread { get; } = [];
    /// <summary>Stands for the closing pictures, which no campaign variable records.</summary>
    internal const int Ending = 900000;
    internal string[] EndingMaps => [.. (_sites.GetValueOrDefault(('g', "", Ending)) ?? []).SelectMany(row => _places[row.Program]).Distinct()];

    // The procedure an instruction hands on: straight before a call, or before the last argument of an answer.
    internal static int? Called(IReadOnlyList<ClassicIntInstruction> steps, int at) => steps[at].Operand is { } procedure
        && (at + 1 < steps.Count && steps[at + 1].Opcode == 0x8005 || at + 2 < steps.Count && steps[at + 2].Opcode is 0x811f or 0x8121) ? procedure : null;

    private static Node? Parse(IReadOnlyList<ClassicIntInstruction> steps, ref int at)
    {
        if (at < 0) return null;
        var step = steps[at--];
        if (step.Operand is { } constant) return new(0, constant, []);
        // A call without arguments: where to come back to, no arguments, which procedure.
        if (step.Opcode == 0x8005)
        {
            if (at < 3 || steps[at].Operand is not { } called || steps[at - 1].Operand != 0 || steps[at - 2].Opcode != 0x800d || steps[at - 3].Operand is null) return null;
            at -= 4;
            return new(0x8005, 0, [new(0, called, [])]);
        }
        if (Takes(step.Opcode) is not { } takes) return null;
        var parts = new Node[takes];
        for (var index = takes - 1; index >= 0; index--) if (Parse(steps, ref at) is { } part) parts[index] = part; else return null;
        if (step.Opcode == 0x8046 && parts[0].Op == 0) return new(0, -parts[0].Constant, []);
        if (step.Opcode is >= 0x8033 and <= 0x8038 && parts[0].Op == 0 && parts[1].Op == 0)
        {
            var (left, right) = (parts[0].Constant, parts[1].Constant);
            return new(0, step.Opcode switch { 0x8033 => left == right, 0x8034 => left != right, 0x8035 => left <= right, 0x8036 => left >= right, 0x8037 => left < right, _ => left > right } ? 1 : 0, []);
        }
        return new(step.Opcode, 0, parts);
    }

    // The conditions a run must pass to reach an instruction inside its own procedure.
    // Each entry is met by any one of its needs.
    private ClassicNeed[][] Gates(string name, int procedure, int offset) => _gates.GetOrAdd((name, offset), _ =>
    {
        var steps = _programs[name].ProcedureOrder[procedure].Instructions;
        var needs = new List<ClassicNeed[]>();
        // A reply is for wits of at least so much, or with a minus sign of at most so much.
        var here = 0;
        while (here < steps.Count && steps[here].Offset != offset) here++;
        if (here + 2 < steps.Count && steps[here].Operand is not null && steps[here + 2].Opcode == 0x8121)
        {
            var before = here - 1;
            if (Parse(steps, ref before) is not null && Parse(steps, ref before) is not null && Parse(steps, ref before) is { Op: 0 } wits)
                needs.Add([new('t', "", 4, wits.Constant < 0 ? (ushort)0x8035 : (ushort)0x8036, Math.Abs(wits.Constant), true)]);
        }
        for (var at = 1; at < steps.Count && steps[at].Offset < offset; at++)
        {
            if (steps[at].Opcode != 0x802f) continue;
            var back = at - 1;
            if (Parse(steps, ref back) is not { } condition || back < 0 || steps[back].Operand is not { } otherwise) continue;
            condition = Resolve(steps, at, condition);
            if (offset < otherwise)
            {
                needs.AddRange(Collect(name, condition, true));
                continue;
            }
            // Past the first branch: only inside the other one if that branch jumps beyond here.
            var target = 0;
            for (var next = at; next < steps.Count && steps[next].Offset < otherwise; next++)
                if (steps[next].Opcode == 0x8004 && next + 1 < steps.Count && steps[next + 1].Offset == otherwise && steps[next - 1].Operand is { } end) target = end;
            if (offset < target) needs.AddRange(Collect(name, condition, false));
        }
        // A value this very procedure has just given its own variable, unless something on the way here gives it another one.
        foreach (var known in needs.Where(row => row is [{ Kind: 'v', Holds: true }] && row[0].Scope == name).ToArray())
        {
            if (!_sites.TryGetValue(('v', name, known[0].Index), out var given)) continue;
            var earlier = given.Where(site => site.Procedure == procedure && site.Offset < offset).OrderBy(site => site.Offset).ToArray();
            var last = Array.FindLastIndex(earlier, site => site.Value is { } value && known[0].Met(value));
            if (last < 0 || Gates(name, procedure, earlier[last].Offset).Any(gate => !needs.Any(held => held.SequenceEqual(gate)))) continue;
            var ways = earlier[(last + 1)..].Select(site => Gates(name, procedure, site.Offset).Where(gate => gate.Length == 1 && !needs.Any(held => held.SequenceEqual(gate)))
                .Select(gate => new ClassicNeed(gate[0].Kind, gate[0].Scope, gate[0].Index, gate[0].Compare, gate[0].Amount, !gate[0].Holds)).ToArray()).ToArray();
            if (ways.Any(way => way.Length == 0)) continue;
            needs.Remove(known);
            needs.AddRange(ways);
        }
        return [.. needs.Select(row => row.Select(need => _same.GetOrAdd(need, need)).ToArray())];
    });
    private readonly ConcurrentDictionary<ClassicNeed, ClassicNeed> _same = [];

    // A name a procedure gives to something once, read back as that something.
    private static Node Resolve(IReadOnlyList<ClassicIntInstruction> steps, int before, Node node, int depth = 0)
    {
        if (depth > 4) return node;
        if (node.Op == 0x8032 && node.Parts[0].Op == 0)
        {
            var stores = Enumerable.Range(1, steps.Count - 1).Where(at => steps[at].Opcode == 0x8031 && steps[at - 1].Operand == node.Parts[0].Constant).ToArray();
            if (stores.Length != 1 || stores[0] >= before) return node;
            var back = stores[0] - 2;
            return Parse(steps, ref back) is { } value ? Resolve(steps, stores[0], value, depth + 1) : node;
        }
        // The same for a value the program keeps, when this very procedure has just worked it out from what is happening.
        if (node.Op == 0x8012 && node.Parts[0].Op == 0)
        {
            var stores = Enumerable.Range(1, steps.Count - 1).Where(at => steps[at].Opcode == 0x8013 && steps[at - 1].Operand == node.Parts[0].Constant).ToArray();
            if (stores.Length != 1 || stores[0] >= before) return node;
            var back = stores[0] - 2;
            return Parse(steps, ref back) is { Op: 0x8100 or 0x80fa or 0x80f7 } value ? value : node;
        }
        return node.Parts.Length == 0 ? node : node with { Parts = [.. node.Parts.Select(part => Resolve(steps, before, part, depth))] };
    }

    // What a procedure that answers yes or no has to find.
    private List<ClassicNeed[]> Answer(string name, int procedure, bool holds)
    {
        var steps = _programs[name].ProcedureOrder[procedure].Instructions;
        var yes = Enumerable.Range(0, Math.Max(0, steps.Count - 2)).Where(at => steps[at].Operand is not null and not 0 && steps[at + 1].Opcode == 0x800d && steps[at + 2].Opcode == 0x8019).ToArray();
        if (yes.Length != 1) return [];
        var gates = Gates(name, procedure, steps[yes[0]].Offset);
        return holds ? [.. gates] : gates.Any(row => row.Length != 1) || gates.Length == 0 ? [] : [[.. gates.Select(row => row[0] with { Holds = !row[0].Holds })]];
    }

    private List<ClassicNeed[]> Collect(string name, Node node, bool holds)
    {
        if (node.Op == 0) return node.Constant != 0 == holds ? [] : [[ClassicNeed.Impossible]];
        if (node.Op == 0x8045) return Collect(name, node.Parts[0], !holds);
        if (node.Op is 0x803e or 0x803f)
        {
            // A side that is always so decides nothing, or everything.
            if (node.Parts.Any(part => part.Op == 0 && part.Constant != 0 != (node.Op == 0x803e))) return holds == (node.Op == 0x803f) ? [] : [[ClassicNeed.Impossible]];
            if (node.Parts.FirstOrDefault(part => part.Op == 0) is { } certain) return Collect(name, node.Parts[ReferenceEquals(node.Parts[0], certain) ? 1 : 0], holds);
            var parts = node.Parts.Select(part => Collect(name, part, holds)).ToArray();
            // Both sides of a met "and" and of a failed "or" bind; otherwise either side will do, unless one is nothing this can judge.
            if (holds == (node.Op == 0x803e)) return [.. parts.SelectMany(row => row)];
            return parts.Any(row => row.Count == 0) ? [] : [[.. parts.SelectMany(row => row).SelectMany(row => row)]];
        }
        var (value, compare, amount) = node.Op is >= 0x8033 and <= 0x8038 && node.Parts[1].Op == 0 ? (node.Parts[0], node.Op, node.Parts[1].Constant) : (node, (ushort)0, 0);
        // A yes or no compared with a number is that yes or no, or its opposite.
        if (compare is 0x8033 or 0x8034 && amount is 0 or 1 && value.Op is >= 0x8033 and <= 0x8038 or 0x803e or 0x803f or 0x8045)
            return Collect(name, value, holds == (compare == 0x8033 == (amount == 1)));
        if (value.Op is 0x80ba or 0x810d && value.Parts[1].Op == 0 && value.Parts[0].Op == 0x80bf) return Pocket(value.Parts[1].Constant);
        if (value.Op == 0x8138 && value.Parts[0].Op == 0x80bf) return Pocket(41);
        List<ClassicNeed[]> Pocket(int pid)
        {
            var (least, more) = compare switch { 0x8033 => amount == 0 ? (1, false) : (amount, true), 0x8034 => amount == 0 ? (1, true) : (0, true), 0x8035 => (amount + 1, false), 0x8036 => (amount, true), 0x8037 => (amount, false), 0x8038 => (amount + 1, true), _ => (1, true) };
            return least < 1 ? [] : [[new('i', "", pid, 0x8036, least, holds == more)]];
        }
        // The item in the player's hand, and a roll against one of their skills.
        if (value is { Op: 0x8100, Parts: [{ Op: 0x80c0 }] } && compare == 0x8033) return holds ? [[new('i', "", amount, 0x8036, 1, true)]] : [];
        if (value is { Op: 0x80af, Parts: [{ Op: 0x80ac, Parts: [{ Op: 0x80bf or 0x80bd }, { Op: 0 } skill, { Op: 0 } help] }] } && compare == 0)
            return holds ? [[new('s', "", skill.Constant, 0x8036, Math.Clamp(60 - help.Constant, 1, 150), true)]] : [];
        if (value.Op is 0x80aa or 0x80ca && compare != 0 && value.Parts[1].Op == 0 && value.Parts[0].Op == 0x80bf)
            return [[new(value.Op == 0x80aa ? 's' : 't', "", value.Parts[1].Constant, compare, amount, holds)]];
        if (value.Op == 0x8040 && value.Parts.FirstOrDefault(part => part.Op == 0) is { Constant: not 0 } flag && value.Parts.FirstOrDefault(part => part.Op != 0) is { } whole
            && (compare == 0 || amount == 0 && compare is 0x8033 or 0x8034 or 0x8038 || amount == flag.Constant && (amount & amount - 1) == 0 && compare is 0x8033 or 0x8034))
        {
            // One flag among those a value holds.
            holds = compare is 0 or 0x8038 ? holds : holds == (compare == 0x8034 == (amount == 0));
            (value, compare, amount) = (whole, ClassicNeed.Flag, flag.Constant);
        }
        // The number a timer was set with.
        if (value.Op == 0x80f7 && compare != 0) return [[new('p', name, 0, compare, amount, holds)]];
        if (value is { Op: 0x80e1, Parts: [{ Op: 0, Constant: 105 }, { Op: 0 } across, { Op: 0 } down, _] }) return [[new('w', "", across.Constant * 10000 + down.Constant, compare, amount, holds)]];
        if (value.Op == 0x80d2 && compare != 0 && value.Parts.FirstOrDefault(part => part is { Op: 0, Constant: > 200 and < 40000 }) is { } hex) return [[new('d', "", hex.Constant, compare, amount, holds)]];
        if (value is { Op: 0x8005, Parts: [{ Op: 0 } asked] } && compare == 0) return Answer(name, asked.Constant, holds);
        // Whether a place is on the player's map.
        if (value is { Op: 0x810b, Parts: [{ Op: 0, Constant: 17 }, { Op: 0 } place] }) return [[new('a', "", place.Constant, compare == 0 ? (ushort)0x8034 : compare, amount, holds)]];
        if (value is { Op: 0x810b, Parts: [{ Op: 0, Constant: 14 }, _] }) return [[new('f', name, 0, compare, amount, holds)]];
        // The map the script finds itself on.
        if (value.Op == 0x8101 && compare is 0x8033 or 0x8034 && MapName(amount) is not null) return [[new('h', "", 0, 0x8033, amount, holds == (compare == 0x8033))]];
        if (value.Op == 0x8014 && value.Parts[0].Op == 0) return [[new('x', External(name, value.Parts[0].Constant), 0, compare, amount, holds)]];
        if (value.Op is not (0x80c1 or 0x80c3 or 0x80c5 or 0x8012) || value.Parts[0].Op != 0) return [];
        var kind = value.Op switch { 0x80c1 => 'l', 0x80c3 => 'm', 0x80c5 => 'g', _ => 'v' };
        return [[new(kind, kind == 'g' ? "" : name, value.Parts[0].Constant, compare, amount, holds)]];
    }

    /// <summary>What still stands between a world and an instruction, along the way in that asks for the least.</summary>
    // Whether somebody has to die for this to happen. That closes more doors than it opens.
    private readonly ConcurrentDictionary<Site, bool> _deadly = [];
    private bool Deadly(Site site) => _deadly.GetOrAdd(site, _ =>
    {
        var procedure = _programs[site.Program].ProcedureOrder[site.Procedure];
        if (procedure.Name.Equals("destroy_p_proc", StringComparison.OrdinalIgnoreCase)) return true;
        var steps = procedure.Instructions;
        for (var at = 1; at < steps.Count && steps[at].Offset < site.Offset; at++)
        {
            var back = at - 1;
            if (steps[at].Opcode == 0x802f && Parse(steps, ref back) is { Op: 0x8033, Parts: [{ Op: 0x80c7 }, { Op: 0, Constant: 18 }] } && back >= 0 && steps[back].Operand is { } otherwise && site.Offset < otherwise) return true;
        }
        return false;
    });

    // Programs that work out which procedure to call. Anything in them may be asked for.
    private readonly HashSet<string> _opaque = [];
    private static readonly HashSet<string> Events = [.. new[] { ("fallout-1", 24), ("fallout-2", 28) }.SelectMany(game => Enumerable.Range(0, game.Item2).Select(action => ClassicIntEvents.Name(game.Item1, action).ToLowerInvariant()))];

    // Whether the engine itself starts a procedure. One that nobody starts and nothing calls was left behind by its author.
    private bool Named(string program, int procedure) => procedure <= 1 || Events.Contains(_programs[program].ProcedureOrder[procedure].Name.ToLowerInvariant());
    // What nothing visibly calls may still be meant by a call that is worked out while the program runs, but that is a last resort.
    private bool Begins(string program, int procedure) => Named(program, procedure) ||
        _callers[program][procedure].Count == 0 && _opaque.Contains(program);

    // A procedure nothing in its own program ever asks for.
    private bool Orphan(Site site)
    {
        var order = _programs[site.Program].ProcedureOrder;
        var seen = new HashSet<int>();
        var wave = new Stack<int>([site.Procedure]);
        while (wave.TryPop(out var at))
        {
            if (at <= 1 || order[at].Name.EndsWith("_p_proc", StringComparison.OrdinalIgnoreCase)) return false;
            if (seen.Add(at)) foreach (var (from, _) in _callers[site.Program][at]) wave.Push(from);
        }
        return true;
    }

    private List<ClassicNeed> Missing(Site site, Func<ClassicNeed, bool?> met)
    {
        var best = new Dictionary<int, List<ClassicNeed>>();
        var wave = new PriorityQueue<(int Procedure, List<ClassicNeed> Needs), int>();
        List<ClassicNeed> Open(int procedure, int offset) => [.. Gates(site.Program, procedure, offset).Where(needs => needs.All(need => met(need) != true)).SelectMany(needs => needs).Distinct()];
        var start = Open(site.Procedure, site.Offset);
        wave.Enqueue((site.Procedure, start), start.Count);
        List<ClassicNeed>? root = null;
        while (wave.TryDequeue(out var at, out _))
        {
            if (!best.TryAdd(at.Procedure, at.Needs)) continue;
            var callers = _callers[site.Program][at.Procedure];
            if (Begins(site.Program, at.Procedure))
            {
                root = at.Needs;
                break;
            }
            foreach (var (from, offset) in callers)
                if (!best.ContainsKey(from))
                {
                    var needs = at.Needs.Union(Open(from, offset)).ToList();
                    wave.Enqueue((from, needs), needs.Count * 16 + best.Count);
                }
        }
        return root ?? [ClassicNeed.Impossible];
    }

    internal sealed record Step(ClassicNeed Goal, Site? Site, string[] Maps, bool Ready, int Depth);

    /// <summary>The assignments worth making next, and where. A ready one has nothing known in its way.</summary>
    internal List<Step> Next(int variable, int wanted, Func<ClassicNeed, bool?> met, int depth = 5)
    {
        var steps = new List<Step>();
        var seen = new HashSet<ClassicNeed>();
        // Nearest first, so a long tail of small talk never crowds out a campaign fact.
        var wave = new Queue<(ClassicNeed Goal, int Level)>();
        wave.Enqueue((new('g', "", variable, 0x8036, wanted, true), 0));
        while (wave.TryDequeue(out var next)) Expand(next.Goal, next.Level);
        return steps;

        void Expand(ClassicNeed goal, int level)
        {
            if (level > depth || !seen.Add(goal) || steps.Count > 1500) return;
            if (goal.Kind == 'i')
            {
                if (!goal.Holds) return;
                if (ItemPlaces.TryGetValue(goal.Index, out var shelves)) steps.Add(new(goal, null, [.. shelves], true, level));
                foreach (var maker in (_makers.GetValueOrDefault(goal.Index) ?? []).Where(row => _present.Contains(row.Program)))
                {
                    var before = Missing(maker, met);
                    steps.Add(new(goal, maker, [.. _places[maker.Program]], before.All(need => !need.Shared), level));
                    foreach (var need in before) wave.Enqueue((need, level + 1));
                }
                return;
            }
            foreach (var site in _sites.GetValueOrDefault((goal.Kind, goal.Kind == 'm' ? "" : goal.Scope, goal.Index)) ?? [])
            {
                // A map's variables are only shared by the programs that stand on it.
                if (goal.Kind == 'm' && !_places[site.Program].Overlaps(_places[goal.Scope])) continue;
                if (!site.Meets(goal) || !_present.Contains(site.Program)) continue;
                var missing = Missing(site, met);
                steps.Add(new(goal, site, [.. _places[site.Program]], missing.All(need => !need.Shared), level));
                foreach (var need in missing) wave.Enqueue((need, level + 1));
            }
        }
    }

    // Something to bring about: a need, one of several needs, or a run of one procedure. Any one offer brings it about, once all of its parts are.
    private sealed class Aim(ClassicNeed? need)
    {
        internal ClassicNeed? Need => need;
        internal readonly List<Offer> Offers = [];
        internal readonly List<Offer> Users = [];
        internal double Cost = Never;
        internal Offer? Best;
        internal string Name = "";
        internal (string Program, string Event) Root = ("", "");
        internal bool Begins;
    }
    private sealed record Offer(Aim Of, double Price, Site? Site, Aim[] Parts)
    {
        internal int Waiting = Parts.Length;
        internal double Sum = Price;
    }
    private const double Never = 1e6;

    /// <summary>
    /// The cheapest way from a world to a goal: an assignment costs one more than everything still missing in front of it,
    /// over every chain of calls and answers that leads to it. Gives that cost and the assignments on the way that can be made now.
    /// </summary>
    internal (double Cost, List<Step> Open, List<Site> Way, HashSet<(string Program, string Event)> Roots) Cheapest(int variable, int wanted, Func<ClassicNeed, bool?> ask, Func<object, double>? tired = null, Action<string>? explain = null, Func<int, string, bool>? bare = null)
    {
        const int Reach = 7, Memory = 2;
        var answers = new Dictionary<ClassicNeed, bool?>();
        bool? Met(ClassicNeed need)
        {
            if (!answers.TryGetValue(need, out var answer)) answers.Add(need, answer = ask(need));
            return answer;
        }
        bool Free(ClassicNeed need) => Met(need) == true || need.Kind == 'i' && !need.Holds;
        var needs = new Dictionary<ClassicNeed, Aim>();
        var runs = new Dictionary<(string, int), Aim>();
        var wave = new Queue<(Aim Aim, string Program, int Procedure, int Level)>();
        void Give(Aim aim, double price, Site? site, params IEnumerable<Aim> parts)
        {
            var offer = new Offer(aim, price, site, [.. parts]);
            aim.Offers.Add(offer);
            foreach (var part in offer.Parts) part.Users.Add(offer);
        }
        Aim Need(ClassicNeed need, int level)
        {
            if (!needs.TryGetValue(need, out var aim))
            {
                needs.Add(need, aim = new(need));
                wave.Enqueue((aim, "", -1, level));
            }
            return aim;
        }
        Aim Run(string program, int procedure, int level)
        {
            if (!runs.TryGetValue((program, procedure), out var aim))
            {
                runs.Add((program, procedure), aim = new(null) { Name = $"{Path.GetFileNameWithoutExtension(program)}.{_programs[program].ProcedureOrder[procedure].Name}", Root = (program, _programs[program].ProcedureOrder[procedure].Name) });
                wave.Enqueue((aim, program, procedure, level));
            }
            return aim;
        }
        // What an instruction inside a procedure still asks for: that the procedure runs, and one need of each unmet condition.
        IEnumerable<Aim> Inside(string program, int procedure, int offset, int level)
        {
            yield return Run(program, procedure, level);
            foreach (var gate in Gates(program, procedure, offset))
            {
                // Somebody who is not on that map from the start has to be brought to it.
                if (gate is [{ Kind: 'h', Holds: true } here] && !Standing.Contains(program) && _sites.ContainsKey(('b', program, 0)) && new ClassicNeed('b', program, here.Amount + 1, 0x8036, 1, true) is var brought && !Free(brought))
                    yield return Need(brought, level);
                if (gate.Any(Free)) continue;
                if (gate.Length == 1)
                {
                    yield return Need(gate[0], level);
                    continue;
                }
                var any = new Aim(null);
                foreach (var need in gate) Give(any, 0, null, Need(need, level));
                yield return any;
            }
        }
        // What the map undoes again when the player leaves it, as things stand now, has to be put right first.
        IEnumerable<Aim> Spoilt(Site site, ClassicNeed need, int level)
        {
            if (need.Kind != 'g') yield break;
            foreach (var undone in _sites.GetValueOrDefault(('g', "", need.Index)) ?? [])
            {
                if (undone.Value is not { } value || need.Met(value) || undone.Program == site.Program && undone.Procedure == site.Procedure || !_present.Contains(undone.Program) ||
                    !_programs[undone.Program].ProcedureOrder[undone.Procedure].Name.Equals("map_exit_p_proc", StringComparison.OrdinalIgnoreCase) || !_places[site.Program].IsSubsetOf(_places[undone.Program])) continue;
                var gates = Gates(undone.Program, undone.Procedure, undone.Offset);
                if (gates.Length == 0 || !gates.All(gate => gate.Any(Free))) continue;
                var any = new Aim(null);
                foreach (var gate in gates)
                    Give(any, 0, null, [.. gate.Where(Free).Select(row => Need(new(row.Kind, row.Scope, row.Index, row.Compare, row.Amount, !row.Holds), level))]);
                yield return any;
            }
        }
        // An event happens to somebody who is there, or to an item in the player's hands.
        IEnumerable<Aim> Before(string program, string name, int level)
        {
            // The dead tell nothing.
            if (name.Equals("talk_p_proc", StringComparison.OrdinalIgnoreCase) && Met(new('n', program, 0, 0x8036, 1, true)) == false)
            {
                yield return Need(ClassicNeed.Impossible, level);
                yield break;
            }
            if (Bearers.TryGetValue(program, out var bearers) && name.ToLowerInvariant() is "use_p_proc" or "use_obj_on_p_proc" or "timed_event_p_proc")
            {
                var carry = bearers.Select(pid => new ClassicNeed('i', "", pid, 0x8036, 1, true)).ToArray();
                if (carry.Any(Free)) yield break;
                var any = new Aim(null);
                foreach (var need in carry) Give(any, 0, null, Need(need, level));
                yield return any;
            }
            else if (!Standing.Contains(program) && _sites.ContainsKey(('b', program, 0)) && new ClassicNeed('b', program, 0, 0x8036, 1, true) is var born && !Free(born)) yield return Need(born, level);
        }
        var goal = Need(new('g', "", variable, 0x8036, wanted, true), 0);
        while (wave.TryDequeue(out var at))
        {
            if (at.Aim.Need is not { } need)
            {
                var callers = _callers[at.Program][at.Procedure];
                if (Begins(at.Program, at.Procedure))
                {
                    at.Aim.Begins = true;
                    Give(at.Aim, Named(at.Program, at.Procedure) ? 0 : 30, null, Before(at.Program, _programs[at.Program].ProcedureOrder[at.Procedure].Name, at.Level));
                }
                else foreach (var (from, offset) in callers) Give(at.Aim, .02, null, Inside(at.Program, from, offset, at.Level));
                continue;
            }
            if (need.Kind == 'i' && ItemPlaces.TryGetValue(need.Index, out var shelves) && (bare is null || shelves.Any(map => !bare(need.Index, map)))) Give(at.Aim, 1 + (tired?.Invoke(need) ?? 0), null);
            // Practice raises a skill. A trait takes another character.
            if (need.Ability)
            {
                Give(at.Aim, need.Kind == 's' ? 1.5 : 9, null);
                continue;
            }
            if (need.Kind == '!') continue;
            if (need.Going)
            {
                Give(at.Aim, .3, null);
                continue;
            }
            if (need.Kind == 'a')
            {
                if (new ClassicNeed('a', "", need.Index, 0x8034, 0, true).Equals(need) || need.Met(1)) Give(at.Aim, 3, null);
                continue;
            }
            if (need.Arrival)
            {
                if (Met(need) is null) Give(at.Aim, .1, null);
                continue;
            }
            // Nobody has remembered anything yet when a world is new.
            if (!need.Shared && need.Met(0) && Met(need) is null)
            {
                Give(at.Aim, .2, null);
                continue;
            }
            // What somebody merely remembers is left to the conversation once it is far enough from the goal.
            if (at.Level >= Reach || !need.Shared && at.Level > Memory)
            {
                if (!need.Shared) Give(at.Aim, .5, null);
                continue;
            }
            foreach (var site in (need.Kind == 'i' ? _makers.GetValueOrDefault(need.Index) : _sites.GetValueOrDefault((need.Kind, need.Kind == 'm' ? "" : need.Scope, need.Kind == 'b' ? 0 : need.Index)) is var own && need.Kind == 'p' ? [.. own ?? [], .. _sites.GetValueOrDefault(('p', "*", 0)) ?? []] : own) ?? [])
            {
                if (!_present.Contains(site.Program) || need.Kind != 'i' && !site.Meets(need)) continue;
                if (need.Kind is 'm' or 'p' && _places.TryGetValue(need.Scope, out var home) && !_places[site.Program].Overlaps(home)) continue;
                // A map keeps its own memory, so what is written on another map does not count.
                if (need.Kind == 'm' && Gates(site.Program, site.Procedure, site.Offset).Any(gate => gate is [{ Kind: 'h', Holds: true } on] && !_places[need.Scope].Contains(MapName(on.Amount)!))) continue;
                if (need is { Kind: 'b', Index: > 0 } && !_places[site.Program].Contains(MapName(need.Index - 1)!)) continue;
                Give(at.Aim, (need.Shared ? 1 : .3) + (Orphan(site) ? 6 : 0) + (Deadly(site) ? 3 : 0) + (tired?.Invoke(site) ?? 0) +
                    (site.Value is null && (site.Flags == 0 && site.Clears == 0 || need.Compare != ClassicNeed.Flag) ? .5 : 0), site, [.. Inside(site.Program, site.Procedure, site.Offset, at.Level + 1), .. Spoilt(site, need, at.Level + 1)]);
            }
        }
        // Settle the cheapest first; an offer stands once all of its parts do.
        var ready = new PriorityQueue<Offer, double>();
        foreach (var offer in needs.Values.Concat(runs.Values).SelectMany(aim => aim.Offers).Where(offer => offer.Waiting == 0)) ready.Enqueue(offer, offer.Sum);
        while (ready.TryDequeue(out var offer, out var cost))
        {
            if (offer.Of.Best is not null) continue;
            (offer.Of.Best, offer.Of.Cost) = (offer, cost);
            foreach (var user in offer.Of.Users)
            {
                user.Sum += cost;
                if (--user.Waiting == 0) ready.Enqueue(user, user.Sum);
            }
        }
        if (goal.Best is null)
        {
            if (explain is not null) Lacking(goal, 0, []);
            return (Never, [], [], []);
        }
        if (explain is not null) Show(goal, 1, []);
        void Show(Aim aim, int level, HashSet<Aim> told)
        {
            var space = new string(' ', level * 2);
            var again = !told.Add(aim);
            explain($"{space}{aim.Need?.ToString() ?? aim.Name}{(aim.Best!.Site is { } site ? $" at {Path.GetFileNameWithoutExtension(site.Program)}@{site.Offset:x}" : "")} [{aim.Cost:0.0}]{(again ? " ..." : "")}");
            if (!again) foreach (var part in aim.Best!.Parts) Show(part, level + 1, told);
        }
        void Lacking(Aim aim, int level, HashSet<Aim> told)
        {
            if (level > 5 || !told.Add(aim)) return;
            var space = new string(' ', level * 2);
            if (aim.Need is not null && aim.Offers.Count == 0) explain(space + aim.Need + ": nothing sets it");
            foreach (var offer in aim.Offers.Take(6))
            {
                if (aim.Need is not null) explain($"{space}{aim.Need} by {Path.GetFileName(offer.Site?.Program)}@{offer.Site?.Offset:x}");
                foreach (var part in offer.Parts.Where(part => part.Best is null).Take(3)) Lacking(part, level + (aim.Need is null ? 0 : 1), told);
            }
        }
        var open = new List<Step>();
        var way = new List<Site>();
        var seen = new HashSet<Aim>();
        // Lists what the best way does; true when something it needs from elsewhere is still missing.
        bool Walk(Aim aim, int level)
        {
            if (!seen.Add(aim)) return aim.Need?.Shared == true;
            var offer = aim.Best!;
            var blocked = false;
            if (offer.Site is not null) way.Add(offer.Site);
            foreach (var part in offer.Parts) blocked |= Walk(part, level + (aim.Need is null ? 0 : 1));
            if (aim.Need is not { } need) return blocked;
            if (!blocked) open.Add(new(need, offer.Site, offer.Site is { } from ? [.. _places[from.Program].Where(map => Gates(from.Program, from.Procedure, from.Offset).All(gate => gate is not [{ Kind: 'h', Holds: true } on] || MapName(on.Amount) == map))] : need.Kind == 'i' ? [.. ItemPlaces[need.Index].Where(map => bare is null || !bare(need.Index, map))] : need is { Kind: 'h', Holds: true } ? [MapName(need.Amount)!] : [.. _places.GetValueOrDefault(need.Scope) ?? []], true, level));
            return need.Shared || blocked;
        }
        Walk(goal, 0);
        return (goal.Cost, open, way, [.. seen.Where(aim => aim.Root.Program.Length > 0 && aim.Begins).Select(aim => aim.Root)]);
    }

    /// <summary>
    /// Whether any order of events in the shipped programs can carry a variable to this value. Everything a program could
    /// set is allowed as soon as its own conditions could be met, until nothing new appears; whatever this cannot judge
    /// counts as possible. A value outside the result is therefore out of reach for certain.
    /// </summary>
    internal bool Possible(int variable, int wanted)
    {
        lock (_places) _reach ??= Reach();
        return _reach.TryGetValue(('g', "", variable), out var values) && (values.Contains(null) || values.Any(value => value >= wanted));
    }
    /// <summary>What keeps every shipped line that would set a variable to this value from ever running.</summary>
    internal IEnumerable<string> Barred(int variable, int wanted)
    {
        Possible(variable, wanted);
        var sites = (_sites.GetValueOrDefault(('g', "", variable)) ?? []).Where(site => site.Value is null || site.Value >= wanted).ToArray();
        if (sites.Length == 0) yield return "no shipped line sets it";
        foreach (var site in sites)
            yield return $"{Path.GetFileNameWithoutExtension(site.Program)}@{site.Offset:x} " + (!_present.Contains(site.Program) ? "belongs to nothing on any map"
                : Missing(site, need => _can!(need) ? true : null) is var lacks && lacks.Contains(ClassicNeed.Impossible) ? "is never called" : "needs " + string.Join(", ", lacks));
    }
    private Func<ClassicNeed, bool>? _can;
    // What a program's opening leaves in its own variables, or null when that takes more than listing numbers.
    private static List<int?>? Opening(ClassicIntProgram program)
    {
        var values = new List<int?>();
        foreach (var step in program.ModuleInitializer?.Instructions ?? [])
        {
            var drop = step.Opcode switch { 0x802c or 0x8003 => 0, 0x8016 => 1, 0x8015 => 2, 0x8004 => 1, _ => step.Operand is not null ? 0 : -1 };
            if (drop < 0 || drop > values.Count) return null;
            values.RemoveRange(values.Count - drop, drop);
            if (step.Operand is { } value) values.Add(value);
            if (step.Opcode == 0x8004) return values;
        }
        return values;
    }

    private Dictionary<(char, string, int), HashSet<int?>>? _reach;
    internal HashSet<int> Engine { get; } = [];
    internal Dictionary<int, int> Initial { get; } = [];
    private Dictionary<(char, string, int), HashSet<int?>> Reach()
    {
        var reach = Initial.ToDictionary(row => ('g', "", row.Key), row => new HashSet<int?> { row.Value });
        // The engine keeps a few of its own: standing, kills and the way into a map.
        foreach (var own in Engine) reach[('g', "", own)] = [null];
        // A program's own variables start with the numbers its opening lists; a map's with whatever its file holds.
        var openings = _programs.ToDictionary(row => row.Key, row => Opening(row.Value));
        HashSet<int?> Start(char kind, string scope, int index) => kind switch { 'm' or 'x' => [null], 'v' => [openings[scope] is { } listed && index < listed.Count ? listed[index] : null], _ => [0] };
        bool Can(ClassicNeed need) => need.Kind == 'i'
            ? !need.Holds || _loose || ItemPlaces.ContainsKey(need.Index) || _makers.GetValueOrDefault(need.Index)?.Any(row => _present.Contains(row.Program)) == true
            : need.Kind != '!' && (need.Ability || need.Going || need.Arrival || need.Kind is 'b' or 'p' || (reach.GetValueOrDefault((need.Kind, need.Kind == 'm' ? "" : need.Scope, need.Index)) ?? Start(need.Kind, need.Scope, need.Index)).Any(value => value is null || need.Met(value.Value)));
        var waiting = _sites.SelectMany(row => row.Value.Select(site => (row.Key, Site: site))).Where(row => row.Key.Kind is not ('p' or 'b') && _present.Contains(row.Site.Program)).ToList();
        for (var grown = true; grown;)
        {
            grown = false;
            var later = new List<((char Kind, string Scope, int Index) Key, Site Site)>();
            // What one pass can reach does not depend on the order it is asked in; the next pass sees the rest.
            var open = waiting.AsParallel().AsOrdered().Select(row => Missing(row.Site, need => Can(need) ? true : null).Count == 0).ToArray();
            for (var at = 0; at < waiting.Count; at++)
            {
                var row = waiting[at];
                if (!open[at])
                {
                    later.Add(row);
                    continue;
                }
                if (!reach.TryGetValue(row.Key, out var values)) reach.Add(row.Key, values = Start(row.Key.Kind, row.Key.Scope, row.Key.Index));
                values.Add(row.Site.Value);
                grown = true;
            }
            waiting = later;
        }
        _can = Can;
        return reach;
    }

    internal IEnumerable<string> Places(string program) => _places.GetValueOrDefault(program) ?? [];

    /// <summary>Calls and answers from each procedure of a program to the nearest of these assignments. Every condition that does not hold now counts as a long detour.</summary>
    internal int[]? Steps(string program, IEnumerable<Site> goals, Func<ClassicNeed, bool?> met)
    {
        if (!_callers.TryGetValue(program, out var callers)) return null;
        int Closed(int procedure, int offset) => Gates(program, procedure, offset).Count(needs => needs.All(need => met(need) == false)) * 12;
        var result = Enumerable.Repeat(int.MaxValue, callers.Length).ToArray();
        var wave = new PriorityQueue<int, int>();
        void Reach(int procedure, int cost)
        {
            if (cost < result[procedure])
            {
                result[procedure] = cost;
                wave.Enqueue(procedure, cost);
            }
        }
        foreach (var site in goals.Where(row => row.Program == program)) Reach(site.Procedure, Closed(site.Procedure, site.Offset));
        if (wave.Count == 0) return null;
        while (wave.TryDequeue(out var at, out var cost))
            if (cost == result[at]) foreach (var (from, offset) in callers[at]) Reach(from, cost + 1 + Closed(from, offset));
        return result;
    }

    internal static string Describe(Step step) => $"{new string(' ', step.Depth * 2)}{step.Goal} {(step.Site is { } site ? $"by {Path.GetFileName(site.Program)}@{site.Offset:x}={site.Value?.ToString() ?? "?"}" : "found")} on " +
        $"{string.Join(',', step.Maps.Take(3).Select(Path.GetFileNameWithoutExtension))}{(step.Ready ? " (open)" : "")}";
}
