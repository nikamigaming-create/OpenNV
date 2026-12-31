using Godot;
using OpenNV.Runtime.Campaigns.NewVegas.Opening;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Tools;

/// <summary>Observe the ordinary data-root launch, never construct actors, change campaign state, or supply a camera.</summary>
public sealed partial class PlayAudit : Node
{
    private RuntimeNativePlayer? _player;
    private RuntimeNativeOpeningStageDriver? _opening;
    private LoadingScreen? _loading;
    private NativeGamebryoMovie? _movie;
    private bool _skipRequested;
    private NativeOwnedMessageMenu? _message;
    private ulong _messageSince, _nextMenu;
    private NativeOwnedNameMenu? _name;
    private NativeOwnedRaceSexMenu? _race;
    private NativeOwnedLoveTesterMenu? _tester;
    private PlayExcerpt? _clip;
    private string _previous = "";
    private ulong _launch, _started, _next;
    private bool _done;
    private int _limit, _recordFrom;
    private bool _resume;
    private NativeGamebryoStartMenu? _title;

    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always;
        _launch = Time.GetTicksMsec();
        BeginJournal();
        BeginRoute();
        _resume = OS.GetEnvironment("OPENNV_PLAY_CONTINUE") == "1";
        _recordFrom = int.TryParse(OS.GetEnvironment("OPENNV_PLAY_FROM"), out var from) && from is >= 0 and <= 240 ? from : 0;
        _limit = int.TryParse(OS.GetEnvironment("OPENNV_PLAY_SECONDS"), out int seconds) && seconds > 0 && seconds <= (_journal is null ? 180 : 900) ? seconds : 35;
        _limit += _recordFrom;
        GetTree().NodeAdded += Added;
        AddChild(new RuntimeCoordinator { Name = "RuntimeCoordinator", ProcessMode = ProcessModeEnum.Pausable });
    }

    private void Added(Node n)
    {
        if (n is NativeGamebryoStartMenu title) _title = title;
        if (n is NativeOwnedLoveTesterMenu tester) _tester = tester;
        if (n is RuntimeNativePlayer player) _player = player;
        if (n is RuntimeNativeOpeningStageDriver stage) _opening = stage;
        if (n is NativeOwnedMessageMenu menu)
        {
            _message = menu;
            _messageSince = Time.GetTicksMsec();
        }
        if (n is NativeOwnedNameMenu name)
        {
            _name = name;
            _nextMenu = Time.GetTicksMsec() + 1400;
        }
        if (n is NativeOwnedRaceSexMenu race)
        {
            _race = race;
            _nextMenu = Time.GetTicksMsec() + 1700;
        }
        if (n is NativeGamebryoMovie movie)
        {
            _movie = movie;
            _skipRequested = false;
        }
        if (n is LoadingScreen loading) _loading = loading;
    }

    public override void _Process(double delta)
    {
        if (_done) return;
        try
        {
            var now = Time.GetTicksMsec();
            if (_started == 0 && now - _launch > 185000) throw new TimeoutException("The normal player did not enter the cell.");
            if (_resume && _started == 0 && now >= _nextMenu && IsInstanceValid(_title) && _title!.IsInsideTree() &&
                _title.IsVisibleInTree())
            {
                foreach (var name in new[] { "sYes", "sContinue" })
                    if (_title.FindChild(name, true, false) is BaseButton { Disabled: false } choice && choice.IsVisibleInTree())
                    {
                        GD.Print($"OPENNV_PLAY_TITLE action={name}");
                        _nextMenu = now + 1200;
                        ClickAt(choice.GetGlobalTransformWithCanvas() * (choice.Size * .5f));
                        if (name == "sYes") _resume = false;
                        break;
                    }
            }
            if (!IsInstanceValid(_player) || !_player!.IsInsideTree() || !IsInstanceValid(_opening) || !_opening!.IsInsideTree() ||
                (IsInstanceValid(_loading) && _loading!.Visible && _loading.IsInsideTree())) return;
            if (IsInstanceValid(_movie) && _movie!.IsInsideTree() && !_movie.IsQueuedForDeletion())
            {
                if (!_skipRequested && _movie.HasMeta("opennv_movie_source"))
                {
                    _skipRequested = true;
                    KeyPress(Key.Escape);
                    GD.Print("OPENNV_PLAY_INPUT movie=escape");
                }
                if (_started == 0) return;
            }
            if (_started == 0)
            {
                _started = now;
                GD.Print($"OPENNV_PLAY_READY loadMs={_started - _launch} cell={_opening.ActiveCell}");
            }
            var elapsed = (now - _started) / 1000.0;
            if (_recordFrom >= 0 && elapsed >= _recordFrom)
            {
                _clip = PlayExcerpt.Begin(this);
                _recordFrom = -1;
            }
            if (IsInstanceValid(_message) && _message!.IsInsideTree() && !_message.IsQueuedForDeletion() &&
                _message.IsVisibleInTree() && now - _messageSince > 740)
            {
                var buttons = _message.FindChildren("MM_Button_*", "", true, false).OfType<Control>()
                    .Where(c => c.IsVisibleInTree()).ToArray();
                // This tools launch uses a fresh, isolated profile. Use the first offered
                // choice for a new character, and the second button for appearance confirmation.
                if (buttons.Length > 0 && !_route.Any(step => step.StartsWith("button:MM_Button_", StringComparison.Ordinal)))
                {
                    _messageSince = now;
                    var index = buttons.Length == 2 && _message.GetParent() is RuntimeNativeRaceSexEntry ? 1 : 0;
                    var pt = buttons[index].GetGlobalRect().GetCenter();
                    GD.Print($"OPENNV_PLAY_INPUT message={index}/{buttons.Length} labels={string.Join('|', buttons.OfType<NativeBitmapMenuButton>().Select(b => b.Text))} at={pt} t={elapsed:F2}");
                    ClickAt(pt);
                }
            }
            else if (now >= _nextMenu && IsInstanceValid(_name) && _name!.IsInsideTree() && _name.IsVisibleInTree())
            {
                _nextMenu = now + 1350;
                GD.Print($"OPENNV_PLAY_INPUT name=enter t={elapsed:F2}");
                KeyPress(Key.Enter);
            }
            else if (now >= _nextMenu && IsInstanceValid(_race) && _race!.IsInsideTree() && _race.IsVisibleInTree() &&
                _race.FindChild("RSM_next_button", true, false) is BaseButton { Visible: true } advance)
            {
                var key = advance.HasFocus() ? Key.Enter : Key.Up;
                _nextMenu = now + (key == Key.Enter ? 1020u : 220u);
                GD.Print($"OPENNV_PLAY_INPUT appearance={key} t={elapsed:F2}");
                KeyPress(key);
            }
            ObserveSubjects(now, elapsed);
            ReadJournal(now, elapsed);
            FollowRoute(now, elapsed);
            if (now >= _next)
            {
                _next = now + 100;
                var status = $"quest={_opening.QuestEditorId} stage={_opening.Stage} menus={string.Join(',', _opening.ActiveMenus())} " +
                    $"pending={string.Join(',', _opening.PendingBlockers)} speech={_opening.PeopleTalking} hex={_player.HexWorldView} camera={GetViewport().GetCamera3D()?.Name} input={_player.HexViewActive} " +
                    $"paused={GetTree().Paused} cell={_opening.ActiveCell} movement={_player.SourceControls.Movement} pov={_player.SourceControls.PointOfView} fight={_player.SourceControls.Fighting} drawn={_player.WeaponDrawn} fault={_opening.ExecutionFault}";
                if (status != _previous)
                {
                    GD.Print($"OPENNV_PLAY_STATE t={elapsed:F2} {status}");
                    _previous = status;
                }
            }
            if (elapsed >= _limit)
            {
                _done = true;
                _clip?.Dispose();
                _clip = null;
                GD.Print($"OPENNV_PLAY_END time={elapsed:F2} stage={_opening.Stage} hex={_player.HexWorldView} camera={GetViewport().GetCamera3D()?.Name} input={_player.HexViewActive} " +
                    $"position={_player.GlobalPosition} fault={_opening.ExecutionFault}");
                // Use the same shutdown boundary as a window close. A raw
                // tree quit would destroy audio nodes before their actors
                // can retain animation and source playback continuations.
                GetNode<RuntimeCoordinator>("RuntimeCoordinator").QuitNativeSession();
            }
        }
        catch (Exception e)
        {
            _done = true;
            GD.PushError("OPENNV_PLAY_FAILED " + e);
            try { _clip?.Dispose(); }
            finally
            {
                _clip = null;
                if (_started != 0 && GetNodeOrNull<RuntimeCoordinator>("RuntimeCoordinator") is { } runtime)
                    runtime.QuitNativeSession(1);
                else GetTree().Quit(1);
            }
        }
    }

    private void KeyPress(Key key)
    {
        foreach (var pressed in new[] { true, false })
            GetViewport().PushInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
    }

    public override void _ExitTree()
    {
        ReleaseHeld();
        GetTree().NodeAdded -= Added;
        _clip?.Dispose();
    }
}
