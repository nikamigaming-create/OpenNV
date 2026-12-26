using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

internal static class QuestObjectiveProbe
{
    internal static void Run()
    {
        var directory = Path.Combine(Path.GetTempPath(), "opennv-objectives-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            File.WriteAllBytes(Path.Combine(directory, "Base.esm"), Header().Concat(Quest("Original", 17, 91)).ToArray());
            File.WriteAllBytes(Path.Combine(directory, "Override.esp"), Header("Base.esm").Concat(Quest("Winning", 17, 91)).ToArray());
            using var stack = FalloutPluginStack.Load(directory, ["Base.esm", "Override.esp"]);
            var notices = new FalloutHudNotifications();
            var state = new FalloutQuestState(stack, notices);
            var events = new List<FalloutQuestObjectiveChange>();
            state.ObjectiveChanged += events.Add;
            var commands = FalloutQuestState.ReadObjectiveCommands(
                "; SetObjectiveDisplayed Ignored 999 1\nSetObjectiveDisplayed ProbeQuest 17 1\n" +
                "SetObjectiveCompleted ProbeQuest 17 1\nSetObjectiveDisplayed ProbeQuest 17 0");
            var probe = FalloutDialogueTopic.Find(stack, "QUST", "ProbeQuest").FormKey;
            state.SetRunning(probe, false);
            foreach (var command in commands) state.ApplyObjective(command);
            Require(state.IsRunning(probe), "Showing a goal did not start its quest.");
            state.SetRunning(probe, false);
            state.ApplyObjective(commands[1]);
            state.ApplyObjective(commands[2]);
            Require(!state.IsRunning(probe), "Completing or hiding a goal started its quest.");
            state = new FalloutQuestState(stack, notices = new());
            events.Clear();
            state.ObjectiveChanged += events.Add;
            foreach (var command in commands) state.ApplyObjective(command);
            Require(events.Count == 3 && events[0].Quest == new FalloutFormKey("Base.esm", 0x100) &&
                events[0].Text == "Winning17" && events[0].After.Displayed &&
                events[1].After.Completed && events[2].After is { Displayed: false, Completed: false },
                "Objective source identity, ordering or marks differ, or a goal taken from view kept its completion.");
            var revision = state.Revision;
            Require(notices.Capture().Pending.Select(notice => notice.Event.Kind).SequenceEqual(
                    new[] { FalloutHudEventKind.ObjectiveDisplayed, FalloutHudEventKind.ObjectiveCompleted }) &&
                notices.Capture().Pending.All(notice => notice.Event.ObjectiveIndex == 17 && notice.Event.Source == events[0].Quest),
                "Quest notices lost source objective identity or notified a hidden objective.");
            state.ApplyObjective(commands[^1]);
            Require(state.Revision == revision && events.Count == 3, "An unchanged objective emitted a second mutation.");
            state.ApplyObjective(new("ProbeQuest", 17, false, true));
            Require(events[^1].After is { Displayed: false, Completed: true }, "A hidden goal could not be completed.");
            state.ApplyObjective(new("ProbeQuest", 17, true, true));
            Require(events[^1].After is { Displayed: true, Completed: false }, "Showing a hidden completed goal did not begin it anew.");
            state.ApplyObjective(new("ProbeQuest", 17, false, true));
            var kept = events.Count;
            state.ApplyObjective(new("ProbeQuest", 17, true, true));
            Require(events.Count == kept, "Showing a goal that is shown and completed changed it.");
            state.ApplyObjective(new("ProbeQuest", 17, false, false));
            Require(events[^1].After is { Displayed: false, Completed: false }, "Taking the completion away left the goal in view.");
            state.ApplyObjective(new("ProbeQuest", 91, true, true));
            // Once the quest is over its goals stay, but all of them can still be ticked off together.
            var over = new FalloutQuestState(stack);
            var overKey = FalloutDialogueTopic.Find(stack, "QUST", "ProbeQuest").FormKey;
            over.ApplyObjective(new("ProbeQuest", 17, true, true));
            over.Complete(overKey);
            over.ApplyObjective(new("ProbeQuest", 17, false, true));
            Require(over.ObjectiveDisplayed(overKey, 17) && !over.ObjectiveCompleted(overKey, 17), "A goal of a finished quest changed.");
            over.CompleteAllObjectives(overKey);
            Require(over.ObjectiveCompleted(overKey, 17), "The goals of a finished quest could not be ticked off together.");
            var saved = JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(JsonSerializer.Serialize(state.Capture()))!;
            var restoredNotices = new FalloutHudNotifications();
            var savedNotices = JsonSerializer.Deserialize<FalloutHudNotificationsSnapshot>(JsonSerializer.Serialize(notices.Capture()))!;
            restoredNotices.Restore(savedNotices);
            var restored = new FalloutQuestState(stack, restoredNotices);
            restored.Restore(saved);
            Require(JsonSerializer.Serialize(restored.Capture()) == JsonSerializer.Serialize(saved),
                "Objective flags changed across JSON persistence.");
            var conditionOwner = stack.GetEffective(new FalloutFormKey("Base.esm", 0x100));
            var conditionState = new FalloutQuestState(stack);
            conditionState.Restore(saved);
            var displayed = new FalloutCondition(conditionOwner, 0, 1, 421, 0x100, 17, 0, 0);
            var completed = displayed with { Function = 420 };
            foreach (var flags in new[] { (false, false), (true, false), (true, true), (false, true) })
            {
                conditionState.ApplyObjective(new("ProbeQuest", 17, true, false));
                if (flags.Item1) conditionState.ApplyObjective(new("ProbeQuest", 17, true, true));
                if (flags.Item2) conditionState.ApplyObjective(new("ProbeQuest", 17, false, true));
                Require(conditionState.Evaluate(displayed) == (flags.Item1 ? 1 : 0) &&
                    conditionState.Evaluate(completed) == (flags.Item2 ? 1 : 0),
                    "Winning-owner objective conditions conflated display and completion.");
                var cold = new FalloutQuestState(stack);
                cold.Restore(JsonSerializer.Deserialize<FalloutQuestSnapshot[]>(JsonSerializer.Serialize(conditionState.Capture()))!);
                Require(cold.Evaluate(displayed) == conditionState.Evaluate(displayed) &&
                    cold.Evaluate(completed) == conditionState.Evaluate(completed),
                    "Cold objective conditions changed their authoritative quest flags.");
            }
            var restoredEvents = new List<FalloutQuestObjectiveChange>();
            restored.ObjectiveChanged += restoredEvents.Add;
            restored.ApplyObjective(new("ProbeQuest", 91, true, true));
            Require(restoredEvents.Count == 0, "Restore replayed a previously displayed objective.");
            Require(JsonSerializer.Serialize(restoredNotices.Capture()) == JsonSerializer.Serialize(savedNotices),
                "Cold quest restoration duplicated or lost pending reminders.");
            var beforeMissing = JsonSerializer.Serialize(state.Capture());
            var beforeNotices = JsonSerializer.Serialize(notices.Capture());
            var beforeRevision = state.Revision;
            var beforeEvents = events.Count;
            foreach (var displayFlag in new[] { false, true })
                foreach (var value in new[] { false, true })
                    state.ApplyObjective(new("ProbeQuest", 999, displayFlag, value));
            Require(beforeMissing == JsonSerializer.Serialize(state.Capture()) &&
                beforeNotices == JsonSerializer.Serialize(notices.Capture()) &&
                beforeRevision == state.Revision && beforeEvents == events.Count &&
                !state.ObjectiveDisplayed(conditionOwner.FormKey, 999) && !state.ObjectiveCompleted(conditionOwner.FormKey, 999) &&
                state.Evaluate(displayed with { Argument2 = 999 }) == 0 && state.Evaluate(completed with { Argument2 = 999 }) == 0,
                "Absent objective commands created state, emitted notifications or disagreed with condition queries.");
            Expect<NotSupportedException>(() => state.Objective(conditionOwner.FormKey, 999));
            Expect<NotSupportedException>(() => FalloutQuestState.ReadObjectiveCommands("SetObjectiveDisplayed ProbeQuest 17 2"));
            Expect<NotSupportedException>(() => FalloutQuestState.ReadObjectiveCommands("if SomeCondition\nSetObjectiveCompleted ProbeQuest 17 1\nendif"));
            Expect<InvalidDataException>(() => new FalloutQuestState(stack).Restore([saved[0] with { Objectives = null }]));
            Expect<InvalidDataException>(() => new FalloutQuestState(stack).Restore([saved[0] with
            {
                Objectives = [new(17, false, false), new(17, false, false)],
            }]));
            File.WriteAllBytes(Path.Combine(directory, "Duplicate.esm"), Header().Concat(Quest("Duplicate", 17, 17)).ToArray());
            using var duplicate = FalloutPluginStack.Load(directory, ["Duplicate.esm"]);
            Expect<InvalidDataException>(() => new FalloutQuestState(duplicate).ApplyObjective(new("ProbeQuest", 17, true, true)));
        }
        finally
        {
            foreach (var name in new[] { "Base.esm", "Override.esp", "Duplicate.esm" }) File.Delete(Path.Combine(directory, name));
            Directory.Delete(directory);
        }
        Console.WriteLine("OPENNV_QUEST_OBJECTIVES_PASS winningSource=true independentFlags=true eventOrder=true persistence=true absentNoOp=true invalidSourceRefused=true");
    }

    private static byte[] Quest(string text, params uint[] indices) => Record("QUST", 0x100,
        Field("EDID", Encoding.ASCII.GetBytes("ProbeQuest\0")).Concat(indices.SelectMany(index =>
            Field("QOBJ", BitConverter.GetBytes(index)).Concat(Field("NNAM", Encoding.ASCII.GetBytes(text + index + '\0'))))).ToArray());

    private static byte[] Header(string? master = null)
    {
        var header = new byte[12];
        BinaryPrimitives.WriteSingleLittleEndian(header, 1.34f);
        var fields = Field("HEDR", header);
        if (master is not null) fields = fields.Concat(Field("MAST", Encoding.ASCII.GetBytes(master + '\0')))
            .Concat(Field("DATA", new byte[8])).ToArray();
        return Record("TES4", 0, fields);
    }

    private static byte[] Field(string signature, byte[] data)
    {
        var result = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(result, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(result, 6);
        return result;
    }

    private static byte[] Record(string signature, uint id, byte[] data)
    {
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature).CopyTo(result, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(4), (uint)data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), id);
        data.CopyTo(result, 24);
        return result;
    }

    private static void Expect<T>(Action action) where T : Exception
    {
        try { action(); }
        catch (T) { return; }
        throw new InvalidOperationException("Invalid objective state was admitted.");
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
