using System.Buffers.Binary;
using System.Globalization;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

/// <summary>
/// Works out everything that can come about in Fallout 3 or New Vegas from a new game on: which quests start, which stages they reach, what
/// people can say, what appears, what can be owned and what every script variable can hold. Whatever has come about stays possible, and that is
/// repeated until nothing new turns up. The player is taken to manage whatever a player could do by hand, such as a fight, a lock or a check.
/// A stage that never turns up this way cannot be reached at all. One that does has a chain of causes that can be read with its name.
/// </summary>
internal sealed partial class QuestProof
{
    private const int Cap = 512;
    /// <summary>What a term can come to: a few numbers, or anything.</summary>
    private sealed class Worth(double[]? values)
    {
        internal readonly double[]? Values = values;
        internal static readonly Worth Any = new(null), No = new([0]), Yes = new([1]), Either = new([0, 1]), Nothing = new([]);
        internal static Worth Of(IEnumerable<double> values)
        {
            var all = values.Distinct().Order().Take(Cap + 1).ToArray();
            return all.Length > Cap ? Any : new(all);
        }
        internal static Worth Of(uint id) => new([id]);
        internal static Worth Truth(bool no, bool yes) => no ? yes ? Either : No : yes ? Yes : Nothing;
        internal bool MayHold => Values is null || Values.Any(value => value != 0);
        internal bool MayFail => Values is null || Values.Contains(0);
    }

    private abstract record Term;
    private sealed record Number(double Value) : Term;
    private sealed record Name(string Text) : Term;
    private sealed record Ask(string? Target, string Command, IReadOnlyList<Term> Arguments) : Term;
    private sealed record Two(string Sign, Term Left, Term Right) : Term;
    private enum Step { Do, Set, If, ElseIf, Else, EndIf, Return }
    private sealed record Line(Step Step, Term? Term, string? Into, string Text);
    private sealed class Scope(uint script, HashSet<string> own)
    {
        internal readonly uint Script = script;
        internal readonly HashSet<string> Own = own;
        internal readonly List<uint> Bearers = [], Selves = [], Links = [];
    }
    private sealed record Piece(uint Source, string Label, Scope Scope, Func<bool> Runs, IReadOnlyList<Line> Lines, string When = "", Func<IEnumerable<string>>? Needs = null);
    private sealed record Stage(int Index, int Flags, FalloutPluginSubrecord[] Conditions, FalloutPluginRecord Quest);

    private readonly FalloutPluginStack _records;
    private readonly Dictionary<string, uint> _names = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<uint, (string Kind, string Name, FalloutPluginRecord Record)> _forms = [];
    private readonly Dictionary<uint, uint> _scriptOf = [], _baseOf = [], _topicOf = [];
    private readonly Dictionary<uint, Scope> _scopes = [];
    private readonly Dictionary<(uint, uint), string> _variables = [];
    private readonly Dictionary<uint, (bool Off, uint Parent, bool Opposite)> _refs = [];
    private readonly List<uint> _waiting = [];
    private readonly Dictionary<uint, List<uint>> _holds = [], _routines = [], _topicInfos = [], _refsOf = [];
    private readonly Dictionary<uint, List<Stage>> _stages = [];
    private readonly Dictionary<uint, List<int>> _objectives = [];
    private readonly Dictionary<uint, (int Kind, int Flags)> _topics = [];
    private readonly List<Piece> _pieces = [];
    private readonly List<(uint Id, Func<bool> May, uint[] Topics)> _infos = [];
    private readonly HashSet<uint> _said = [];
    private readonly Dictionary<(uint, string), Worth> _values = [];
    private readonly Dictionary<(uint, string), int> _grown = [];
    private readonly Dictionary<(string Kind, uint Form, int Index), string> _facts = [];
    private readonly HashSet<string> _strange = [];
    private bool _changed;
    private string _why = "a new game";
    private Piece? _by;

    private QuestProof(FalloutPluginStack records) => _records = records;

    internal static int Run(FalloutPluginStack records, string[] wanted)
    {
        var proof = new QuestProof(records);
        proof.Read();
        var rounds = proof.Settle();
        return proof.Report(rounds, wanted);
    }

    private uint Id(FalloutFormKey key) => _records.RuntimeFormId(key);
    private uint Form(FalloutPluginRecord record, ReadOnlySpan<byte> bytes, int at = 0) =>
        bytes.Length < at + 4 ? 0 : Real(record, BinaryPrimitives.ReadUInt32LittleEndian(bytes[at..]));
    // Some shipped fields hold numbers that name no file of the game. The game finds nobody there either.
    private uint Real(FalloutPluginRecord record, uint raw)
    {
        if (raw == 0) return 0;
        try { return record.Plugin.AdjustOptionalFormId(raw) is { } key ? Id(key) : 0; }
        catch (FalloutPluginFormatException)
        {
            _strange.Add($"no such form {raw:x8} in {record.Signature} {record.FormKey}");
            return 0;
        }
    }
    private static void Put<TKey>(Dictionary<TKey, List<uint>> table, TKey key, uint value) where TKey : notnull
    {
        if (!table.TryGetValue(key, out var list)) table.Add(key, list = []);
        list.Add(value);
    }
    private string Label(uint id) => _forms.TryGetValue(id, out var form) ? $"{form.Kind} {(form.Name.Length > 0 ? form.Name : id.ToString("x8"))}" : id.ToString("x8");

    // ---- What happens ----

    private bool Has(string kind, uint form, int index = 0) => _facts.ContainsKey((kind, form, index));
    private void Fact(string kind, uint form, int index = 0)
    {
        if (form == 0) return;
        if (kind is "runs" or "stage" or "done" or "failed" or "shown" or "met" or "on" or "off" or "thing") Way(kind, form, index);
        if (_facts.TryAdd((kind, form, index), _why))
        {
            _changed = true;
            if (kind == "thing") Holds(form);
        }
    }

    // Whatever exists brings along what it carries, what may stand in for it and what it does all day.
    private void Holds(uint form)
    {
        var was = _why;
        _why = Label(form);
        foreach (var inside in _holds.GetValueOrDefault(form) ?? []) Fact("thing", inside);
        foreach (var routine in _routines.GetValueOrDefault(form) ?? []) Fact(_topics.ContainsKey(routine) ? "topic" : "routine", routine);
        _why = was;
    }

    private bool MayStand(uint reference, int depth = 0)
    {
        if (reference == 0x14 || Has("on", reference)) return true;
        if (!_refs.TryGetValue(reference, out var stands)) return false;
        return stands.Parent != 0 ? stands.Opposite || depth < 8 && MayStand(stands.Parent, depth + 1) : !stands.Off;
    }

    private bool Changes(uint owner, string name, Worth worth)
    {
        WayTo(owner, name, worth);
        var had = _values.GetValueOrDefault((owner, name), Worth.No);
        if (had.Values is null) return false;
        var now = worth.Values is null ? Worth.Any : Worth.Of(had.Values.Concat(worth.Values));
        if (now.Values is not null && now.Values.Length == had.Values.Length) return false;
        // A number that keeps growing by way of others can grow to anything.
        if ((_grown[(owner, name)] = _grown.GetValueOrDefault((owner, name)) + 1) > 40) now = Worth.Any;
        _values[(owner, name)] = now;
        _facts.TryAdd(("variable", owner, name.GetHashCode()), _why);
        return _changed = true;
    }

    private int Settle()
    {
        var rounds = 0;
        do
        {
            _changed = false;
            rounds++;
            _why = "it stands in the world";
            _waiting.RemoveAll(reference =>
            {
                if (!MayStand(reference)) return false;
                Fact("stands", reference);
                Fact("thing", _baseOf[reference]);
                return true;
            });
            foreach (var (quest, stages) in _stages)
                foreach (var stage in stages.Where(stage => Has("stage", quest, stage.Index)))
                    if ((stage.Flags & 3) != 0 && !Has((stage.Flags & 2) != 0 ? "failed" : "done", quest) && May(stage.Quest, stage.Conditions))
                    {
                        _why = $"stage {stage.Index}";
                        Fact((stage.Flags & 2) != 0 ? "failed" : "done", quest);
                    }
            foreach (var info in _infos)
            {
                if (_said.Contains(info.Id) || !info.May()) continue;
                _said.Add(info.Id);
                _changed = true;
                _why = Label(info.Id) + " of " + Label(_topicOf[info.Id]);
                Fact("said", info.Id);
                foreach (var topic in info.Topics) Fact("topic", topic);
            }
            foreach (var piece in _pieces) if (piece.Runs())
            {
                _by = piece;
                _within.Clear();
                Walk(piece);
                _by = null;
            }
        } while (_changed && rounds < 400);
        return rounds;
    }

    // Follows every branch that may be taken. With a list to fill, it also tells which question keeps each other line from its turn.
    private void Walk(Piece piece, Dictionary<Line, string>? kept = null)
    {
        var open = new Stack<(bool Outer, bool Left)>();
        var live = true;
        var asked = new Stack<string>();
        foreach (var line in piece.Lines)
        {
            if (kept is not null)
            {
                if (line.Step == Step.If) asked.Push(live ? line.Text : "");
                else if (line.Step == Step.ElseIf && asked.Count > 0)
                {
                    var before = asked.Pop();
                    asked.Push(open.Count > 0 && open.Peek().Outer ? line.Text : before);
                }
                else if (line.Step == Step.EndIf && asked.Count > 0) asked.Pop();
                if (!live && line.Step is Step.Do) kept[line] = asked.FirstOrDefault(text => text.Length > 0) ?? "return";
            }
            Within(line);
            switch (line.Step)
            {
                case Step.If:
                    {
                        var worth = live ? Work(line.Term!, piece.Scope) : Worth.Nothing;
                        open.Push((live, live && worth.MayFail));
                        live = live && worth.MayHold;
                        break;
                    }
                case Step.ElseIf when open.Count > 0:
                    {
                        var (outer, left) = open.Pop();
                        var worth = left ? Work(line.Term!, piece.Scope) : Worth.Nothing;
                        open.Push((outer, left && worth.MayFail));
                        live = left && worth.MayHold;
                        break;
                    }
                case Step.Else when open.Count > 0:
                    {
                        var (outer, left) = open.Pop();
                        open.Push((outer, false));
                        live = left;
                        break;
                    }
                case Step.EndIf when open.Count > 0:
                    live = open.Pop().Outer;
                    break;
                case Step.Return when live && open.Count == 0: return;
                case Step.Do when live:
                    _why = $"{piece.Label}: {line.Text}";
                    Work(line.Term!, piece.Scope);
                    break;
                case Step.Set when live:
                    {
                        _why = $"{piece.Label}: {line.Text}";
                        var worth = Mentions(line.Term!, line.Into!) ? Worth.Any : Work(line.Term!, piece.Scope);
                        foreach (var (owner, name) in Owners(line.Into!, piece.Scope)) Changes(owner, name, worth);
                        break;
                    }
            }
        }
    }

    private static bool Mentions(Term term, string name) => term switch
    {
        Name value => value.Text.Equals(name, StringComparison.OrdinalIgnoreCase),
        Two two => Mentions(two.Left, name) || Mentions(two.Right, name),
        _ => false,
    };

    // ---- What a term is worth ----

    private IEnumerable<(uint Owner, string Name)> Owners(string text, Scope scope)
    {
        var dot = text.IndexOf('.');
        var name = text[(dot + 1)..].ToLowerInvariant();
        if (dot < 0)
        {
            if (scope.Own.Contains(name)) return [(scope.Script, name)];
            if (_names.TryGetValue(text, out var form) && _forms[form].Kind == "GLOB") return [(form, "")];
            _strange.Add(text);
            return [];
        }
        var target = Lookup(text[..dot], scope);
        if (target.Values is null) return [];
        return target.Values.Select(value => ScriptOf((uint)value)).Where(script => script != 0 && _scopes.TryGetValue(script, out var other) && other.Own.Contains(name)).Distinct().Select(script => (script, name));
    }
    private uint ScriptOf(uint form) => _scriptOf.TryGetValue(form, out var script) ? script : _baseOf.TryGetValue(form, out var basis) ? _scriptOf.GetValueOrDefault(basis) : 0;

    private Worth Lookup(string text, Scope scope)
    {
        if (scope.Own.Contains(text)) return _values.GetValueOrDefault((scope.Script, text.ToLowerInvariant()), Worth.No);
        if (text.Equals("player", StringComparison.OrdinalIgnoreCase) || text.Equals("playerref", StringComparison.OrdinalIgnoreCase)) return Worth.Of(0x14);
        if (_names.TryGetValue(text, out var form)) return _forms[form].Kind == "GLOB" ? _values.GetValueOrDefault((form, ""), Worth.Any) : Worth.Of(form);
        _strange.Add(text);
        return Worth.Any;
    }

    private Worth Work(Term term, Scope scope)
    {
        switch (term)
        {
            case Number number: return new([number.Value]);
            case Name name:
                {
                    if (!name.Text.Contains('.')) return Lookup(name.Text, scope);
                    var owners = Owners(name.Text, scope).ToArray();
                    if (owners.Length == 0) return Worth.Any;
                    var worths = owners.Select(owner => _values.GetValueOrDefault(owner, Worth.No)).ToArray();
                    return worths.Any(worth => worth.Values is null) ? Worth.Any : Worth.Of(worths.SelectMany(worth => worth.Values!));
                }
            case Ask ask: return Answer(ask.Command, ask.Target is null ? null : Lookup(ask.Target, scope), [.. ask.Arguments.Select(argument => Work(argument, scope))], scope);
            case Two two: return Both(two.Sign, Work(two.Left, scope), Work(two.Right, scope));
            default: throw new InvalidOperationException();
        }
    }

    private static Worth Both(string sign, Worth left, Worth right)
    {
        if (sign == "&&") return Worth.Truth(left.MayFail || right.MayFail, left.MayHold && right.MayHold);
        if (sign == "||") return Worth.Truth(left.MayFail && right.MayFail, left.MayHold || right.MayHold);
        var compares = sign is "==" or "!=" or "<" or ">" or "<=" or ">=";
        if (left.Values is null || right.Values is null) return left.Values is { Length: 0 } || right.Values is { Length: 0 } ? Worth.Nothing : compares ? Worth.Either : Worth.Any;
        if (left.Values.Length * right.Values.Length > 4096) return compares ? Worth.Either : Worth.Any;
        return Worth.Of(left.Values.SelectMany(_ => right.Values, (one, other) => sign switch
        {
            "==" => one == other ? 1 : 0,
            "!=" => one != other ? 1 : 0,
            "<" => one < other ? 1 : 0,
            ">" => one > other ? 1 : 0,
            "<=" => one <= other ? 1 : 0,
            ">=" => one >= other ? 1d : 0,
            "+" => one + other,
            "-" => one - other,
            "*" => one * other,
            "/" => other == 0 ? 0 : one / other,
            "%" => other == 0 ? 0 : one % other,
            _ => throw new InvalidOperationException(sign),
        }));
    }

    private IEnumerable<uint> Each(Worth? worth, string? kind = null) => worth?.Values?.Select(value => value is > 0 and < uint.MaxValue ? (uint)value : 0).Where(id => id != 0 && (kind is null || _forms.TryGetValue(id, out var form) && form.Kind == kind)) ?? [];

    // The questions and commands that quests hang on. Any other question may have any answer, and any other command changes nothing here.
    private Worth Answer(string command, Worth? target, Worth[] arguments, Scope? scope)
    {
        Worth At(int index) => index < arguments.Length ? arguments[index] : Worth.No;
        Worth When(string kind) => Each(At(0), "QUST").ToArray() is not { Length: > 0 } quests ? Worth.Any : quests.Any(quest => Has(kind, quest)) ? Worth.Either : Worth.No;
        Worth Mark(string kind)
        {
            if (At(0).Values is null) return Worth.Any;
            return Each(At(0), "QUST").Any(quest => At(1).Values is null || At(1).Values!.Any(index => Has(kind, quest, (int)index))) ? Worth.Either : Worth.No;
        }
        IEnumerable<uint> Whom() => target is not null ? Each(target) : scope?.Selves ?? [];
        var known = target is null ? scope is { Selves.Count: > 0 } : target.Values is { Length: > 0 };
        var absent = known && Whom().All(who => who != 0x14 && _refs.ContainsKey(who) && !MayStand(who));
        switch (command)
        {
            case "getstage": return At(0).Values is null ? Worth.Any : Worth.Of(Each(At(0), "QUST").SelectMany(quest => _stages.GetValueOrDefault(quest) ?? []).Where(stage => Has("stage", Id(stage.Quest.FormKey), stage.Index)).Select(stage => (double)stage.Index).Append(0));
            case "getstagedone": return Mark("stage");
            case "getquestrunning": return When("runs");
            case "getquestcompleted": return When("done");
            case "getobjectivedisplayed": return Mark("shown");
            case "getobjectivecompleted": return Mark("met");
            case "getglobalvalue": return Each(At(0), "GLOB").Select(id => _values.GetValueOrDefault((id, ""), Worth.Any)).FirstOrDefault() ?? Worth.Any;
            case "getisid": return Each(At(0)).ToArray() is { Length: > 0 } ids ? ids.Any(id => id == 7 || Has("thing", id)) ? Worth.Either : Worth.No : Worth.Any;
            case "getisreference": return Each(At(0)).ToArray() is { Length: > 0 } those ? those.Any(id => MayStand(id)) ? Worth.Either : Worth.No : Worth.Any;
            case "getitemcount" or "gethasnote": return Each(At(0)).ToArray() is not { Length: > 0 } items || items.Any(item => Has("thing", item) || _holds.GetValueOrDefault(item)?.Any(inside => Has("thing", inside)) == true) ? Worth.Any : Worth.No;
            case "getdeadcount": return Each(At(0)).ToArray() is not { Length: > 0 } bodies || bodies.Any(body => Has("thing", body)) ? Worth.Any : Worth.No;
            case "getdead": return absent ? Worth.No : Worth.Either;
            case "getdisabled": return absent ? Worth.Yes : Worth.Either;
            case "getself": return scope is { Selves.Count: > 0 and <= Cap } ? Worth.Of(scope.Selves.Select(id => (double)id)) : Worth.Any;
            case "getlinkedref" when target?.Values is not null:
                return Worth.Of(Each(target).Where(id => _refs.ContainsKey(id)).SelectMany(id => _forms[id].Record.ReadSubrecords().Where(field => field.Signature == "XLKR").Select(field => (double)Form(_forms[id].Record, field.Data.Span))).Append(0));
            case "getlinkedref": return scope is { Links.Count: > 0 and <= Cap } && target is null ? Worth.Of(scope.Links.Select(id => (double)id)) : Worth.Any;
            case "isxbox" or "isps3": return Worth.No;
            case "iswin32": return Worth.Yes;
            case "setstage":
                foreach (var quest in Each(At(0), "QUST"))
                    foreach (var stage in _stages.GetValueOrDefault(quest) ?? []) if (At(1).Values?.Contains(stage.Index) ?? true)
                    {
                        Fact("stage", quest, stage.Index);
                        Fact("runs", quest);
                    }
                return Worth.Any;
            case "showmessage" or "showwarning":
                foreach (var message in Each(At(0), "MESG")) Shows(message);
                return Worth.Any;
            case "startquest":
                foreach (var quest in Each(At(0), "QUST")) Fact("runs", quest);
                return Worth.Any;
            case "completequest":
                foreach (var quest in Each(At(0), "QUST")) Fact("done", quest);
                return Worth.Any;
            case "failquest":
                foreach (var quest in Each(At(0), "QUST")) Fact("failed", quest);
                return Worth.Any;
            case "setobjectivedisplayed" or "setobjectivecompleted":
                if (arguments.Length > 2 && !At(2).MayHold) return Worth.Any;
                foreach (var quest in Each(At(0), "QUST")) foreach (var goal in _objectives.GetValueOrDefault(quest) ?? []) if (At(1).Values?.Contains(goal) ?? true)
                {
                    Fact(command == "setobjectivedisplayed" ? "shown" : "met", quest, goal);
                    if (command == "setobjectivedisplayed") Fact("runs", quest);
                }
                return Worth.Any;
            case "completeallobjectives":
                foreach (var quest in Each(At(0), "QUST")) foreach (var goal in _objectives.GetValueOrDefault(quest) ?? []) Fact("met", quest, goal);
                return Worth.Any;
            case "activate":
                if (target?.Values is not { } touched || touched.Any(one => scope?.Selves.Contains((uint)one) == true)) Opens();
                if (arguments.Length > 1 && At(1).MayHold) foreach (var reference in Whom()) Fact("worked", reference);
                return Worth.Any;
            case "enable":
                if (target is { Values: null }) _strange.Add("enable of an unknown reference in " + _why);
                foreach (var reference in Whom()) Fact("on", reference);
                return Worth.Any;
            case "disable" or "markfordelete":
                foreach (var reference in Whom()) Fact("off", reference);
                return Worth.Any;
            case "additem" or "additemhealthpercent" or "addnote" or "placeatme" or "placeatmehealthpercent" or "equipitem" or "additemtoleveledlist" or "placeleveledactoratme":
                foreach (var argument in arguments) foreach (var thing in Each(argument)) if (_forms.TryGetValue(thing, out var form) && form.Kind is not ("REFR" or "ACHR" or "ACRE")) Fact("thing", thing);
                return Worth.Any;
        }
        foreach (var argument in arguments)
            foreach (var form in Each(argument)) if (_topics.ContainsKey(form))
            {
                Way("said", form, 0);
                Fact("topic", form);
            }
            else if (_forms.TryGetValue(form, out var kind) && kind.Kind == "PACK") Fact("routine", form);
        return Worth.Any;
    }

    // ---- Conditions kept in records ----

    private bool May(FalloutPluginRecord record, IReadOnlyList<FalloutPluginSubrecord> conditions)
    {
        var group = false;
        var any = false;
        foreach (var field in conditions)
        {
            var condition = FalloutCondition.Read(record, field.Data.Span);
            any = true;
            if (!group) group = Holds(record, condition);
            if ((condition.Flags & 1) == 0)
            {
                if (!group) return false;
                group = false;
                any = false;
            }
        }
        return !any || group;
    }

    private bool Holds(FalloutPluginRecord record, FalloutCondition condition)
    {
        if (!Commands.TryGetValue((ushort)(condition.Function + 0x1000), out var command)) return true;
        var name = command.Name.ToLowerInvariant();
        var raw = new[] { condition.Argument1, condition.Argument2 };
        Worth worth;
        if (name is "getquestvariable" or "getscriptvariable")
        {
            var script = ScriptOf(Real(record, raw[0]));
            worth = script != 0 && _variables.TryGetValue((script, raw[1]), out var variable) ? _values.GetValueOrDefault((script, variable), Worth.No) : Worth.Any;
        }
        else
        {
            var arguments = raw.Select((value, index) => index < command.ParameterSignature.Length && command.ParameterSignature[index] is 'R' ? Worth.Of(Real(record, value)) : new Worth([value])).ToArray();
            var target = condition.SubjectRunOn == 2 ? Worth.Of(Real(record, condition.Reference)) : Worth.Any;
            worth = Answer(name, target, arguments, null);
        }
        var other = (condition.Flags & 4) == 0 ? new Worth([condition.Comparison]) : _values.GetValueOrDefault((Real(record, unchecked((uint)BitConverter.SingleToInt32Bits(condition.Comparison))), ""), Worth.Any);
        return Both((condition.Flags >> 5) switch { 0 => "==", 1 => "!=", 2 => ">", 3 => ">=", 4 => "<", _ => "<=" }, worth, other).MayHold;
    }

    private static readonly Dictionary<ushort, FalloutCompiledCommandMetadata> Commands = ReadCommands();
    private static Dictionary<ushort, FalloutCompiledCommandMetadata> ReadCommands()
    {
        var result = new Dictionary<ushort, FalloutCompiledCommandMetadata>();
        foreach (var command in FalloutCompiledScriptCommands.ScriptDefinitions) result.TryAdd(command.Opcode, command);
        return result;
    }

    // ---- The game's own files ----

    private void Read()
    {
        var all = _records.EffectiveRecords().Where(record => !record.IsDeleted && record.Signature is not ("LAND" or "NAVM" or "NAVI" or "STAT" or "TXST" or "SOUN")).ToArray();
        foreach (var record in all)
        {
            var id = Id(record.FormKey);
            var fields = record.ReadSubrecords().ToArray();
            var name = fields.FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } text ? FalloutDialogueTopic.Text(text.Span) : "";
            _forms[id] = (record.Signature, name, record);
            if (name.Length > 0) _names[name] = id;
            if (record.Signature == "GLOB") _values[(id, "")] = name.StartsWith("Game", StringComparison.OrdinalIgnoreCase) || name.StartsWith("TimeScale", StringComparison.OrdinalIgnoreCase) || !fields.Any(field => field.Signature == "FLTV") ? Worth.Any
                : new([BinaryPrimitives.ReadSingleLittleEndian(fields.First(field => field.Signature == "FLTV").Data.Span)]);
            if (record.Signature == "SCPT") Script(id, fields);
        }
        foreach (var record in all)
        {
            var id = Id(record.FormKey);
            var fields = record.ReadSubrecords().ToArray();
            var name = _forms[id].Name;
            uint One(string signature, int at = 0) => fields.FirstOrDefault(field => field.Signature == signature).Data is { IsEmpty: false } data ? Form(record, data.Span, at) : 0;
            if (One("SCRI") is var script and not 0)
            {
                _scriptOf[id] = script;
                if (_scopes.TryGetValue(script, out var scope)) scope.Bearers.Add(id);
            }
            switch (record.Signature)
            {
                case "REFR" or "ACHR" or "ACRE":
                    {
                        _baseOf[id] = One("NAME");
                        Put(_refsOf, _baseOf[id], id);
                        var parent = fields.FirstOrDefault(field => field.Signature == "XESP").Data;
                        _refs[id] = ((record.Flags & 0x800) != 0, parent.Length >= 4 ? Form(record, parent.Span) : 0, parent.Length >= 5 && (parent.Span[4] & 1) != 0);
                        _waiting.Add(id);
                        break;
                    }
                case "CONT" or "NPC_" or "CREA" or "LVLI" or "LVLN" or "LVLC" or "RCPE" or "FLST" or "TERM":
                    foreach (var field in fields)
                        if (field.Signature is "CNTO" or "TPLT" or "RCOD" or "LNAM" or "TNAM" && !(field.Signature == "TNAM" && record.Signature != "TERM" || field.Signature == "LNAM" && record.Signature != "FLST")) Put(_holds, id, Form(record, field.Data.Span));
                        else if (field.Signature == "LVLO") Put(_holds, id, Form(record, field.Data.Span, field.Data.Length >= 8 ? 4 : 0));
                        else if (field.Signature == "PKID") Put(_routines, id, Form(record, field.Data.Span));
                    break;
                case "DIAL":
                    {
                        var data = fields.FirstOrDefault(field => field.Signature == "DATA").Data;
                        _topics[id] = data.IsEmpty ? (0, 0) : (data.Span[0], data.Length > 1 ? data.Span[1] : 0);
                        break;
                    }
                // A casino's own quest begins once the player has won enough there to be noticed.
                case "CSNO":
                    if (fields.First(field => field.Signature == "DATA").Data is { Length: 56 } house && Form(record, house.Span, 48) is var comps and not 0) _facts[("runs", comps, 0)] = "winnings at " + name;
                    break;
                // A recorded voice says the lines of its topic whenever somebody plays it.
                case "NOTE":
                    if (fields.Any(field => field.Signature == "DATA" && field.Data.Length > 0 && field.Data.Span[0] == 3) && One("TNAM") is var recorded and not 0)
                    {
                        Put(_routines, id, recorded);
                        if (One("SNAM") is var voice and not 0) Put(_holds, id, voice);
                    }
                    break;
                case "PACK":
                    if (One("PKDD", 4) is var topic and not 0) Put(_holds, id, topic);
                    break;
            }
        }
        foreach (var (id, topicId) in all.Where(record => record.Signature == "INFO").Select(record => (Id(record.FormKey), Topic(record))))
        {
            _topicOf[id] = topicId;
            Put(_topicInfos, topicId, id);
        }
        foreach (var scope in _scopes.Values)
            foreach (var bearer in scope.Bearers)
                foreach (var stands in _refsOf.GetValueOrDefault(bearer) ?? [])
                {
                    scope.Selves.Add(stands);
                    foreach (var field in _forms[stands].Record.ReadSubrecords().Where(field => field.Signature == "XLKR")) if (Form(_forms[stands].Record, field.Data.Span) is var link and not 0) scope.Links.Add(link);
                }
        foreach (var record in all) Programs(record, Id(record.FormKey));
        // A new game begins with the quest that both games name for it.
        foreach (var first in new[] { "VCG00", "CG00" }.Where(_names.ContainsKey).Take(1))
        {
            _facts[("runs", _names[first], 0)] = "a new game";
            if (_stages[_names[first]].Count > 0) _facts[("stage", _names[first], _stages[_names[first]].Min(stage => stage.Index))] = "a new game";
        }
    }

    private uint Topic(FalloutPluginRecord info)
    {
        foreach (var group in info.Groups) if (group.Type == 7) return Id(info.Plugin.AdjustFormId(group.LabelAsUInt32));
        return 0;
    }

    private void Script(uint id, FalloutPluginSubrecord[] fields)
    {
        var own = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        uint index = 0;
        foreach (var field in fields)
            if (field.Signature == "SLSD") index = BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span);
            else if (field.Signature == "SCVR")
            {
                var name = FalloutDialogueTopic.Text(field.Data.Span);
                own.Add(name);
                _variables[(id, index)] = name.ToLowerInvariant();
            }
        _scopes[id] = new(id, own);
    }

    private void Programs(FalloutPluginRecord record, uint id)
    {
        if (record.Signature is not ("SCPT" or "INFO" or "QUST" or "TERM" or "PACK" or "PERK" or "IDLE")) return;
        var fields = record.ReadSubrecords().ToArray();
        var label = Label(id);
        FalloutPluginSubrecord[] Conditions(int from, int to) => [.. fields[from..to].Where(field => field.Signature == "CTDA")];
        void Add(string at, Func<bool> runs, int from, int to, string when = "", Func<IEnumerable<string>>? needs = null)
        {
            for (var index = from; index < to; index++)
                if (fields[index].Signature == "SCTX" && Parse(FalloutDialogueTopic.ScriptText(fields[index].Data.Span), null) is { Count: > 0 } lines) _pieces.Add(new(id, at, new(id, new(StringComparer.OrdinalIgnoreCase)), runs, lines, when, needs));
        }
        switch (record.Signature)
        {
            case "SCPT":
                {
                    var scope = _scopes[id];
                    var source = fields.FirstOrDefault(field => field.Signature == "SCTX").Data;
                    if (source.IsEmpty) return;
                    var quests = scope.Bearers.Where(bearer => _forms[bearer].Kind == "QUST").ToArray();
                    var things = scope.Bearers.Where(bearer => _forms[bearer].Kind is not ("QUST" or "MGEF")).ToArray();
                    var always = scope.Bearers.Any(bearer => _forms[bearer].Kind is "MGEF" or "CHAL");
                    if (Parse(FalloutDialogueTopic.ScriptText(source.Span), scope) is { Count: > 0 } lines)
                        foreach (var (when, block) in Blocks(lines))
                        {
                            // What stands in the world switched off is still told that its place is there and that time goes by, except people and animals.
                            var asleep = when is "gamemode" or "onload" && things.Any(thing => _forms[thing].Kind is not ("NPC_" or "CREA") && _refsOf.ContainsKey(thing));
                            _pieces.Add(new(id, label, scope, () => always || asleep || quests.Any(quest => Has("runs", quest)) || things.Any(thing => Has("thing", thing)) || when == "onactivate" && scope.Selves.Any(self => Has("worked", self)), block, when,
                                () => quests.Length > 0 && things.Length == 0 ? quests.Take(1).Select(quest => Need("runs", quest, 0, "==", 1, false)) : []));
                        }
                    break;
                }
            case "QUST":
                {
                    _stages[id] = [];
                    _objectives[id] = [];
                    if (fields.FirstOrDefault(field => field.Signature == "DATA").Data is { IsEmpty: false } data && (data.Span[0] & 1) != 0) _facts[("runs", id, 0)] = "it runs from the start";
                    var index = 0;
                    for (var at = 0; at < fields.Length; at++)
                    {
                        if (fields[at].Signature == "INDX") index = BinaryPrimitives.ReadInt16LittleEndian(fields[at].Data.Span);
                        if (fields[at].Signature == "QOBJ") _objectives[id].Add(BinaryPrimitives.ReadInt32LittleEndian(fields[at].Data.Span));
                        if (fields[at].Signature == "INDX" && (at + 1 >= fields.Length || fields[at + 1].Signature != "QSDT")) _stages[id].Add(new(index, 0, [], record));
                        if (fields[at].Signature != "QSDT") continue;
                        var to = at + 1;
                        while (to < fields.Length && fields[to].Signature is not ("INDX" or "QSDT" or "QOBJ")) to++;
                        var conditions = Conditions(at, to);
                        var stage = index;
                        _stages[id].Add(new(index, fields[at].Data.Span[0], conditions, record));
                        Add($"{label} stage {index}", () => Has("stage", id, stage) && May(record, conditions), at, to, "", () => Needs(record, conditions).Prepend(Need("stage", id, stage, "==", 1, false)));
                    }
                    break;
                }
            case "INFO":
                {
                    var conditions = Conditions(0, fields.Length);
                    var quest = fields.FirstOrDefault(field => field.Signature == "QSTI").Data is { IsEmpty: false } whose ? Form(record, whose.Span) : 0;
                    var topic = _topicOf[id];
                    FalloutPluginSubrecord[] above = quest != 0 && _forms.TryGetValue(quest, out var owner) ? [.. owner.Record.ReadSubrecords().TakeWhile(field => field.Signature is not ("INDX" or "QOBJ")).Where(field => field.Signature == "CTDA")] : [];
                    var leads = fields.Where(field => field.Signature is "NAME" or "TCLT" or "TCFU").Select(field => field.Signature == "TCFU" ? _topicOf.GetValueOrDefault(Form(record, field.Data.Span)) : Form(record, field.Data.Span)).ToArray();
                    var from = fields.Where(field => field.Signature == "TCLF").Select(field => Form(record, field.Data.Span)).ToArray();
                    var (kind, flags) = _topics.GetValueOrDefault(topic);
                    var title = _forms.TryGetValue(topic, out var named) ? named.Name : "";
                    var open = kind != 0 || (flags & 2) != 0 || title.Equals("GREETING", StringComparison.OrdinalIgnoreCase) || title.Equals("GOODBYE", StringComparison.OrdinalIgnoreCase) || title.Equals("HELLO", StringComparison.OrdinalIgnoreCase);
                    bool Sayable() => (open || Has("topic", topic) || from.Any(other => _topicInfos.GetValueOrDefault(other)?.Any(_said.Contains) == true)) && (quest == 0 || Has("runs", quest)) &&
                        (above.Length == 0 || May(_forms[quest].Record, above)) && May(record, conditions);
                    _infos.Add((id, Sayable, leads));
                    Add($"{label} of {Label(topic)}", () => _said.Contains(id), 0, fields.Length, "",
                        () => (quest == 0 ? [] : Needs(_forms[quest].Record, above).Prepend(Need("runs", quest, 0, "==", 1, false))).Concat(open || Linked(topic) ? [] : [Need("topic", topic, 0, "==", 1, false)]).Concat(Needs(record, conditions)));
                    break;
                }
            case "TERM":
                for (var at = 0; at < fields.Length; at++)
                {
                    if (fields[at].Signature != "ITXT") continue;
                    var to = at + 1;
                    while (to < fields.Length && fields[to].Signature != "ITXT") to++;
                    var conditions = Conditions(at, to);
                    Add($"{label} choice", () => Has("thing", id) && May(record, conditions), at, to, System.Text.Encoding.Latin1.GetString(fields[at].Data.Span).TrimEnd('\0').Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' '), () => Needs(record, conditions));
                }
                Add(label, () => Has("thing", id), 0, Array.FindIndex(fields, field => field.Signature == "ITXT") is var first and >= 0 ? first : fields.Length);
                break;
            case "PACK":
                {
                    var conditions = Conditions(0, fields.Length);
                    _infos.Add((id, () => Has("routine", id) && May(record, conditions), [.. _holds.GetValueOrDefault(id) ?? []]));
                    _topicOf[id] = id;
                    Add(label, () => _said.Contains(id), 0, fields.Length, "", () => Needs(record, conditions));
                    break;
                }
            default:
                Add(label, () => true, 0, fields.Length);
                break;
        }
    }

    // ---- Reading script text ----

    private static readonly Regex Words = new("\"[^\"]*\"|\\d+\\.\\d*(?![A-Za-z_])|\\.\\d+|\\w+(?:\\s*\\.\\s*[A-Za-z_]\\w*)?|&&|\\|\\||[=!<>]=|[-+*/%<>()]", RegexOptions.Compiled);
    private const string Begins = "\u0001";

    private static IEnumerable<(string When, IReadOnlyList<Line> Lines)> Blocks(IReadOnlyList<Line> lines)
    {
        var block = new List<Line>();
        var when = "";
        foreach (var line in lines) if (line.Text == Begins)
        {
            if (block.Count > 0) yield return (when, block);
            block = [];
            when = line.Into!;
        }
        else block.Add(line);
        if (block.Count > 0) yield return (when, block);
    }

    private List<Line> Parse(string source, Scope? scope)
    {
        var lines = new List<Line>();
        var own = scope?.Own ?? [];
        foreach (var raw in source.Split('\n', '\r'))
        {
            var text = FalloutGameModeProgram.StripComment(raw).Trim();
            if (text.Length == 0) continue;
            var words = Words.Matches(text).Select(match => match.Value.StartsWith('"') ? match.Value : Regex.Replace(match.Value, "\\s", "")).ToList();
            if (words.Count == 0) continue;
            var first = words[0].ToLowerInvariant();
            if (first is "scn" or "scriptname" or "short" or "long" or "int" or "float" or "ref" or "reference")
            {
                if (first is not ("scn" or "scriptname") && words.Count > 1) own.Add(words[1]);
                continue;
            }
            if (first is "begin" or "end")
            {
                lines.Add(new(Step.EndIf, null, first == "begin" && words.Count > 1 ? words[1].ToLowerInvariant() : "", Begins));
                continue;
            }
            try
            {
                var at = 1;
                switch (first)
                {
                    case "if":
                        lines.Add(new(Step.If, Expression(words, ref at, own, 0), null, text));
                        break;
                    case "elseif":
                        lines.Add(new(Step.ElseIf, Expression(words, ref at, own, 0), null, text));
                        break;
                    case "else" when words.Count > 1 && words[1].Equals("if", StringComparison.OrdinalIgnoreCase):
                        at = 2;
                        lines.Add(new(Step.ElseIf, Expression(words, ref at, own, 0), null, text));
                        break;
                    case "else":
                        lines.Add(new(Step.Else, null, null, text));
                        break;
                    case "endif":
                        lines.Add(new(Step.EndIf, null, null, text));
                        break;
                    case "return":
                        lines.Add(new(Step.Return, null, null, text));
                        break;
                    case "set":
                        at = 3;
                        lines.Add(new(Step.Set, Expression(words, ref at, own, 0), words[1], text));
                        break;
                    default:
                        at = 0;
                        lines.Add(new(Step.Do, Command(words, ref at, own, true), null, text));
                        break;
                }
            }
            catch (Exception error) when (error is FormatException or ArgumentOutOfRangeException)
            {
                _strange.Add("unread: " + text);
                if (first is "if") lines.Add(new(Step.If, new Number(1), null, text));
            }
        }
        return lines;
    }

    private static int Weight(string sign) => sign switch { "||" => 1, "&&" => 2, "==" or "!=" or "<" or ">" or "<=" or ">=" => 3, "+" or "-" => 4, "*" or "/" or "%" => 5, _ => 0 };
    private static Term Expression(List<string> words, ref int at, HashSet<string> own, int least)
    {
        Term left;
        if (words[at] == "(")
        {
            at++;
            left = Expression(words, ref at, own, 0);
            if (at < words.Count && words[at] == ")") at++;
        }
        else if (words[at] == "-")
        {
            at++;
            left = Expression(words, ref at, own, 6) is var below && below is Number whole ? new Number(-whole.Value) : new Two("-", new Number(0), below);
        }
        else left = Command(words, ref at, own, false);
        while (at < words.Count && Weight(words[at]) is var weight && weight > least)
        {
            var sign = words[at++];
            left = new Two(sign, left, Expression(words, ref at, own, weight));
        }
        return left;
    }

    private static Term Command(List<string> words, ref int at, HashSet<string> own, bool line)
    {
        var word = words[at++];
        if (double.TryParse(word, NumberStyles.Float, CultureInfo.InvariantCulture, out var number)) return new Number(number);
        if (word is ")" or "(" || Weight(word) != 0) throw new FormatException(word);
        var dot = word.IndexOf('.');
        var name = word[(dot + 1)..];
        if (word[0] == '"' || !FalloutCompiledScriptCommands.IsCommand(name) || dot < 0 && own.Contains(word)) return line ? throw new FormatException(word) : new Name(word);
        var arguments = new List<Term>();
        while (at < words.Count && words[at] != ")" && (Weight(words[at]) == 0 || line && words[at] == "-"))
        {
            if (words[at] == "(")
            {
                at++;
                arguments.Add(Expression(words, ref at, own, 0));
                if (at < words.Count) at++;
                continue;
            }
            if (words[at] == "-")
            {
                at++;
                arguments.Add(double.TryParse(words[at++], NumberStyles.Float, CultureInfo.InvariantCulture, out var below) ? new Number(-below) : new Number(0));
                continue;
            }
            var argument = words[at++];
            arguments.Add(double.TryParse(argument, NumberStyles.Float, CultureInfo.InvariantCulture, out var value) ? new Number(value) : argument[0] == '"' ? new Number(0) : new Name(argument));
        }
        return new Ask(dot < 0 ? null : word[..dot], FalloutCompiledScriptCommands.FullName(name).ToLowerInvariant(), arguments);
    }

    // ---- What came of it ----

    private int Report(int rounds, string[] wanted)
    {
        int ends = 0, ended = 0, stages = 0, reached = 0, starts = 0, blocked = 0, cutEnds = 0;
        // Where the game's own files say that a stage or an objective comes about, whether or not it ever does.
        var told = new Dictionary<(string Kind, uint Quest, int Index), List<string>>();
        foreach (var piece in _pieces)
            foreach (var line in piece.Lines)
                if (line.Term is Ask { Arguments.Count: > 1 } ask && ask.Command is "setstage" or "setobjectivedisplayed" && line.Term is Ask { Arguments: [Name whose, Number which, ..] } && _names.TryGetValue(whose.Text, out var quest))
                {
                    var key = (ask.Command == "setstage" ? "stage" : "shown", quest, (int)which.Value);
                    if (!told.TryGetValue(key, out var places)) told.Add(key, places = []);
                    if (piece.Runs())
                    {
                        var kept = new Dictionary<Line, string>();
                        Walk(piece, kept);
                        places.Add($"{piece.Label} asks \"{kept.GetValueOrDefault(line, line.Text)}\"");
                    }
                    else places.Add($"{piece.Label} never runs: {Reason(piece.Source)}");
                }
        var ending = _pieces.SelectMany(piece => piece.Lines).Select(line => line.Term).OfType<Ask>().Where(ask => ask.Command is "completequest" or "failquest" && ask.Arguments.Count > 0).Select(ask => ask.Arguments[0]).OfType<Name>().Select(name => _names.GetValueOrDefault(name.Text)).ToHashSet();
        foreach (var (quest, list) in _stages.OrderBy(entry => _forms[entry.Key].Name, StringComparer.OrdinalIgnoreCase))
        {
            var indices = list.Select(stage => stage.Index).Distinct().Order().ToArray();
            var missing = indices.Where(index => !Has("stage", quest, index)).ToArray();
            stages += indices.Length;
            reached += indices.Length - missing.Length;
            var hasEnd = list.Any(stage => (stage.Flags & 3) != 0) || ending.Contains(quest);
            var runs = Has("runs", quest);
            if (runs) starts++;
            var ok = Has("done", quest) || Has("failed", quest);
            if (hasEnd)
            {
                ends++;
                if (ok) ended++;
            }
            var goals = _objectives[quest];
            var unseen = goals.Where(goal => !Has("shown", quest, goal)).ToArray();
            if (hasEnd && !ok && !list.Any(stage => told.ContainsKey(("stage", quest, stage.Index)))) cutEnds++;
            foreach (var (kind, index) in missing.Select(index => ("stage", index)).Concat(unseen.Select(goal => ("shown", goal))))
                if (told.TryGetValue((kind, quest, index), out var places))
                {
                    if (kind == "stage") blocked++;
                    Console.WriteLine($"BLOCKED\t{Label(quest)[5..]}\t{kind} {index}\t{string.Join(" | ", places.Distinct().Take(4))}");
                }
            if (!runs || missing.Length > 0 || hasEnd && !ok || unseen.Length > 0)
                Console.WriteLine($"QUEST\t{Label(quest)[5..]}\t{(goals.Count > 0 ? "journal" : "hidden")}\t{(!runs ? "NEVER STARTS" : hasEnd && !ok ? "NO ENDING" : "ok")}\tstages {indices.Length - missing.Length}/{indices.Length}\tmissing {string.Join(',', missing)}\tgoals {string.Join(',', unseen)}");
        }
        foreach (var name in wanted) if (_names.TryGetValue(name, out var quest)) Why(quest);
        if (wanted.Contains("ways")) Tell();
        if (wanted.Contains("strange")) foreach (var word in _strange.Order(StringComparer.OrdinalIgnoreCase)) Console.WriteLine("STRANGE\t" + word);
        Console.WriteLine($"PROOF\trounds={rounds}\tquests={_stages.Count}\tstart={starts}\tendings={ended}/{ends}\tstages={reached}/{stages}\tblocked={blocked}\tcut={stages - reached - blocked}\tcut endings={cutEnds}\tlines said={_infos.Count(info => _said.Contains(info.Id))}/{_infos.Count}\tpieces={_pieces.Count}\tstrange={_strange.Count}");
        return 0;
    }

    /// <summary>What keeps a script, a line of talk or a routine from ever having its turn.</summary>
    private string Reason(uint source, int depth = 0)
    {
        var record = _forms[source].Record;
        var fields = record.ReadSubrecords().ToArray();
        string Asked()
        {
            foreach (var field in fields.Where(field => field.Signature == "CTDA"))
                if (FalloutCondition.Read(record, field.Data.Span) is var condition && !Holds(record, condition))
                {
                    var command = Commands[(ushort)(condition.Function + 0x1000)];
                    string Named(uint raw, int at) => at < command.ParameterSignature.Length && command.ParameterSignature[at] == 'R' ? Label(Real(record, raw)) : raw.ToString(CultureInfo.InvariantCulture);
                    return $"{command.Name}({Named(condition.Argument1, 0)}, {Named(condition.Argument2, 1)}) {(condition.Flags >> 5) switch { 0 => "==", 1 => "!=", 2 => ">", 3 => ">=", 4 => "<", _ => "<=" }} {condition.Comparison}{((condition.Flags & 1) != 0 ? " or" : "")}";
                }
            return "";
        }
        switch (record.Signature)
        {
            case "SCPT":
                {
                    if (_scopes[source].Bearers is not { Count: > 0 } bearers) return "nothing bears it";
                    return string.Join(", ", bearers.Take(3).Select(bearer => _forms[bearer].Kind == "QUST" ? $"{Label(bearer)} never runs" : _refsOf.GetValueOrDefault(bearer) is { Count: > 0 } stands ? $"{Label(bearer)} stands switched off ({string.Join(' ', stands.Take(3).Select(Label))})" : $"{Label(bearer)} is nowhere"));
                }
            case "INFO":
                {
                    var quest = fields.FirstOrDefault(field => field.Signature == "QSTI").Data is { IsEmpty: false } whose ? Form(record, whose.Span) : 0;
                    if (quest != 0 && !Has("runs", quest)) return Label(quest) + " never runs";
                    if (Asked() is { Length: > 0 } asked) return asked;
                    var topic = _topicOf[source];
                    if (depth > 2) return "nobody leads to " + Label(topic);
                    var leads = _forms.Values.Where(form => form.Kind == "INFO" && form.Record.ReadSubrecords().Any(field => field.Signature is "NAME" or "TCLT" && Form(form.Record, field.Data.Span) == topic)).Select(form => Id(form.Record.FormKey)).ToArray();
                    return leads.Length == 0 ? "nobody leads to " + Label(topic) : $"{Label(topic)} < {Label(leads[0])} < {Reason(leads[0], depth + 1)}";
                }
            case "PACK": return Has("routine", source) ? Asked() : "nobody has the routine";
            case "TERM": return Has("thing", source) ? Asked() : _refsOf.ContainsKey(source) ? "it stands switched off" : "it is nowhere";
            case "QUST": return "its stage is never reached";
            default: return "";
        }
    }

    /// <summary>Who or what in the world a cause belongs to: the speaker of a line, the bearer of a script, the holder of an item.</summary>
    private IEnumerable<(uint Reference, uint Thing)> Bodies(uint source)
    {
        var record = _forms[source].Record;
        switch (record.Signature)
        {
            case "SCPT": return _scopes[source].Bearers.SelectMany(Stands);
            case "TERM": return Stands(source);
            case "PACK": return _routines.Where(pair => pair.Value.Contains(source)).SelectMany(pair => _refsOf.ContainsKey(pair.Key) ? _refsOf[pair.Key].Select(stands => (stands, 0u)) : [(pair.Key, 0u)]);
            case "INFO":
                {
                    var quest = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "QSTI").Data is { IsEmpty: false } whose ? Form(record, whose.Span) : 0;
                    var asked = new[] { source, quest }.Where(_forms.ContainsKey).SelectMany(id => _forms[id].Record.ReadSubrecords().TakeWhile(field => field.Signature is not ("INDX" or "QOBJ")).Where(field => field.Signature == "CTDA")
                        .Select(field => FalloutCondition.Read(_forms[id].Record, field.Data.Span)).Where(condition => condition.RunOn == 0 && condition.Comparison == 1 && condition.Flags >> 5 == 0).Select(condition => (condition.Function, Form: Real(_forms[id].Record, condition.Argument1)))).ToArray();
                    var named = asked.Where(ask => ask.Function is 72).SelectMany(ask => Stands(ask.Form)).Concat(asked.Where(ask => ask.Function is 136).Select(ask => (ask.Form, 0u))).ToArray();
                    if (named.Length > 0) return named;
                    // Nobody by name: whoever has the voice or belongs to the group.
                    return asked.Where(ask => ask.Function is 71 or 427).SelectMany(ask => _refsOf.Where(pair => _forms.TryGetValue(pair.Key, out var body) && body.Kind is "NPC_" or "CREA" &&
                        _forms[pair.Key].Record.ReadSubrecords().Any(field => field.Signature == (ask.Function == 71 ? "SNAM" : "VTCK") && Form(_forms[pair.Key].Record, field.Data.Span) == ask.Form)).SelectMany(pair => pair.Value.Select(stands => (stands, 0u))));
                }
            default: return [];
        }
    }

    private void Why(uint quest)
    {
        foreach (var kind in new[] { "runs", "stage", "shown", "met", "done", "failed" })
            foreach (var (fact, why) in _facts.Where(fact => fact.Key.Kind == kind && fact.Key.Form == quest).OrderBy(fact => fact.Key.Index)) Console.WriteLine($"WHY\t{Label(quest)[5..]}\t{kind} {fact.Index}\t{why}");
    }
}
