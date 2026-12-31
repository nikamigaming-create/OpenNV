using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerController
{
    private ClassicConversationScreen? _talk;
    private int _reply;
    private IClassicSpeaker? _speaker;
    /// <summary>What can be answered now, and what each answer does.</summary>
    private (string Text, Action Choose)[] _choices = [];
    /// <summary>What happens once the player has said their words.</summary>
    private Action? _said;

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
        var speaker = _speaker = SpeakerBody(serial);
        var closeup = !_trackedView && !_world.Camera.FirstPerson && speaker is not null;
        var scriptHead = closeup && opened.Start.Head > 0 ? ClassicPortraitSet.Head(_art.Read, opened.Start.Head) : null;
        var path = closeup ? ClassicPortraitSet.Find(_art.Read, opened.Start.Head, opened.Start.Background) : null;
        var portrait = !closeup ? null
            : ClassicTalkingHead.Of(speaker, _body?.FacePosition ?? _position.GlobalPosition, GetViewport().GetCamera3D(), scriptHead, Path.GetFileNameWithoutExtension(path));
        if (portrait is not null)
        {
            try
            {
                if (path is not null)
                    portrait.UseSet(path, _art);
                if (scriptHead is not null && portrait.Framing.Pose is not null)
                    portrait.Track(new(_art.Read, _headFiles.Value, scriptHead));
                portrait.SelectPortrait(ClassicPortraitPreference.Read());
                _talk.Show(portrait, _art.Frame("art/intrface/alltlk.frm").Texture);
            }
            catch
            {
                if (portrait.GetParent() is null) portrait.Free();
                throw;
            }
        }
        _talk.Animate = delta =>
        {
            if (!IsInstanceValid(speaker as Node)) return;
            var eye = portrait is not null ? portrait.Eye : _world.Camera.FirstPerson ? _world.Camera.GlobalPosition :
                _body?.FacePosition ?? _position.GlobalPosition + Vector3.Up * 1.56f;
            portrait?.AdvancePerformance(delta);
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
            try
            {
                if (Player.Actors.Contains(caller)) Player.Actors.Talk(caller, called: true); else Player.Animations.UseOn(caller, 11);
            }
            catch (Exception e) when (e is InvalidOperationException or InvalidDataException or NotSupportedException or IOException or OverflowException)
            { _world.ReportPresentationFailure($"Conversation {caller}: {e.Message}"); }
        }
        OpenConversation();
    }

    private string SpeakerName(ClassicConversation turn) =>
        turn.Start.ObjectHandle == int.MaxValue ? Player.Choice.Character.Name : Player.Inventory.HostName(turn.Start.ObjectHandle - 1);

    private void ShowTurn(bool speak = true)
    {
        var turn = Player.Doors.Conversation;
        if (Player.TakeBarter()) OpenTrade();
        if (turn is null)
        {
            _talk!.Finish();
            _talk = null;
            if (IsInstanceValid(_speaker as Node)) _speaker!.TurnAway();
            _speaker = null;
            _body?.TurnAway();
            Hud.Show();
            PublishMessages();
            return;
        }
        if (IsInstanceValid(_speaker as Node)) _speaker!.Feel(turn.Mood);
        var reply = turn.Replies[_reply];
        Player.Meet(SpeakerName(turn));
        Player.Meet(reply.Line.Text);
        _choices = Choices(turn, reply, Play);
        foreach (var choice in _choices) Player.Meet(choice.Text);
        var note = reply.Line.VoiceCue is not null ? "Original recording" :
            Presentation.Speech.RuntimeVoiceStudio.Find(this) is not null ? "Local voice" : "Dialogue";
        _talk!.Ask = null;
        _talk.Used = new HashSet<int>();
        _talk.Display(SpeakerName(turn), reply.Line.Text, _choices.Select(choice => choice.Text).ToArray(), note, SelectResponse, Play);
        if (speak) Play();
        GD.Print($"OPENNV_DIALOGUE_TURN map={Player.MapPath} serial={turn.Serial} replies={turn.Replies.Length} " +
            $"options={turn.Options.Length} recorded={reply.Line.VoiceCue is not null} mood={turn.Mood} speaks={_speaker?.SpeaksWith ?? "nothing"} input=player");
        void Play() => Speak(turn.Start.ObjectHandle, reply.Line, $"{reply.List}/{reply.Id}");
    }

    private (string, Action)[] Choices(ClassicConversation turn, ClassicSpokenReply reply, Action again)
    {
        if (_reply + 1 < turn.Replies.Length) return [("Continue", () =>
        {
            _reply++;
            ShowTurn();
        })];
        List<(string, Action)> choices = [.. turn.Options.Select<ClassicResponse, (string, Action)>((option, index) => (option.Line.Text, () => Respond(turn, index)))];
        if (choices.Count == 0) choices.Add(("Continue", () => FinishResponse(turn, null)));
        else if (Player.Trades) choices.Add(("[Trade]", OpenTrade));
        if (turn.Topics(Player.Choice.Campaign, Player.Doors.Messages) is { } about)
            choices.Add(("[Tell me about...]", () => Asking(turn, about.List, about.Topics, reply.Line.Text, again)));
        return [.. choices];
    }

    private void SelectResponse(int index)
    {
        if (_talk is null || Player.Doors.Conversation is not { } turn) return;
        if (_said is not null)
        {
            InterruptSpeaker(int.MaxValue);
            Said();
            return;
        }
        if ((uint)index >= _choices.Length) return;
        InterruptSpeaker(turn.Start.ObjectHandle);
        _choices[index].Choose();
    }

    private void Respond(ClassicConversation turn, int index)
    {
        var option = turn.Options[index];
        SayAsPlayer(option.Line, $"{option.Source.MessageList}/{option.Source.MessageId}", () => FinishResponse(turn, index));
    }

    /// <summary>Lets the player say something, and goes on when they are done or cut short.</summary>
    private void SayAsPlayer(ClassicMessageLine line, string source, Action then)
    {
        _talk!.Remember(Player.Choice.Character.Name, line.Text);
        Speak(int.MaxValue, line, source);
        if (!_speaking.TryGetValue(int.MaxValue, out var output))
        {
            then();
            return;
        }
        _said = then;
        _talk.Ask = null;
        _talk.Used = new HashSet<int>();
        _talk.Display(Player.Choice.Character.Name, line.Text, ["Skip voice"], "Local voice", SelectResponse, null);
        output.Completed += Said;
    }

    private void Said()
    {
        var then = _said;
        _said = null;
        if (_talk is not null) then?.Invoke();
    }

    private void FinishResponse(ClassicConversation turn, int? index)
    {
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
