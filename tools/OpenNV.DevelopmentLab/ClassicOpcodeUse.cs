using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

/// <summary>Counts source INT uses of an opcode and shows the instructions around the first few.</summary>
internal static class ClassicOpcodeUse
{
    internal static int Run(string install, string campaign, ushort opcode, int shown)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1"
            ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        var uses = 0; var programs = 0; var unreadable = 0;
        foreach (var path in source.EffectiveLogicalPaths("scripts/", ".int"))
        {
            OpenNV.Runtime.Campaigns.Classic.ClassicIntProgram program;
            try { program = ClassicNativeIntReader.Read(source.Read(path, out _), path); }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException) { unreadable++; continue; }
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
