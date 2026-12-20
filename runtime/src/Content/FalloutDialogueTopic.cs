using Function = OpenNV.Runtime.Content.Definitions.FalloutConditionFunction;
using System.Buffers.Binary;
using System.Text;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Content;

// Implemented character and radio categories from the source INFO/DIAL type
// vocabulary. Parent DIAL grouping and a child INFO's category are independent;
// character conversation topics can contain Topic-category INFO records.
internal enum FalloutDialogueCategory : byte { Topic = 0, Conversation = 1, Radio = 7 }

internal sealed record FalloutSayToCommand(string SpeakerEditorId, string TargetEditorId, string TopicEditorId,
    bool ForceSubtitles = false)
{
    internal static bool SubtitleFlag(double value) => double.IsFinite(value) && value == Math.Truncate(value) &&
        value >= int.MinValue && value <= int.MaxValue ? value > 0 :
        throw new InvalidDataException("SayTo subtitle flag must be a signed integer.");
}
internal sealed record FalloutSpeechSubtitle(FalloutFormKey Speaker, FalloutFormKey Info, FalloutFormKey Topic,
    string Text, bool Forced);
internal sealed record FalloutDialogueResponse(byte Number, string Text, uint Emotion, int EmotionValue,
    FalloutFormKey? Sound, FalloutFormKey? SpeakerAnimation, FalloutFormKey? ListenerAnimation, byte[] SourceBytes);
internal sealed record FalloutDialogueInfo(FalloutPluginRecord Record, FalloutFormKey Quest, byte Type,
    byte NextSpeaker, byte Flags, byte Flags2, IReadOnlyList<byte[]> Conditions,
    IReadOnlyList<FalloutDialogueResponse> Responses, string BeginScript, string EndScript)
{
    internal ReadOnlyMemory<byte> BeginCompiled { get; init; }
    internal ReadOnlyMemory<byte> EndCompiled { get; init; }
    internal bool HasResultScript(bool begin) =>
        FalloutDialogueTopic.CodeLines(begin ? BeginScript : EndScript).Any() ||
        !(begin ? BeginCompiled : EndCompiled).IsEmpty;
    internal IReadOnlyList<FalloutFormKey> Choices { get; init; } = [];
    internal IReadOnlyList<FalloutFormKey> AddedTopics { get; init; } = [];
    internal IReadOnlyList<FalloutFormKey> FollowUps { get; init; } = [];
    internal string? Prompt { get; init; }
    internal FalloutFormKey? Speaker { get; init; }
}

/// <summary>Winning INFO data and file order, with explicit PNAM insertion.</summary>
internal sealed partial class FalloutDialogueTopic
{
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<FalloutPluginStack,
        IReadOnlyDictionary<FalloutFormKey, IReadOnlyList<FalloutPluginRecord>>> InfoIndexes = new();
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<FalloutPluginStack,
        IReadOnlyDictionary<FalloutFormKey, (byte Type, byte Flags, float Priority)>> TopicHeaders = new();
    internal FalloutPluginRecord Topic { get; }
    private readonly IReadOnlyList<FalloutDialogueInfo> _ordered;
    private readonly IReadOnlyList<(FalloutDialogueInfo Info, FalloutFormKey Missing)> _unplaced;
    internal IReadOnlyList<FalloutDialogueInfo> Infos => _unplaced.Count == 0
        ? _ordered : throw MissingOrder(_unplaced[0]);

    private FalloutDialogueTopic(FalloutPluginRecord topic, IReadOnlyList<FalloutDialogueInfo> ordered,
        IReadOnlyList<(FalloutDialogueInfo, FalloutFormKey)> unplaced)
    {
        Topic = topic;
        _ordered = ordered;
        _unplaced = unplaced;
    }

    private static NotSupportedException MissingOrder((FalloutDialogueInfo Info, FalloutFormKey Missing) entry) =>
        new($"INFO {entry.Info.Record.FormKey} PNAM precedes an unavailable INFO {entry.Missing}.");

    // DIAL top-level flags expose the default topic list after an unlinked
    // response. INFO/quest conditions are evaluated anew for this speaker and
    // world state; the previous menu is not a source of available topics.
    internal static IEnumerable<FalloutFormKey> DefaultTopics(FalloutPluginStack stack) => Headers(stack)
        .Where(pair => (pair.Value.Flags & 2) != 0 && (pair.Value.Type == 0 || IsGoodbye(stack, pair.Key))).Select(pair => pair.Key);

    // The built-in GOODBYE lives on the conversation tab but is also a
    // top-level player choice. Its eligible INFO and voice belong to the actor.
    internal static bool IsGoodbye(FalloutPluginStack stack, FalloutFormKey topic) => Headers(stack)[topic].Type == 1 &&
        stack.GetEffective(topic).ReadSubrecords().Any(field => field.Signature == "EDID" &&
            Text(field.Data.Span).Equals("GOODBYE", StringComparison.OrdinalIgnoreCase));

    internal static float Priority(FalloutPluginStack stack, FalloutFormKey topic) => Headers(stack).TryGetValue(topic, out var header)
        ? header.Priority : throw new InvalidDataException($"Dialogue choice {topic} is not a winning DIAL.");

    internal static byte Type(FalloutPluginStack stack, FalloutFormKey topic) => Headers(stack).TryGetValue(topic, out var header)
        ? header.Type : throw new InvalidDataException($"Dialogue topic {topic} is not a winning DIAL.");

    private static IReadOnlyDictionary<FalloutFormKey, (byte Type, byte Flags, float Priority)> Headers(FalloutPluginStack stack) =>
        TopicHeaders.GetValue(stack, records => records.EffectiveRecords("DIAL").ToDictionary(record => record.FormKey, record =>
        {
            var fields = record.ReadSubrecords().ToArray();
            var data = fields.Where(field => field.Signature == "DATA").ToArray();
            var priorities = fields.Where(field => field.Signature == "PNAM").ToArray();
            if (data.Length != 1 || data[0].Data.Length is not (1 or 2) || priorities.Length > 1 ||
                priorities.Length == 1 && priorities[0].Data.Length != 4)
                throw new InvalidDataException($"DIAL {record.FormKey} has invalid type/priority metadata.");
            var type = data[0].Data.Span[0];
            var flags = data[0].Data.Length == 2 ? data[0].Data.Span[1] : (byte)0;
            // Legacy built-in topics omit PNAM; the field's source default is 50.
            var priority = priorities.Length == 0 ? 50 : BinaryPrimitives.ReadSingleLittleEndian(priorities[0].Data.Span);
            if (type > 7 || (flags & ~3) != 0 || !float.IsFinite(priority))
                throw new NotSupportedException($"DIAL {record.FormKey} type, flags or priority are unsupported.");
            return (type, flags, priority);
        }));

    internal static FalloutDialogueTopic Read(FalloutPluginStack stack, string editorId)
        => Read(stack, Find(stack, "DIAL", editorId).FormKey);

    internal static FalloutDialogueTopic Read(FalloutPluginStack stack, FalloutFormKey form)
    {
        var topic = ForSelection(stack, form);
        _ = topic.Infos; // Unscoped enumeration requires a proven order for every winning response.
        return topic;
    }

    internal static FalloutDialogueTopic ForSelection(FalloutPluginStack stack, FalloutFormKey form)
    {
        var topic = stack.GetEffective(form);
        if (topic.Signature != "DIAL") throw new InvalidDataException("Dialogue topic is not DIAL.");
        var index = InfoIndexes.GetValue(stack, records => records.Plugins.SelectMany(context => context.Plugin.Records)
            .Where(record => record.Signature == "INFO")
            .GroupBy(record => record.Plugin.AdjustFormId(record.Groups.Single(group => group.Type == 7).LabelAsUInt32))
            .ToDictionary(group => group.Key, group => (IReadOnlyList<FalloutPluginRecord>)group.ToArray()));
        var order = new List<FalloutFormKey>();
        var unplaced = new Dictionary<FalloutFormKey, FalloutFormKey>();
        foreach (var record in index.GetValueOrDefault(form) ?? [])
        {
            var previous = record.ReadSubrecords().Where(field => field.Signature == "PNAM").ToArray();
            if (previous.Length > 1 || (previous.Length == 1 && previous[0].Data.Length != 4))
                throw new InvalidDataException($"INFO {record.FormKey} has invalid PNAM.");
            if (record.IsDeleted) { order.Remove(record.FormKey); unplaced.Remove(record.FormKey); continue; }
            if (previous.Length == 0)
            {
                if (!order.Contains(record.FormKey) && !unplaced.ContainsKey(record.FormKey)) order.Add(record.FormKey);
                continue;
            }
            order.Remove(record.FormKey);
            unplaced.Remove(record.FormKey);
            var raw = BinaryPrimitives.ReadUInt32LittleEndian(previous[0].Data.Span);
            if (raw == 0) { order.Insert(0, record.FormKey); continue; }
            var predecessor = record.Plugin.AdjustFormId(raw);
            var indexOfPrevious = order.IndexOf(predecessor);
            if (indexOfPrevious >= 0) order.Insert(indexOfPrevious + 1, record.FormKey);
            else unplaced[record.FormKey] = unplaced.GetValueOrDefault(predecessor, predecessor);
        }
        var infos = order.Where(key => stack.TryGetEffective(key, out _)).Select(key => Decode(stack.GetEffective(key))).ToArray();
        // Authored topic lists can contain empty placeholders. They remain
        // real DIAL records but contribute no eligible response or choice.
        return new FalloutDialogueTopic(topic, infos, unplaced.Where(entry => stack.TryGetEffective(entry.Key, out _))
            .Select(entry => (Decode(stack.GetEffective(entry.Key)), entry.Value)).ToArray());
    }

    internal FalloutDialogueInfo? Select(FalloutFormKey speakerBase, IReadOnlySet<FalloutFormKey> said,
        Func<FalloutFormKey, float> questStage, Func<FalloutCondition, float>? context = null,
        Func<FalloutFormKey, bool>? questEligible = null, Func<FalloutFormKey, int>? questPriority = null,
        Func<uint, uint>? random = null, bool npcConversation = false,
        bool immediateResults = false, bool radio = false)
    {
        // A line excluded by its source speaker/SayOnce gate cannot own a
        // quest-priority query in this request. Retain uncertain OR/random and
        // unbound speaker restrictions, so their reached owners still fail.
        // A dangling PNAM has no invented placement. Reject before priority,
        // randomness or results if the source speaker gates admit that line
        // or any descendant whose order still depends on it.
        foreach (var entry in _unplaced)
            if (EligibleSpeaker(entry.Info, speakerBase, said, context, radio)) throw MissingOrder(entry);
        IEnumerable<FalloutDialogueInfo> candidates = _ordered.Where(info =>
            EligibleSpeaker(info, speakerBase, said, context, radio));
        if (questPriority is not null) candidates = candidates.OrderByDescending(info => questPriority(info.Quest));
        List<FalloutDialogueInfo>? pool = null;
        foreach (var info in candidates)
        {
            if (!EligibleAfterSpeaker(info, speakerBase, questStage, context, questEligible)) continue;
            if ((info.Flags & 2) == 0 && pool is not null) return Choose();
            RequireFlags(info, randomSelection: true, npcConversation: npcConversation,
                immediateResults: immediateResults, radio: radio);
            if ((info.Flags & 2) == 0) return info;
            (pool ??= []).Add(info);
            if ((info.Flags & 32) != 0) return Choose();
        }
        return pool is null ? null : Choose();

        FalloutDialogueInfo Choose()
        {
            var count = checked((uint)pool!.Count);
            var index = (random ?? throw new NotSupportedException("Random dialogue selection has no shared saved RNG owner."))(count);
            if (index >= count) throw new InvalidDataException("Dialogue RNG selected outside the eligible source group.");
            return pool[(int)index];
        }
    }

    internal static IReadOnlyList<FalloutSayToCommand> SayToCommands(string script)
    {
        var commands = new List<FalloutSayToCommand>();
        foreach (var line in CodeLines(script))
        {
            var match = SayToPattern().Match(line);
            if (match.Success)
                commands.Add(new FalloutSayToCommand(match.Groups["speaker"].Value,
                    match.Groups["target"].Value, match.Groups["topic"].Value,
                    match.Groups["subtitles"].Success && SubtitleFlag(match.Groups["subtitles"].Value)));
            else if (line.Contains("sayto", StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException($"Unsupported source SayTo command: {line}");
        }
        return commands;
    }

    internal static IEnumerable<string> CodeLines(string script) => script.Split('\n')
        .Select(line => line.Split(';')[0].Trim()).Where(line => line.Length != 0);

    internal static FalloutPluginRecord Find(FalloutPluginStack stack, string signature, string editorId)
    {
        var matches = stack.EffectiveRecords(signature).Where(record => record.ReadSubrecords().Any(field =>
            field.Signature == "EDID" && Text(field.Data.Span).Equals(editorId, StringComparison.OrdinalIgnoreCase))).ToArray();
        return matches.Length == 1 ? matches[0] :
            throw new InvalidDataException($"Expected one winning {signature} with EDID {editorId}, found {matches.Length}.");
    }

    internal static FalloutFormKey RequiredForm(FalloutPluginRecord record, string signature)
    {
        var fields = record.ReadSubrecords().Where(field => field.Signature == signature).ToArray();
        if (fields.Length != 1 || fields[0].Data.Length != 4)
            throw new InvalidDataException($"{record.FormKey} requires one {signature} FormID.");
        return record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(fields[0].Data.Span));
    }

    internal static string Text(ReadOnlySpan<byte> bytes)
    {
        var end = bytes.IndexOf((byte)0);
        if (end != bytes.Length - 1) throw new InvalidDataException("Dialogue source text is not null-terminated.");
        return CodePagesEncodingProvider.Instance.GetEncoding(1252)!.GetString(bytes[..end]);
    }

    internal static string ScriptText(ReadOnlySpan<byte> bytes)
    {
        // SCTX has a declared byte extent; unlike EDID, its terminal null is optional.
        if (bytes.Length != 0 && bytes[^1] == 0) bytes = bytes[..^1];
        if (bytes.IndexOf((byte)0) >= 0) throw new InvalidDataException("Embedded null in source script.");
        return CodePagesEncodingProvider.Instance.GetEncoding(1252)!.GetString(bytes);
    }

    internal static FalloutDialogueInfo Decode(FalloutPluginRecord record)
    {
        if (record.Signature != "INFO") throw new InvalidDataException("Dialogue response target is not INFO.");
        var fields = record.ReadSubrecords().ToArray();
        var data = fields.Single(field => field.Signature == "DATA").Data.ToArray();
        if (data.Length is not (3 or 4)) throw new InvalidDataException($"INFO {record.FormKey} DATA size is unsupported.");
        var responses = new List<FalloutDialogueResponse>();
        var conditions = new List<byte[]>();
        for (var index = 0; index < fields.Length; ++index)
        {
            var field = fields[index];
            if (field.Signature is "NEXT" or "SCTX") continue;
            if (field.Signature == "CTDA") { conditions.Add(field.Data.ToArray()); continue; }
            if (field.Signature is "NAM1" or "NAM2" or "NAM3" or "SNAM" or "LNAM")
                throw new InvalidDataException($"INFO {record.FormKey} has response fields without TRDT.");
            if (field.Signature != "TRDT") continue;
            var response = field.Data.ToArray();
            if (response.Length is not (16 or 20 or 24)) throw new InvalidDataException($"INFO {record.FormKey} TRDT size is unsupported.");
            string? text = null;
            FalloutFormKey? speakerAnimation = null, listenerAnimation = null;
            while (index + 1 < fields.Length && fields[index + 1].Signature is "NAM1" or "NAM2" or "NAM3" or "SNAM" or "LNAM")
            {
                var next = fields[++index];
                if (next.Signature == "NAM1") text = text is null ? Text(next.Data.Span) : throw new InvalidDataException("Duplicate response text.");
                if (next.Signature is "SNAM" or "LNAM")
                {
                    if (next.Data.Length != 4) throw new InvalidDataException("Invalid response animation FormID.");
                    var key = record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(next.Data.Span));
                    if (next.Signature == "SNAM") speakerAnimation = key; else listenerAnimation = key;
                }
            }
            var sound = response.Length < 20 ? 0 : BinaryPrimitives.ReadUInt32LittleEndian(response.AsSpan(16));
            responses.Add(new FalloutDialogueResponse(response[12], text ?? throw new InvalidDataException("Missing response text."),
                BinaryPrimitives.ReadUInt32LittleEndian(response), BinaryPrimitives.ReadInt32LittleEndian(response.AsSpan(4)),
                sound == 0 ? null : record.Plugin.AdjustFormId(sound), speakerAnimation, listenerAnimation, response));
        }
        // The response collection is optional. Empty authored INFOs still
        // retain conditions, result scripts and links for source selection.
        if (responses.Select(response => response.Number).Distinct().Count() != responses.Count)
            throw new InvalidDataException($"INFO {record.FormKey} has duplicate responses.");
        IReadOnlyList<FalloutFormKey> Forms(string signature) => fields.Where(field => field.Signature == signature).Select(field =>
            field.Data.Length == 4 ? record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(field.Data.Span)) :
                throw new InvalidDataException($"INFO {record.FormKey} has an invalid {signature} extent.")).ToArray();
        var prompts = fields.Where(field => field.Signature == "RNAM").ToArray();
        if (prompts.Length > 1) throw new InvalidDataException("INFO prompt is duplicated.");
        var speakers = Forms("ANAM");
        if (speakers.Count > 1) throw new InvalidDataException("INFO speaker is duplicated.");
        return new FalloutDialogueInfo(record, RequiredForm(record, "QSTI"), data[0], data[1], data[2],
            data.Length == 4 ? data[3] : (byte)0, conditions, responses, ResultSource(fields, true), ResultSource(fields, false))
        {
            BeginCompiled = ResultCompiled(fields, true),
            EndCompiled = ResultCompiled(fields, false),
            Choices = Forms("TCLT"),
            AddedTopics = Forms("NAME"),
            FollowUps = Forms("TCFU"),
            Prompt = prompts.Length == 0 ? null : Text(prompts[0].Data.Span),
            Speaker = speakers.Count == 0 ? null : speakers[0],
        };
    }

    private static ReadOnlyMemory<byte> ResultCompiled(FalloutPluginSubrecord[] fields, bool begin)
    {
        var split = Array.FindIndex(fields, field => field.Signature == "NEXT");
        var selected = begin ? (split < 0 ? fields : fields[..split]) : (split < 0 ? [] : fields[(split + 1)..]);
        var headers = selected.Where(field => field.Signature == "SCHR").ToArray();
        if (headers.Length == 1 && FalloutScriptHeader.Read(headers[0].Data.Span).CompiledBytes == 0)
            return ReadOnlyMemory<byte>.Empty;
        var bodies = selected.Where(field => field.Signature == "SCDA").ToArray();
        if (bodies.Length > 1) throw new InvalidDataException("INFO result repeats its compiled body.");
        return bodies.Length == 1 ? bodies[0].Data : ReadOnlyMemory<byte>.Empty;
    }

    private static string ResultSource(FalloutPluginSubrecord[] fields, bool begin)
    {
        var split = Array.FindIndex(fields, field => field.Signature == "NEXT");
        var selected = begin ? (split < 0 ? fields : fields[..split]) : (split < 0 ? [] : fields[(split + 1)..]);
        var headers = selected.Where(field => field.Signature == "SCHR").ToArray();
        if (headers.Length > 1) throw new InvalidDataException("INFO result has ambiguous script headers.");
        if (headers.Length == 1 && FalloutScriptHeader.Read(headers[0].Data.Span).CompiledBytes == 0)
        {
            var bodies = selected.Where(field => field.Signature == "SCDA").ToArray();
            if (bodies.Length > 1 || bodies.Any(field => field.Data.Length != 0))
                throw new InvalidDataException("INFO result compiled body disagrees with its zero SCHR extent.");
            if (selected.Any(field => field.Signature is "SCRO" or "SCRV" && field.Data.Length != 4))
                throw new InvalidDataException("INFO result reference extent is invalid.");
            // The interpreter has no instructions to execute. Retained editor
            // text and stale reference counts cannot create a runtime result;
            // the unchanged record still owns those original source fields.
            return string.Empty;
        }
        return string.Join('\n', selected.Where(field => field.Signature == "SCTX").Select(field => ScriptText(field.Data.Span)));
    }

    internal static bool ConditionsPass(FalloutDialogueInfo info, FalloutFormKey speaker,
        Func<FalloutFormKey, float> questStage, Func<FalloutCondition, float>? context) =>
        FalloutCondition.AllPass(info.Conditions.Select(bytes => FalloutCondition.Read(info.Record, bytes)).ToArray(), condition =>
        {
            if (condition.SubjectRunOn == 0)
            {
                if (condition.Kind == Function.GetIsID) return condition.FormArgument1 == speaker ? 1 : 0;
                if (condition.Kind == Function.GetStage) return questStage(condition.FormArgument1);
            }
            return context?.Invoke(condition) ?? throw new NotSupportedException(
                $"INFO {info.Record.FormKey} condition {condition.Function} RunOn {condition.RunOn} is unbound.");
        }, evaluateRunOn: true);

    internal static void RequireFlags(FalloutDialogueInfo info, bool randomSelection = false,
        bool npcConversation = false, bool immediateResults = false, bool radio = false)
    {
        if (info.Responses.Count == 0)
            throw new NotSupportedException($"INFO {info.Record.FormKey} zero-response result/flow behavior is unbound.");
        var supported = randomSelection ? 39 : 5;
        if (immediateResults) supported |= 8;
        if (!SupportsCategory(info.Type, radio) || info.NextSpeaker > 1 || info.NextSpeaker != 0 && !npcConversation ||
            (info.Flags & ~supported) != 0 || info.Flags2 != 0)
            throw new NotSupportedException($"INFO {info.Record.FormKey} needs its conversation/random/flag owner.");
    }

    internal static bool SupportsCategory(byte type, bool radio) => radio
        ? (FalloutDialogueCategory)type == FalloutDialogueCategory.Radio
        : (FalloutDialogueCategory)type is FalloutDialogueCategory.Topic or FalloutDialogueCategory.Conversation;

    internal static bool Eligible(FalloutDialogueInfo info, FalloutFormKey speaker, IReadOnlySet<FalloutFormKey> said,
        Func<FalloutFormKey, float> questStage, Func<FalloutCondition, float>? context,
        Func<FalloutFormKey, bool>? questEligible = null, bool radio = false) =>
        EligibleSpeaker(info, speaker, said, context, radio) &&
        EligibleAfterSpeaker(info, speaker, questStage, context, questEligible);

    private static bool EligibleSpeaker(FalloutDialogueInfo info, FalloutFormKey speaker, IReadOnlySet<FalloutFormKey> said,
        Func<FalloutCondition, float>? context, bool radio) =>
        !((info.Flags & 4) != 0 && said.Contains(info.Record.FormKey)) &&
        (radio || info.Speaker is null || info.Speaker == speaker) && AdmitsSpeaker(info, speaker, context);

    private static bool EligibleAfterSpeaker(FalloutDialogueInfo info, FalloutFormKey speaker,
        Func<FalloutFormKey, float> questStage, Func<FalloutCondition, float>? context,
        Func<FalloutFormKey, bool>? questEligible) =>
        (questEligible is null || questEligible(info.Quest)) && ConditionsPass(info, speaker, questStage, context);

    private static bool AdmitsSpeaker(FalloutDialogueInfo info, FalloutFormKey speaker, Func<FalloutCondition, float>? context)
    {
        var conditions = info.Conditions.Select(bytes => FalloutCondition.Read(info.Record, bytes)).ToArray();
        // Pure actor restrictions can prove a line belongs to another actor
        // before unrelated quest/service queries need evaluation. Never split
        // an OR group or move predicates across random queries.
        if (conditions.Any(condition => condition.Kind == Function.GetRandomPercent)) return true;
        for (var index = 0; index < conditions.Length; index++)
        {
            var condition = conditions[index];
            if (condition.RunOn != 0 || (condition.Flags & 0x1f) != 0 || index != 0 && (conditions[index - 1].Flags & 1) != 0) continue;
            if (condition.Kind == Function.GetIsID)
            {
                if (!FalloutCondition.AllPass([condition], value => value.FormArgument1 == speaker ? 1 : 0)) return false;
            }
            else if (condition.Kind is Function.GetIsRace or Function.GetIsSex or Function.GetInFaction or Function.IsChild or Function.GetIsVoiceType && context is not null)
            {
                // Some scalar callers lack actor traits. In that case the
                // ordinary ordered evaluator retains the unresolved query.
                try { if (!FalloutCondition.AllPass([condition], context)) return false; }
                catch (NotSupportedException) { }
            }
        }
        return true;
    }
    private static bool SubtitleFlag(string value) => FalloutSayToCommand.SubtitleFlag(
        int.Parse(value, System.Globalization.CultureInfo.InvariantCulture));
    [GeneratedRegex(@"^(?<speaker>[A-Za-z0-9_]+)\.sayto\s+(?<target>[A-Za-z0-9_]+)\s+(?<topic>[A-Za-z0-9_]+)(?:\s+(?<subtitles>-?[0-9]+))?$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex SayToPattern();
}
