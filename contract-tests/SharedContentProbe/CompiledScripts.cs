using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.SharedContent;
using OpenNV.SharedContent;
using OpenNV.SharedContent.Talk;

namespace OpenNV.SharedContentProbe;

/// <summary>Reads a script written here, the way the old compiler would have put it, back into steps.</summary>
internal static class CompiledScripts
{
    private const ushort Push = 0xc001, Begin = 0x802b, ReadOwn = 0x8032, SetOwn = 0x8031, Jump = 0x8004, If = 0x802f, While = 0x8030,
        Equal = 0x8033, Less = 0x8037, Add = 0x8039, ScriptOverrides = 0x80b9;

    private static readonly ushort[] HandBack = [0x800d, 0x8019, 0x802a, 0x8029, 0x800c, 0x801c];

    internal static void Check()
    {
        var book = SharedDocument.Read<CommandBook>(File.ReadAllBytes(Path.Combine(OurRepository.Root, "tools/OpenNV.SharedContent/Talk/commands.json")));
        var steps = new ProcedureReading(Program(), Counting(), new(book, "fallout-1"), parameters: 1).Read();
        var said = JsonSerializer.Serialize(steps, new JsonSerializerOptions(SharedDocument.Spelling) { WriteIndented = false });
        Expect.That(said == Expected.ReplaceLineEndings(""), $"The steps read {said}");
    }

    private const string Expected = """
        [{"Set":"own 1","To":{"Number":0}},
        {"While":{"Do":"less","With":[{"Reads":"own 1"},{"Number":5}]},"Repeat":[{"Set":"own 1","To":{"Do":"add","With":[{"Reads":"own 1"},{"Number":2}]}}]},
        {"If":{"Do":"equal","With":[{"Reads":"own 0"},{"Number":1}]},"Then":[{"Do":"script_overrides","With":[]}],"Else":[{"Set":"own 1","To":{"Number":3}}]},
        {"Answer":{"Reads":"own 1"}}]
        """;

    // variable count := 0;
    // while (count < 5) do count := count + 2;
    // if (given == 1) then script_overrides; else count := 3;
    // return count;
    private static ClassicIntInstruction[] Counting()
    {
        var code = new Assembly();
        code.Add(Begin).Add(Push, 0);
        code.Mark("again").AddPlace("counted").Add(Push, 1).Add(ReadOwn).Add(Push, 5).Add(Less).Add(While);
        code.Add(Push, 1).Add(ReadOwn).Add(Push, 2).Add(Add).Add(Push, 1).Add(SetOwn).AddPlace("again").Add(Jump);
        code.Mark("counted").AddPlace("otherwise").Add(Push, 0).Add(ReadOwn).Add(Push, 1).Add(Equal).Add(If);
        code.Add(ScriptOverrides).AddPlace("end").Add(Jump);
        code.Mark("otherwise").Add(Push, 3).Add(Push, 1).Add(SetOwn);
        code.Mark("end").Add(Push, 1).Add(ReadOwn);
        foreach (var opcode in HandBack) code.Add(opcode);
        return code.Instructions();
    }

    private static ClassicIntProgram Program()
    {
        var procedure = new ClassicIntProcedure("counting", 0, null, Counting()) { ArgumentCount = 1 };
        return new("written here", [procedure], new Dictionary<string, ClassicIntProcedure> { [procedure.Name] = procedure },
            procedure.Instructions.ToDictionary(row => row.Offset), new Dictionary<int, string>(), new Dictionary<int, string>());
    }

    /// <summary>Lays instructions one behind the other and fills in the places they jump to.</summary>
    private sealed class Assembly
    {
        private const int Bare = 2, WithNumber = 6;

        private readonly List<(int Offset, ushort Opcode, int? Operand, string? Place)> _rows = [];
        private readonly Dictionary<string, int> _places = [];
        private int _length;

        internal Assembly Add(ushort opcode, int? operand = null) => Add(opcode, operand, place: null);

        internal Assembly AddPlace(string name) => Add(Push, operand: 0, name);

        internal Assembly Mark(string name)
        {
            _places.Add(name, _length);
            return this;
        }

        internal ClassicIntInstruction[] Instructions() =>
            [.. _rows.Select(row => new ClassicIntInstruction(row.Offset, row.Opcode, row.Place is { } name ? _places[name] : row.Operand))];

        private Assembly Add(ushort opcode, int? operand, string? place)
        {
            _rows.Add((_length, opcode, operand, place));
            _length += operand is null ? Bare : WithNumber;
            return this;
        }
    }
}
