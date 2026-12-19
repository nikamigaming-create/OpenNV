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

    private void ShowTurn()
    {
        var turn = Player.Doors.Conversation;
        if (turn is null)
        {
            _talk!.Finish();
            _talk = null;
            Hud.Show();
            PublishMessages();
            return;
        }
        var speaker = Player.Inventory.HostName(turn.Serial);
        var reply = turn.Replies[_reply];
        var last = _reply == turn.Replies.Length - 1;
        var options = last && turn.Options.Length > 0
            ? turn.Options.Select(o => o.Line.Text).ToArray() : ["Continue"];
        var note = reply.Line.VoiceCue is not null ? "Original recording" :
            Presentation.Speech.RuntimeVoiceStudio.Find(this) is not null ? "Local voice" : "Dialogue";
        _talk!.Display(speaker, reply.Line.Text, options, note, SelectResponse, Play);
        Play();
        GD.Print($"OPENNV_DIALOGUE_TURN map={Player.MapPath} serial={turn.Serial} replies={turn.Replies.Length} " +
            $"options={turn.Options.Length} recorded={reply.Line.VoiceCue is not null} input=player");
        void Play() => Speak(turn.Serial + 1, reply.Line, $"{reply.List}/{reply.Id}");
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
        InterruptSpeaker(turn.Serial + 1);
        if (_reply + 1 < turn.Replies.Length)
        {
            _reply++;
            ShowTurn();
            return;
        }
        if (turn.Options.Length == 0) { FinishResponse(turn, null); return; }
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
                InterruptSpeaker(turn.Serial + 1);
                _talk.Report(e.Message);
            }
            else throw;
        }
    }
}
