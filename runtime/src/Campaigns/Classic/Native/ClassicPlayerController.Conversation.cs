using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerController
{
    private ClassicConversationScreen? _talk;
    private int _reply;
    private bool _answering;

    private void Talk(int serial)
    {
        Player.Actors.Talk(serial);
        var hasMessages = PublishMessages();
        if (Player.Doors.Conversation is null)
        {
            if (!hasMessages) Hud.Message("No response.");
            return;
        }
        OpenConversation();
    }

    /// <summary>Shows whatever conversation the last event opened, whoever or whatever started it.</summary>
    private void OpenConversation()
    {
        if (_talk is not null || Player.Doors.Conversation is not { } opened) return;
        var serial = opened.Start.ObjectHandle - 1;
        var layer = new CanvasLayer { Name = "DialogueLayer", Layer = 9 };
        AddChild(layer);
        _talk = new ClassicConversationScreen();
        layer.AddChild(_talk);
        _talk.TreeExiting += layer.QueueFree;
        var speaker = SpeakerBody(serial);
        _talk.Animate = delta =>
        {
            if (!IsInstanceValid(speaker)) return;
            var eye = _world.Camera.FirstPerson ? _world.Camera.GlobalPosition :
                _body?.FacePosition ?? _position.GlobalPosition + Vector3.Up * 1.56f;
            speaker!.AttendTo(eye, delta);
            _body?.AttendTo(speaker.FacePosition, delta);
        };
        _talk.Configure(_art);
        Hud.Hide();
        _reply = 0;
        ShowTurn();
    }

    // Some characters open the conversation themselves, and some objects do when used.
    private void SpeakFirst()
    {
        if (_talk is not null || Player.Moving || Player.Combat.Active != false) return;
        if (Player.Doors.Conversation is null && Player.TakeTalk() is { } caller)
        {
            try { if (Player.Actors.Contains(caller)) Player.Actors.Talk(caller, called: true); else Player.Animations.UseOn(caller, 11); }
            catch (Exception e) when (e is InvalidOperationException or InvalidDataException or NotSupportedException or IOException or OverflowException)
            { _world.ReportPresentationFailure($"Conversation {caller}: {e.Message}"); }
        }
        OpenConversation();
    }

    private void ShowTurn()
    {
        var turn = Player.Doors.Conversation;
        if (Player.TakeBarter()) OpenTrade();
        if (turn is null)
        {
            _talk!.Finish();
            _talk = null;
            Hud.Show();
            PublishMessages();
            return;
        }
        var voice = turn.Start.ObjectHandle;
        var speaker = voice == int.MaxValue ? Player.Choice.Character.Name : Player.Inventory.HostName(voice - 1);
        var reply = turn.Replies[_reply];
        var last = _reply == turn.Replies.Length - 1;
        string[] options = last && turn.Options.Length > 0
            ? [.. turn.Options.Select(o => o.Line.Text), .. Player.Trades ? new[] { "[Trade]" } : []] : ["Continue"];
        var note = reply.Line.VoiceCue is not null ? "Original recording" :
            Presentation.Speech.RuntimeVoiceStudio.Find(this) is not null ? "Local voice" : "Dialogue";
        _talk!.Display(speaker, reply.Line.Text, options, note, SelectResponse, Play);
        Play();
        GD.Print($"OPENNV_DIALOGUE_TURN map={Player.MapPath} serial={turn.Serial} replies={turn.Replies.Length} " +
            $"options={turn.Options.Length} recorded={reply.Line.VoiceCue is not null} input=player");
        void Play() => Speak(voice, reply.Line, $"{reply.List}/{reply.Id}");
    }

    private void SelectResponse(int index)
    {
        if (_talk is null || Player.Doors.Conversation is not { } turn) return;
        if (_answering)
        {
            InterruptSpeaker(int.MaxValue);
            FinishResponse(turn, _pendingAnswer);
            return;
        }
        InterruptSpeaker(turn.Start.ObjectHandle);
        if (_reply + 1 < turn.Replies.Length)
        {
            _reply++;
            ShowTurn();
            return;
        }
        if (turn.Options.Length == 0) { FinishResponse(turn, null); return; }
        if (index == turn.Options.Length && Player.Trades) { OpenTrade(); return; }
        if ((uint)index >= turn.Options.Length) return;
        var option = turn.Options[index];
        _talk.Remember(Player.Choice.Character.Name, option.Line.Text);
        _pendingAnswer = index;
        Speak(int.MaxValue, option.Line, $"{option.Source.MessageList}/{option.Source.MessageId}");
        if (!_speaking.TryGetValue(int.MaxValue, out var output))
        {
            FinishResponse(turn, index);
            return;
        }
        _answering = true;
        _talk.Display(Player.Choice.Character.Name, option.Line.Text, ["Skip voice"],
            option.Line.VoiceCue is null ? "Local voice" : "Original recording", SelectResponse, null);
        output.Completed += () => FinishResponse(turn, index);
    }

    private int _pendingAnswer;
    private void FinishResponse(ClassicConversation turn, int? index)
    {
        _answering = false;
        if (_talk is null || !ReferenceEquals(turn, Player.Doors.Conversation)) return;
        try
        {
            Player.Actors.Respond(turn, index);
            _reply = 0;
            GD.Print($"OPENNV_DIALOGUE_RESPONSE actor={turn.Serial} option={index} ended={Player.Doors.Conversation is null}");
            ShowTurn();
        }
        catch (Exception e) when (e is InvalidOperationException or InvalidDataException or NotSupportedException or
            IOException or OverflowException)
        {
            GD.PushWarning($"OPENNV_CLASSIC_RESPONSE_UNBOUND actor={turn.Serial} option={index} {e.Message}");
            if (ReferenceEquals(Player.Doors.Conversation, turn))
            {
                ShowTurn();
                InterruptSpeaker(turn.Start.ObjectHandle);
                _talk.Report(e.Message);
            }
            else throw;
        }
    }
}
