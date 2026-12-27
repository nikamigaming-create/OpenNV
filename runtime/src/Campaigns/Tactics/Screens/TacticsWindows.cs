using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Everything that lies over a mission: the bar, the skills beside it, and one window at a time.</summary>
internal sealed partial class TacticsWindows : Control
{
    // The first leads on, the second ends the whole campaign.
    private const string Won = "World Map", WonAll = "Win Screen";

    private readonly TacticsSetup _setup;
    private readonly TacticsSoundstage _sounds;
    private readonly TacticsPieces _pieces;
    private readonly TacticsBar _bar;
    private readonly TacticsSkilldex _skilldex;
    private readonly TextureRect _paused;
    private readonly TacticsJourney _journey;
    private readonly Texture2D? _map;
    private readonly TacticsMark[] _marks;
    // Whom one of the squad has spoken to, for the window that comes after the talk.
    private (TacticsSoldier Member, TacticsSoldier Host)? _met;
    private TacticsPlay _play = null!;
    private readonly TacticsHaul _haul;
    private Control? _window;
    // What lies over the window and behind it, and the function that opened it.
    private TacticsPane? _question;
    private TacticsGround? _ground;
    private string? _toggled;
    private bool _filmRuns, _toldEnd;

    /// <summary>A button was pressed. What it asks for is given by the name the game has for it.</summary>
    internal event Action<string>? Asked;

    /// <summary>The player wants to see a place.</summary>
    internal event Action<TacticsSpot>? Sought;

    internal bool IsOpen => _window is not null || _filmRuns;

    internal TacticsDisplay Display => _bar.Display;

    internal TacticsWindows(TacticsSetup setup, TacticsSoundstage sounds, TacticsJourney journey, TacticsPieces pieces)
    {
        (_setup, _sounds, _journey, _pieces, MouseFilter) = (setup, sounds, journey, pieces, MouseFilterEnum.Ignore);
        _haul = new(() => _play, why => _play.Tell(new TacticsRefused(_play.Command.Chosen[0].Slot, why)), AskHowMany);
        _bar = new(pieces, _haul, setup.Chart, setup.NameOf, Ask);
        _bar.Sought += soldier => Sought?.Invoke(soldier.Spot);
        _bar.Given += (load, soldier) => _haul.Move(load, new TacticsPackShelf(_play, soldier));
        _bar.Display.Map.Sought += spot => Sought?.Invoke(spot);
        _skilldex = new(pieces, UseSkill, ToggleSkilldex) { Visible = false };
        _paused = Paused(pieces);
        foreach (var part in new Control[] { _bar, _skilldex, _paused }) AddChild(part);
        _marks = [.. setup.Mission.File.Marks.Select(mark => mark with { Text = setup.TextOf(mark.Text) })];
        if (setup.Mission.File.Head.Picture is { } map) _map = NativeHold.Keep(ImageTexture.CreateFromImage(Image.CreateFromData(map.Width, map.Height, false, Image.Format.Rgba8, map.Rgba)));
    }

    private static TextureRect Paused(TacticsPieces pieces)
    {
        var plate = pieces.Picture("back/pause", 242, 192);
        plate.AddChild(new TacticsLine(pieces.Art.Type(TacticsFace.Large), new(82, 16, 152, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = pieces.Text("paused") });
        return plate;
    }

    internal void Take(TacticsPlay play)
    {
        (_play, _toldEnd, _met) = (play, false, null);
        Close();
    }

    internal void Say(string text) => _bar.Display.Tell(text);

    private void Ask(string function) => Asked?.Invoke(function);

    /// <param name="aims">Whether attacks go to one part of the body.</param>
    internal void Advance(TacticsOutlook outlook, bool aims, bool isPaused)
    {
        _bar.Advance(_play, outlook, aims);
        _skilldex.Advance(_play.Command.Chosen.FirstOrDefault());
        _paused.Visible = isPaused && !IsOpen;
        if (IsOpen) return;
        if (_play.Story.Windows.TryPeek(out var window)) Show(window);
        else if (_play.Story.End is { } end && !_toldEnd) ShowEnd(end);
        else if (_met is { } met) Open(met.Member, met.Host);
    }

    /// <summary>These keys end a window as its last button does.</summary>
    public override void _UnhandledKeyInput(InputEvent happening)
    {
        if (happening is not InputEventKey { Pressed: true, Echo: false, Keycode: Key.Escape or Key.Enter or Key.KpEnter } || _filmRuns || !Answer()) return;
        GetViewport().SetInputAsHandled();
    }

    /// <summary>Somebody who trades or keeps the recruits has been spoken to. What they have is shown once they have said their piece.</summary>
    internal void Meet(TacticsSoldier member, TacticsSoldier host) => _met = (member, host);

    private void Open(TacticsSoldier member, TacticsSoldier host)
    {
        _met = null;
        if (host.Sheet.Duty == TacticsDuty.Recruiter) Open(new TacticsRecruits(_pieces, _play, _journey, _setup.NameOf, Close));
        else OpenShop(_journey.Trade(_play, member, host));
    }

    /// <summary>What the squad is told before the mission begins, if anything.</summary>
    internal void Brief()
    {
        if (_setup.Voices.Briefing is not { } briefing) return;
        OpenPipboy("pipboy_startMission").Show(Briefing()!);
        _sounds.Say(briefing.Key);
    }

    internal TacticsPipboy OpenPipboy(string last = "pipboy_off")
    {
        var talks = _play.Story.Said.Select(said => new TacticsArticle(SpeakerOf(said) is { } speaker ? _setup.NameOf(speaker) : FirstWords(TextOf(said)), TextOf(said))).ToArray();
        var record = new TacticsRecord(Briefing() is { } briefing ? [briefing] : [], talks, _map, _marks, _journey.Films);
        var pipboy = new TacticsPipboy(_pieces, record, last, film => ShowFilms(new([film]), () => { }), Close);
        Open(pipboy);
        return pipboy;
    }

    /// <summary>What the squad was told, and below it what they have to do and have done.</summary>
    private TacticsArticle? Briefing()
    {
        var tasks = _play.Story.Objectives.Select(objective => $"\u007f{_setup.TextOf(objective.Text)}{(objective.Done ? $" <Cy>({_pieces.Text("objective_complete")})<C->" : "")}");
        var text = string.Join("\n\n", tasks.Prepend(_setup.Voices.Briefing?.Text ?? "").Where(part => part.Length > 0));
        return text.Length == 0 ? null : new(_setup.TextOf(_setup.Mission.File.Head.Name), text);
    }

    private static string FirstWords(string text)
    {
        const int Words = 8;
        var words = text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        return string.Join(' ', words.Take(Words)) + (words.Length > Words ? "..." : "");
    }

    private string? SpeakerOf(TacticsWindow window) => window.Speaker is { } slot ? _play.Soldier(slot)?.Sheet.Name : null;

    private string TextOf(TacticsWindow window) => string.Join("\n\n", window.Texts.Select(_setup.TextOf));

    private void Show(TacticsWindow window)
    {
        if (window.Kind == TacticsWindowKind.Film)
        {
            _journey.Films.AddRange(window.Texts.Except(_journey.Films));
            ShowFilms(new(window.Texts), _play.CloseWindow);
            return;
        }
        Open(new TacticsTalk(_pieces, SpeakerOf(window), TextOf(window), CloseWindow));
        if (window.Texts is [var first, ..]) _sounds.Say(first, window.Speaker);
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
        var told = isWon ? story.Debriefing.Values.Select(_setup.TextOf).Append(_pieces.Text("reason", "log_gainExperience").Replace("<amount>", story.Experience.ToString(), StringComparison.Ordinal))
            : [story.DeathText is { } text ? _setup.TextOf(text) : ""];
        var page = new TacticsPipboy(_pieces, new([], [], _map, _marks, _journey.Films), "pipboy_off", film => ShowFilms(new([film]), () => { }), () =>
        {
            Close();
            Ask(isWon ? "finish" : "again");
        });
        Open(page);
        page.Show(new(_pieces.Text("generic_mission", isWon ? "title_success" : "title_failure"), string.Join("\n\n", told)));
    }

    internal void OpenMenu() => Open(new TacticsGameMenu(_pieces, function =>
    {
        Close();
        Ask(function);
    }, Close));

    internal void ToggleSkilldex() => _skilldex.Visible = !_skilldex.Visible;

    private void UseSkill(string name)
    {
        _skilldex.Visible = false;
        Ask(name);
    }

    /// <param name="other">The chest or the body somebody looks into. Null for their own things.</param>
    internal void OpenBag(TacticsSoldier soldier, int? other)
    {
        void Leave()
        {
            if (other is not null) _play.Story.CloseScreen();
            Close();
        }
        var inventory = new TacticsInventory(_pieces, _haul, _play, soldier, null, _setup.NameOf, Leave);
        if (other is { } slot)
        {
            var body = _play.Soldier(slot);
            var things = _play.Store(slot)?.Items ?? body!.Pack;
            inventory.AddChild(new TacticsLoot(_pieces, _haul, new TacticsHeapShelf(things), body, () => TakeAll(inventory.Soldier, things), Leave));
        }
        Open(inventory);
        _ground = new(_haul, () => new TacticsGroundShelf(_play, inventory.Soldier));
        AddChild(_ground);
        MoveChild(_ground, _bar.GetIndex());
    }

    private void TakeAll(TacticsSoldier soldier, List<TacticsGear> things)
    {
        foreach (var gear in things.ToArray())
            if (!_play.Handwork.Take(soldier, things, gear)) return;
    }

    private void OpenShop(TacticsTrade trade)
    {
        void Leave()
        {
            trade.Clear();
            Close();
        }
        var inventory = new TacticsInventory(_pieces, _haul, _play, trade.Buyer, trade.Buyer, _setup.NameOf, Leave);
        inventory.AddChild(new TacticsLoot(_pieces, _haul, new TacticsPackShelf(_play, trade.Trader) { Owner = trade.Trader }, trade.Trader, null, Leave));
        inventory.AddChild(new TacticsTable(_pieces, _haul, trade, agreed =>
        {
            if (!agreed) Say(_pieces.Text("reason", "log_fail"));
        }, Leave));
        Open(inventory);
    }

    private void AskHowMany(TacticsGear gear, Action<int> answered)
    {
        LayOver(away => new TacticsHowMany(_pieces, gear, count =>
        {
            away();
            answered(count);
        }));
    }

    internal void OpenCharacter(TacticsSoldier soldier) => Open(new TacticsCharacter(_pieces, _play, soldier, _setup.NameOf, () => _journey.Reputation + _play.Story.Reputation, AskWhich, Ask, Close));

    private void AskWhich(string title, IReadOnlyList<TacticsTopic> topics, Action<TacticsTopic> picked) => LayOver(away => new TacticsPick(_pieces, title, topics, topic =>
    {
        away();
        picked(topic);
    }, away));

    /// <summary>Lays a second window over the open one, which waits until that one is answered.</summary>
    /// <param name="make">Makes it, and gets what takes it away again.</param>
    private void LayOver(Func<Action, TacticsPane> make)
    {
        _question = make(() =>
        {
            _question!.QueueFree();
            _question = null;
        });
        AddChild(_question);
    }

    /// <summary>Whether a function opens one of the windows that are always to be had.</summary>
    internal static bool IsWindow(string function) => function is "inventory" or "character" or "pipboy" or "pipboyMap" or "options";

    /// <summary>Opens such a window, or closes it when it is the one that is open. Whoever is being spoken to listens first.</summary>
    internal void Toggle(string function, Action open)
    {
        if (_window is TacticsTalk) return;
        var wasOpen = _toggled == function;
        (_window as TacticsPane)?.Done();
        if (wasOpen) return;
        open();
        _toggled = function;
    }

    private void Open(Control window)
    {
        Close();
        _window = window;
        AddChild(window);
    }

    /// <summary>Takes away whatever window is open.</summary>
    internal void Close()
    {
        foreach (var part in new[] { _window, _question, _ground }) part?.QueueFree();
        (_window, _question, _ground, _toggled) = (null, null, null, null);
        _sounds.Hush();
    }

    /// <summary>Ends an open window as its last button does. Says no when there is none, as during a film.</summary>
    internal bool Answer()
    {
        switch (_question ?? _window)
        {
            case TacticsPane pane:
                pane.Done();
                return true;
            case { } makeshift when makeshift.FindChildren("*", nameof(Button), true, false).OfType<Button>().LastOrDefault() is { } last:
                last.EmitSignal(BaseButton.SignalName.Pressed);
                return true;
            default:
                return false;
        }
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
