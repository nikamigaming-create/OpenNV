using System.Text;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Talk;

/// <summary>Describes one script of the owned game together with its lines.</summary>
internal sealed partial class ScriptWriter(ExportJob job, SharedPart part, CommandBook book)
{
    private readonly ClassicMapCatalog _catalog = job.OpenGame(part);
    private readonly CommandCodes _commands = new(book, job.Game);

    /// <summary>Every script the game lists or holds.</summary>
    internal IReadOnlyList<string> Names() => [.. _catalog.ScriptNames.Concat(_catalog.EffectiveLogicalPaths("scripts/", ".int"))
        .Select(path => Path.GetFileNameWithoutExtension(ClassicMapCatalog.Canonical(path))).Distinct().Order(StringComparer.Ordinal)];

    internal ScriptDocument Write(string name)
    {
        var id = SharedIdentity.Talk(job.Game, name);
        var number = NumberOf(name);
        var lines = Lines(name);
        var program = Program(name, id);
        var procedures = program is null ? [] : Procedures(program, id);
        return new(id,
            program?.ModuleInitializer is { } start ? new ProcedureReading(program, start.Instructions, _commands, parameters: 0).ReadStart() : [],
            procedures,
            [.. lines.OrderBy(row => row.Key).Select(row => new SpokenLine(row.Key, row.Value.Text, Recording(row.Value.VoiceCue, $"{id}/{row.Key}")))],
            number, number is { } listed ? Locals(listed) : null, Talk(procedures, id), Topics(lines));
    }

    private int? NumberOf(string name)
    {
        for (var index = 0; index < _catalog.ScriptNames.Count; index++)
            if (Path.GetFileNameWithoutExtension(_catalog.ScriptNames[index]).Equals(name, StringComparison.OrdinalIgnoreCase)) return index + 1;
        return null;
    }

    private ClassicIntProgram? Program(string name, string id)
    {
        var path = $"scripts/{name}.int";
        try
        {
            return ClassicNativeIntReader.Read(_catalog.Read(path, out _), path);
        }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
        {
            part.Unsupported(id, error.Message);
            return null;
        }
    }

    private ScriptProcedure[] Procedures(ClassicIntProgram program, string id)
    {
        var read = new List<ScriptProcedure>();
        foreach (var procedure in program.ProcedureOrder.Where(IsNamed))
        {
            try
            {
                // The compiler ends every procedure the same way, whether that is ever reached or not.
                var code = procedure.CanonicalEpilogueOffset is { } end ? procedure.Instructions.TakeWhile(instruction => instruction.Offset < end).ToArray() : procedure.Instructions;
                read.Add(new(procedure.Name, ClassicIntEvents.IsEvent(job.Game, procedure.Name), procedure.ArgumentCount,
                    new ProcedureReading(program, code, _commands, procedure.ArgumentCount).Read()));
            }
            catch (Exception error) when (error is NotSupportedException or InvalidOperationException or InvalidDataException)
            {
                part.Unsupported($"{id}/{procedure.Name}", error.Message);
            }
        }
        return [.. read];
    }

    // The compiler puts a procedure without a name in front, which has the body of another.
    private static bool IsNamed(ClassicIntProcedure procedure) => procedure.Name.Any(letter => letter != '.');

    private Conversation? Talk(ScriptProcedure[] procedures, string id)
    {
        try
        {
            return new ConversationReading(ScriptNumbered).Read(procedures);
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException)
        {
            part.Unsupported($"{id}/conversation", error.Message);
            return null;
        }
    }

    private string? ScriptNumbered(int number) => number < 1 || number > _catalog.ScriptNames.Count ? null : SharedIdentity.Talk(job.Game, Path.GetFileNameWithoutExtension(_catalog.ScriptPath(number - 1)));

    private Dictionary<int, ClassicMessageLine> Lines(string name)
    {
        try
        {
            return _catalog.Read($"text/english/dialog/{name}.msg", out _) is { Length: > 0 } bytes ? ClassicNativeScriptMessages.ReadDialogue(bytes) : [];
        }
        catch (FileNotFoundException)
        {
            return [];
        }
    }

    private string? Recording(string? cue, string line)
    {
        if (cue is null) return null;
        if (_catalog.Speech.Has(cue)) return _catalog.Speech.Resolve(cue);
        part.Unsupported(line, $"The recording {cue} is not in the installed game.");
        return null;
    }

    // Only the first game lets the player type what to ask about.
    private AskableTopic[]? Topics(Dictionary<int, ClassicMessageLine> lines)
    {
        if (job.Game != "fallout-1") return null;
        var topics = ClassicTopics.Read(lines).Topics;
        return topics.Count == 0 ? null : [.. topics.Select(topic => new AskableTopic(topic.Names, topic.Answer))];
    }

    private int? Locals(int number)
    {
        var rows = Encoding.Latin1.GetString(_catalog.Read("scripts/scripts.lst", out _)).Split('\n').Where(row => row.Trim().Length > 0).ToArray();
        return LocalCount().Match(rows[number - 1]) is { Success: true } count ? int.Parse(count.Groups[1].ValueSpan, System.Globalization.CultureInfo.InvariantCulture) : null;
    }

    [GeneratedRegex(@"local_vars\s*=\s*(\d+)")]
    private static partial Regex LocalCount();
}
