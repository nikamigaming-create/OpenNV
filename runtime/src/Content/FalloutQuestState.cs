using Function = OpenNV.Runtime.Content.Definitions.FalloutConditionFunction;
using System.Buffers.Binary;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutQuestSnapshot(FalloutFormKey Quest, short Stage, bool Completed,
    IReadOnlyList<short> EnteredStages, IReadOnlyDictionary<uint, double> Variables,
    IReadOnlyList<FalloutQuestObjectiveSnapshot>? Objectives = null, bool? Running = null, FalloutFormKey? NextQuest = null,
    bool Active = false, bool Failed = false);

internal sealed record FalloutQuestObjectiveSnapshot(uint Index, bool Displayed, bool Completed);
internal sealed record FalloutQuestObjectiveCommand(string QuestEditorId, uint Index, bool Display, bool Value);
internal sealed record FalloutQuestObjectiveChange(FalloutFormKey Quest, string Text,
    FalloutQuestObjectiveSnapshot Before, FalloutQuestObjectiveSnapshot After, long Revision);

/// <summary>Authoritative new-game quest values; observations never populate this owner.</summary>
internal sealed partial class FalloutQuestState(FalloutPluginStack stack, FalloutHudNotifications? notifications = null)
{
    private sealed class State
    {
        internal short Stage;
        internal bool Completed;
        internal bool Failed;
        internal bool Running;
        internal FalloutFormKey? NextQuest;
        internal bool Active;
        internal readonly HashSet<short> Stages = [];
        internal readonly Dictionary<uint, double> Variables = [];
        internal readonly Dictionary<uint, string> ObjectiveText = [];
        internal readonly Dictionary<uint, FalloutQuestObjectiveSnapshot> Objectives = [];
    }

    private readonly Dictionary<FalloutFormKey, State> _states = [];
    internal long Revision { get; private set; }
    // Bot progress excludes recurring variable/timer writes and stage reentry.
    internal long ProgressRevision { get; private set; }
    /// <summary>How many of the quests that the player is told about are done, and done well.</summary>
    internal int CompletedCount => _states.Values.Count(state => state.Completed && !state.Failed && state.Objectives.Count != 0);
    internal event Action<FalloutQuestObjectiveChange>? ObjectiveChanged;

    internal object ProgressState => _states.Where(pair => pair.Value.Stages.Count != 0)
        .OrderBy(pair => stack.RuntimeFormId(pair.Key)).Select(pair => new
        {
            quest = pair.Key.ToString(),
            stage = pair.Value.Stage,
            completed = pair.Value.Completed,
            failed = pair.Value.Failed,
            failurePresentation = pair.Value.Failed ? "unbound-HUD-banner-and-sound" : null,
            running = pair.Value.Running,
            enteredStages = pair.Value.Stages.Order().ToArray(),
        }).ToArray();

    internal IReadOnlyList<FalloutQuestSnapshot> Capture() => _states.OrderBy(pair => stack.RuntimeFormId(pair.Key))
        .Select(pair => new FalloutQuestSnapshot(pair.Key, pair.Value.Stage, pair.Value.Completed,
            pair.Value.Stages.Order().ToArray(), new Dictionary<uint, double>(pair.Value.Variables),
            pair.Value.Objectives.Values.OrderBy(value => value.Index).ToArray(), pair.Value.Running, pair.Value.NextQuest, pair.Value.Active, pair.Value.Failed)).ToArray();

    internal object ObjectiveState => new
    {
        revision = Revision,
        quests = _states.Where(pair => pair.Value.Objectives.Count != 0).Select(pair => new
        {
            quest = pair.Key.ToString(),
            objectives = pair.Value.Objectives.Values.OrderBy(value => value.Index).Select(value => new
            {
                value.Index,
                text = pair.Value.ObjectiveText[value.Index],
                value.Displayed,
                value.Completed,
            }).ToArray(),
        }).ToArray(),
        presentation = "unbound",
        targets = "unbound",
    };

    internal object ObjectiveSummaryState => new
    {
        revision = Revision,
        detail = "counts;request-state-for-objective-text-and-individual-flags",
        quests = _states.Where(pair => pair.Value.Objectives.Count != 0).Select(pair => new
        {
            quest = pair.Key.ToString(),
            count = pair.Value.Objectives.Count,
            displayed = pair.Value.Objectives.Values.Count(value => value.Displayed),
            completed = pair.Value.Objectives.Values.Count(value => value.Completed),
        }).ToArray(),
        presentation = "unbound",
        targets = "unbound",
    };

    internal object VariableSummaryState => new
    {
        revision = Revision,
        detail = "counts;request-state-for-individual-values-and-bits",
        quests = _states.Where(pair => pair.Value.Variables.Count != 0).Select(pair => new
        {
            quest = pair.Key.ToString(),
            count = pair.Value.Variables.Count,
        }).ToArray(),
    };

    internal void Restore(IReadOnlyList<FalloutQuestSnapshot> snapshots)
    {
        if (Revision != 0) throw new InvalidOperationException("Quest restoration requires an unmodified owner.");
        if (snapshots.Count(state => state.Active) > 1) throw new InvalidDataException("Saved quests contain competing active selections.");
        var validated = new FalloutQuestState(stack);
        foreach (var snapshot in snapshots)
        {
            if (validated._states.ContainsKey(snapshot.Quest) || snapshot.EnteredStages.Distinct().Count() != snapshot.EnteredStages.Count ||
                snapshot.Stage < 0 || snapshot.EnteredStages.Any(stage => stage < 0 || stage > snapshot.Stage) ||
                snapshot.Variables.Values.Any(value => !double.IsFinite(value)) || snapshot.Failed && !snapshot.Completed)
                throw new InvalidDataException("Saved quest state is invalid or duplicated.");
            var state = validated.Require(snapshot.Quest);
            if (!state.Variables.Keys.Order().SequenceEqual(snapshot.Variables.Keys.Order()))
                throw new InvalidDataException("Saved quest variables differ from the winning script declarations.");
            if (snapshot.Objectives is null && state.Objectives.Count != 0)
                throw new InvalidDataException("Saved quest objectives are absent; their state cannot be inferred from quest stages.");
            var objectives = snapshot.Objectives ?? [];
            if (!state.Objectives.Keys.Order().SequenceEqual(objectives.Select(value => value.Index).Order()))
                throw new InvalidDataException("Saved quest objectives differ from the winning declarations or contain duplicates.");
            state.Stage = snapshot.Stage;
            state.Completed = snapshot.Completed;
            state.Failed = snapshot.Failed;
            state.Running = snapshot.Running ?? state.Running;
            if (snapshot.NextQuest is { } next && stack.GetEffective(next).Signature != "QUST")
                throw new InvalidDataException("Saved next-quest identity is not a quest.");
            state.NextQuest = snapshot.NextQuest;
            state.Active = snapshot.Active;
            state.Stages.UnionWith(snapshot.EnteredStages);
            foreach (var (key, value) in snapshot.Variables) state.Variables[key] = value;
            foreach (var objective in objectives) state.Objectives[objective.Index] = objective;
        }
        _states.Clear();
        foreach (var (quest, state) in validated._states) _states.Add(quest, state);
        Revision++;
        ProgressRevision++;
    }

    private State Require(FalloutFormKey quest)
    {
        if (_states.TryGetValue(quest, out var state)) return state;
        var record = stack.GetEffective(quest);
        if (record.Signature != "QUST") throw new InvalidDataException($"Quest state target {quest} is not QUST.");
        state = new();
        var header = record.ReadSubrecords().SingleOrDefault(field => field.Signature == "DATA").Data;
        if (!header.IsEmpty && header.Length is not (2 or 8)) throw new InvalidDataException("Quest header has an invalid extent.");
        state.Running = !header.IsEmpty && (header.Span[0] & 1) != 0;
        uint? objective = null;
        var textIndices = new HashSet<uint>();
        foreach (var field in record.ReadSubrecords())
        {
            if (field.Signature == "QOBJ")
            {
                if (field.Data.Length != 4) throw new InvalidDataException("Quest objective index extent is invalid.");
                objective = BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span);
                if (!state.Objectives.TryAdd(objective.Value, new(objective.Value, false, false)))
                    throw new InvalidDataException("Duplicate source quest objective index.");
                state.ObjectiveText.Add(objective.Value, "");
            }
            else if (field.Signature == "NNAM")
            {
                if (objective is not { } index || !textIndices.Add(index))
                    throw new InvalidDataException("Quest objective text has no unique source index.");
                state.ObjectiveText[index] = FalloutDialogueTopic.Text(field.Data.Span);
            }
        }
        var scripts = record.ReadSubrecords().Where(field => field.Signature == "SCRI").ToArray();
        if (scripts.Length != 0)
        {
            var script = stack.GetEffective(FalloutDialogueTopic.RequiredForm(record, "SCRI"));
            if (script.Signature != "SCPT") throw new InvalidDataException("Quest script target is not SCPT.");
            foreach (var index in FalloutScriptLocals.Read(script).Values) state.Variables.Add(index, 0);
        }
        _states.Add(quest, state);
        return state;
    }

    internal void EnterStage(FalloutFormKey quest, short stage)
    {
        var state = Require(quest);
        state.Stage = Math.Max(state.Stage, stage);
        if (state.Stages.Add(stage)) ProgressRevision++;
        Revision++;
    }

    internal void Complete(FalloutFormKey quest)
    {
        var state = Require(quest);
        if (state.Completed) return;
        state.Completed = true;
        Revision++;
        ProgressRevision++;
    }

    internal void Fail(FalloutFormKey quest)
    {
        var state = Require(quest);
        // Native failure does not turn a previously completed quest into failure.
        // Its running bit and source objectives have independent owners.
        if (state.Completed) return;
        state.Failed = true;
        state.Completed = true;
        ++Revision;
        ++ProgressRevision;
    }

    internal void ClearActive(FalloutFormKey quest)
    {
        var state = Require(quest);
        if (!state.Active) return;
        state.Active = false;
        ++Revision;
        ++ProgressRevision;
    }

    internal static IReadOnlyList<FalloutQuestObjectiveCommand> ReadObjectiveCommands(string source)
    {
        var lines = FalloutDialogueTopic.CodeLines(source).ToArray();
        var commands = new List<FalloutQuestObjectiveCommand>();
        foreach (var line in lines)
        {
            var words = line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
            var display = words[0].Equals("SetObjectiveDisplayed", StringComparison.OrdinalIgnoreCase);
            if (!display && !words[0].Equals("SetObjectiveCompleted", StringComparison.OrdinalIgnoreCase)) continue;
            if (words.Length != 4 || !uint.TryParse(words[2], System.Globalization.NumberStyles.None,
                    System.Globalization.CultureInfo.InvariantCulture, out var index) || words[3] is not ("0" or "1"))
                throw new NotSupportedException($"Quest objective command arguments are unbound: {line}");
            commands.Add(new(words[1], index, display, words[3] == "1"));
        }
        if (commands.Count != 0 && lines.Any(line => line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries)[0]
                .ToLowerInvariant() is "if" or "elseif" or "else" or "endif"))
            throw new NotSupportedException("Conditional quest-objective commands require their script control-flow owner.");
        return commands;
    }

    internal void ApplyObjective(FalloutQuestObjectiveCommand command)
    {
        var quest = FalloutDialogueTopic.Find(stack, "QUST", command.QuestEditorId).FormKey;
        ApplyObjective(quest, command.Index, command.Display, command.Value);
    }

    internal void CompleteAllObjectives(FalloutFormKey quest)
    {
        // Source declaration order controls reminder order. Hidden objectives
        // also complete; completion does not change their displayed state.
        foreach (var index in Require(quest).Objectives.Keys.ToArray())
            ApplyObjective(quest, index, display: false, value: true, all: true);
    }

    internal void KillQuestUpdates() => notifications?.RequestQuestUpdateCancellation();

    internal void ApplyObjective(FalloutFormKey quest, uint index, bool display, bool value, bool all = false)
    {
        var state = Require(quest);
        // The goals of a quest that is over stay as they were, except that all of them can be ticked off together.
        if (state.Completed && !all) return;
        // Owned commands may retain a removed objective index. The engine
        // completes that command without creating an objective or stopping
        // the result script; only declared objectives have mutable state.
        if (!state.Objectives.TryGetValue(index, out var before)) return;
        // Taking either mark away clears the goal altogether, and showing a goal
        // that was not shown begins it anew, whatever it was before.
        var after = !value ? before with { Displayed = false, Completed = false } :
            !display ? before with { Completed = true } : before.Displayed ? before : before with { Displayed = true, Completed = false };
        // A goal shown to the player starts the quest it belongs to.
        if (display && value) SetRunning(quest, true);
        if (after == before) return;
        state.Objectives[index] = after;
        Revision++;
        ProgressRevision++;
        if (!state.Completed && after.Displayed && (!before.Displayed || !before.Completed && after.Completed))
            notifications?.Publish([new(after.Completed ? FalloutHudEventKind.ObjectiveCompleted : FalloutHudEventKind.ObjectiveDisplayed,
                quest, 0, Quest: quest, ObjectiveIndex: index)]);
        ObjectiveChanged?.Invoke(new(quest, state.ObjectiveText[index], before, after, Revision));
    }

    internal short Stage(FalloutFormKey quest) => Require(quest).Stage;
    internal bool IsRunning(FalloutFormKey quest) => Require(quest).Running;
    internal bool IsCompleted(FalloutFormKey quest) => Require(quest).Completed;
    internal bool IsFailed(FalloutFormKey quest) => Require(quest).Failed;
    internal FalloutFormKey? ActiveQuest => _states.Where(pair => pair.Value.Active).Select(pair => (FalloutFormKey?)pair.Key).SingleOrDefault();
    internal string? ActiveObjectiveText()
    {
        // Before a map marker is selected, tutorials often have one visible
        // objective. Never choose a quest on the player's behalf.
        State? current = ActiveQuest is { } key ? Require(key) : null;
        if (current is null)
        {
            foreach (var candidate in _states.Values)
            {
                if (!candidate.Running || candidate.Completed || candidate.Failed ||
                    !candidate.Objectives.Values.Any(objective => objective.Displayed && !objective.Completed)) continue;
                if (current is not null) return null;
                current = candidate;
            }
            if (current is null) return null;
        }
        if (current.Completed || current.Failed) return null;
        foreach (var objective in current.Objectives.Values)
            if (objective.Displayed && !objective.Completed) return current.ObjectiveText[objective.Index];
        return null;
    }
    internal string ObjectiveText(FalloutFormKey quest, uint index) => Require(quest).ObjectiveText[index];
    internal void ForceActive(FalloutFormKey quest)
    {
        var selected = Require(quest);
        if (selected.Active) return;
        foreach (var state in _states.Values) state.Active = false;
        selected.Active = true;
        ++Revision;
        ProgressRevision++;
    }
    internal void SetNextQuest(FalloutFormKey quest, FalloutFormKey next)
    {
        if (stack.GetEffective(next).Signature != "QUST") throw new InvalidDataException("Next-quest identity is not QUST.");
        Require(quest).NextQuest = next;
        Revision++;
        ProgressRevision++;
    }
    internal void SetRunning(FalloutFormKey quest, bool running)
    {
        var state = Require(quest);
        if (state.Running == running) return;
        state.Running = running;
        Revision++;
        ProgressRevision++;
    }
    /// <summary>Puts a quest back to how the game's file begins it: its stages, objectives and variables, and whether it runs.</summary>
    internal void Reset(FalloutFormKey quest)
    {
        _ = Require(quest);
        _states.Remove(quest);
        _ = Require(quest);
        Revision++;
        ProgressRevision++;
    }

    internal bool StageDone(FalloutFormKey quest, short stage) => Require(quest).Stages.Contains(stage);

    internal object VariableState => _states.Where(pair => pair.Value.Variables.Count != 0).Select(pair => new
    {
        quest = pair.Key.ToString(),
        variables = pair.Value.Variables.Select(variable => new
        {
            index = variable.Key,
            value = variable.Value,
            bits = BitConverter.DoubleToInt64Bits(variable.Value).ToString("x16", System.Globalization.CultureInfo.InvariantCulture),
        }).ToArray(),
    }).ToArray();

    internal FalloutQuestObjectiveSnapshot Objective(FalloutFormKey quest, uint index) =>
        Require(quest).Objectives.TryGetValue(index, out var objective) ? objective :
            throw new NotSupportedException($"Quest {quest} has no declared objective {index}.");

    internal bool ObjectiveDisplayed(FalloutFormKey quest, uint index) =>
        Require(quest).Objectives.TryGetValue(index, out var objective) && objective.Displayed;

    internal bool ObjectiveCompleted(FalloutFormKey quest, uint index) =>
        Require(quest).Objectives.TryGetValue(index, out var objective) && objective.Completed;

    internal bool Declares(FalloutFormKey quest, uint index) => Require(quest).Variables.ContainsKey(index);

    internal double Variable(FalloutFormKey quest, uint index) => Require(quest).Variables.TryGetValue(index, out var value)
        ? value : throw new NotSupportedException($"Quest {quest} has no declared variable {index}.");

    internal void SetVariable(FalloutFormKey quest, uint index, double value)
    {
        if (!double.IsFinite(value)) throw new InvalidDataException("Non-finite quest variable.");
        var previous = Variable(quest, index);
        if (previous == value) return;
        Require(quest).Variables[index] = value;
        Revision++;
    }

    // These getters initialize their numeric result before testing the quest
    // pointer. Other null-argument contracts remain with their actual owners.
    internal static float? ExplicitNullQuestValue(Function function) => function is Function.GetQuestRunning or
        Function.GetStage or Function.GetStageDone or Function.GetQuestVariable or Function.GetQuestCompleted ? 0 : null;

    internal float Evaluate(FalloutCondition condition)
        => condition.Argument1 == 0 && ExplicitNullQuestValue(condition.Kind) is { } empty
            ? empty : Evaluate(condition.Kind, condition.FormArgument1, condition.Argument2);

    internal float Evaluate(Function function, FalloutFormKey quest, uint argument)
    {
        var state = Require(quest);
        return function switch
        {
            Function.GetQuestRunning => state.Running ? 1 : 0,
            Function.GetStage => state.Stage,
            Function.GetStageDone => state.Stages.Contains(checked((short)argument)) ? 1 : 0,
            Function.GetQuestVariable => state.Variables.TryGetValue(argument, out var value) ? (float)value :
                throw new NotSupportedException($"Quest {quest} has no declared variable {argument}."),
            Function.GetQuestCompleted => state.Completed ? 1 : 0,
            Function.GetObjectiveCompleted => state.Objectives.TryGetValue(argument, out var completed) && completed.Completed ? 1 : 0,
            Function.GetObjectiveDisplayed => state.Objectives.TryGetValue(argument, out var displayed) && displayed.Displayed ? 1 : 0,
            _ => throw new NotSupportedException($"Quest condition {function} has no runtime owner."),
        };
    }
}
