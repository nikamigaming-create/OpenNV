using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

// The stations that are on the air by themselves: news, records and calls for
// help, one line after another for as long as there is somebody to hear them.
internal partial class RuntimeNativeSpeech
{
    private const double StationLookSeconds = .25, StationIdleSeconds = 5, StationFaultSeconds = 4, StationLongestFaultSeconds = 120;
    private const float RoomReachMeters = 45, RoomFullMeters = 4, RoomDb = -4, PipBoyDb = -5;
    private readonly Dictionary<FalloutFormKey, double> _offAirUntil = [];
    private readonly Dictionary<FalloutFormKey, int> _stationFaults = [];
    private double _airTime, _nextStationLook;
    private IDisposable? _receiver;
    /// <summary>Whether the player is where a station can be received.</summary>
    internal Func<FalloutFormKey, bool>? StationInRange { get; set; }

    // The station goes on by its own clock. Being tuned to it only lets it through.
    private sealed class Tuning : IDisposable { public void Dispose() { } }

    /// <summary>What the stations are saying and how loud it comes through, for tools.</summary>
    internal string OnTheAir => string.Join("; ", _channels.Values.Where(voice => voice.Radio is not null && voice.Info is not null).Select(voice =>
        $"{voice.Reference} info={voice.Info!.Record.FormKey} at={voice.Player.GetPlaybackPosition():f1}s of={voice.Player.Stream?.GetLength():f0} playing={voice.Player.Playing} pipboy={voice.Player.VolumeDb:f0}dB room=" +
        (IsInstanceValid(voice.Room) ? $"{voice.Room!.VolumeDb:f0}dB {(ListenerPosition?.Invoke() is { } ear ? ear.DistanceTo(voice.Room.GlobalPosition) : -1):f1}m" : "none"))) +
        " waiting: " + string.Join("; ", _stack.ReadRadioStationIndex().Stations.Values.Where(station => Broadcasting(station) && !IsTalking(station.Reference)).Select(station =>
        {
            var radios = FalloutRadioReceivers.TryRead(_stack)?.GetValueOrDefault(station.Base) ?? [];
            return $"{station.Reference} range={StationInRange?.Invoke(station.Reference)} radios={radios.Count} here={radios.Count(radio => _presentation?.Invoke(radio) is not null)} on={radios.Count(radio => _references!.Get(radio).DoorOpen)} heard={PhysicalRadioListeners(station).Count} sends={Sends(station)} rests={_offAirUntil.GetValueOrDefault(station.Reference) - _airTime:f0}s";
        }));

    private void AdvanceBroadcasts(double delta)
    {
        _airTime += delta;
        if (_airTime < _nextStationLook || _references is null || _quests is null) return;
        _nextStationLook = _airTime + StationLookSeconds;
        foreach (var station in _stack.ReadRadioStationIndex().Stations.Values)
        {
            if (_channels.TryGetValue(station.Reference, out var voice) && voice.Info is not null)
            {
                if (voice.Radio is { Broadcast: true } radio && !Broadcasting(station)) LeaveAir(voice, radio, 0);
                continue;
            }
            if (_offAirUntil.TryGetValue(station.Reference, out var until) && _airTime < until || !OnAir(station)) continue;
            try
            {
                var conversation = Conversation(station.Reference);
                conversation.Abandon();
                conversation.Start(station.Reference);
                if (conversation.Info is not { } info)
                {
                    _offAirUntil[station.Reference] = _airTime + StationIdleSeconds;
                    continue;
                }
                StartCore(new(station.Reference.ToString(), "", conversation.Topic!.Value.ToString()), _stack.GetEffective(station.Reference),
                    conversation.Topic.Value, null, selectedInfo: info, radio: conversation);
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException or InvalidOperationException or KeyNotFoundException)
            {
                Refuse(error);
                if (_channels.TryGetValue(station.Reference, out var begun)) LeaveAir(begun, _radioConversations[station.Reference], 0);
                Falter(station.Reference);
            }
        }
    }

    // Something may only not be ready yet, as on the way through a door: soon again at first, then ever more rarely.
    private void Falter(FalloutFormKey station)
    {
        var times = _stationFaults[station] = _stationFaults.GetValueOrDefault(station) + 1;
        _offAirUntil[station] = _airTime + Math.Min(StationLongestFaultSeconds, StationFaultSeconds * Math.Pow(2, times - 1));
    }

    private bool Broadcasting(FalloutRadioStation station) => _references!.IsEnabled(station.Reference) && _references.GetBroadcastState(station.Reference);

    private bool OnAir(FalloutRadioStation station) => Broadcasting(station) && StationInRange?.Invoke(station.Reference) != false &&
        (_references!.PipBoyRadio.CurrentStation == station.Reference || PhysicalRadioListeners(station).Count != 0 && Sends(station));

    // Some stations have a second mast for another part of the story. A radio in
    // the room plays one of them, never both.
    private bool Sends(FalloutRadioStation station) => _stack.ReadRadioStationIndex().Stations.Values
        .Where(other => other.Base == station.Base && Broadcasting(other) && StationInRange?.Invoke(other.Reference) != false)
        .OrderBy(other => _stack.RuntimeFormId(other.Reference)).FirstOrDefault()?.Reference == station.Reference;

    private void LeaveAir(Voice voice, FalloutRadioConversation radio, double seconds)
    {
        Release(voice);
        voice.Topic = null;
        voice.Radio = null;
        radio.Abandon();
        _offAirUntil[voice.Reference] = _airTime + seconds;
    }

    private void PlayBroadcast(Voice voice, FalloutDialogueInfo info, FalloutDialogueResponse response)
    {
        string? path;
        if (response.Sound is { } record) path = FalloutSoundRecordReader.Read(_stack, record).LogicalPath;
        else
        {
            _voiceIndex ??= (RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned source is absent.")).Voices;
            path = _voiceIndex.ResolveOrUnrecorded(voice.Identity ?? throw new InvalidOperationException("Source voice type was lost."), info, voice.ResponseIndex)?.AudioPath;
        }
        voice.UtteranceActive = true;
        if (path is null)
        {
            voice.Unrecorded = new(response.Text, FalloutGameSettingFloats.Read(_stack, "fAIDefaultSpeechMult"));
            return;
        }
        var stream = NativeOwnedMediaLoader.LoadAudio(path);
        if (!IsInstanceValid(voice.Room))
        {
            voice.Room = new AudioStreamPlayer3D { Name = "RadioInTheRoom", ProcessMode = ProcessModeEnum.Always, UnitSize = RoomFullMeters, MaxDistance = RoomReachMeters };
            AddChild(voice.Room);
        }
        // Both start together and one of them is silent, so that turning a radio
        // on, or walking up to one, comes in at the same bar.
        voice.Player.ProcessMode = ProcessModeEnum.Always;
        voice.Player.Stream = voice.Room!.Stream = stream;
        UpdateRadioListener(voice);
        voice.Player.Play();
        voice.Room.Play();
        _stationFaults.Remove(voice.Reference);
        GD.Print($"OPENNV_BROADCAST_LINE station={voice.Reference} info={info.Record.FormKey} response={response.Number} audio={path} seconds={stream.GetLength():0.0}");
    }

    private void PlaceRadio(Voice voice, bool tuned, IReadOnlyList<FalloutFormKey> radios)
    {
        var inRange = StationInRange?.Invoke(voice.Reference) != false;
        voice.Player.VolumeDb = tuned && inRange ? PipBoyDb : -80;
        if (!IsInstanceValid(voice.Room)) return;
        var ear = ListenerPosition?.Invoke();
        Vector3? nearest = null;
        foreach (var radio in radios)
            if (_presentation?.Invoke(radio) is { } node && (nearest is not { } best || ear is { } at && at.DistanceSquaredTo(node.GlobalPosition) < at.DistanceSquaredTo(best)))
                nearest = node.GlobalPosition;
        voice.Room!.VolumeDb = nearest is not null && inRange && (!voice.Radio!.Broadcast || Sends(voice.Radio.Station!)) ? RoomDb : -80;
        if (nearest is { } place) voice.Room.GlobalPosition = place;
    }
}
