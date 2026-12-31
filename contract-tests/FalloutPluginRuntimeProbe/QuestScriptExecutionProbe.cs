using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

internal static class QuestScriptExecutionProbe
{
    private const string Body = "if active == 1\nif timer > 0\nset timer to timer - GetSecondsPassed\nelse\n" +
        "set result to Abs (Player.GetActorValue Strength - 4) * 2\nset active to 0\nSetStage ProbeQuest 42\n" +
        "if GetStage ProbeQuest == 42\nset result to result + 1\nendif\nendif\nendif";
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-script-execution-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            File.WriteAllBytes(Path.Combine(directory, "Base.esm"), Header().Concat(Quest()).Concat(Script(Body, [1, 2, 3])).ToArray());
            File.WriteAllBytes(Path.Combine(directory, "Override.esp"), Header("Base.esm").Concat(Script(Body, [11, 19, 27])).ToArray());
            using var records = FalloutPluginStack.Load(directory, ["Base.esm", "Override.esp"]);
            var quest = FalloutDialogueTopic.Find(records, "QUST", "ProbeQuest");
            var graph = FalloutOpeningPlayerControlResolver.Resolve(records, ["ProbeQuest"]);
            var state = new FalloutQuestState(records);
            var writes = FalloutStageQuestVariableProgram.Read(records, graph.Stage("ProbeQuest", 0)).Prepare(state, null);
            Require(writes.Select(write => write.Index).SequenceEqual([19u, 11u, 27u]),
                "Stage assignments ignored winning compiled variable slots or source order.");
            foreach (var write in writes) state.SetVariable(write.Owner, write.Index, write.Value);
            Require(JsonSerializer.SerializeToElement(state.ProgressState).GetArrayLength() == 0,
                "Declaring quest variables invented an entered stage in progress telemetry.");
            state.EnterStage(quest.FormKey, 0);
            var script = records.GetEffective(FalloutDialogueTopic.RequiredForm(quest, "SCRI"));
            var bindings = new FalloutScriptBindings(records, quest, script, script.ReadSubrecords());
            Reject(() => bindings.Form("UnboundQuest"));
            Reject(() => state.Variable(quest.FormKey, 1));
            var claims = new HashSet<FalloutFormKey> { quest.FormKey };
            FalloutQuestScripts Scripts(FalloutQuestState owner) => new(records, owner, claims, new FalloutPlayerInventory(), defaultProcessingDelay: 1);
            FalloutQuestScriptHost Host(FalloutQuestState owner) => new((target, stage) =>
            {
                Require(target == quest.FormKey && stage == 42, "Source SetStage selected a different target.");
                return () =>
                {
                    Require(owner.Variable(target, 27) == 9 && owner.Variable(target, 11) == 0,
                        "SetStage published before its preceding source calculations.");
                    owner.EnterStage(target, stage);
                };
            }, name => name.Equals("Strength", StringComparison.OrdinalIgnoreCase) ? 8.5 :
                throw new InvalidDataException("Unexpected actor value argument."));
            var scripts = Scripts(state);
            var dormant = JsonSerializer.Serialize(scripts.Capture());
            scripts.AdvanceClaimed(quest.FormKey, 10, Host(state));
            Require(JsonSerializer.Serialize(scripts.Capture()) == dormant, "Claiming a dormant quest implicitly started its clock.");
            state.SetRunning(quest.FormKey, true);
            scripts.Advance(10); // The presentation owner, not this scheduler lane, invokes claimed scripts.
            Require(scripts.Capture().Instances.Single().Executions == 0, "Claimed scripts acquired a second executor.");
            scripts.AdvanceClaimed(quest.FormKey, 0.025, Host(state));
            var savedQuests = JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(JsonSerializer.Serialize(state.Capture()))!;
            var savedScripts = JsonSerializer.Deserialize<FalloutQuestScriptsSnapshot>(JsonSerializer.Serialize(scripts.Capture()))!;
            var restoredState = new FalloutQuestState(records);
            restoredState.Restore(savedQuests);
            var restoredScripts = Scripts(restoredState);
            restoredScripts.Restore(savedScripts);
            for (var frame = 0; frame < 30; frame++)
            {
                scripts.AdvanceClaimed(quest.FormKey, 0.025, Host(state));
                restoredScripts.AdvanceClaimed(quest.FormKey, 0.025, Host(restoredState));
                Require(JsonSerializer.Serialize(state.Capture()) == JsonSerializer.Serialize(restoredState.Capture()) &&
                    JsonSerializer.Serialize(scripts.Capture()) == JsonSerializer.Serialize(restoredScripts.Capture()),
                    "Cold script recurrence, effects or variable storage diverged.");
            }
            Require(state.Stage(quest.FormKey) == 42 && state.Variable(quest.FormKey, 27) == 10,
                "The complete source calculation did not drive progression.");
            var progress = JsonSerializer.SerializeToElement(state.ProgressState).EnumerateArray().Single();
            Require(progress.GetProperty("quest").GetString() == quest.FormKey.ToString() &&
                progress.GetProperty("stage").GetInt16() == 42 &&
                progress.GetProperty("enteredStages").EnumerateArray().Select(value => value.GetInt16()).SequenceEqual<short>([0, 42]) &&
                JsonSerializer.Serialize(state.ProgressState) == JsonSerializer.Serialize(restoredState.ProgressState),
                "Live and cold progress telemetry lost entered source stages or reported scheduler counts as progress.");
            TypedStringColdState(directory);
            Reject(() => Scripts(new FalloutQuestState(records)).Restore(savedScripts with { Instances = [], ParserVersion = 0 }));
            Reject(() => Scripts(new FalloutQuestState(records)).Restore(savedScripts with { ParserVersion = FalloutGameModeProgram.ParserVersion + 1 }));
            File.WriteAllBytes(Path.Combine(directory, "Commas.esm"), Header().Concat(Quest())
                .Concat(Script("set result to 7\nSetStage ProbeQuest,42", [1, 2, 3])).ToArray());
            using var commas = FalloutPluginStack.Load(directory, ["Commas.esm"]);
            var commaQuest = new FalloutFormKey("Commas.esm", 0x100);
            var commaState = new FalloutQuestState(commas);
            commaState.SetVariable(commaQuest, 2, 123.5);
            FalloutQuestScripts CommaScripts() => new(commas, commaState, new HashSet<FalloutFormKey>(),
                new FalloutPlayerInventory(), defaultProcessingDelay: 1);
            var commaScripts = CommaScripts();
            var commaInitial = commaScripts.Capture();
            commaScripts.Restore(commaInitial with { Instances = [], ParserVersion = 0 });
            Require(commaState.Variable(commaQuest, 2) == 123.5 && commaScripts.Capture().Instances.Single().Executions == 0 &&
                commaScripts.Capture().Instances.Single().Clock!.HasSameBits(commaInitial.Instances.Single().Clock!),
                "Legacy parser migration reset quest locals or invented script executions/timing.");
            Reject(() => CommaScripts().Restore(commaInitial with { Instances = [] }));
            var commaCold = CommaScripts();
            commaCold.Restore(commaScripts.Capture());
            Require(JsonSerializer.Serialize(commaCold.Capture()) == JsonSerializer.Serialize(commaScripts.Capture()),
                "Migrated script owners did not survive a current-version cold restore.");
            NumericColdState(directory);
            BranchAdmissionColdState(directory);
            File.WriteAllBytes(Path.Combine(directory, "Bad.esm"), Header().Concat(Quest())
                .Concat(Script("set result to 99\nUnknownReachedCommand", [1, 2, 3])).ToArray());
            using var bad = FalloutPluginStack.Load(directory, ["Bad.esm"]);
            var badQuest = new FalloutFormKey("Bad.esm", 0x100);
            var badState = new FalloutQuestState(bad);
            var badScripts = new FalloutQuestScripts(bad, badState, new HashSet<FalloutFormKey> { badQuest },
                new FalloutPlayerInventory(), defaultProcessingDelay: 1);
            badState.SetRunning(badQuest, true);
            Reject(() => badScripts.AdvanceClaimed(badQuest, 0.1, new((_, _) => () => { }, _ => 0)));
            Require(badState.Variable(badQuest, 3) == 99 && badScripts.Capture().Instances.Single().Error is not null,
                "An unsupported reached command discarded the executed prefix or hid its failure.");
            VerifyObservation(badScripts, badState);
            Reject(() => badScripts.AdvanceClaimed(badQuest, 1, new((_, _) => () => { }, _ => 0)));
            Require(badState.Variable(badQuest, 3) == 99, "A faulted script executed its prefix twice.");
        }
        finally
        {
            foreach (var file in new[] { "Base.esm", "Override.esp", "Commas.esm", "Numeric.esm", "Strings.esm", "Branches.esm", "Bad.esm" }) File.Delete(Path.Combine(directory, file));
            Directory.Delete(directory);
        }
        Console.WriteLine("OPENNV_QUEST_SCRIPT_EXECUTION_PASS sourceSlots=true stageEffects=true nestedStageQuery=true calculations=true coldRestore=true failurePrefix=true retryRejected=true observationPurity=true summaryFaultsAndClocks=true detailedVariableBits=true");
    }

    private static void VerifyObservation(FalloutQuestScripts scripts, FalloutQuestState quests)
    {
        var savedScripts = JsonSerializer.Serialize(scripts.Capture());
        var savedQuests = JsonSerializer.Serialize(quests.Capture());
        var detailed = JsonSerializer.SerializeToElement(scripts.State);
        var summary = JsonSerializer.SerializeToElement(scripts.Observe(detailed: false));
        foreach (var field in new[] { "quests", "unbound", "newlyParsedOnRestore", "session", "menus" })
            Require(detailed.GetProperty(field).GetRawText() == summary.GetProperty(field).GetRawText(),
                "Periodic script observation lost fault identities, errors, clocks or session state: " + field);
        foreach (var field in new[] { "events", "strings" })
            Require(summary.GetProperty(field).ValueKind == JsonValueKind.Null && detailed.GetProperty(field).ValueKind != JsonValueKind.Null,
                "Routine observation materialized full storage or explicit detail lost it: " + field);
        Require(summary.GetProperty("detail").GetString()!.Contains("request-state", StringComparison.Ordinal) &&
            summary.GetProperty("variables").GetProperty("detail").GetString()!.Contains("request-state", StringComparison.Ordinal) &&
            summary.GetProperty("objectives").GetProperty("detail").GetString()!.Contains("request-state", StringComparison.Ordinal),
            "Reduced periodic observations did not explicitly declare their detail scope.");
        var variables = detailed.GetProperty("variables").EnumerateArray().Single().GetProperty("variables");
        var variableCounts = summary.GetProperty("variables").GetProperty("quests").EnumerateArray().Single();
        Require(variableCounts.GetProperty("count").GetInt32() == variables.GetArrayLength() &&
            variables.EnumerateArray().Single(value => value.GetProperty("index").GetUInt32() == 3).GetProperty("bits").GetString() ==
            BitConverter.DoubleToInt64Bits(99d).ToString("x16", System.Globalization.CultureInfo.InvariantCulture),
            "Detailed request observation lost the retained failed-prefix value or exact bits.");
        Require(savedScripts == JsonSerializer.Serialize(scripts.Capture()) && savedQuests == JsonSerializer.Serialize(quests.Capture()),
            "Observing script detail consumed or mutated authoritative state.");
    }

    private static void BranchAdmissionColdState(string directory)
    {
        File.WriteAllBytes(Path.Combine(directory, "Branches.esm"), Header().Concat(Quest())
            .Concat(Script("if active == 0\nset result to 7\nelse UnboundTrailingText\nset result to 9\nelseif MissingDeadTailFunction\nset result to 99\nendif\nendif", [1, 2, 3])).ToArray());
        using var records = FalloutPluginStack.Load(directory, ["Branches.esm"]);
        var quest = new FalloutFormKey("Branches.esm", 0x100);
        var state = new FalloutQuestState(records);
        state.SetVariable(quest, 2, 123.5);
        state.SetRunning(quest, true);
        FalloutQuestScripts Scripts(FalloutQuestState? owner = null) => new(records, owner ?? state, new HashSet<FalloutFormKey>(),
            new FalloutPlayerInventory(), defaultProcessingDelay: 1);
        var initial = Scripts().Capture();
        var legacy = initial with { ParserVersion = 1 };
        var restored = Scripts();
        restored.Restore(legacy);
        Require(restored.Capture().Instances.SequenceEqual(legacy.Instances) && state.Variable(quest, 2) == 123.5,
            "Branch parser changes rejected or reset an existing quest script owner.");
        foreach (var version in new[] { 3, 4, 9, 10 })
        {
            var newlyAdmitted = Scripts();
            newlyAdmitted.Restore(initial with { ParserVersion = version, Instances = [] });
            Require(newlyAdmitted.Capture().Instances.SequenceEqual(initial.Instances),
                "Strict branch parser migration fabricated prior execution.");
        }
        Reject(() => Scripts().Restore(initial with { Instances = [] }));
        restored.Advance(1);
        Require(state.Variable(quest, 3) == 7 && restored.Capture().Instances.Single() is { Error: null, Executions: 1 },
            "Recognized Else parameter text rejected a completed earlier branch or became a condition.");
        state.SetVariable(quest, 1, 1);
        restored.Advance(1);
        Require(state.Variable(quest, 3) == 9 && restored.Capture().Instances.Single() is { Error: null, Executions: 2 },
            "Quest recurrence failed to select the unconditional Else after its original condition changed.");
        var coldState = new FalloutQuestState(records);
        coldState.Restore(JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(JsonSerializer.Serialize(state.Capture()))!);
        var cold = Scripts(coldState);
        cold.Restore(JsonSerializer.Deserialize<FalloutQuestScriptsSnapshot>(JsonSerializer.Serialize(restored.Capture()))!);
        for (var frame = 0; frame < 8; ++frame)
        {
            restored.Advance(.25);
            cold.Advance(.25);
        }
        Require(restored.Capture().Instances.Single().Executions > 2 &&
            JsonSerializer.Serialize(cold.Capture()) == JsonSerializer.Serialize(restored.Capture()) &&
            JsonSerializer.Serialize(coldState.Capture()) == JsonSerializer.Serialize(state.Capture()),
            "Recognized Else quest recurrence changed its source clock, execution count or values across cold restoration.");

        // Explicit synthetic legacy failure state: admitting the new Else
        // semantics must not restart a previously faulted invocation. The
        // retained result is a prefix witness; a restart would overwrite it.
        var stoppedState = new FalloutQuestState(records);
        stoppedState.Restore(JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(JsonSerializer.Serialize(state.Capture()))!);
        stoppedState.SetVariable(quest, 3, 7);
        var successful = restored.Capture();
        var legacyFault = successful with
        {
            ParserVersion = 9,
            Instances = successful.Instances.Select(instance => instance with { Error = "Elseif follows else.", PendingCommand = null }).ToArray()
        };
        var stopped = Scripts(stoppedState);
        stopped.Restore(JsonSerializer.Deserialize<FalloutQuestScriptsSnapshot>(JsonSerializer.Serialize(legacyFault))!);
        var retainedInstances = stopped.Capture().Instances;
        var retainedValues = JsonSerializer.Serialize(stoppedState.Capture());
        stopped.Advance(10);
        var after = stopped.Capture().Instances.Single();
        var before = retainedInstances.Single();
        Require(after.Error == "Elseif follows else." && after.Executions == before.Executions &&
            after.PendingCommand is null && after.Clock!.HasSameBits(before.Clock!) &&
            JsonSerializer.Serialize(stopped.Capture().Instances) == JsonSerializer.Serialize(retainedInstances) &&
            JsonSerializer.Serialize(stoppedState.Capture()) == retainedValues && stoppedState.Variable(quest, 3) == 7,
            "Cold legacy Else failure was cleared, advanced or replayed its retained quest prefix.");
    }

    private static void NumericColdState(string directory)
    {
        File.WriteAllBytes(Path.Combine(directory, "Numeric.esm"), Header().Concat(Quest())
            .Concat(Script("timer += 0.25\nlet result := timer * 4\nif eval result > 80\nactive = 1\nendif", [11, 19, 27])).ToArray());
        using var records = FalloutPluginStack.Load(directory, ["Numeric.esm"]);
        var quest = new FalloutFormKey("Numeric.esm", 0x100);
        var state = new FalloutQuestState(records);
        state.SetVariable(quest, 19, 20);
        state.SetRunning(quest, true);
        FalloutQuestScripts Scripts(FalloutQuestState owner) => new(records, owner, new HashSet<FalloutFormKey> { quest },
            new FalloutPlayerInventory(), defaultProcessingDelay: 1);
        var scripts = Scripts(state);
        var initial = scripts.Capture();
        scripts.Restore(initial with { Instances = [], ParserVersion = 1 });
        Require(state.Variable(quest, 19) == 20 && scripts.Capture().Instances.Single().Executions == 0 &&
            scripts.Capture().Instances.Single().Clock!.HasSameBits(initial.Instances.Single().Clock!),
            "Numeric parser migration reset compiled locals or invented executions/timing.");
        Scripts(state).Restore(initial with { Instances = [], ParserVersion = 0 });
        Reject(() => Scripts(state).Restore(initial with { Instances = [] }));
        FalloutQuestScriptHost host = new((_, _) => throw new InvalidOperationException("Unexpected stage effect."),
            _ => throw new InvalidOperationException("Unexpected player query."));
        scripts.AdvanceClaimed(quest, 0.1, host);
        Require(state.Variable(quest, 19) == 20.25 && state.Variable(quest, 27) == 81 && state.Variable(quest, 11) == 1,
            "Numeric assignment did not execute against winning compiled quest slots.");
        var restoredState = new FalloutQuestState(records);
        restoredState.Restore(JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(JsonSerializer.Serialize(state.Capture()))!);
        var restoredScripts = Scripts(restoredState);
        restoredScripts.Restore(JsonSerializer.Deserialize<FalloutQuestScriptsSnapshot>(JsonSerializer.Serialize(scripts.Capture()))!);
        for (var frame = 0; frame < 30; ++frame)
        {
            scripts.AdvanceClaimed(quest, 0.025, host);
            restoredScripts.AdvanceClaimed(quest, 0.025, host);
        }
        Require(JsonSerializer.Serialize(state.Capture()) == JsonSerializer.Serialize(restoredState.Capture()) &&
            JsonSerializer.Serialize(scripts.Capture()) == JsonSerializer.Serialize(restoredScripts.Capture()),
            "Numeric quest execution changed across cold save restoration.");
    }

    private static void TypedStringColdState(string directory)
    {
        File.WriteAllBytes(Path.Combine(directory, "Strings.esm"), Header().Concat(StringQuest())
            .Concat(StringScript()).ToArray());
        using var records = FalloutPluginStack.Load(directory, ["Strings.esm"]);
        var quest = new FalloutFormKey("Strings.esm", 0x100);
        var state = new FalloutQuestState(records);
        state.SetRunning(quest, true);
        FalloutQuestScripts Scripts(FalloutQuestState owner) => new(records, owner, new HashSet<FalloutFormKey>(),
            new FalloutPlayerInventory(), defaultProcessingDelay: 1);
        var scripts = Scripts(state);
        scripts.Advance(1);
        Require(scripts.Capture().Instances.Single().Executions == 1,
            "A typed string source script did not execute through the quest owner.");
        var savedQuests = JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(
            JsonSerializer.Serialize(state.Capture()))!;
        var savedScripts = JsonSerializer.Deserialize<FalloutQuestScriptsSnapshot>(
            JsonSerializer.Serialize(scripts.Capture()))!;
        var textIndex = 11u;
        var copyIndex = 12u;
        var textHandle = state.Variable(quest, textIndex);
        var copyHandle = state.Variable(quest, copyIndex);
        Require(textHandle != copyHandle && scripts.ScriptValues.Read(FalloutScriptLocalKind.String, textHandle).Text == "Start/7/enabled/changed" &&
            scripts.ScriptValues.Read(FalloutScriptLocalKind.String, copyHandle).Text == "Start/7/enabled",
            "A source string assignment did not copy and independently mutate its value.");
        Require(state.Variable(quest, 14) == 0 && scripts.ScriptValues.Capture().Strings.Count == 2,
            "sv_Destruct did not clear the source string local and release its owned handle.");
        var restoredState = new FalloutQuestState(records);
        restoredState.Restore(savedQuests);
        var restoredScripts = Scripts(restoredState);
        restoredScripts.Restore(savedScripts);
        Require(JsonSerializer.Serialize(state.Capture()) == JsonSerializer.Serialize(restoredState.Capture()) &&
            JsonSerializer.Serialize(scripts.Capture()) == JsonSerializer.Serialize(restoredScripts.Capture()) &&
            restoredScripts.ScriptValues.Read(FalloutScriptLocalKind.String, restoredState.Variable(quest, textIndex)).Text ==
                "Start/7/enabled/changed",
            "Typed string values did not survive a serialized cold quest restore.");
        var truncated = savedScripts with
        {
            Values = savedScripts.Values! with { Strings = savedScripts.Values.Strings.Take(1).ToArray() },
        };
        var invalidState = new FalloutQuestState(records);
        invalidState.Restore(savedQuests);
        Reject(() => Scripts(invalidState).Restore(truncated));
    }

    private static byte[] Quest()
    {
        var data = new byte[8];
        BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(4), 0.05f);
        var header = new byte[20];
        BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(4), 1);
        return Record("QUST", 0x100, Field("EDID", Text("ProbeQuest")).Concat(Field("DATA", data))
            .Concat(Field("SCRI", BitConverter.GetBytes(0x200u))).Concat(Field("INDX", BitConverter.GetBytes((short)0)))
            .Concat(Field("SCHR", header)).Concat(Field("SCTX", Text("set ProbeQuest.timer to 0.15\nset ProbeQuest.active to 1\nset ProbeQuest.result to 0")))
            .Concat(Field("SCRO", BitConverter.GetBytes(0x100u))).Concat(Field("INDX", BitConverter.GetBytes((short)42)))
            .Concat(Field("SCTX", Text(""))).ToArray());
    }
    private static byte[] Script(string body, uint[] indices)
    {
        var header = new byte[20];
        header[16] = 1;
        BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(4), 2);
        BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(12), 3);
        var fields = Field("SCHR", header).Concat(Field("SCTX", Text("begin GameMode\n" + body + "\nend")))
            .Concat(Field("SCRO", BitConverter.GetBytes(0x100u))).Concat(Field("SCRO", BitConverter.GetBytes(0x14u)));
        foreach (var (name, index) in new[] { "active", "timer", "result" }.Zip(indices))
        {
            var declaration = new byte[24];
            BinaryPrimitives.WriteUInt32LittleEndian(declaration, index);
            fields = fields.Concat(Field("SLSD", declaration)).Concat(Field("SCVR", Text(name)));
        }
        return Record("SCPT", 0x200, fields.ToArray());
    }

    private static byte[] StringQuest()
    {
        var data = new byte[8];
        BinaryPrimitives.WriteSingleLittleEndian(data.AsSpan(4), 0.05f);
        return Record("QUST", 0x100, Field("EDID", Text("StringQuest")).Concat(Field("DATA", data))
            .Concat(Field("SCRI", BitConverter.GetBytes(0x200u))).ToArray());
    }

    private static byte[] StringScript()
    {
        var header = new byte[20];
        header[16] = 1;
        var source = "string_var text\nstring_var copy\nshort index\nbegin GameMode\n" +
            "set index to 7\nset text to \"Start/\" + $index + \"/enabled\"\n" +
            "set copy to text\nset text to text + \"/changed\"\nset discard to text\nsv_Destruct discard\nend";
        source = "string_var discard\n" + source;
        var fields = Field("SCHR", header).Concat(Field("SCTX", Text(source)));
        foreach (var (name, index) in new[] { ("text", 11u), ("copy", 12u), ("index", 13u), ("discard", 14u) })
        {
            var declaration = new byte[24];
            BinaryPrimitives.WriteUInt32LittleEndian(declaration, index);
            fields = fields.Concat(Field("SLSD", declaration)).Concat(Field("SCVR", Text(name)));
        }
        return Record("SCPT", 0x200, fields.ToArray());
    }
    private static byte[] Header(string? master = null)
    {
        var header = new byte[12];
        BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
        var fields = Field("HEDR", header);
        if (master is not null) fields = fields.Concat(Field("MAST", Text(master))).Concat(Field("DATA", new byte[8])).ToArray();
        return Record("TES4", 0, fields);
    }
    private static byte[] Text(string text) => Encoding.ASCII.GetBytes(text + '\0');
    private static byte[] Field(string signature, byte[] data)
    {
        var result = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(result, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(result, 6);
        return result;
    }
    private static byte[] Record(string signature, uint form, byte[] data)
    {
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(result, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(4), (uint)data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), form);
        data.CopyTo(result, 24);
        return result;
    }
    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidOperationException("An unbound script operation was admitted.");
    }
}
