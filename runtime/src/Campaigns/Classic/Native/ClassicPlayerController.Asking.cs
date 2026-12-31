namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>"Tell me about": the player asks whom they talk with about anything they have heard of, from a list or in their own words.</summary>
internal sealed partial class ClassicPlayerController
{
    private readonly HashSet<ClassicMessageLine> _toldAbout = [];
    private int _unanswered;

    /// <summary>Offers what can be asked, under the words that were said last.</summary>
    private void Asking(ClassicConversation turn, int list, ClassicTopics topics, string said, Action? again)
    {
        // What was not asked yet comes first.
        var known = topics.Within(Player.WordsMet()).Select(topic => (topic.Name, topic.Answer, Told: _toldAbout.Contains(Player.Doors.Messages.Line(list, topic.Answer))))
            .OrderBy(topic => topic.Told).ToArray();
        _choices = [.. known.Select<(string Name, int Answer, bool Told), (string, Action)>(topic => (topic.Name, () => Ask(topic.Name, [topic.Answer]))),
            ("Never mind", () => ShowTurn(speak: false))];
        _talk!.Used = Enumerable.Range(0, known.Length).Where(index => known[index].Told).ToHashSet();
        _talk.Display(SpeakerName(turn), said, _choices.Select(choice => choice.Text).ToArray(), "", SelectResponse, again);
        _talk.Ask = question => Ask(question, topics.Answers(question, SpeakerName(turn)));

        void Ask(string about, IReadOnlyList<int> answers)
        {
            InterruptSpeaker(turn.Start.ObjectHandle);
            SayAsPlayer(new($"Tell me about {about}.", null), "ask", () =>
            {
                if (answers.Count == 0)
                {
                    Asking(turn, list, topics, $"{SpeakerName(turn)} has nothing to say about that.", null);
                    return;
                }
                var id = answers[_unanswered % answers.Count];
                if (answers.Count > 1) _unanswered++;
                var line = Player.Doors.Messages.Line(list, id);
                Player.Meet(line.Text);
                _toldAbout.Add(line);
                Asking(turn, list, topics, line.Text, Say);
                Say();
                Godot.GD.Print($"OPENNV_DIALOGUE_TOPIC actor={turn.Serial} line={list}/{id} recorded={line.VoiceCue is not null}");
                void Say() => Speak(turn.Start.ObjectHandle, line, $"{list}/{id}");
            });
        }
    }
}
