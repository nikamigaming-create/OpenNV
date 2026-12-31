using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicModuleInitializerProbe
{
    internal static void Run(ClassicIntExpressionContext context)
    {
        var bytes = Source();
        var program = ClassicNativeIntReader.Read(bytes, "synthetic-module");
        var state = new ClassicIntProcedureState(new Dictionary<int, int>(), new Dictionary<int, int>(),
            new Dictionary<int, int>(), new Dictionary<int, int>(), new Dictionary<int, int>(), [], null);
        context = context with { ExternalVariables = new Dictionary<string, int>(), ExternalOwners = new Dictionary<string, string>() };
        var world = ClassicIntWorldObjectState.Empty;
        var before = JsonSerializer.Serialize(new { state, context.ExternalVariables, context.ExternalOwners });
        ClassicIntProcedureResult Run(ClassicIntProgram code, ClassicIntExpressionContext game, int budget = 100) =>
            ClassicIntProcedureVm.Execute(code, code.StartupProcedure!, state, game, world, null, budget, initializeModule: true);
        var result = Run(program, context);
        var traits = ClassicNativeIntReader.Read(Source(traits: true), "trait-statements");
        var actorWorld = world with { Objects = new Dictionary<int, ClassicIntWorldObject> { [9] = new(9, 0x01000001, 100, 0, true) } };
        var applied = ClassicIntEvents.Execute(traits, "fallout-1", 1, state, context, actorWorld, null, initializeModule: true);
        if (applied.WorldObjects.TraitAssignments.Count != 2 || applied.State.ValueStack.Count != 0)
            throw new InvalidOperationException("FO1 consecutive trait assignments lost state or left a value.");
        try
        {
            ClassicIntEvents.Execute(traits, "fallout-2", 1, state, context, actorWorld, null, initializeModule: true);
            throw new Exception("FO2 accepted an unbound trait return value.");
        }
        catch (Exception error) when (error.Message.Contains("opcode-result-is-observed", StringComparison.Ordinal)) { }
        // A helper may return a live handle or null before the final
        // compiler epilogue. Preserve the caller's values in both cases.
        const int companion = 0x01000017;
        var partyCode = ClassicNativeIntReader.Read(Source(partyPid: companion), "party-query");
        var present = context with { PartyMembersByPid = new Dictionary<int, int> { [companion] = 62 } };
        var room = world with
        {
            Objects = new Dictionary<int, ClassicIntWorldObject>
            {
                [62] = new(62, companion, 117, 0, true),
                [61] = new(61, companion, 119, 0, true)
            }
        };
        ClassicIntProcedureResult Query(ClassicIntExpressionContext game, int budget = 90) =>
            ClassicIntProcedureVm.Execute(partyCode, partyCode.StartupProcedure!, state, game, room, null, budget);
        var member = Query(present);
        var absent = Query(context with { PartyMembersByPid = new Dictionary<int, int>() });
        if (member.ReturnValue != 62 || absent.ReturnValue != 0 ||
            member.State.ValueStack.Count != 0 || absent.State.ValueStack.Count != 0)
            throw new InvalidOperationException("Party object lookup leaked a local or selected an unaffiliated critter.");
        void RejectQuery(ClassicIntExpressionContext game, string reason, int budget = 90)
        {
            try { _ = Query(game, budget); }
            catch (InvalidOperationException error) when (error.Message.Contains(reason, StringComparison.Ordinal)) { return; }
            throw new Exception($"Party query accepted {reason}.");
        }
        RejectQuery(context with { PartyMembersByPid = null }, "missing-party-roster");
        RejectQuery(context with { PartyMembersByPid = new Dictionary<int, int> { [companion] = 999 } }, "missing-world-object");
        RejectQuery(present, "instruction-budget", 8);
        Console.WriteLine("OPENNV_CLASSIC_PARTY_QUERY_PASS roster=true absent=true earlyReturn=true stack=true budget=true");
        var capitalized = (byte[])bytes.Clone();
        capitalized[74] = (byte)'S';
        var capitalizedProgram = ClassicNativeIntReader.Read(capitalized, program.Identity);
        if (capitalizedProgram.StartupProcedure != "Start" || Run(capitalizedProgram, context).State.ProgramVariables[0] != 12)
            throw new InvalidOperationException("Source startup name spelling was rejected or rewritten.");
        if (result.State.ProgramVariables.Count != 3 || result.State.ProgramVariables[0] != 12 ||
            result.State.ProgramVariables[1] != 9 || result.State.ProgramVariables[2] != 21 ||
            result.State.ValueStack.Count != 0 || result.ExternalVariables["Shared"] != 9 ||
            result.ExternalOwners["Shared"] != program.Identity || program.ProcedureOrder.Count != 1)
            throw new InvalidOperationException("Source module instructions, global frame, export or procedure indexes changed.");
        var redeclared = Run(program with { Identity = "SYNTHETIC-MODULE" }, context with
        {
            ExternalVariables = new Dictionary<string, int> { ["sHaReD"] = 77, ["InitializerOnly"] = 77 },
            ExternalOwners = new Dictionary<string, string> { ["sHaReD"] = program.Identity, ["InitializerOnly"] = program.Identity }
        });
        if (redeclared.ExternalVariables.Count != 2 || redeclared.ExternalVariables["sHaReD"] != 9 || redeclared.ExternalVariables["InitializerOnly"] != 0)
            throw new InvalidOperationException("Same-module export redeclaration or ASCII name comparison changed.");
        var assignment = ClassicNativeIntReader.Read(Source(declareShared: false), "synthetic-writer");
        var shared = context with
        {
            ExternalVariables = new Dictionary<string, int> { ["sHaReD"] = 77 },
            ExternalOwners = new Dictionary<string, string> { ["sHaReD"] = "other-module" }
        };
        var sharedBefore = JsonSerializer.Serialize(new { shared.ExternalVariables, shared.ExternalOwners });
        var written = Run(assignment, shared);
        if (written.ExternalVariables["sHaReD"] != 9 || written.ExternalOwners["sHaReD"] != "other-module" ||
            written.State.ProgramVariables[1] != 9)
            throw new InvalidOperationException("Cross-module assignment changed export ownership or name resolution.");
        try
        {
            _ = Run(assignment, context);
            throw new Exception("Assignment created an undeclared export.");
        }
        catch (InvalidOperationException error) when (error.Message.Contains("undeclared-external-variable", StringComparison.Ordinal)) { }
        // A subsequent source fault must also roll back a successful shared write.
        var brokenAssignment = Source(declareShared: false);
        var assignmentEnd = assignment.ModuleInitializer!.Instructions.Single(row => row.Opcode == 0x8003);
        BinaryPrimitives.WriteUInt16BigEndian(brokenAssignment.AsSpan(assignmentEnd.Offset), 0xffff);
        try
        {
            _ = Run(ClassicNativeIntReader.Read(brokenAssignment, assignment.Identity), shared);
            throw new Exception("Fault after shared assignment was skipped.");
        }
        catch (InvalidOperationException error) when (error.Message.Contains("unsupported-opcode-ffff", StringComparison.Ordinal)) { }
        if (JsonSerializer.Serialize(new { shared.ExternalVariables, shared.ExternalOwners }) != sharedBefore)
            throw new InvalidOperationException("Shared assignment mutated its caller's inputs.");
        var save = new ClassicDoorWorldSave([], result.ExternalVariables, new Dictionary<int, int>(),
            new Dictionary<string, Dictionary<int, int>>())
        { ExternalOwners = result.ExternalOwners };
        var cold = JsonSerializer.Deserialize<ClassicDoorWorldSave>(JsonSerializer.Serialize(save))!;
        _ = Run(program, context with { ExternalVariables = cold.Externals, ExternalOwners = cold.ExternalOwners });
        try
        {
            _ = Run(program with { Identity = "other-module" }, context with { ExternalVariables = cold.Externals, ExternalOwners = cold.ExternalOwners });
            throw new Exception("Cold export lost its owning module.");
        }
        catch (InvalidOperationException) { }
        // A shared name nobody has claimed yet belongs to the first module that declares it.
        if (Run(program, context with { ExternalVariables = result.ExternalVariables, ExternalOwners = new Dictionary<string, string>() }).ExternalOwners["Shared"] != program.Identity)
            throw new InvalidOperationException("An unclaimed export found no owner.");
        foreach (var (code, game, budget) in new[]
        {
            (program with { Identity = "other-module" }, context with { ExternalVariables = result.ExternalVariables, ExternalOwners = result.ExternalOwners }, 100),
            (program, context, 5),
            (program, context, result.ExecutedInstructions - 1)
        })
        {
            try
            {
                _ = Run(code, game, budget);
                throw new Exception("Invalid initializer was admitted.");
            }
            catch (InvalidOperationException) { }
        }
        var broken = (byte[])bytes.Clone();
        var referenceGlobal = (byte[])bytes.Clone();
        var firstGlobal = program.ModuleInitializer!.Instructions[1];
        BinaryPrimitives.WriteUInt16BigEndian(referenceGlobal.AsSpan(firstGlobal.Offset), 0x9001);
        // A global can hold text; the module starts exactly as it does with a number there.
        if (Run(ClassicNativeIntReader.Read(referenceGlobal, program.Identity), context).State.ProgramVariables.Count != result.State.ProgramVariables.Count)
            throw new Exception("A global holding text changed its module's startup.");
        var fault = program.ModuleInitializer!.Instructions.Single(row => row.Opcode == 0x8003);
        BinaryPrimitives.WriteUInt16BigEndian(broken.AsSpan(fault.Offset), 0xffff);
        var unsupported = ClassicNativeIntReader.Read(broken, program.Identity);
        try
        {
            _ = Run(unsupported, context);
            throw new Exception("Unknown initializer opcode was skipped.");
        }
        catch (InvalidOperationException error) when (error.Message.Contains("unsupported-opcode-ffff", StringComparison.Ordinal)) { }
        if (JsonSerializer.Serialize(new { state, context.ExternalVariables, context.ExternalOwners }) != before)
            throw new InvalidOperationException("Failed module initialization mutated input state.");
        if (ClassicIntExportNames.Equal("À", "à") || !ClassicIntExportNames.Equal("Ascii", "aSCII"))
            throw new InvalidOperationException("Export comparison must fold ASCII only.");
        Console.WriteLine("OPENNV_CLASSIC_MODULE_INITIALIZER_PASS sourceInstructions=true globalFrame=true exports=true ownership=true rollback=true budget=true");
    }

    private static byte[] Source(bool declareShared = true, bool traits = false, int? partyPid = null)
    {
        // Synthetic INT, including an export used only by the initializer and
        // non-contiguous globals. No owned script bytes enter this fixture.
        using var stream = new MemoryStream();
        void Word(int value)
        {
            Span<byte> buffer = stackalloc byte[4];
            BinaryPrimitives.WriteInt32BigEndian(buffer, value);
            stream.Write(buffer);
        }
        void Op(ushort opcode, int? operand = null)
        {
            Span<byte> buffer = stackalloc byte[2];
            BinaryPrimitives.WriteUInt16BigEndian(buffer, opcode);
            stream.Write(buffer);
            if (operand is { } value) Word(value);
        }
        stream.Write(new byte[42]);
        Word(1);
        Word(4);
        Word(0);
        Word(0);
        Word(0);
        var bodyPointer = (int)stream.Position;
        Word(0);
        Word(0);
        var names = Encoding.ASCII.GetBytes("start\0Shared\0shared\0InitializerOnly\0");
        Word(names.Length);
        stream.Write(names);
        Word(-1);
        Word(-1);
        Op(0x802c);
        Op(0xc001, 5);
        if (declareShared)
        {
            Op(0x9001, 10);
            Op(0x8016);
        }
        Op(0xc001, 9);
        Op(0x9001, 17);
        Op(0x8015);
        Op(0x9001, 24);
        Op(0x8016);
        Op(0xc001, 0);
        Op(0x8012);
        Op(0xc001, 7);
        Op(0x8039);
        Op(0xc001, 0);
        Op(0x8013);
        Op(0xc001, 0);
        Op(0xc001, 21);
        Op(0x8003);
        var jumpPointer = (int)stream.Position + 2;
        Op(0xc001, 0);
        Op(0x8004);
        var body = (int)stream.Position;
        if (partyPid is { } pid)
        {
            Op(0x802b);
            Op(0xc001, 72);
            Op(0xc001, pid);
            Op(0x814b);
            Op(0x800d);
            Op(0x8019);
            Op(0x802a);
            Op(0x8029);
            Op(0x800c);
            Op(0x801c);
        }
        if (traits)
            foreach (var trait in new[] { 5, 6 })
            {
                Op(0xc001, 9);
                Op(0xc001, 1);
                Op(0xc001, trait);
                Op(0xc001, 3);
                Op(0x8102);
            }
        Op(0x9001, 17);
        Op(0x8014);
        Op(0xc001, 1);
        Op(0x8013);
        Op(0x801c);
        var bytes = stream.ToArray();
        BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(bodyPointer), body);
        BinaryPrimitives.WriteInt32BigEndian(bytes.AsSpan(jumpPointer), body);
        return bytes;
    }
}
