using System.Buffers.Binary;

namespace OpenNV.Runtime.Content;

// Stage log entries retain their own condition and compiled-reference scopes.
// Entered state is published before a result script; nested stages and a failed
// result retain the reached prefix rather than replaying rewards on retry.
internal sealed partial class FalloutQuestStages(FalloutPluginStack records, FalloutQuestState quests,
    Func<FalloutPluginRecord, IReadOnlyList<FalloutPluginSubrecord>, string, IEnumerable<bool>> execute,
    Func<FalloutCondition, float> evaluate, Func<bool>? canContinue = null, bool evaluateRunOn = false)
{
    private readonly Dictionary<(FalloutFormKey, short), string> _errors = [];
    private readonly List<(FalloutFormKey Quest, short Stage, IEnumerator<bool> Steps)> _pending = [];
    private readonly Dictionary<(FalloutFormKey Quest, short Stage), (int Steps, bool Completed)> _progress = [];
    private int _depth;
    internal bool HasUnfinishedResults => _pending.Count != 0 || _errors.Count != 0;
    internal bool HasPendingResults => _pending.Count != 0 || _depth != 0;
    internal object Errors => _errors.Select(value => new { quest = value.Key.Item1.ToString(), stage = value.Key.Item2, error = value.Value }).ToArray();
    internal object State => new
    {
        errors = Errors,
        pending = _pending.Select(value => new { quest = value.Quest.ToString(), stage = value.Stage }).ToArray(),
        progress = _progress.Select(value => new
        {
            quest = value.Key.Quest.ToString(),
            stage = value.Key.Stage,
            steps = value.Value.Steps,
            completed = value.Value.Completed
        }).ToArray()
    };

    internal void Enter(FalloutFormKey key, short stage)
    {
        if (stage < 0) throw new ArgumentOutOfRangeException(nameof(stage));
        if (_errors.TryGetValue((key, stage), out var failure))
        {
            var retainedError = new NotSupportedException(failure);
            RetainClosedFailure(key, stage, retainedError);
            throw retainedError;
        }
        var quest = records.GetEffective(key);
        if (quest.Signature != "QUST") throw new InvalidDataException("SetStage target is not a quest.");
        var fields = quest.ReadSubrecords().ToArray();
        var header = fields.Single(field => field.Signature == "DATA").Data;
        if (header.Length is not (2 or 8)) throw new InvalidDataException("Quest header extent is invalid.");
        if (quests.StageDone(key, stage) && (header.Span[0] & 8) == 0) return;
        var begin = Array.FindIndex(fields, field => field.Signature == "INDX" &&
            field.Data.Length == 2 && BinaryPrimitives.ReadInt16LittleEndian(field.Data.Span) == stage);
        if (begin < 0) throw new NotSupportedException($"Quest {key} has no authored stage {stage}.");
        // A quest that is over takes the stage but is not started again by it.
        if (!quests.IsCompleted(key)) quests.SetRunning(key, true);
        quests.EnterStage(key, stage);
        _progress[(key, stage)] = (0, false);
        Resume((key, stage, EntrySteps().GetEnumerator()));

        IEnumerable<bool> EntrySteps()
        {
            var end = begin + 1;
            while (end < fields.Length && fields[end].Signature is not ("INDX" or "QOBJ")) ++end;
            for (var index = begin + 1; index < end;)
            {
                if (fields[index].Signature != "QSDT") throw new InvalidDataException("Quest stage entry has no flag header.");
                var next = index + 1;
                while (next < end && fields[next].Signature != "QSDT") ++next;
                var entry = fields[index..next];
                var flags = entry[0].Data;
                if (flags.Length != 1 || (flags.Span[0] & ~3) != 0) throw new NotSupportedException("Quest stage flags are unbound.");
                var conditions = entry.Where(field => field.Signature == "CTDA").Select(field => FalloutCondition.Read(quest, field.Data.Span)).ToArray();
                if (FalloutCondition.AllPass(conditions, evaluate, evaluateRunOn))
                {
                    // Entry flags precede the result program. Completion wins
                    // when both flags are authored. Either also stops the quest,
                    // which the commands CompleteQuest and FailQuest do not.
                    if ((flags.Span[0] & 1) != 0) quests.Complete(key);
                    if ((flags.Span[0] & 2) != 0) quests.Fail(key);
                    if ((flags.Span[0] & 3) != 0)
                    {
                        quests.SetRunning(key, false);
                        quests.ClearActive(key);
                    }
                    var sources = entry.Where(field => field.Signature == "SCTX").ToArray();
                    if (sources.Length > 1) throw new InvalidDataException("Quest stage entry has ambiguous source.");
                    if (sources.Length == 1)
                        foreach (var step in execute(quest, entry, FalloutDialogueTopic.ScriptText(sources[0].Data.Span))) yield return step;
                    else if (entry.Any(field => field.Signature == "SCDA" && field.Data.Length > 0))
                        foreach (var step in execute(quest, entry, "")) yield return step;
                    foreach (var field in entry.Where(field => field.Signature == "NAM0"))
                    {
                        if (field.Data.Length != 4) throw new InvalidDataException("Quest stage next-quest extent is invalid.");
                        if (quest.Plugin.AdjustOptionalFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) is { } nextQuest)
                            quests.SetNextQuest(key, nextQuest);
                    }
                }
                index = next;
            }
        }
    }

    internal void Continue()
    {
        var pending = _pending.ToArray();
        _pending.Clear();
        for (var index = 0; index < pending.Length; ++index)
            try { Resume(pending[index]); }
            catch
            {
                // Only this execution has retired. Other suspended source
                // iterators keep their original consumed prefix and lease.
                _pending.AddRange(pending[(index + 1)..]);
                throw;
            }
    }

    private void Resume((FalloutFormKey Quest, short Stage, IEnumerator<bool> Steps) execution)
    {
        if (++_depth > 64)
        {
            --_depth;
            throw new InvalidDataException("Recursive quest stage limit exceeded.");
        }
        try
        {
            while (canContinue?.Invoke() ?? true)
            {
                if (execution.Steps.MoveNext())
                {
                    var progress = _progress[(execution.Quest, execution.Stage)];
                    _progress[(execution.Quest, execution.Stage)] = (progress.Steps + 1, false);
                    continue;
                }
                var completed = _progress[(execution.Quest, execution.Stage)];
                _progress[(execution.Quest, execution.Stage)] = (completed.Steps, true);
                execution.Steps.Dispose();
                return;
            }
            _pending.Add(execution);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException or OverflowException)
        {
            _errors[(execution.Quest, execution.Stage)] = error.Message;
            RetainClosedFailure(execution.Quest, execution.Stage, error);
            execution.Steps.Dispose();
            throw;
        }
        finally { --_depth; }
    }
}
