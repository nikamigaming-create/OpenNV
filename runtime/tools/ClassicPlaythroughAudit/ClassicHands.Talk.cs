using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

internal sealed partial class ClassicHands
{
    private const int MostTurns = 120;
    // Every turn of every conversation so far, with the turn each of its answers led to last. No turn means the end.
    private readonly Dictionary<string, Dictionary<string, string?>> _talks = [];
    private (string Turn, string Answer)? _given;

    /// <summary>How many different answers were given so far.</summary>
    internal int AnswersGiven => _talks.Values.Sum(turn => turn.Count(row => row.Value != Untried));
    /// <summary>How many answers were on offer and never given.</summary>
    internal int AnswersLeft => _talks.Values.Sum(turn => turn.Count(row => row.Value == Untried));
    private const string Untried = "untried", Over = "over";

    /// <summary>Forgets what was said to one person before somebody else is spoken to.</summary>
    internal void BeginTalks()
    {
        _talks.Clear();
        _given = null;
    }

    /// <summary>Gives an answer nobody gave yet, or the one that leads to such an answer in the fewest turns.</summary>
    internal int Explore(ClassicConversation turn)
    {
        var here = string.Join('/', turn.Replies.Select(row => $"{row.List}.{row.Id}"));
        string Name(int index) => $"{turn.Options[index].Source.MessageList}.{turn.Options[index].Source.MessageId}";
        if (!_talks.TryGetValue(here, out var known)) _talks[here] = known = [];
        for (var index = 0; index < turn.Options.Length; index++) known.TryAdd(Name(index), Untried);
        LeadsTo(here);
        var answer = Enumerable.Range(0, turn.Options.Length).MinBy(index => known[Name(index)] == Untried ? 0 : 1 + Away(known[Name(index)]!));
        _given = (here, Name(answer));
        return answer;
    }

    private void LeadsTo(string turn)
    {
        if (_given is { } before) _talks[before.Turn][before.Answer] = turn;
        _given = null;
    }

    // How many turns lie between a turn and the nearest answer nobody gave.
    private int Away(string turn)
    {
        const int never = 1000;
        var seen = new HashSet<string> { turn };
        var edge = new Queue<(string Turn, int Steps)>([(turn, 0)]);
        while (edge.TryDequeue(out var at))
        {
            if (!_talks.TryGetValue(at.Turn, out var answers)) continue;
            if (answers.ContainsValue(Untried)) return at.Steps;
            foreach (var next in answers.Values) if (seen.Add(next!)) edge.Enqueue((next!, at.Steps + 1));
        }
        return never;
    }

    /// <summary>Goes up to somebody, speaks to them and answers until they are done. Tells whether they spoke, over their
    /// head or in a conversation. Somebody else can speak up on the way and even take the player elsewhere.</summary>
    internal async Task<bool> Converse(int serial)
    {
        _given = null;
        var (map, floor) = (Player.MapPath, Player.Elevation);
        _met.Remove(serial);
        await Beside(serial);
        var turns = 0;
        var overhead = false;
        while (!_met.Contains(serial) && !overhead && Together())
        {
            if (turns++ == MostTurns) throw new InvalidOperationException($"{serial} on {Player.MapPath} was never spoken to.");
            var heard = _heard;
            if (!await ClickThing(serial)) throw Unclickable(serial);
            await Frames(4);
            if (Player.Doors.Conversation is null && !Player.Moving)
            {
                overhead = browser.PlayerController!.Hud.Over(serial + 1) is not null;
                // Somebody else may have spoken up in between.
                if (!overhead && heard == _heard) break;
            }
            await Hear();
        }
        LeadsTo(Over);
        await Frames(30);
        return _met.Contains(serial) || overhead;

        bool Together() => browser.PlayerController is not null && !Player.Dead && Player.Combat.Active != true && Player.MapPath == map && Player.Elevation == floor && Near(serial);

        async Task Hear()
        {
            for (; browser.PlayerController is not null && Player.Doors.Conversation is not null; turns++)
            {
                if (turns == MostTurns) throw new InvalidOperationException($"{serial} on {Player.MapPath} never stopped talking.");
                if (Shown<ClassicTradeScreen>() is null) await Answer();
                else
                {
                    Press(Key.Escape);
                    await Frames(4);
                }
            }
        }
    }

    /// <summary>Leaves the game through its menu and goes on from a game saved elsewhere.</summary>
    internal async Task GoOnFrom(string saved, string slot)
    {
        if (browser.PlayerController is not null)
        {
            // Nobody can leave in the middle of somebody else's turn.
            await Until(() => Player.Dead || Player.Combat.Active != true || MyTurn, "The turn never came back.", FramesPerRound);
            if (Player.Dead) await Until(() => Shown<ClassicEndingScreen>() is not null, "The death was not told.");
            for (var frame = 0; Shown<ClassicEndingScreen>() is not null; frame++)
            {
                if (frame == 60) throw new InvalidOperationException("The end could not be left.");
                Press(Key.Escape);
                await Frames(10);
            }
            if (!Player.Dead) Press(Key.Escape);
            await ClickButton("ClassicReturnToBrowser");
        }
        File.Copy(saved, slot, true);
        await ClickButton("ClassicContinue");
        await Until(() => browser.PlayerController is not null, "The prepared game did not open.");
        await Frames(10);
    }
}
