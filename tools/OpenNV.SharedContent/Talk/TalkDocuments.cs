using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Talk;

/// <summary>Everything a script can ask for or do, in our words.</summary>
[SharedDocument("talk.commands")]
internal sealed record CommandBook(ScriptCommand[] Commands, ScriptWord[] Words);

/// <param name="Only">The game in which the command has this meaning, where they differ.</param>
/// <param name="Code">The number the original gives the command, in hexadecimal.</param>
/// <param name="With">What the command is given, in this order.</param>
/// <param name="Answers">Whether it gives a value back.</param>
internal sealed record ScriptCommand(string Name, string Code, string[] With, bool Answers, string Does, string? Only = null);

/// <summary>What a word under With means.</summary>
internal sealed record ScriptWord(string Name, string Means);

/// <summary>One script: what it does, what it says and how a conversation with its bearer can go.</summary>
/// <param name="Number">The place in the original's list of scripts. Commands name the lines of a script by it.</param>
/// <param name="Locals">How many numbers each bearer of the script remembers in a save.</param>
/// <param name="Shared">The variables all procedures of the script share, with the values they start with.</param>
/// <param name="TalkedAboutAs">What the bearer can be asked about by name.</param>
[SharedDocument("talk.script", Dense = true)]
internal sealed record ScriptDocument(string Id, ScriptValue[] Shared, ScriptProcedure[] Procedures, SpokenLine[] Lines,
    int? Number = null, int? Locals = null, Conversation? Conversation = null, AskableTopic[]? Topics = null);

/// <param name="Event">Whether the game itself runs this procedure when something happens.</param>
internal sealed record ScriptProcedure(string Name, bool Event, int Parameters, ScriptStep[] Steps);

/// <summary>
/// One step. It does a command, runs a procedure, sets a variable, asks (If and Then, any number of further questions under
/// ElseIf, and Else), repeats (While and Repeat) or ends the procedure with an answer.
/// </summary>
internal sealed record ScriptStep(string? Do = null, string? Run = null, ScriptValue[]? With = null,
    string? Set = null, ScriptValue? To = null,
    ScriptValue? If = null, ScriptStep[]? Then = null, FurtherQuestion[]? ElseIf = null, ScriptStep[]? Else = null,
    ScriptValue? While = null, ScriptStep[]? Repeat = null,
    ScriptValue? Answer = null);

/// <summary>Asked only when every question before it came out wrong.</summary>
internal sealed record FurtherQuestion(ScriptValue If, ScriptStep[] Then);

/// <summary>
/// A value: a number, a text, the name of a procedure, what a variable holds, or what a command or procedure answers. Variables
/// are called "own 0" (of one run of a procedure, its parameters first), "shared 0" (of the script) or "world name" (of all scripts).
/// </summary>
internal sealed record ScriptValue(int? Number = null, double? Fraction = null, string? Text = null, string? Procedure = null,
    string? Reads = null, string? Do = null, string? Run = null, ScriptValue[]? With = null);

/// <param name="Voice">The recording of the line in the owned game.</param>
internal sealed record SpokenLine(int Line, string Text, string? Voice = null);

/// <param name="Starts">The procedures that open the conversation.</param>
internal sealed record Conversation(ConversationStart[] Starts, ConversationNode[] Nodes);

/// <param name="Head">The large head that speaks, or -1.</param>
internal sealed record ConversationStart(string Procedure, ScriptValue Mood, ScriptValue Head, ScriptValue Background);

/// <summary>One turn: what is said, what can be answered, and what else happens. Everything in the order of the script.</summary>
internal sealed record ConversationNode(string Procedure, SaidLine[] Says, PlayerOption[] Options, ConversationEffect[] Effects, ConversationPassage[] Passes);

/// <param name="From">The script whose line it is.</param>
/// <param name="Words">How the words are put together, where it is not simply one line.</param>
internal sealed record SaidLine(Condition[] When, string? From = null, int? Line = null, ScriptValue? Words = null);

/// <param name="Leads">The procedure that runs when the player answers so.</param>
/// <param name="Intelligence">The least intelligence that is offered this, or with a minus sign the most.</param>
/// <param name="Reaction">49 pleases the speaker, 50 leaves them cold, 51 offends them.</param>
internal sealed record PlayerOption(Condition[] When, ScriptValue Leads, ScriptValue? Intelligence = null, ScriptValue? Reaction = null,
    string? From = null, int? Line = null, ScriptValue? Words = null);

/// <summary>Something that changes besides the words.</summary>
internal sealed record ConversationEffect(Condition[] When, string Do, ScriptValue[] With);

/// <summary>Another procedure that runs in the same turn.</summary>
internal sealed record ConversationPassage(Condition[] When, string To);

/// <param name="Is">What the test has to give.</param>
internal sealed record Condition(ScriptValue Test, bool Is);

/// <summary>Something the bearer can be asked about by typing one of its names, and the line that answers.</summary>
internal sealed record AskableTopic(string[] Names, int Line);
