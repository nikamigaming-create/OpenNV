using System.Buffers.Binary;
using System.Globalization;
using OpenNV.Runtime.Content;

/// <summary>
/// Writes down every way that something comes about and what each way asks for first, so that a tool can play a quest in the running game
/// from its end back to what can be done now.
/// </summary>
internal sealed partial class QuestProof
{
    private readonly Dictionary<(string Kind, uint Form, int Index, uint Source, string When, string Text, string Needs), string> _ways = [];
    private readonly Dictionary<Line, string> _asks = new(ReferenceEqualityComparer.Instance);
    private readonly Stack<Term?> _within = new();
    private Line? _line;
    private Dictionary<(uint, string), uint>? _numbers;
    private readonly Dictionary<uint, Piece> _asked = [];

    private void Within(Line line)
    {
        _line = line;
        if (line.Step == Step.If) _within.Push(line.Term);
        else if (line.Step is Step.ElseIf or Step.Else or Step.EndIf && _within.Count > 0)
        {
            _within.Pop();
            if (line.Step != Step.EndIf) _within.Push(line.Term);
        }
    }

    private void Way(string kind, uint form, int index, string value = "")
    {
        if (_by is { } by && _line is not null) _ways[(kind, form, index, by.Source, by.When, _why, Asks(by, _line))] = value;
    }

    private string Asks(Piece by, Line line)
    {
        if (!_asks.TryGetValue(line, out var asks)) _asks.Add(line, asks = string.Join(' ', (by.Needs?.Invoke() ?? []).Concat(_within.Where(term => term is not null).SelectMany(term => Needs(term!, by.Scope, false))).Distinct()));
        return asks;
    }

    // A script that answers a touch decides itself when its computer opens.
    private readonly Dictionary<uint, HashSet<string>> _opens = [];
    private void Opens()
    {
        if (_by is not { When: "onactivate" } by || _line is null) return;
        if (!_opens.TryGetValue(by.Source, out var asks)) _opens.Add(by.Source, asks = []);
        asks.Add(Asks(by, _line));
    }

    // The answers of a question that its script asks may themselves wait for something, such as a spare part to answer "repair it" with.
    private readonly Dictionary<uint, HashSet<uint>> _shows = [];
    private void Shows(uint message)
    {
        if (_by is not { } by) return;
        if (!_shows.TryGetValue(by.Source, out var all)) _shows.Add(by.Source, all = []);
        all.Add(message);
        if (_line is null) return;
        if (!_showsOnly.TryGetValue(by.Source, out var asks)) _showsOnly.Add(by.Source, asks = []);
        asks.Add(Asks(by, _line));
    }

    // A script reads which button was pressed only after it has put its question, and it puts that only under conditions of its own.
    private readonly Dictionary<uint, HashSet<string>> _showsOnly = [];
    private static string OneOf(IReadOnlyCollection<string> ways) => ways.Count == 1 ? ways.First() :
        string.Join(' ', ways.SelectMany(way => way.Split(' ', StringSplitOptions.RemoveEmptyEntries)).Select(need => need[..(need.LastIndexOf(',') + 1)] + "or").Distinct());

    private string Answers((string Kind, uint Form, int Index, uint Source, string When, string Text, string Needs) way)
    {
        if (way.Kind == "var" && way.Text.Contains("getbuttonpressed", StringComparison.OrdinalIgnoreCase)) 
        {
            // What is only said after an answer is not the question.
            var self = $"var,{way.Source:x8},{way.Index},";
            return _showsOnly.TryGetValue(way.Source, out var put) ? OneOf([.. put.Where(asks => !asks.Contains(self))]) : "";
        }
        if (way.When != "gamemode" || !_shows.TryGetValue(way.Source, out var messages)) return "";
        foreach (var need in way.Needs.Split(' ').Select(need => need.Split(',')).Where(need => need is ["var", _, _, "==", _, _] && need[1] == way.Source.ToString("x8")))
        {
            var index = int.Parse(need[2], CultureInfo.InvariantCulture);
            if (!double.TryParse(need[4], CultureInfo.InvariantCulture, out var pressed) || pressed < 0) continue;
            if (!_ways.Keys.Any(other => other.Kind == "var" && other.Form == way.Source && other.Index == index && other.Source == way.Source && other.Text.Contains("getbuttonpressed", StringComparison.OrdinalIgnoreCase))) continue;
            var asked = messages.Select(message => Button(message, (int)pressed)).Where(button => button is not null).Distinct().ToArray();
            if (asked.Length == 1) return asked[0]!;
        }
        return "";
    }

    private string? Button(uint message, int button)
    {
        var at = -1;
        var conditions = new List<FalloutPluginSubrecord>();
        var record = _forms[message].Record;
        foreach (var field in record.ReadSubrecords()) if (field.Signature == "ITXT") at++; else if (field.Signature == "CTDA" && at == button) conditions.Add(field);
        return at < button ? null : string.Join(' ', Needs(record, conditions).Distinct());
    }

    private string Opened(uint screen)
    {
        // A page further in is opened from the first one, which is what stands in the world.
        var doors = Stands(screen).Select(stands => ScriptOf(stands.Item1)).Where(_opens.ContainsKey).Distinct().SelectMany(script => _opens[script]).Distinct().ToArray();
        return OneOf(doors);
    }

    private void WayTo(uint owner, string name, Worth worth) => Way("var", owner, (int)VariableNumber(owner, name), worth.Values is null ? "?" : string.Join(',', worth.Values.Take(12).Select(value => value.ToString(CultureInfo.InvariantCulture))));
    private uint VariableNumber(uint owner, string name) => (_numbers ??= _variables.GroupBy(pair => (pair.Key.Item1, pair.Value)).ToDictionary(group => group.Key, group => group.Min(pair => pair.Key.Item2))).GetValueOrDefault((owner, name));

    // ---- What has to be so first ----

    private static bool Fits(string sign, double value, double wanted) => Both(sign, new Worth([value]), new Worth([wanted])).MayHold;

    private IEnumerable<string> Needs(Term term, Scope scope, bool either)
    {
        if (term is Two { Sign: "&&" or "||" } both) return Needs(both.Left, scope, either || both.Sign == "||").Concat(Needs(both.Right, scope, either || both.Sign == "||"));
        var (left, sign, value) = term is Two { Right: Number right } two ? (two.Left, two.Sign, right.Value) : (term, "!=", 0d);
        return left switch
        {
            Name name when !scope.Own.Contains(name.Text) && !name.Text.Contains('.') && _names.TryGetValue(name.Text, out var form) && _forms[form].Kind != "GLOB" => [],
            Name name => Owners(name.Text, scope).Select(owner => Need("var", owner.Owner, (int)VariableNumber(owner.Owner, owner.Name), sign, value, either)),
            Ask ask => Asked(ask.Command, ask.Target is null ? scope.Selves : Each(Lookup(ask.Target, scope)), [.. ask.Arguments.Select(argument => argument is Name or Number ? Work(argument, scope) : Worth.Any)], sign, value, either),
            _ => [],
        };
    }

    private static string Need(string kind, uint form, int index, string sign, double value, bool either) => $"{kind},{form:x8},{index},{sign},{value.ToString(CultureInfo.InvariantCulture)},{(either ? "or" : "and")}";

    private IEnumerable<string> Asked(string command, IEnumerable<uint> whom, Worth[] arguments, string sign, double value, bool either)
    {
        IEnumerable<uint> Forms() => arguments.Length > 0 ? Each(arguments[0]).Take(4) : [];
        var second = arguments.Length > 1 && arguments[1].Values is [var one, ..] ? (int)one : 0;
        bool yes = Fits(sign, 1, value) && !Fits(sign, 0, value), no = Fits(sign, 0, value) && !Fits(sign, 1, value);
        IEnumerable<string> True(string kind, int index = 0) => yes ? Forms().Select(form => Need(kind, form, index, "==", 1, either)) : [];
        switch (command)
        {
            // How far a quest has come. Several steps may do for that, and one that has been passed no longer does.
            case "getstage": return Forms().Where(_stages.ContainsKey).Select(quest => Need("at", quest, 0, sign, value, either));
            case "getstagedone": return True("stage", second);
            case "getquestrunning": return True("runs");
            case "getquestcompleted": return True("done");
            case "getobjectivedisplayed": return True("shown", second);
            case "getobjectivecompleted": return True("met", second);
            // What lies in a chest was put there by somebody: the player carries it over.
            case "getitemcount" when !whom.Contains(0x14u) && whom.Where(chest => _baseOf.TryGetValue(chest, out var kind) && _forms.TryGetValue(kind, out var stands) && stands.Kind == "CONT").ToArray() is { Length: > 0 } chests:
                return Fits(sign, 0, value) ? [] : Forms().SelectMany(item => chests.Take(2).Select(chest => Need("laid", item, (int)chest, sign, value, either || chests.Length > 1)));
            case "getitemcount" or "gethasnote": return Fits(sign, 0, value) ? [] : Forms().Select(item => Need("thing", item, 0, sign, value, either));
            case "getdeadcount": return Fits(sign, 0, value) ? [] : Forms().Select(body => Need("fallen", body, 0, sign, value, either));
            case "getdead": return yes ? whom.Where(_refs.ContainsKey).Take(8).Select(body => Need("dead", body, 0, "==", 1, either)) : [];
            case "getdisabled": return yes || no ? whom.Where(_refs.ContainsKey).Take(8).Select(body => Need(yes ? "off" : "on", body, 0, "==", 1, either)) : [];
            // Where the player has to stand: in a place, or near something.
            case "getincell" or "getinworldspace": return yes && whom.Contains(0x14u) ? Forms().Select(place => Need("place", place, 0, "==", 1, either)) : [];
            case "getdistance":
                if (sign is not ("<" or "<=") || value <= 0) return [];
                var near = whom.Contains(0x14u) ? Forms() : arguments.Length > 0 && Each(arguments[0]).Contains(0x14u) ? whom.Take(4) : [];
                return near.Where(_refs.ContainsKey).Select(thing => Need("near", thing, (int)value, "==", 1, either));
            case "getglobalvalue": return Forms().Select(global => Need("var", global, 0, sign, value, either));
            default: return [];
        }
    }

    private IEnumerable<string> Needs(FalloutPluginRecord record, IReadOnlyList<FalloutPluginSubrecord> conditions)
    {
        var before = false;
        foreach (var field in conditions)
        {
            var condition = FalloutCondition.Read(record, field.Data.Span);
            var either = before || (condition.Flags & 1) != 0;
            before = (condition.Flags & 1) != 0;
            if ((condition.Flags & 4) != 0 || !Commands.TryGetValue((ushort)(condition.Function + 0x1000), out var command)) continue;
            var sign = (condition.Flags >> 5) switch { 0 => "==", 1 => "!=", 2 => ">", 3 => ">=", 4 => "<", _ => "<=" };
            var name = command.Name.ToLowerInvariant();
            double value = condition.Comparison;
            if (name is "getquestvariable" or "getscriptvariable")
            {
                if (ScriptOf(Real(record, condition.Argument1)) is var script and not 0) yield return Need("var", script, (int)condition.Argument2, sign, value, either);
                continue;
            }
            var raw = new[] { condition.Argument1, condition.Argument2 };
            var arguments = raw.Select((one, index) => index < command.ParameterSignature.Length && command.ParameterSignature[index] is 'R' ? Worth.Of(Real(record, one)) : new Worth([one])).ToArray();
            foreach (var need in Asked(name, condition.SubjectRunOn == 2 ? [Real(record, condition.Reference)] : [], arguments, sign, value, either)) yield return need;
        }
    }

    // Whether some other line of talk offers this topic. Otherwise somebody has to bring it up first.
    private HashSet<uint>? _linked;
    private bool Linked(uint topic) => (_linked ??= [.. Lines("TCLT", "TCFU").Select(link => link.Topic).Concat(_forms.Where(form => form.Value.Kind == "INFO" && form.Value.Record.ReadSubrecords().Any(field => field.Signature == "TCLF")).Select(form => _topicOf[form.Key]))]).Contains(topic);
    private IEnumerable<(uint Info, uint Topic)> Lines(params string[] fields) => _forms.Where(form => form.Value.Kind == "INFO").SelectMany(form => form.Value.Record.ReadSubrecords().Where(field => fields.Contains(field.Signature))
        .Select(field => (form.Key, field.Signature == "TCFU" ? _topicOf.GetValueOrDefault(Form(form.Value.Record, field.Data.Span)) : Form(form.Value.Record, field.Data.Span))));

    private void Tell()
    {
        foreach (var piece in _pieces.Where(piece => _forms[piece.Source].Kind == "INFO")) _asked[piece.Source] = piece;
        foreach (var (info, topic) in Lines("NAME").Where(link => _said.Contains(link.Info) && !Linked(link.Topic)))
        {
            var needs = _asked.TryGetValue(info, out var piece) ? string.Join(' ', piece.Needs!().Distinct()) : string.Join(' ', Needs(_forms[info].Record, [.. _forms[info].Record.ReadSubrecords().Where(field => field.Signature == "CTDA")]).Distinct());
            _ways[("topic", topic, 0, info, "", $"{Label(info)} of {Label(_topicOf[info])}: brings up {Label(topic)}", needs)] = "";
        }
        foreach (var (quest, list) in _stages) foreach (var stage in list) Console.WriteLine($"STAGE\t{quest:x8}\t{Label(quest)[5..]}\t{stage.Index}\t{stage.Flags}");
        foreach (var (way, value) in _ways.OrderBy(way => way.Key.Form).ThenBy(way => way.Key.Index).ThenBy(way => way.Key.Source).ThenBy(way => way.Key.Text, StringComparer.Ordinal))
            Console.WriteLine($"WAY\t{way.Form:x8}\t{way.Kind}\t{way.Index}\t{_forms[way.Source].Kind}\t{way.Source:x8}\t{way.When}\t{way.Text.Replace('\t', ' ')}\t{value}\t{(_forms[way.Source].Kind == "TERM" ? string.Join(' ', way.Needs.Split(' ').Concat(Opened(way.Source).Split(' ')).Where(need => need.Length > 0).Distinct()) : string.Join(' ', way.Needs.Split(' ').Concat(Answers(way).Split(' ')).Where(need => need.Length > 0).Distinct()))}");
        foreach (var source in _ways.Keys.Select(way => way.Source).Distinct().Order()) Console.WriteLine($"WHERE\t{source:x8}\t{_topicOf.GetValueOrDefault(source):x8}\t{string.Join(' ', Bodies(source).Distinct().Take(24).Select(body => $"{body.Reference:x8}:{body.Thing:x8}"))}");
        // A talking tree or an intercom answers only where its script lets it.
        foreach (var (script, asks) in _opens) foreach (var reference in _scopes[script].Selves.Where(self => _baseOf.TryGetValue(self, out var kind) && _forms.TryGetValue(kind, out var stands) && stands.Kind == "TACT").Order())
            Console.WriteLine($"HEARS\t{reference:x8}\t{OneOf(asks)}");
        foreach (var link in _infos.Where(info => _forms[info.Id].Kind == "INFO").SelectMany(info => info.Topics.Where(topic => topic != 0).Select(topic => (From: _topicOf[info.Id], To: topic))).Distinct().Order()) Console.WriteLine($"LINK\t{link.From:x8}\t{link.To:x8}");
        var offers = _infos.ToLookup(info => info.Id, info => info.Topics);
        foreach (var (info, piece) in _forms.Where(form => form.Value.Kind == "INFO").Select(form => (form.Key, form.Value.Record)))
        {
            var fields = piece.ReadSubrecords().ToArray();
            var quest = fields.FirstOrDefault(field => field.Signature == "QSTI").Data is { IsEmpty: false } whose ? Form(piece, whose.Span) : 0;
            var asked = fields.Where(field => field.Signature == "CTDA").ToArray();
            var who = asked.Select(field => FalloutCondition.Read(piece, field.Data.Span)).Where(condition => condition.Function == 72 && condition.RunOn == 0 && condition.Comparison == 1).Select(condition => Real(piece, condition.Argument1).ToString("x8"));
            var needs = (quest == 0 ? [] : new[] { Need("runs", quest, 0, "==", 1, false) }).Concat(Needs(piece, asked));
            Console.WriteLine($"ASK\t{info:x8}\t{_topicOf[info]:x8}\t{string.Join(' ', who)}\t{string.Join(' ', needs)}\t{string.Join(' ', offers[info].SelectMany(topics => topics).Where(topic => topic != 0).Distinct().Select(topic => topic.ToString("x8")))}");
        }
        foreach (var (reference, stands) in _refs.Where(pair => pair.Value.Parent != 0).OrderBy(pair => pair.Key)) Console.WriteLine($"PARENT\t{reference:x8}\t{stands.Parent:x8}\t{(stands.Opposite ? 1 : 0)}");
        foreach (var script in _ways.Keys.Where(way => way.Kind == "var").Select(way => way.Form).Distinct().Order())
            Console.WriteLine($"BEARER\t{script:x8}\t{(_forms[script].Kind == "GLOB" ? "GLOB" : string.Join(' ', (_scopes[script].Bearers.Where(bearer => _forms[bearer].Kind == "QUST").Concat(_scopes[script].Selves)).Take(4).Select(form => form.ToString("x8"))))}");
        var wanted = _ways.Keys.SelectMany(way => way.Needs.Split(' ')).Where(need => need.StartsWith("thing,", StringComparison.Ordinal) || need.StartsWith("laid,", StringComparison.Ordinal) || need.StartsWith("fallen,", StringComparison.Ordinal)).Select(need => uint.Parse(need.Split(',')[1], NumberStyles.HexNumber, CultureInfo.InvariantCulture)).Distinct().Order();
        // A door is the way into a place; without one, whatever stands there marks it.
        foreach (var place in _ways.Keys.SelectMany(way => way.Needs.Split(' ')).Where(need => need.StartsWith("place,", StringComparison.Ordinal)).Select(need => uint.Parse(need.Split(',')[1], NumberStyles.HexNumber, CultureInfo.InvariantCulture)).Distinct().Order())
        {
            if (!_forms.TryGetValue(place, out var where) || where.Kind != "CELL") continue;
            var inside = _records.EffectiveCellChildren(where.Record.FormKey, new HashSet<string> { "REFR", "ACHR", "ACRE" }).Where(record => _refs.TryGetValue(Id(record.FormKey), out var stands) && !stands.Off && stands.Parent == 0).ToArray();
            if ((inside.FirstOrDefault(record => record.ReadSubrecords().Any(field => field.Signature == "XTEL")) ?? inside.FirstOrDefault()) is { } mark) Console.WriteLine($"IN\t{place:x8}\t{Id(mark.FormKey):x8}");
        }
        foreach (var form in wanted) Console.WriteLine($"PLACED\t{form:x8}\t{string.Join(' ', Stands(form).Concat(Chanced(form)).Distinct().OrderBy(stands => stands.Item2 != 0).Take(60).Select(body => $"{body.Item1:x8}:{body.Item2:x8}"))}");
    }

    // What chests may hold by chance, through one list in another.
    private IEnumerable<(uint, uint)> Chanced(uint thing)
    {
        var lists = new HashSet<uint>();
        var open = new Queue<uint>([thing]);
        while (open.TryDequeue(out var inside)) foreach (var (list, held) in _holds) if (held.Contains(inside) && _forms.TryGetValue(list, out var form) && form.Kind == "LVLI" && lists.Add(list)) open.Enqueue(list);
        foreach (var (holder, held) in _holds) if (_forms.TryGetValue(holder, out var form) && form.Kind == "CONT" && held.Any(lists.Contains)) foreach (var stands in _refsOf.GetValueOrDefault(holder) ?? []) yield return (stands, thing);
    }

    private IEnumerable<(uint, uint)> Stands(uint thing)
    {
        foreach (var stands in _refsOf.GetValueOrDefault(thing) ?? []) yield return (stands, 0);
        foreach (var (holder, inside) in _holds) if (inside.Contains(thing)) foreach (var stands in _refsOf.GetValueOrDefault(holder) ?? []) yield return (stands, _forms[thing].Kind is "TERM" or "NPC_" or "CREA" ? 0 : thing);
    }
}
