using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeSpeech
{
    private readonly Dictionary<FalloutFormKey, FalloutRadioConversation> _radioConversations = [];

    internal void StartRadioConversation(FalloutFormKey station, FalloutFormKey? topic)
    {
        if (Error is not null) throw new InvalidOperationException(Error);
        try
        {
            var conversation = Conversation(station);
            // Whatever the station was saying gives way to what it is told to say.
            if (_channels.TryGetValue(station, out var busy) && busy.Info is not null) Release(busy);
            conversation.Abandon();
            conversation.Start(station, topic);
            if (conversation.Info is { } info)
                StartCore(new(station.ToString(), "", conversation.Topic!.Value.ToString()), _stack.GetEffective(station),
                    conversation.Topic.Value, null, selectedInfo: info, radio: conversation);
            GD.Print($"OPENNV_NATIVE_RADIO_REQUEST station={station} topic={conversation.Topic} active={conversation.Active} continuous={conversation.Broadcast} owner=source-radio-conversation");
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException or InvalidOperationException)
        {
            Fail(error);
            throw;
        }
    }

    private FalloutRadioConversation Conversation(FalloutFormKey station)
    {
        if (!_radioConversations.TryGetValue(station, out var conversation))
            _radioConversations.Add(station, conversation = new(_stack,
                _references ?? throw new InvalidOperationException("Radio has no reference world."),
                _quests ?? throw new InvalidOperationException("Radio has no quest state."), EvaluateRadioCondition,
                _questStage, _said, _dialogueRandom));
        return conversation;
    }

    /// <summary>How this somebody's own state answers each condition of a line, one sign for each: 1 holds, 0 does not, ? unanswered.</summary>
    internal string Judge(FalloutDialogueInfo info, FalloutFormKey speaker) => string.Concat(info.Asked.Select(condition =>
    {
        try
        {
            return FalloutCondition.AllPass([condition with { Flags = (byte)(condition.Flags & ~1) }], asked => EvaluateRadioCondition(DialogueSubject(speaker), asked), true) ? '1' : '0';
        }
        catch (Exception) { return '?'; }
    }));

    /// <summary>What one function answers about somebody. Any record of the game's own file stands for whoever would ask.</summary>
    internal float Worth(FalloutCondition asked, FalloutFormKey speaker) => EvaluateRadioCondition(DialogueSubject(speaker), asked);

    private float EvaluateRadioCondition(FalloutFormKey station, FalloutCondition condition) => new FalloutDialogueConditions(
        _stack, _quests!, station, SpeakerIdentity(station), _conditionContext, actorValue: _actorValue,
        playerFemale: _playerFemale, actorRace: _actorRace, currentPackage: _currentPackage, vampireQuery: _vampireQuery,
        itemCount: _itemCount, referenceDistance: _referenceDistance, referenceInZone: _referenceInZone,
        sitting: _sitting, deadCount: _deadCount, isDead: _isDead,
        sleeping: reference => (_references ?? throw new NotSupportedException("Radio has no shared sleeping owner.")).GetSleeping(reference),
        world: _references, randomPercent: _dialogueRandom is null ? null : () => _dialogueRandom(100)).Evaluate(condition);

    private void BindRadioSpeaker(Voice voice, FalloutPluginRecord station, Node3D? presentation, FalloutRadioConversation radio)
    {
        EndListenerAnimation(voice);
        voice.Speaker = null;
        voice.Creature = null;
        voice.Presentation = presentation;
        voice.TalkingActivator = true;
        voice.DialogueSubject = station.FormKey;
        voice.Identity = radio.VoiceIdentity();
        voice.Radio = radio;
        UpdateRadioListener(voice);
    }

    private IReadOnlyList<FalloutFormKey> PhysicalRadioListeners(FalloutRadioStation station)
    {
        var carriers = _references!.RadioCarriers.Where(actor => actor.NpcRadioStation == station.Reference).Select(actor => actor.Reference);
        var switchedOn = (FalloutRadioReceivers.TryRead(_stack)?.GetValueOrDefault(station.Base) ?? []).Where(reference => _references!.Get(reference).DoorOpen);
        return switchedOn.Concat(carriers).Where(reference =>
            _presentation?.Invoke(reference) is { } node && node.IsInsideTree() && _references!.IsEnabled(reference)).ToArray();
    }

    private void UpdateRadioListener(Voice voice)
    {
        var station = voice.Radio!.Station!;
        var nearby = PhysicalRadioListeners(station);
        bool tuned = _references!.PipBoyRadio.CurrentStation == station.Reference;
        var audible = nearby.Count != 0 || tuned;
        if (voice.RadioAudible != audible)
        {
            voice.RadioAudible = audible;
            voice.Pcm?.SetAudible(audible);
            GD.Print($"OPENNV_RADIO_RECEIVERS station={station.Reference} tuned={tuned} physical={string.Join(',', nearby)} audible={audible}");
        }
        // The transmitter clock continues without a receiver. Actual resident
        // ACTI radios, actor receivers and the player receiver determine whether it is audible.
        // Spatial attenuation and receiver toggle state remain explicit lanes.
        if (voice.Radio!.Transient)
        {
            PlaceRadio(voice, tuned, nearby);
            return;
        }
        voice.Player.VolumeDb = audible ? 0 : -80;
        _unbound.Add("scripted-radio-physical-attenuation");
    }

    private object RadioState => _radioConversations.Select(pair => new
    {
        station = pair.Key.ToString(),
        topic = pair.Value.Topic?.ToString(),
        info = pair.Value.Info?.Record.FormKey.ToString(),
        pair.Value.Active,
        pair.Value.CompletedLines,
        physicalListeners = pair.Value.Station is { } source ?
            PhysicalRadioListeners(source).Select(form => form.ToString()).ToArray() : [],
        pair.Value.Broadcast,
        activeSave = _channels.TryGetValue(pair.Key, out var voice) && CanCaptureRadioVoice(voice) ? "source-pcm-response" : "unbound"
    }).ToArray();
}
