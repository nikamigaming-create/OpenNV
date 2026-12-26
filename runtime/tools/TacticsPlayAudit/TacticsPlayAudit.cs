using System.Diagnostics;
using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Plays a mission of an owned Fallout Tactics with the mouse and the keys a player has, as a list of steps says, and writes down what came of it.
/// Arguments: install folder, mission or saved game, folder for pictures, New Vegas data folder, steps behind each other with semicolons between them:
/// wait SECONDS; clear (answers every window and passes over films until none is left); skip (ends a running film, as Escape does); do FUNCTION (what a key stands for, by its name in the game); key NAME; down NAME; up NAME; answer (the first button of the open window); point X Y (as shares of the screen); click; turn X Y (dots);
/// talk SLOT (sends the nearest to somebody); leave (sends the squad to the nearest exits); travel NAME (on the world map, by the end of a place's key);
/// hunt (sends the squad towards the nearest enemy); attack (everybody attacks the enemy the first hits best); leader SLOT (looks from above at somebody); door (sends the squad to the nearest door that is not locked); see (writes down how things stand); time NAME (writes down how long the pictures since the last time took); hide NAME (takes a part of the mission out, by the name of its node, to see what it costs); picture NAME.
/// Fails when an error comes up or a step is not known.
/// </summary>
public sealed partial class TacticsPlayAudit : Node3D
{
    // Those who are in the squad at the end of the first mission. A bunker that is entered without a saved game would have nobody in it.
    private static readonly string[] FirstSquad = ["entities/characters/demo/bos_03_smg.ent", "entities/recruits/hf03.ent", "entities/recruits/hm09.ent"];

    private readonly List<double> _frames = [], _scripts = [], _drawing = [];
    private long _lastFrame, _begun;
    private TacticsTour _tour = null!;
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
            Time("PASS");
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
        var content = new TacticsContent(install);
        var maker = new TacticsBodyMaker(content, newVegasRoot);
        TreeExited += maker.Dispose;
        TreeExited += install.Dispose;
        var isSave = mission.EndsWith(".json", StringComparison.OrdinalIgnoreCase);
        _tour = new(content, maker, isSave ? mission : null, atEyeLevel: false);
        AddChild(_tour);
        AddChild(new Last(EndOfScripts) { ProcessPriority = int.MaxValue });
        RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
        await _tour.Begin(mission, IsBunker(mission) ? FirstSquad : null);
        GD.Print($"TACTICS_PLAY_WORLD people={_tour.Scene?.Play!.Soldiers.Count} in {clock.ElapsedMilliseconds} ms");
    }

    private static bool IsBunker(string mission) => Path.GetFileName(mission).StartsWith("bunker", StringComparison.OrdinalIgnoreCase);

    private TacticsScene Game => _tour.Scene ?? throw new InvalidOperationException("The squad is in no mission.");

    /// <summary>This node comes before the mission it holds, and a second one after it.</summary>
    public override void _Process(double delta)
    {
        _begun = Stopwatch.GetTimestamp();
        if (_tour?.Scene?.Play is not null && _lastFrame != 0) _frames.Add(Stopwatch.GetElapsedTime(_lastFrame, _begun).TotalMilliseconds);
        _lastFrame = _begun;
    }

    private void EndOfScripts()
    {
        if (_tour?.Scene?.Play is null) return;
        _scripts.Add(Stopwatch.GetElapsedTime(_begun).TotalMilliseconds);
        _drawing.Add(RenderingServer.ViewportGetMeasuredRenderTimeGpu(GetViewport().GetViewportRid()));
    }

    /// <summary>Tells when all others have had their turn in a picture.</summary>
    private sealed partial class Last(Action then) : Node
    {
        public override void _Process(double delta) => then();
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
            case "talk":
                Game.Play!.Command.Choose(Game.Play.Command.Members);
                Game.Play.Command.Touch((int)Number(1));
                break;
            case "leave":
                foreach (var soldier in Game.Play!.Command.Members) Game.Play.Legs.Send(soldier, Game.Play.Board.Exits.MinBy(exit => exit.MetresTo(soldier.Spot)), 0, runs: true);
                break;
            case "travel":
                var goal = _tour.Journey.Open.Single(place => place.Name!.EndsWith(step[1], StringComparison.OrdinalIgnoreCase));
                _tour.Atlas!.Go(goal);
                break;
            case "answer": Game.Windows.Answer(); break;
            case "clear": await Clear(); break;
            case "skip": await Skip(); break;
            case "do": Game.Do(step[1]); break;
            case "hunt": Hunt(); break;
            case "attack": Attack(); break;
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
            case "leader": Game.Hand.LookAt(Game.Play!.Soldier((int)Number(1))!.Spot.Metres()); break;
            case "door": UseDoor(); break;
            case "see": See(); break;
            case "time": Time(step[1]); break;
            case "hide":
                var part = Game.FindChild(step[1], recursive: true, owned: false) as Node3D ?? throw new ArgumentException($"There is no {step[1]}.");
                part.Visible = false;
                part.ProcessMode = ProcessModeEnum.Disabled;
                break;
            case "picture": await Picture(step[1]); break;
            default: throw new ArgumentException($"Nobody knows how to {step[0]}.");
        }
        await Pictures(2);
    }

    /// <summary>What a mission shows at its beginning comes a moment after the last window is closed.</summary>
    private async Task Clear()
    {
        const int Most = 200, Quiet = 60;
        var windows = 0;
        for (var quiet = 0; quiet < Quiet; quiet++)
        {
            await Pictures(1);
            if (!Game.Windows.IsOpen) continue;
            quiet = 0;
            if (++windows > Most) throw new InvalidOperationException("The windows do not come to an end.");
            if (Game.Windows.Answer()) continue;
            await Skip();
        }
    }

    private async Task Skip()
    {
        Press("Escape", true);
        await Pictures(2);
        Press("Escape", false);
    }

    private IEnumerable<TacticsSoldier> Enemies(TacticsSoldier member) => Game.Play!.Soldiers.Where(other => other.IsHere && Game.Play.AreEnemies(member, other));

    private void Hunt()
    {
        var play = Game.Play!;
        play.Command.Choose(play.Command.Members);
        var first = play.Command.Chosen[0];
        if (Enemies(first).MinBy(other => other.Spot.MetresTo(first.Spot)) is { } enemy) play.Command.MoveTo(enemy.Spot, runs: false);
    }

    private void Attack()
    {
        var play = Game.Play!;
        play.Command.Choose(play.Command.Members);
        var first = play.Command.Chosen[0];
        if (Enemies(first).MaxBy(other => play.Fight.ChanceToHit(first, other)) is not { } enemy) return;
        GD.Print($"TACTICS_PLAY_ATTACK {enemy.Slot} {enemy.Sheet.Name} at {enemy.Spot.MetresTo(first.Spot):f1} m, {play.Fight.ChanceToHit(first, enemy)} %");
        play.Command.Attack(enemy, again: true);
        Game.Hand.LookAt((first.Spot.Metres() + enemy.Spot.Metres()) / 2);
    }

    private static void Press(string name, bool pressed)
    {
        var parts = name.Split('+');
        Input.ParseInputEvent(new InputEventKey { Keycode = OS.FindKeycodeFromString(parts[^1]), CtrlPressed = parts.Contains("ctrl"), AltPressed = parts.Contains("alt"), ShiftPressed = parts.Contains("shift"), Pressed = pressed });
    }

    private void Click(bool pressed) => Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = pressed, Position = _mouse, GlobalPosition = _mouse });

    private void UseDoor()
    {
        var play = Game.Play!;
        var hero = play.Command.Chosen[0];
        if (play.Board.Gates.Where(gate => !gate.IsLocked && !gate.IsOpen).MinBy(gate => gate.Box.From.MetresTo(hero.Spot)) is not { } door) throw new InvalidOperationException("There is no door to open.");
        GD.Print($"TACTICS_PLAY_DOOR {door.Slot} {door.Box.From.MetresTo(hero.Spot):f1} m away at {door.Box.From.Metres()}");
        play.Command.Touch(door.Slot);
        Game.Hand.LookAt(door.Box.From.Metres());
    }

    private void See()
    {
        var play = Game.Play!;
        GD.Print($"TACTICS_PLAY_SEE {play.Seconds:f1}s window={Game.Windows.IsOpen} end={play.Story.End ?? "none"} open={play.Board.Gates.Count(gate => gate.IsOpen)} pointed={Game.Hand.Pointed.Target} {Game.Hand.Pointed.Spot.Metres()} cut={Game.Hand.CutHeight}");
        foreach (var soldier in play.Command.Members)
            GD.Print($"TACTICS_PLAY_SQUAD {soldier.Slot} {soldier.Sheet.Name} at {soldier.Spot.Metres()} {soldier.Stance} hp={soldier.HitPoints} ap={soldier.ActionPoints:f0} task={soldier.Task?.GetType().Name ?? "none"} chosen={play.Command.IsChosen(soldier)}");
    }

    private void Time(string name)
    {
        double Monitor(Performance.Monitor what) => Performance.GetMonitor(what);
        GD.Print($"TACTICS_PLAY_{name} frames={_frames.Count} {Told("picture", _frames)} {Told("scripts", _scripts)} {Told("drawing", _drawing)} draws={Monitor(Performance.Monitor.RenderTotalDrawCallsInFrame)} triangles={Monitor(Performance.Monitor.RenderTotalPrimitivesInFrame)} nodes={Monitor(Performance.Monitor.ObjectNodeCount)}");
        foreach (var times in new[] { _frames, _scripts, _drawing }) times.Clear();
    }

    private static string Told(string what, List<double> times)
    {
        if (times.Count == 0) return $"{what}=none";
        var slowest = times.Order().ToArray();
        return $"{what}={slowest[slowest.Length / 2]:f1}/{slowest[slowest.Length * 99 / 100]:f1}/{slowest[^1]:f1}ms";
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
