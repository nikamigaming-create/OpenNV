using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Counts source INT uses of an opcode and shows the instructions around the first few.</summary>
internal static class ClassicOpcodeUse
{
    /// <summary>Lists every opcode in the owned programs with its use and program counts.</summary>
    internal static int List(string install, string campaign)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1"
            ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        var unreadable = 0;
        var uses = new SortedDictionary<ushort, (int Uses, int Programs)>();
        foreach (var path in source.EffectiveLogicalPaths("scripts/", ".int"))
        {
            OpenNV.Runtime.Campaigns.Classic.ClassicIntProgram program;
            try { program = ClassicNativeIntReader.Read(source.Read(path, out _), path); }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException)
            {
                unreadable++;
                Console.WriteLine($"unreadable {path}: {error.Message}");
                continue;
            }
            foreach (var group in program.ProcedureOrder.SelectMany(row => row.Instructions).GroupBy(row => row.Opcode))
            {
                var total = uses.GetValueOrDefault(group.Key);
                uses[group.Key] = (total.Uses + group.Count(), total.Programs + 1);
            }
        }
        var missing = uses.Where(row => !Implemented(row.Key)).OrderByDescending(row => row.Value.Programs).ToArray();
        foreach (var (opcode, total) in missing) Console.WriteLine($"missing {opcode:x4} uses={total.Uses} programs={total.Programs}");
        Console.WriteLine($"OPENNV_CLASSIC_COMMANDS campaign={campaign} used={uses.Count} missing={missing.Length} unreadable={unreadable}");
        return missing.Length == 0 && unreadable == 0 ? 0 : 2;
    }

    /// <summary>Asks the interpreter itself, by running the one instruction with nothing else around it.</summary>
    private static bool Implemented(ushort opcode)
    {
        // Frame unwinding runs only as part of a complete return sequence.
        if (opcode is 0x8029 or 0x802a) return true;
        var body = new ClassicIntProcedure("start", 0, null, [new(0, opcode, null)]);
        var program = new ClassicIntProgram("coverage", [body], new Dictionary<string, ClassicIntProcedure> { ["start"] = body },
            new Dictionary<int, ClassicIntInstruction> { [0] = body.Instructions[0] }, new Dictionary<int, string>(), new Dictionary<int, string>());
        var none = new Dictionary<int, int>();
        try
        {
            ClassicIntProcedureVm.Execute(program, "start", new(none, none, none, none, none, [], null),
                new(none, none, none, none, none, 1, 2, null, null, new Dictionary<(int, int), int>(), new Dictionary<(int, int), int>(), none,
                    new Dictionary<(int, int), int>(), new Dictionary<string, int>(), null, null, null,
                    new ClassicIntObjectHandleTable(new Dictionary<ClassicIntObjectCreation, int>())),
                ClassicIntWorldObjectState.Empty, null, 4);
            return true;
        }
        catch (Exception error) when (error is not OutOfMemoryException)
        {
            return !error.Message.Contains("unsupported-opcode-", StringComparison.Ordinal);
        }
    }

    internal static int Run(string install, string campaign, ushort opcode, int shown)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1"
            ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        var uses = 0;
        var programs = 0;
        var unreadable = 0;
        foreach (var path in source.EffectiveLogicalPaths("scripts/", ".int"))
        {
            OpenNV.Runtime.Campaigns.Classic.ClassicIntProgram program;
            try { program = ClassicNativeIntReader.Read(source.Read(path, out _), path); }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException)
            {
                unreadable++;
                continue;
            }
            var before = uses;
            foreach (var procedure in program.ProcedureOrder)
                for (var index = 0; index < procedure.Instructions.Count; index++)
                {
                    if (procedure.Instructions[index].Opcode != opcode || ++uses > shown) continue;
                    Console.WriteLine($"{path}:{procedure.Name} " + string.Join(" ", Enumerable.Range(Math.Max(0, index - 10), 16)
                        .Where(at => at < procedure.Instructions.Count).Select(at => procedure.Instructions[at])
                        .Select(row => $"{(row.Offset == procedure.Instructions[index].Offset ? "*" : "")}{row.Offset:x}:{row.Opcode:x4}{(row.Operand is { } value ? "=" + value : "")}")));
                }
            if (uses != before) programs++;
        }
        Console.WriteLine($"OPENNV_CLASSIC_OPCODE campaign={campaign} opcode={opcode:x4} uses={uses} programs={programs} unreadable={unreadable}");
        return 0;
    }
}
