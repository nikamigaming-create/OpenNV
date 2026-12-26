using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Everything that lies over the world: the squad bar, and one window at a time.</summary>
internal sealed partial class TacticsWindows : CanvasLayer
{
    // The first leads on, the second ends the whole campaign.
    private const string Won = "World Map", WonAll = "Win Screen";

    private readonly TacticsSetup _setup;
    private readonly TacticsSoundstage _sounds;
    private readonly TacticsArt _art;
    private readonly TacticsBar _bar;
    private readonly TacticsJourney _journey;
    // Whom one of the squad has spoken to, for the window that comes after the talk.
    private (TacticsSoldier Member, TacticsSoldier Host)? _met;
    private TacticsPlay _play = null!;
    private Control? _window;
    private bool _filmRuns, _toldEnd;

    /// <summary>A button was pressed. What it asks for is given by the name the game has for it.</summary>
    internal event Action<string>? Asked;

    internal bool IsOpen => _window is not null || _filmRuns;

    internal TacticsWindows(TacticsSetup setup, TacticsSoundstage sounds, TacticsJourney journey)
    {
        (_setup, _sounds, _journey, Layer) = (setup, sounds, journey, 10);
        _art = new(setup.Content.Install);
        _bar = new(_art, Ask);
        AddChild(_bar);
    }

    internal void Take(TacticsPlay play)
    {
        (_play, _toldEnd, _met) = (play, false, null);
        Close();
    }

    internal void Say(string text) => _bar.Say(text);

    internal void Point(string text, Vector2 at) => _bar.Point(text, at);

    private void Ask(string function) => Asked?.Invoke(function);

    internal void Advance(double delta)
    {
        _bar.Advance(_play, _setup.NameOf, _setup.TextOf, delta);
        if (IsOpen) return;
        if (_play.Story.Windows.TryPeek(out var window)) Show(window);
        else if (_play.Story.End is { } end && !_toldEnd) ShowEnd(end);
        else if (_met is { } met) Open(met.Member, met.Host);
    }

    /// <summary>Somebody who trades or keeps the recruits has been spoken to. What they have is shown once they have said their piece.</summary>
    internal void Meet(TacticsSoldier member, TacticsSoldier host) => _met = (member, host);

    private void Open(TacticsSoldier member, TacticsSoldier host)
    {
        _met = null;
        if (host.Sheet.Duty == TacticsDuty.Recruiter) Open(new TacticsRoster(_play, _journey, _setup.NameOf, Close));
        else Open(new TacticsShop(_journey.Trade(_play, member, host), member, _setup.NameOf, Close));
    }

    /// <summary>What the squad is told before the mission begins, if anything.</summary>
    internal void Brief()
    {
        if (_setup.Voices.Briefing is not { } briefing) return;
        Open(new TacticsPage("Briefing", briefing.Text ?? briefing.Key, null, ("Begin", Close)));
        _sounds.Say(briefing.Key);
    }

    private void Show(TacticsWindow window)
    {
        if (window.Kind == TacticsWindowKind.Film)
        {
            ShowFilms(new(window.Texts), _play.CloseWindow);
            return;
        }
        var speaker = window.Speaker is { } slot ? _play.Soldier(slot)?.Sheet.Name : null;
        var text = string.Join("\n\n", window.Texts.Select(_setup.TextOf));
        Open(new TacticsPage(speaker is null ? "" : _setup.NameOf(speaker), text, speaker is null ? null : _art.Picture($"char/{speaker}"), ("Go on", CloseWindow)));
        if (window.Texts is [var first, ..]) _sounds.Say(first);
    }

    private void CloseWindow()
    {
        Close();
        _play.CloseWindow();
    }

    private void ShowEnd(string end)
    {
        _toldEnd = true;
        var story = _play.Story;
        var isWon = end is Won or WonAll;
        // Nobody makes words about leaving a bunker.
        if (end == Won && story is { Debriefing.Count: 0, Experience: 0 })
        {
            Ask("finish");
            return;
        }
        if (isWon)
        {
            var done = story.Debriefing.Values.Select(_setup.TextOf).Append($"Experience: {story.Experience}");
            Open(new TacticsPage("Mission accomplished", string.Join("\n\n", done), null, Answer("Go on", "finish")));
            return;
        }
        var told = story.DeathText is { } text ? _setup.TextOf(text) : "";
        Open(new TacticsPage("The mission has failed", told, null, Answer("Again", "again"), Answer("Load", "load"), Answer("Leave", "leave")));
    }

    internal void OpenMenu() => Open(new TacticsPage(_setup.Mission.File.Head.Name, "", null,
        ("Go on", Close), Answer($"Fights: {Named(_play.Turns.Mode)}", "fightMode"), Answer("Save", "save"), Answer("Load", "load"), Answer("Again", "again"), Answer("Leave", "leave")));

    internal static string Named(TacticsFightMode mode) => mode switch
    {
        TacticsFightMode.Individual => "one after another",
        TacticsFightMode.Squad => "squad after squad",
        _ => "without turns",
    };

    private (string Text, Action Pressed) Answer(string text, string function) => (text, () =>
    {
        Close();
        Ask(function);
    }
    );

    /// <param name="other">The chest or the body somebody looks into. Null for their own things.</param>
    internal void OpenBag(TacticsSoldier soldier, int? other) => Open(new TacticsBag(_play, soldier, other, _setup.NameOf, () =>
    {
        if (other is not null) _play.Story.CloseScreen();
        Close();
    }));

    private void Open(Control window)
    {
        Close();
        _window = window;
        AddChild(window);
    }

    /// <summary>Takes away whatever window is open.</summary>
    internal void Close()
    {
        _window?.QueueFree();
        _window = null;
        _sounds.Hush();
    }

    /// <summary>Answers an open window with its first answer, for whoever plays without hands. Says no when there is none, as during a film.</summary>
    internal bool Answer()
    {
        if (_window?.FindChildren("*", nameof(Button), true, false).OfType<Button>().FirstOrDefault() is not { } first) return false;
        first.EmitSignal(BaseButton.SignalName.Pressed);
        return true;
    }

    /// <summary>Shows films one after another.</summary>
    private void ShowFilms(Queue<string> files, Action done)
    {
        _filmRuns = files.TryDequeue(out var file);
        if (file is null)
        {
            done();
            return;
        }
        if (_setup.Content.Install.PathOf(file) is not { } path)
        {
            GD.PushWarning($"OPENNV_TACTICS_FILM the install has no {file}");
            ShowFilms(files, done);
            return;
        }
        var film = new NativeGamebryoMovie();
        film.Configure(new FalloutMovieCommand(file, Interruptible: true, MuteWorldAudio: true, PauseMusic: true, Letterboxed: true), _ => ShowFilms(files, done), path);
        AddChild(film);
    }
}
