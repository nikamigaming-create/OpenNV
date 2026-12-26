using System.Diagnostics;
using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Plays a mission of an owned Fallout Tactics with the mouse and the keys a player has, as a list of steps says, and writes down what came of it.
/// Arguments: install folder, mission, folder for pictures, New Vegas data folder, steps behind each other with semicolons between them:
/// wait SECONDS; key NAME; down NAME; up NAME; answer (the first button of the open window); point X Y (as shares of the screen); click; turn X Y (dots);
/// leader SLOT (looks from above at somebody); door (sends the squad to the nearest door that is not locked); see (writes down how things stand); picture NAME.
/// Fails when an error comes up or a step is not known.
/// </summary>
public sealed partial class TacticsPlayAudit : Node3D
{
    private readonly List<double> _frames = [];
    private TacticsScene _game = null!;
    private string? _pictures;
    private Vector2 _mouse;

    public override async void _Ready()
    {
        try
        {
            var arguments = OS.GetCmdlineUserArgs();
            _pictures = arguments.ElementAtOrDefault(2);
            await Begin(arguments[0], arguments[1], arguments.ElementAtOrDefault(3));
            foreach (var step in arguments[4].Split(';', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries)) await Do(step.Split(' ', StringSplitOptions.RemoveEmptyEntries));
            Report();
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"TACTICS_PLAY_FAILED {error}");
            GetTree().Quit(1);
        }
    }

    private async Task Begin(string installRoot, string mission, string? newVegasRoot)
    {
        var clock = Stopwatch.StartNew();
        var install = new TacticsInstall(installRoot);
        var setup = TacticsSetup.Read(new TacticsContent(install), mission, TacticsSetup.CompanionsOf(mission));
        var read = clock.ElapsedMilliseconds;
        _game = new(setup, saveFile: null, atEyeLevel: false);
        AddChild(_game);
        var built = clock.ElapsedMilliseconds;
        var maker = new TacticsBodyMaker(install, newVegasRoot);
        TreeExited += maker.Dispose;
        TreeExited += install.Dispose;
        await _game.Begin(maker, (_, _) => { });
        GD.Print($"TACTICS_PLAY_WORLD read={read}ms built={built - read}ms people={_game.Play!.Soldiers.Count} in {clock.ElapsedMilliseconds - built}ms");
    }

    public override void _Process(double delta)
    {
        if (_game?.Play is not null) _frames.Add(Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000);
    }

    private async Task Do(string[] step)
    {
        float Number(int place) => float.Parse(step[place], CultureInfo.InvariantCulture);
        switch (step[0])
        {
            case "wait": await ToSignal(GetTree().CreateTimer(Number(1)), SceneTreeTimer.SignalName.Timeout); break;
            case "key":
                Press(step[1], true);
                await Pictures(2);
                Press(step[1], false);
                break;
            case "down": Press(step[1], true); break;
            case "up": Press(step[1], false); break;
            case "answer": _game.Windows.Answer(); break;
            case "point":
                _mouse = GetViewport().GetVisibleRect().Size * new Vector2(Number(1), Number(2));
                Input.WarpMouse(_mouse);
                Input.ParseInputEvent(new InputEventMouseMotion { Position = _mouse, GlobalPosition = _mouse });
                break;
            case "click":
                Click(true);
                await Pictures(2);
                Click(false);
                break;
            case "turn": Input.ParseInputEvent(new InputEventMouseMotion { Relative = new(Number(1), Number(2)) }); break;
            case "leader": _game.Hand.LookAt(_game.Play!.Soldier((int)Number(1))!.Spot.Metres()); break;
            case "door": UseDoor(); break;
            case "see": See(); break;
            case "picture": await Picture(step[1]); break;
            default: throw new ArgumentException($"Nobody knows how to {step[0]}.");
        }
        await Pictures(2);
    }

    private static void Press(string name, bool pressed)
    {
        var parts = name.Split('+');
        Input.ParseInputEvent(new InputEventKey { Keycode = OS.FindKeycodeFromString(parts[^1]), CtrlPressed = parts.Contains("ctrl"), AltPressed = parts.Contains("alt"), ShiftPressed = parts.Contains("shift"), Pressed = pressed });
    }

    private void Click(bool pressed) => Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = pressed, Position = _mouse, GlobalPosition = _mouse });

    private void UseDoor()
    {
        var play = _game.Play!;
        var hero = play.Command.Chosen[0];
        if (play.Board.Gates.Where(gate => !gate.IsLocked && !gate.IsOpen).MinBy(gate => gate.Box.From.MetresTo(hero.Spot)) is not { } door) throw new InvalidOperationException("There is no door to open.");
        GD.Print($"TACTICS_PLAY_DOOR {door.Slot} {door.Box.From.MetresTo(hero.Spot):f1} m away at {door.Box.From.Metres()}");
        play.Command.Touch(door.Slot);
        _game.Hand.LookAt(door.Box.From.Metres());
    }

    private void See()
    {
        var play = _game.Play!;
        GD.Print($"TACTICS_PLAY_SEE {play.Seconds:f1}s window={_game.Windows.IsOpen} end={play.Story.End ?? "none"} open={play.Board.Gates.Count(gate => gate.IsOpen)} pointed={_game.Hand.Pointed.Target} {_game.Hand.Pointed.Spot.Metres()} cut={_game.Hand.CutHeight}");
        foreach (var soldier in play.Command.Members)
            GD.Print($"TACTICS_PLAY_SQUAD {soldier.Slot} {soldier.Sheet.Name} at {soldier.Spot.Metres()} {soldier.Stance} hp={soldier.HitPoints} ap={soldier.ActionPoints:f0} task={soldier.Task?.GetType().Name ?? "none"} chosen={play.Command.IsChosen(soldier)}");
    }

    private void Report()
    {
        var slowest = _frames.Order().ToArray();
        GD.Print($"TACTICS_PLAY_PASS frames={slowest.Length} middle={slowest[slowest.Length / 2]:f1}ms slow={slowest[slowest.Length * 99 / 100]:f1}ms worst={slowest[^1]:f1}ms draws={Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame)}");
    }

    private async Task Pictures(int count)
    {
        for (var picture = 0; picture < count; picture++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }

    private async Task Picture(string name)
    {
        if (string.IsNullOrEmpty(_pictures) || DisplayServer.GetName() == "headless") return;
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var picture = GetViewport().GetTexture().GetImage();
        if (picture.SaveJpg(Path.Combine(_pictures, name + ".jpg"), .85f) != Error.Ok) throw new IOException("The picture could not be written.");
    }
}
