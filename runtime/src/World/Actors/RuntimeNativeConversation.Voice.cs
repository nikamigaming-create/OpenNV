using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeConversation
{
    private SpatialSpeech? _answerAudio;

    // Keep the exact selected topic until the player finishes saying it.
    // A skipped line or a synthesis failure submits that same choice once.
    private void StartAnswer(FalloutConversationChoice choice)
    {
        if (_answerAudio is not null || _conversation.Phase != "choices") return;
        _hexDialog?.Remember("You", choice.Text);
        var text = choice.Text.Trim();
        while (text.StartsWith('[') && text.IndexOf(']') is > 0 and var end)
            text = text[(end + 1)..].TrimStart();
        if (text.Any(char.IsLetterOrDigit) && RuntimeVoiceStudio.Find(this) is { Failure: null } studio)
        {
            var face = _player.SpeakingBody;
            Vector3? Anchor()
            {
                if (!IsInstanceValid(_player) || !_player.IsInsideTree()) return null;
                if (IsInstanceValid(face) && face!.IsInsideTree() && face.IsVisibleInTree() &&
                    face.HeadTargetPoint is { } head) return head;
                return _player.Camera.GlobalPosition;
            }
            var cast = VoiceCasting.For($"{RuntimeLiveContentSource.Current?.Game}/player", _playerFemale?.Invoke(),
                _player.ToddlerView ? "child" : null);
            if (studio.Speak(this, cast, text, Anchor) is { } audio)
            {
                _answerAudio = audio;
                if (face is { HasSpeechShapes: true })
                    audio.BindFace(shape =>
                    {
                        if (IsInstanceValid(face)) face.AnimateSpeechEnvelope(shape);
                    });
                audio.Completed += () => Guard(() => CompleteAnswer(audio, choice.Topic, false));
                void Skip() => Guard(() => CompleteAnswer(audio, choice.Topic, true));
                _skipAnswer = Skip;
                if (_hexDialog is { } panel)
                {
                    panel.SetMeta("opennv_reply_count", 0);
                    panel.Display("You", choice.Text, ["Continue"], "Speaking", _ => Skip(), Skip);
                }
                else _menu!.ShowReply("You", choice.Text);
                return;
            }
        }
        _conversation.Choose(choice.Topic);
        Present();
    }

    private Action? _skipAnswer;

    private void SkipPlaying()
    {
        if (_skipAnswer is { } skip) skip();
        else _speech.SkipResponse();
    }

    private void CompleteAnswer(SpatialSpeech audio, FalloutFormKey topic, bool skipped)
    {
        if (_answerAudio != audio) return;
        CancelAnswer();
        GD.Print($"OPENNV_TALK_ANSWER topic={topic} skipped={skipped} samples={audio.SamplesFed} " +
            $"animated={audio.ArticulatedFrames} underruns={audio.Underruns} failure={audio.Failure ?? "none"}");
        _conversation.Choose(topic);
        Present();
    }

    private void CancelAnswer()
    {
        _skipAnswer = null;
        var audio = _answerAudio;
        _answerAudio = null;
        if (IsInstanceValid(audio)) audio!.Cancel();
    }
}
