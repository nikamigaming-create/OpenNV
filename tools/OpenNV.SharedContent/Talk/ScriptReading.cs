using System.Globalization;
using OpenNV.Runtime.Campaigns.Classic;

namespace OpenNV.SharedContent.Talk;

/// <summary>Which command stands behind a number of a compiled script.</summary>
internal sealed class CommandCodes(CommandBook book, string game)
{
    private readonly Dictionary<ushort, ScriptCommand> _commands = book.Commands.Where(command => command.Only is null || command.Only == game)
        .ToDictionary(command => ushort.Parse(command.Code, NumberStyles.HexNumber, CultureInfo.InvariantCulture));

    internal ScriptCommand Named(ushort code) => _commands.GetValueOrDefault(code) ?? throw new NotSupportedException($"The command {code:x4} is not in the book.");
}

/// <summary>
/// Turns one compiled procedure back into steps. The compiler keeps every value on a stack, so the steps come out by following
/// that stack without running anything: a statement ends when only the procedure's own variables are left on it. A command
/// whose answer nobody asked for leaves it there, and was a statement too.
/// </summary>
internal sealed class ProcedureReading(ClassicIntProgram program, IReadOnlyList<ClassicIntInstruction> code, CommandCodes commands, int parameters)
{
    private const ushort PushNumber = 0xc001, PushFraction = 0xa001, PushText = 0x9001,
        Begin = 0x802b, ReadShared = 0x8012, SetShared = 0x8013, ReadWorld = 0x8014, SetWorld = 0x8015, DeclareWorld = 0x8016, ReadOwn = 0x8032, SetOwn = 0x8031,
        Jump = 0x8004, If = 0x802f, While = 0x8030, Call = 0x8005, KeepAddress = 0x800d, SwapReturn = 0x8019, Return = 0x801c,
        Drop = 0x801a, Twice = 0x801b, ProcedureNamed = 0x8028, CheckArguments = 0x8027, DropBase = 0x8029, DropToBase = 0x802a, EndUninterrupted = 0x8003;

    // How an answer is handed back, after the value itself.
    private static readonly ushort[] ReturnOfValue = [KeepAddress, SwapReturn, DropToBase, DropBase, 0x800c, Return];

    private readonly Dictionary<int, int> _places = code.Select((instruction, index) => (instruction.Offset, index)).ToDictionary(row => row.Offset, row => row.index);
    private readonly Stack<ScriptValue> _values = [];
    private int _own;
    private bool _begun;

    /// <summary>The steps of the whole procedure.</summary>
    internal ScriptStep[] Read() => Read(0, code.Count);

    /// <summary>What a run of plain values leaves behind: the start of a script does nothing but lay out its shared variables.</summary>
    internal ScriptValue[] ReadStart()
    {
        var steps = new List<ScriptStep>();
        // The first instruction opens the shared variables and the last two enter the script.
        for (var place = 1; place < code.Count - 2; place++) place = Follow(place, code.Count, steps);
        return [.. _values.Reverse()];
    }

    private ScriptStep[] Read(int from, int to)
    {
        var steps = new List<ScriptStep>();
        for (var place = from; place < to; place++) place = Follow(place, to, steps);
        EndStatement(steps);
        return [.. steps];
    }

    /// <summary>Follows one instruction, or a whole question or loop, and gives back the last place that was read.</summary>
    private int Follow(int place, int to, List<ScriptStep> steps)
    {
        var instruction = code[place];
        switch (instruction.Opcode)
        {
            // Nothing else runs beside a script anyway, so the end of an uninterrupted stretch means nothing.
            case Begin or EndUninterrupted: break;
            case PushNumber:
                _values.Push(new(Number: instruction.Operand));
                break;
            case PushFraction:
                _values.Push(new(Fraction: BitConverter.Int32BitsToSingle(instruction.Operand!.Value)));
                break;
            case PushText:
                _values.Push(new(Text: TextAt(place)));
                break;
            case Twice:
                _values.Push(_values.Peek());
                break;
            case ReadShared:
                _values.Push(new(Reads: "shared " + PopIndex()));
                break;
            case ReadOwn:
                _values.Push(new(Reads: "own " + PopIndex()));
                break;
            case ReadWorld:
                _values.Push(new(Reads: "world " + _values.Pop().Text));
                break;
            case SetShared:
                Set("shared " + PopIndex(), steps);
                break;
            case SetOwn:
                Set("own " + PopIndex(), steps);
                break;
            case SetWorld:
                Set("world " + _values.Pop().Text, steps);
                break;
            case DeclareWorld:
                Emit(new(Do: "declare", With: [_values.Pop()]), steps);
                break;
            case ProcedureNamed when _values.Peek().Text is { } name:
                _values.Pop();
                _values.Push(new(Number: IndexOf(name)));
                break;
            case ProcedureNamed: break;
            case CheckArguments:
                _values.Pop();
                _values.Pop();
                break;
            case Drop:
                DropAnswer(steps);
                break;
            case Call:
                PushCall();
                break;
            // An empty Else is jumped over all the same.
            case Jump when PopPlace() == place + 1: break;
            case Jump: throw new NotSupportedException("The script goes on somewhere else.");
            case If: return FollowQuestion(place, to, steps);
            case While: return FollowLoop(place, steps);
            case KeepAddress when Matches(place, ReturnOfValue):
                Emit(new(Answer: _values.Pop()), steps);
                return place + ReturnOfValue.Length - 1;
            // The address to come back to, which a call lays down before its arguments.
            case KeepAddress:
                _values.Pop();
                break;
            // The end of the procedure, after its last answer.
            case DropToBase or DropBase or Return: break;
            default:
                FollowCommand(commands.Named(instruction.Opcode), steps);
                break;
        }
        return place;
    }

    private void FollowCommand(ScriptCommand command, List<ScriptStep> steps)
    {
        var given = Pop(command.With.Length);
        for (var index = 0; index < given.Length; index++)
            if (command.With[index] == "procedure" && given[index].Number is { } procedure) given[index] = new(Procedure: program.ProcedureOrder[procedure].Name);
        if (command.Answers) _values.Push(new(Do: command.Name, With: given));
        else Emit(new(Do: command.Name, With: given), steps);
    }

    private int FollowQuestion(int place, int to, List<ScriptStep> steps)
    {
        var test = _values.Pop();
        var otherwise = PopPlace();
        if (otherwise <= place || otherwise > to) throw new NotSupportedException("A question leads out of the steps it stands in.");
        EndStatement(steps);
        // Steps that are followed by others only the question skips end by jumping over them.
        var end = PlaceAfterJump(otherwise - 1);
        var jumps = end > otherwise;
        if (!jumps) end = otherwise;
        if (end > to) throw new NotSupportedException("The steps after a question lead somewhere else.");
        var then = Read(place + 1, jumps ? otherwise - 2 : otherwise);
        Emit(Question(test, then, Read(otherwise, end)), steps);
        return end - 1;
    }

    // A chain of questions is one step, not steps within steps.
    private static ScriptStep Question(ScriptValue test, ScriptStep[] then, ScriptStep[] otherwise) => otherwise switch
    {
        [] => new(If: test, Then: then),
        [{ If: { } next }] => new(If: test, Then: then, ElseIf: [new(next, otherwise[0].Then!), .. otherwise[0].ElseIf ?? []], Else: otherwise[0].Else),
        _ => new(If: test, Then: then, Else: otherwise),
    };

    /// <summary>Where a jump leads, or -1 when there is none at this place.</summary>
    private int PlaceAfterJump(int place) => code[place].Opcode == Jump && code[place - 1] is { Opcode: PushNumber, Operand: { } target } ? Place(target) : -1;

    private int FollowLoop(int place, List<ScriptStep> steps)
    {
        var test = _values.Pop();
        var end = PopPlace();
        if (end <= place + 2 || code[end - 1].Opcode != Jump) throw new NotSupportedException("A loop does not come back to its question.");
        EndStatement(steps);
        Emit(new(While: test, Repeat: Read(place + 1, end - 2)), steps);
        return end - 1;
    }

    private void PushCall()
    {
        var called = _values.Pop();
        var count = _values.Pop().Number ?? throw new NotSupportedException("A procedure is run with an unknown number of parameters.");
        var given = Pop(count);
        if (called.Number is { } index) _values.Push(new(Run: program.ProcedureOrder[index].Name, With: given));
        else _values.Push(new(Do: commands.Named(ProcedureNamed).Name, With: [called, .. given]));
    }

    // A value nobody wants was asked for because of what the asking does.
    private void DropAnswer(List<ScriptStep> steps)
    {
        var answer = _values.Pop();
        if (IsDone(answer)) Emit(Done(answer), steps);
        else EndStatement(steps);
    }

    private static bool IsDone(ScriptValue value) => value.Do is not null || value.Run is not null;

    private static ScriptStep Done(ScriptValue value) => new(Do: value.Do, Run: value.Run, With: value.With);

    private void Set(string variable, List<ScriptStep> steps) => Emit(new(Set: variable, To: _values.Pop()), steps);

    private void Emit(ScriptStep step, List<ScriptStep> steps)
    {
        EndStatement(steps);
        steps.Add(step);
    }

    /// <summary>
    /// Looks at what lies on the stack below the statement that just ended. The first time these are the procedure's own
    /// variables, behind its parameters. Everything else must be an answer nobody asked for.
    /// </summary>
    private void EndStatement(List<ScriptStep> steps)
    {
        if (_values.Count < _own) throw new NotSupportedException("A statement takes more than it was given.");
        var left = new Stack<ScriptValue>();
        while (_values.Count > _own) left.Push(_values.Pop());
        foreach (var value in left)
        {
            if (IsDone(value)) steps.Add(Done(value));
            else if (_begun) throw new NotSupportedException("A statement leaves a value behind.");
            else
            {
                steps.Add(new(Set: $"own {parameters + _own++}", To: value));
                _values.Push(value);
            }
        }
        _begun = true;
    }

    private ScriptValue[] Pop(int count)
    {
        if (_values.Count < count) throw new NotSupportedException("A command takes more than it was given.");
        var values = new ScriptValue[count];
        for (var index = count - 1; index >= 0; index--) values[index] = _values.Pop();
        return values;
    }

    private int PopIndex() => _values.Pop().Number ?? throw new NotSupportedException("Which variable is meant is only known while the game runs.");

    private int PopPlace() => Place(_values.Pop().Number ?? throw new NotSupportedException("Where the script goes on is only known while the game runs."));

    private int Place(int offset) => _places.TryGetValue(offset, out var place) ? place
        : offset == code[^1].Offset + 2 ? code.Count : throw new NotSupportedException("The script goes on in another procedure.");

    private bool Matches(int place, ushort[] codes) => place + codes.Length <= code.Count && codes.Select((expected, index) => code[place + index].Opcode == expected).All(same => same);

    // Names of variables and words that are said lie in two lists; which one is meant shows from what happens next.
    private string TextAt(int place)
    {
        var reference = code[place].Operand!.Value;
        var isName = place + 1 < code.Count && code[place + 1].Opcode is ReadWorld or SetWorld or DeclareWorld;
        return (isName ? program.IdentifierReferences : program.StringReferences).GetValueOrDefault(reference) ?? throw new InvalidDataException($"The text {reference} is not there.");
    }

    private int IndexOf(string name)
    {
        for (var index = 0; index < program.ProcedureOrder.Count; index++)
            if (ClassicIntExportNames.Equal(program.ProcedureOrder[index].Name, name)) return index;
        throw new InvalidDataException($"There is no procedure {name}.");
    }
}
