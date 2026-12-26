namespace OpenNV.Runtime.Content;

internal sealed record FalloutConversationChoice(FalloutFormKey Topic, FalloutFormKey Info, string Text, bool Used = false);

/// <summary>Somebody has no line for this topic just now. That is no fault: they stay silent.</summary>
internal sealed class FalloutNothingToSayException(FalloutFormKey topic) : NotSupportedException($"Topic {topic} has no eligible INFO.");

// The dialogue owner decides which authored responses and choices are active.
// Audio and menus report completion/input; they never choose the next INFO.
internal sealed class FalloutConversation(FalloutPluginStack records, FalloutQuestState quests,
    Func<FalloutCondition, float> evaluate, Action<FalloutDialogueInfo, bool> results, HashSet<FalloutFormKey>? saidInfos = null,
    Func<uint, uint>? random = null, HashSet<FalloutFormKey>? addedTopics = null)
{
    private readonly Dictionary<FalloutFormKey, FalloutDialogueTopic> _topics = [];
    private readonly FalloutDialogueQuestSelection _selection = new(records, quests);
    private readonly HashSet<FalloutFormKey> _said = saidInfos ?? [], _added = addedTopics ?? [];
    private FalloutFormKey _speaker;
    private bool _mutating, _ending;
    private FalloutFormKey? _refusals;
    // What could be said before somebody refused can still be said after it.
    private FalloutFormKey[] _again = [];
    internal FalloutDialogueInfo? Info { get; private set; }
    internal int ResponseIndex { get; private set; }
    internal IReadOnlyList<FalloutConversationChoice> Choices { get; private set; } = [];
    internal string Phase { get; private set; } = "closed";
    internal string? Error { get; private set; }
    internal FalloutDialogueResponse? Response => Phase != "speaking" ? null : Outcome is { } outcome && ResponseIndex == 0
        ? Info!.Responses[0] with { Text = outcome + " " + Info.Responses[0].Text } : Info!.Responses[ResponseIndex];
    /// <summary>Settles whether the player talks somebody into something. Without it, everybody lets themselves be talked into everything.</summary>
    internal Func<FalloutDialogueInfo, bool>? Persuade { get; set; }
    /// <summary>What is written before a choice, such as how likely it is to work.</summary>
    internal Func<FalloutDialogueInfo, string?>? Odds { get; set; }
    /// <summary>Told which line the player's own choice led to.</summary>
    internal Action<FalloutDialogueInfo>? Chosen { get; set; }
    /// <summary>The word that says how a try at talking somebody round went, by whether it did.</summary>
    internal Func<bool, string>? Verdict { get; set; }
    /// <summary>The lines that the player has already asked for, in this talk or an earlier one.</summary>
    internal HashSet<FalloutFormKey> Heard { get; set; } = [];
    internal string? Outcome { get; private set; }
    internal bool IsGoodbye(FalloutFormKey topic) => FalloutDialogueTopic.IsGoodbye(records, topic);

    internal void Start(FalloutFormKey speakerBase, FalloutFormKey topic)
    {
        if (Phase != "closed" || Error is not null) throw new InvalidOperationException("Conversation owner is already active or faulted.");
        _speaker = speakerBase;
        Mutate(() =>
        {
            _ending = FalloutDialogueTopic.IsGoodbye(records, topic);
            Begin(Select(topic) ?? throw new FalloutNothingToSayException(topic));
        });
    }

    /// <summary>Lets go of a talk that cannot go on, so that the next one can begin.</summary>
    internal void Abandon()
    {
        Phase = "closed";
        Error = null;
        Info = null;
        Outcome = null;
        Choices = [];
        ResponseIndex = 0;
        _again = [];
        _ending = false;
    }

    internal void CompleteResponse()
    {
        if (Phase != "speaking") throw new InvalidOperationException("No dialogue response is playing.");
        Mutate(() =>
        {
            if (++ResponseIndex < Info!.Responses.Count) return;
            Phase = "results";
            if ((Info.Flags & 8) == 0) results(Info, false);
            foreach (var topic in Info.AddedTopics) _added.Add(topic);
            if (_ending)
            {
                Phase = "closed";
                Choices = [];
                return;
            }
            foreach (var follow in Info.FollowUps)
            {
                var next = FalloutDialogueTopic.Decode(records.GetEffective(follow));
                if (!FalloutDialogueTopic.Eligible(next, _speaker, _said, quest => quests.Stage(quest), evaluate, QuestEligible)) continue;
                FalloutDialogueTopic.RequireFlags(next, immediateResults: true);
                Begin(FalloutDialogueTopic.Said(next));
                return;
            }
            if ((Info.Flags & 1) != 0)
            {
                Phase = "closed";
                Choices = [];
                return;
            }
            // Explicit link order is authored in TCLT. PNAM priority orders the
            // discovered default list, not the author's explicit choice list.
            IEnumerable<FalloutFormKey> topics = Info.Choices.Count != 0 ? Info.Choices : _again.Any(topic => Select(topic) is not null) ? _again : FalloutDialogueTopic.DefaultTopics(records).Concat(_added)
                .Distinct().OrderByDescending(topic => FalloutDialogueTopic.Priority(records, topic));
            var choices = new List<FalloutConversationChoice>();
            foreach (var topic in topics.Distinct().ToArray())
            {
                if (Select(topic) is not { } next) continue;
                var fields = Topic(topic).Topic.ReadSubrecords().Where(field => field.Signature == "FULL").ToArray();
                var text = next.Prompt ?? (fields.Length == 1 ? FalloutDialogueTopic.Text(fields[0].Data.Span) :
                    throw new InvalidDataException($"Topic {topic} has no unique prompt."));
                choices.Add(new(topic, next.Record.FormKey, Odds?.Invoke(next) is { } odds ? odds + " " + text : text, Heard.Contains(next.Record.FormKey)));
            }
            // With nothing left to ask, not even a goodbye, the talk is over.
            _again = [];
            Choices = choices;
            Phase = choices.Count == 0 ? "closed" : "choices";
        });
    }

    internal void Choose(FalloutFormKey topic)
    {
        if (Phase != "choices" || !Choices.Any(choice => choice.Topic == topic))
            throw new InvalidOperationException("Selected topic was not offered by the current conversation.");
        Mutate(() =>
        {
            _ending = FalloutDialogueTopic.IsGoodbye(records, topic);
            var info = Select(topic) ?? throw new InvalidOperationException("Selected dialogue is no longer eligible.");
            Heard.Add(info.Record.FormKey);
            string? outcome = null;
            if (info.IsChallenge && Persuade is { } persuade)
            {
                var works = persuade(info);
                if (!works)
                {
                    // Nobody is asked the same thing twice. Everybody's refusals stand together in one topic of their own.
                    _said.Add(info.Record.FormKey);
                    _ending = false;
                    _again = Choices.Select(choice => choice.Topic).Where(other => other != topic).ToArray();
                    info = Select(_refusals ??= FalloutDialogueTopic.Find(records, "DIAL", "SpeechChallengeFailure").FormKey) ??
                        throw new NotSupportedException($"Nobody has a line for {_speaker} not being persuaded.");
                }
                outcome = Verdict?.Invoke(works);
            }
            Chosen?.Invoke(info);
            Begin(info);
            Outcome = outcome;
        });
    }

    private void Begin(FalloutDialogueInfo info)
    {
        Info = info;
        Outcome = null;
        Choices = [];
        ResponseIndex = 0;
        Phase = "results";
        if (info.IsLimited) _said.Add(info.Record.FormKey);
        results(info, true);
        if ((info.Flags & 8) != 0) results(info, false);
        Phase = "speaking";
    }

    private FalloutDialogueTopic Topic(FalloutFormKey form)
    {
        if (!_topics.TryGetValue(form, out var topic)) _topics.Add(form, topic = FalloutDialogueTopic.ForSelection(records, form));
        return topic;
    }

    private FalloutDialogueInfo? Select(FalloutFormKey topic) => _selection.Select(Topic(topic), _speaker, _said,
        quest => quests.Stage(quest), evaluate, random, immediateResults: true, admits: info => !(info.IsChallenge && Persuade is not null && _said.Contains(info.Record.FormKey)));

    private bool QuestEligible(FalloutFormKey quest) => _selection.Eligible(quest, evaluate);

    private void Mutate(Action action)
    {
        if (_mutating || Error is not null) throw new InvalidOperationException("Conversation cannot repeat or recursively execute a failed transition.");
        _mutating = true;
        try { action(); }
        catch (Exception error)
        {
            Error = error.Message;
            Phase = "failed";
            throw;
        }
        finally { _mutating = false; }
    }
}
