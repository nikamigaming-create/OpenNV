namespace OpenNV.SharedContent.Talk;

/// <summary>
/// Picks the conversation out of a script's steps: who says what, what can be answered and where that leads, each with the
/// questions that must have come out right for it to happen.
/// </summary>
internal sealed class ConversationReading(Func<int, string?> scriptNumbered)
{
    private sealed class Turn
    {
        internal List<SaidLine> Says { get; } = [];
        internal List<PlayerOption> Options { get; } = [];
        internal List<ConversationEffect> Effects { get; } = [];
        internal List<ConversationPassage> Passes { get; } = [];
        internal bool Speaks => Says.Count > 0 || Options.Count > 0;
    }

    private readonly List<ConversationStart> _starts = [];

    /// <summary>The conversation of a script, or null when nobody says anything in it.</summary>
    internal Conversation? Read(ScriptProcedure[] procedures)
    {
        var turns = procedures.ToDictionary(procedure => procedure.Name, Follow);
        if (!turns.Values.Any(turn => turn.Speaks)) return null;
        var led = turns.Values.SelectMany(turn => turn.Options).Select(option => option.Leads.Procedure)
            .Concat(_starts.Select(start => start.Procedure)).ToHashSet();
        return new([.. _starts], [.. turns.Where(row => row.Value.Speaks || led.Contains(row.Key))
            .Select(row => new ConversationNode(row.Key, [.. row.Value.Says], [.. row.Value.Options], [.. row.Value.Effects], [.. row.Value.Passes]))]);
    }

    private Turn Follow(ScriptProcedure procedure)
    {
        var turn = new Turn();
        Follow(procedure.Name, procedure.Steps, [], turn);
        return turn;
    }

    private void Follow(string procedure, ScriptStep[] steps, Condition[] when, Turn turn)
    {
        foreach (var step in steps)
        {
            foreach (var value in Asked(step)) NotePassages(value, when, turn);
            if (step.If is { } question)
            {
                var asked = when;
                foreach (var (test, then) in step.ElseIf?.Select(further => (further.If, further.Then)).Prepend((question, step.Then!)) ?? [(question, step.Then!)])
                {
                    Follow(procedure, then, [.. asked, new(test, true)], turn);
                    asked = [.. asked, new(test, false)];
                    // Where an answer ends the procedure, whatever follows happens only without it.
                    if (Ends(then)) when = [.. when, new(test, false)];
                }
                if (step.Else is { } otherwise) Follow(procedure, otherwise, asked, turn);
            }
            else if (step.While is { } repeated) Follow(procedure, step.Repeat!, [.. when, new(repeated, true)], turn);
            else if (step.Run is { } next) turn.Passes.Add(new(when, next));
            else if (step.Do is not null) Note(procedure, step, when, turn);
        }
    }

    private static bool Ends(ScriptStep[] steps) => steps is [.., var last] &&
        (last.Answer is not null || last.Do == "exit_prog" ||
        last.Else is { } otherwise && Ends(otherwise) && Ends(last.Then!) && (last.ElseIf ?? []).All(further => Ends(further.Then)));

    private void Note(string procedure, ScriptStep step, Condition[] when, Turn turn)
    {
        var given = step.With!;
        switch (step.Do)
        {
            case "start_gdialog":
                _starts.Add(new(procedure, given[2], given[3], given[4]));
                break;
            case "gsay_reply" or "gsay_message":
                turn.Says.Add(Say(when, given[0], given[1]));
                break;
            case "say_reply" or "say_message":
                turn.Says.Add(Say(when, null, given[1]));
                break;
            case "gsay_option":
                turn.Options.Add(Offer(when, given[0], given[1], given[2], given[3]));
                break;
            case "say_option":
                turn.Options.Add(Offer(when, null, given[0], given[1]));
                break;
            case "giq_option":
                turn.Options.Add(Offer(when, given[1], given[2], given[3], given[4]) with { Intelligence = given[0] });
                break;
            case "gsay_start" or "gsay_end" or "say_start" or "say_end": break;
            default:
                turn.Effects.Add(new(when, step.Do!, given));
                break;
        }
    }

    private SaidLine Say(Condition[] when, ScriptValue? list, ScriptValue line)
    {
        var (from, number) = LineOf(list, line);
        return from is null ? new(when, Words: WordsOf(list, line)) : new(when, from, number);
    }

    private PlayerOption Offer(Condition[] when, ScriptValue? list, ScriptValue line, ScriptValue leads, ScriptValue? reaction = null)
    {
        var (from, number) = LineOf(list, line);
        return from is null ? new(when, leads, Reaction: reaction, Words: WordsOf(list, line)) : new(when, leads, Reaction: reaction, From: from, Line: number);
    }

    /// <summary>One line of a list, however the script asks for it, or nothing where the words are only found while the game runs.</summary>
    private (string? From, int? Line) LineOf(ScriptValue? list, ScriptValue line) => (list, line) switch
    {
        (_, { Do: "message_str", With: [{ Number: { } from }, { Number: { } number }] }) => (scriptNumbered(from), number),
        ({ Number: { } script }, { Number: { } number }) => (scriptNumbered(script), number),
        _ => (null, null),
    };

    // A script may ask for a list that is not there; the original then says "Error".
    private static ScriptValue WordsOf(ScriptValue? list, ScriptValue line) => list is null || line.Number is null ? line : new(Do: "message_str", With: [list, line]);

    private static IEnumerable<ScriptValue> Asked(ScriptStep step) => new[] { step.To, step.If, step.While, step.Answer }.OfType<ScriptValue>().Concat(step.With ?? []);

    // A procedure can also be run for the value it answers, and speak while it finds it.
    private static void NotePassages(ScriptValue value, Condition[] when, Turn turn)
    {
        if (value.Run is { } procedure) turn.Passes.Add(new(when, procedure));
        foreach (var given in value.With ?? []) NotePassages(given, when, turn);
    }
}
