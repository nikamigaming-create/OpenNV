using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    internal void RewardExperience(double amount) => _experience.Reward(amount);

    private Node? _pipBoyNoteOwner;
    private FalloutDialogueVoiceIndex? _pipBoyNoteVoices;

    internal void PlayPipBoyNote(FalloutNote note) => PlayNote(note, false);

    private void PlayNote(FalloutNote note, bool onComputer)
    {
        if (!onComputer && !_scripts.References!.PlayerNotes.Contains(note.Record.FormKey))
            throw new InvalidOperationException("This note has not been collected.");
        var source = RuntimeLiveContentSource.Current!;
        var prepared = new Queue<AudioStreamPlayer>();
        Node? owner = null;
        FalloutDialogueInfo? told = null;
        // Whoever speaks on a recording is not here, so what the recording sets going is the listener's doing.
        void Result(bool begin)
        {
            if (told is not { } info || !info.HasResultScript(begin)) return;
            (_speech?.ExecuteResults ?? throw new NotSupportedException("A recording has nobody to carry out its script."))(info, _pluginStack.RuntimeFormKey(0x14), begin);
            GD.Print($"OPENNV_RECORDING_RESULT note={note.Record.FormKey} info={info.Record.FormKey} begin={begin}");
        }
        try
        {
            if (note.Kind == FalloutNoteKind.Sound && note.Sound is { } sound)
                prepared.Enqueue(NativeOwnedSoundPlayback.CreateMenu(FalloutSoundRecordReader.Read(_pluginStack, sound),
                    _pluginStack, source, _ingestibleSoundRandom));
            else if (note.Kind == FalloutNoteKind.Voice && note.Topic is { } topic && note.Actor is { } actor)
            {
                var speaker = FalloutDialogueSpeaker.Read(_pluginStack, actor);
                var conditions = new FalloutDialogueConditions(_pluginStack, _quests, actor, speaker, EvaluateMessageCondition,
                    world: _scripts.References, randomPercent: () => _ingestibleSoundRandom.NextBounded(100));
                var info = FalloutDialogueTopic.Read(_pluginStack, topic).Select(actor, new HashSet<FalloutFormKey>(),
                    quest => _quests.Stage(quest), conditions.Evaluate, random: _ingestibleSoundRandom.NextBounded)
                    ?? throw new InvalidDataException("The note has no available voice response.");
                told = info;
                _pipBoyNoteVoices ??= source.Voices;
                for (var index = 0; index < info.Responses.Count; index++)
                {
                    if (info.Responses[index].Sound is { } responseSound)
                        prepared.Enqueue(NativeOwnedSoundPlayback.CreateMenu(FalloutSoundRecordReader.Read(_pluginStack, responseSound),
                            _pluginStack, source, _ingestibleSoundRandom));
                    else
                    {
                        var binding = _pipBoyNoteVoices.Resolve(speaker, info, index);
                        prepared.Enqueue(new AudioStreamPlayer
                        {
                            Stream = NativeOwnedMediaLoader.LoadAudio(binding.AudioPath),
                            ProcessMode = ProcessModeEnum.Always
                        });
                    }
                }
            }
            else throw new InvalidDataException("The note has no playable sound or voice payload.");
            if (IsInstanceValid(_pipBoyNoteOwner)) _pipBoyNoteOwner!.QueueFree();
            owner = new Node { Name = "PipBoyNotePlayback", ProcessMode = ProcessModeEnum.Always };
            AddChild(owner);
            _pipBoyNoteOwner = owner;
            // Prepared voices share a single owner; replacing a note releases
            // every response, including ones that have not started yet.
            foreach (var voice in prepared) owner.AddChild(voice);
            void PlayNext()
            {
                if (!IsInstanceValid(owner) || owner.IsQueuedForDeletion()) return;
                if (!prepared.TryDequeue(out var next))
                {
                    owner.QueueFree();
                    if (_pipBoyNoteOwner == owner) _pipBoyNoteOwner = null;
                    try { Result(false); }
                    catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException)
                    {
                        GD.PushError($"OPENNV_RECORDING_RESULT_FAIL note={note.Record.FormKey} reason={error.Message}");
                    }
                    return;
                }
                next.ProcessMode = ProcessModeEnum.Always;
                next.Finished += () =>
                {
                    next.QueueFree();
                    PlayNext();
                };
                next.Play();
            }
            Result(true);
            PlayNext();
        }
        catch
        {
            if (IsInstanceValid(owner)) owner!.QueueFree();
            if (_pipBoyNoteOwner == owner) _pipBoyNoteOwner = null;
            foreach (var voice in prepared) if (voice.GetParent() is null) voice.Free();
            throw;
        }
    }
}
