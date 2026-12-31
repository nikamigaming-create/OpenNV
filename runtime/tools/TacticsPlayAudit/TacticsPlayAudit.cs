using System.Diagnostics;
using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Plays a mission of an owned Fallout Tactics with the mouse and the keys a player has, as a list of steps says, and writes down what came of it.
/// Arguments: install folder, mission or saved game, folder for pictures, New Vegas data folder, steps behind each other with semicolons between them:
/// wait SECONDS; clear (answers every window and passes over films until none is left); skip (ends a running film, as Escape does); do FUNCTION (what a key stands for, by its name in the game); key NAME; down NAME; up NAME; answer (the first button of the open window); point X Y (as shares of the screen); click; turn X Y (dots);
/// talk SLOT (sends the nearest to somebody); leave (sends the squad to the nearest exits); travel NAME (on the world map, by the end of a place's key);
/// hunt (sends the squad towards the nearest enemy); attack (everybody attacks the enemy the first hits best); leader SLOT (looks from above at somebody); door (sends the squad to the nearest door that is not locked); see (writes down how things stand); time NAME (writes down how long the pictures since the last time took); hide NAME (takes parts of the land or the mission out, by the name or the kind of their nodes, to see what they cost); picture NAME.
/// go X Z [SECONDS] (sends the squad to a place, in metres of where it is counted now, and waits until all stand there or a mission takes over);
/// until NAME SECONDS (waits until the squad is in a mission or a land that is called so);
/// open MISSION, end and pace TIMES (diagnostic only: lets the journey know of a mission, ends the one that is played as if it were won, and lets time go faster).
/// A sixth argument names the file a new game is saved to. If it exists, that game goes on.
/// Fails when an error comes up or a step is not known.
/// </summary>
public sealed partial class TacticsPlayAudit : Node3D
{
    // Those who are in the squad at the end of the first mission. A bunker that is entered without a saved game would have nobody in it.
    private static readonly string[] FirstSquad = ["entities/characters/demo/bos_03_smg.ent", "entities/recruits/hf03.ent", "entities/recruits/hm09.ent"];

    // A picture that takes longer than this many milliseconds is written down by itself.
    private const double Noticeable = 100;

    private readonly List<double> _frames = [], _scripts = [], _drawing = [];
    private long _lastFrame, _begun;
    private TacticsContent _content = null!;
    private TacticsTour _tour = null!;
    private string? _pictures;
    private Vector2 _mouse;
    private Action? _observeTalk;

    public override async void _Ready()
    {
        try
        {
            var arguments = OS.GetCmdlineUserArgs();
            _pictures = arguments.ElementAtOrDefault(2);
            await Begin(arguments[0], arguments[1], arguments.ElementAtOrDefault(3), arguments.ElementAtOrDefault(5));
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

    private async Task Begin(string installRoot, string mission, string? newVegasRoot, string? saveFile)
    {
        var clock = Stopwatch.StartNew();
        var install = new TacticsInstall(installRoot);
        _content = new TacticsContent(install);
        var maker = new TacticsBodyMaker(_content, newVegasRoot);
        TreeExited += maker.Dispose;
        TreeExited += install.Dispose;
        var isSave = mission.EndsWith(".json", StringComparison.OrdinalIgnoreCase);
        _tour = new(_content, maker, isSave ? mission : saveFile, atEyeLevel: false);
        AddChild(_tour);
        AddChild(new Last(EndOfScripts) { ProcessPriority = int.MaxValue });
        RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
        await _tour.Begin(mission, IsBunker(mission) || TacticsStretch.Named(mission) is not null ? FirstSquad : null);
        GD.Print($"TACTICS_PLAY_WORLD people={_tour.Scene?.Play!.Soldiers.Count} in {clock.ElapsedMilliseconds} ms");
    }

    private static bool IsBunker(string mission) => Path.GetFileName(mission).StartsWith("bunker", StringComparison.OrdinalIgnoreCase);

    private TacticsScene Game => _tour.Scene ?? throw new InvalidOperationException("The squad is in no mission.");

    /// <summary>This node comes before the mission it holds, and a second one after it.</summary>
    public override void _Process(double delta)
    {
        _begun = Stopwatch.GetTimestamp();
        if (_tour?.Scene?.Play is { } play && _lastFrame != 0)
        {
            var took = Stopwatch.GetElapsedTime(_lastFrame, _begun).TotalMilliseconds;
            _frames.Add(took);
            if (took > Noticeable) GD.Print($"TACTICS_PLAY_STUTTER {took:f0}ms {_tour.Scene.Setup.Name} {play.Seconds:f1}s at {play.Command.Members.FirstOrDefault()?.Spot.Metres()} scripts={(_scripts.Count > 0 ? _scripts[^1] : 0):f0}ms");
        }
        _lastFrame = _begun;
    }

    private void EndOfScripts()
    {
        if (_tour?.Scene?.Play is null) return;
        _observeTalk?.Invoke();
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
            case "until": await Until(step[1], Number(2)); break;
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
            case "go": await Go(new(Number(1), 0, Number(2)), step.Length > 3 ? Number(3) : 90); break;
            case "open": Game.Play!.Story.ForCampaign.Add(new(TacticsNewsKind.Open, _content.Campaign.Nodes.Single(place => Path.GetFileNameWithoutExtension(place.File) == step[1]).Name!)); break;
            case "pace": Engine.TimeScale = Number(1); break;
            case "end": End(Game.Play!.Story); break;
            case "answer": Game.Windows.Answer(); break;
            case "clear": await Clear(); break;
            case "skip": await Skip(); break;
            case "do":
                Game.Do(step[1]);
                // What is asked for may take the squad behind the curtain.
                while (_tour.Scene is null && _tour.Atlas is null) await Pictures(1);
                break;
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
            case "track": await Track(); break;
            case "hide":
                var parts = _tour.FindChildren(step[1], owned: false).Concat(_tour.FindChildren("*", step[1], owned: false)).OfType<Node3D>().ToArray();
                if (parts.Length == 0) throw new ArgumentException($"There is no {step[1]}.");
                foreach (var part in parts) (part.Visible, part.ProcessMode) = (false, ProcessModeEnum.Disabled);
                break;
            case "picture": await Picture(step[1]); break;
            default: throw new ArgumentException($"Nobody knows how to {step[0]}.");
        }
        await Pictures(2);
    }

    /// <summary>Waits until the squad is in a mission or in a land, whatever brings it there.</summary>
    private async Task Until(string name, double seconds)
    {
        for (var begun = Stopwatch.GetTimestamp(); _tour.Scene?.Setup.Name.Contains(name, StringComparison.OrdinalIgnoreCase) != true; await Pictures(1))
            if (Stopwatch.GetElapsedTime(begun).TotalSeconds > seconds) throw new InvalidOperationException($"The squad does not come to {name}. It is in {_tour.Scene?.Setup.Name ?? "no mission"} at {_tour.Scene?.Play?.Command.Members[0].Spot.Metres()}.");
    }

    private async Task Go(Vector3 place, float seconds)
    {
        var (scene, play) = (Game, Game.Play!);
        play.Command.Choose(play.Command.Members);
        var leader = play.Command.Chosen[0];
        // A bush may stand on the very spot, so that the next one beside it has to do.
        foreach (var beside in new[] { Vector3.Zero, Vector3.Right, Vector3.Back, Vector3.Left, Vector3.Forward })
        {
            play.Command.MoveTo(OnGround(play, place with { Y = leader.Spot.Metres().Y } + beside * 3), runs: true);
            if (leader.Task is not null) break;
        }
        if (leader.Task is null) throw new InvalidOperationException($"There is no way from {leader.Spot.Metres()} to {place}.");
        for (var ends = play.Seconds + seconds; _tour.Scene == scene && scene.Play == play && play.Squad.Any(soldier => soldier.Task is not null);)
        {
            if (play.Seconds > ends) throw new InvalidOperationException($"The squad is still at {leader.Spot.Metres()} on its way to {place}.");
            await Pictures(1);
        }
        GD.Print($"TACTICS_PLAY_WENT from={scene.Setup.Name} now={_tour.Scene?.Setup.Name ?? "world map"} at={_tour.Scene?.Play?.Command.Members[0].Spot.Metres()} after={play.Seconds:f0}s");
    }

    /// <summary>The ground at a place: the first below a height or, where the land is higher than that, the first above it.</summary>
    private static TacticsSpot OnGround(TacticsPlay play, Vector3 place)
    {
        const float Step = 1, Highest = 200;
        var height = play.Command.Chosen[0].Bearing.Height;
        for (var up = 0f; up <= Highest; up += Step)
            if (play.Board.TryLand((place + Vector3.Up * up).Units(), height, out var foothold)) return foothold.Spot;
        throw new InvalidOperationException($"Nobody can stand at {place}.");
    }

    /// <summary>What a mission shows at its beginning comes a moment after the last window is closed.</summary>
    private async Task Track()
    {
        if (_pictures is null) throw new InvalidDataException("No campaign camera file.");
        var talk = await RequestTalk();
        var hand = Game.Hand;
        var wasAbove = hand.IsAbove;
        var screen = GetViewport();
        var layers = screen.CanvasCullMask;
        var viewer = new Camera3D { Near = .07f, Far = 4000 };
        AddChild(viewer);
        try
        {
            if (wasAbove) hand.SwitchView();
            hand.Observer = viewer;
            screen.CanvasCullMask = 0;
            foreach (var soldier in Game.Play!.Squad)
                GD.Print($"OPENNV_CAMERA_MEMBER slot={soldier.Slot} body={Game.People.PlaceOf(soldier)}");
            if (talk is not null) _observeTalk = () => talk.Observe(viewer);
            await RegionalCamera.Run(_pictures, viewer, Vector3.Zero);
            talk?.Finish();
        }
        finally
        {
            _observeTalk = null;
            hand.Observer = null;
            screen.CanvasCullMask = layers;
            if (wasAbove) hand.SwitchView();
            hand.Camera.MakeCurrent();
            viewer.QueueFree();
        }
    }

    /// <summary>
    /// The optional dialogue shot starts with the same order as "talk SLOT". The speech
    /// name asserts what that actor offers right now. It cannot fire a trigger, change an
    /// assignment or select a response from several alternatives.
    /// </summary>
    private async Task<TalkObservation?> RequestTalk()
    {
        var slotText = System.Environment.GetEnvironmentVariable("OPENNV_TACTICS_TALK_SLOT");
        var speech = System.Environment.GetEnvironmentVariable("OPENNV_TACTICS_TALK_SPEECH");
        if (string.IsNullOrEmpty(slotText) && string.IsNullOrEmpty(speech)) return null;
        if (!int.TryParse(slotText, NumberStyles.None, CultureInfo.InvariantCulture, out var slot) || slot <= 0 || string.IsNullOrWhiteSpace(speech))
            throw new InvalidDataException("The talk shot requires a positive OPENNV_TACTICS_TALK_SLOT and OPENNV_TACTICS_TALK_SPEECH.");
        var scene = Game;
        var setup = scene.Setup;
        var play = scene.Play!;
        static bool Same(string? a, string b) => string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
        if (scene.Windows.IsOpen || play.Story.Windows.Count != 0 || play.Story.End is not null)
            throw new InvalidOperationException("The mission is still in a window or has already ended.");
        var resident = setup.Mission.Actors.SingleOrDefault(a => a.Placed.Slot == slot)?.Placed;
        if (resident is null || play.Soldier(slot) is not { IsHere: true } target || target.Sheet.Player == TacticsPlay.Human ||
            !Same(target.SaysWhenAsked, speech) || scene.People.Speaker(slot) is not { } body)
            throw new InvalidOperationException($"{setup.Name} slot {slot} does not currently offer {speech}.");
        var row = setup.Voices.Speeches.SingleOrDefault(s => Same(s.Speech.Name, speech));
        if (row is not { Speech.InWindow: true, Lines: [{ Voice: { Length: > 0 } file } line] } ||
            !row.Speakers.Any(speaker => Same(resident.Tag ?? resident.Name, speaker)) ||
            !Same(setup.VoiceOf(line.Key), file) || !setup.Content.Install.Has(file))
            throw new InvalidDataException($"{setup.Name} slot {slot} has no unambiguous recorded response for {speech}.");
        var members = play.Command.Members.Where(member => member.IsHere).ToArray();
        if (members.Length == 0 || members.Any(member => play.AreEnemies(member, target)))
            throw new InvalidOperationException("A squad member cannot approach this actor as a friend.");
        var stage = scene.GetChildren().OfType<TacticsSoundstage>().Single();
        // The permanent player is added in TacticsSoundstage._Ready. Other effects
        // are transient, autoplaying children, and never count as a voice here.
        var voice = stage.GetChildren().OfType<AudioStreamPlayer>().Single(player => !player.Autoplay);
        GD.Print($"OPENNV_TALK_ORDER mission={setup.Name} slot={slot} actor={resident.Name} speech={speech} key={line.Key} voice={file} source={body.SpeaksWith} feet={body.Node.GlobalPosition}");
        play.Command.Choose(members);
        play.Command.Touch(slot);
        var start = play.Seconds;
        for (var frame = 0; frame < 5400; frame++)
        {
            await Pictures(1);
            if (Game != scene || scene.Play != play || !target.IsHere || !Same(target.SaysWhenAsked, speech) || scene.People.Speaker(slot) != body)
                throw new InvalidOperationException("The mission, speaker or available response changed during the approach.");
            if (scene.Windows.IsOpen)
            {
                if (!play.Story.Windows.TryPeek(out var window) || window.Kind != TacticsWindowKind.Speech ||
                    window.Speaker != slot || window.Texts is not [var spoken] || !Same(spoken, line.Key))
                    throw new InvalidOperationException($"Another interaction opened before slot {slot} said {line.Key}.");
                GD.Print($"OPENNV_TALK_WINDOW mission={setup.Name} slot={slot} key={spoken} draw={Engine.GetFramesDrawn()} position={body.Node.GlobalPosition} face={body.FacePosition} direction={body.Facing}");
                return new(scene, body, slot, voice, file);
            }
            if (play.Seconds - start > 90 || play.Story.End is not null || frame > 5 && members.All(m => m.Task is null)) break;
        }
        throw new InvalidOperationException($"The squad could not reach slot {slot} for {speech}.");
    }

    /// <summary>Read the selected body's rendered mouth and actual audio clock after
    /// the game's scripts. No speech is synthesized or replayed by the audit.</summary>
    private sealed class TalkObservation(TacticsScene scene, ITacticsBody body, int slot, AudioStreamPlayer voice, string file)
    {
        private readonly (MeshInstance3D Part, int Channel)[] _mouth = MouthOf(body);
        private readonly double _latency = AudioServer.GetOutputLatency();
        private string? _failure;
        private AudioStreamMP3? _source;
        private double _elapsed, _heard;
        private int _frames, _audible, _visible, _moving;
        private float _peak, _last;
        private bool _ended;

        private static (MeshInstance3D, int)[] MouthOf(ITacticsBody actor)
        {
            var names = default(ClassicMouth).Shapes.Select(row => row.Shape).ToHashSet(StringComparer.Ordinal);
            return [.. from part in actor.Node.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>()
                       where part.Mesh is ArrayMesh
                       from channel in Enumerable.Range(0, part.GetBlendShapeCount())
                       where names.Contains(((ArrayMesh)part.Mesh).GetBlendShapeName(channel).ToString())
                       select (part, channel)];
        }

        internal void Observe(Camera3D camera)
        {
            if (_failure is not null || _ended) return;
            try
            {
                if (scene.People.Speaker(slot) != body || scene.Play?.Story.Windows.FirstOrDefault()?.Speaker != slot)
                    throw new InvalidDataException("The selected speaker left the active conversation.");
                if (!voice.Playing)
                {
                    _ended = _source is not null;
                    return;
                }
                var mixed = voice.GetPlaybackPosition();
                var heard = mixed + AudioServer.GetTimeSinceLastMix() - _latency;
                if (_source is null)
                {
                    if (voice.Stream is not AudioStreamMP3 mp3 || !mp3.Data.AsSpan().SequenceEqual(scene.Setup.Content.Install.Read(file)))
                        throw new InvalidDataException("The playing voice does not match this mission's recorded line.");
                    _source = mp3;
                    GD.Print(FormattableString.Invariant($"OPENNV_TALK_AUDIO slot={slot} frame={_frames} draw={Engine.GetFramesDrawn()} mixed={mixed:F6} latency={_latency:F6} length={mp3.GetLength():F6}"));
                }
                if (voice.Stream != _source || !double.IsFinite(heard)) throw new InvalidDataException("The recorded voice changed during the shot.");
                if (heard < 0) return;
                _heard = Math.Max(_heard, heard);
                if (_audible++ == 0)
                    GD.Print(FormattableString.Invariant($"OPENNV_TALK_ONSET slot={slot} frame={_frames} draw={Engine.GetFramesDrawn()} audioAtFrame={_heard:F6} startOffset={_elapsed - _heard:F6}"));
                if (!body.Node.IsVisibleInTree() || !camera.IsPositionInFrustum(body.FacePosition)) return;
                _visible++;
                var peak = 0f;
                foreach (var (part, channel) in _mouth)
                    if (part.IsVisibleInTree()) peak = Math.Max(peak, Math.Abs(part.GetBlendShapeValue(channel)));
                _peak = Math.Max(_peak, peak);
                if (Math.Abs(peak - _last) > .001f && _moving++ == 0)
                    GD.Print(FormattableString.Invariant($"OPENNV_TALK_MOUTH slot={slot} frame={_frames} draw={Engine.GetFramesDrawn()} audio={_heard:F6} peak={peak:F4}"));
                _last = peak;
            }
            catch (Exception error) { _failure = error.Message; }
            finally { _frames++; _elapsed += camera.GetProcessDeltaTime(); }
        }

        internal void Finish()
        {
            GD.Print(FormattableString.Invariant($"OPENNV_TALK_END mission={scene.Setup.Name} slot={slot} voice={file} source={body.SpeaksWith} frames={_frames} audible={_audible} inFrame={_visible} changedMouth={_moving} peak={_peak:F4} audio={_heard:F6}"));
            if (_failure is not null) throw new InvalidDataException(_failure);
            if (_visible == 0 || _audible == 0 || _heard <= 0)
                throw new InvalidDataException("No tracked frames with both the actor and the recorded line.");
            if (body.SpeaksWith == "face" && _moving == 0)
                throw new InvalidDataException("The speaker exposes a face but no visible mouth movement was measured.");
        }
    }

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

    /// <summary>A mission tells the world map that it is done as soon as it is won, and ends when the squad has heard about it.</summary>
    private void End(TacticsStory story)
    {
        foreach (var done in Game.Setup.Mission.Rules.SelectMany(rule => rule.Actions).OfType<TacticsAction.CompleteMission>()) story.ForCampaign.Add(new(TacticsNewsKind.Complete, done.Mission ?? ""));
        story.End = "World Map";
    }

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
        GD.Print($"TACTICS_PLAY_SEE {Game.Setup.Name} {play.Seconds:f1}s window={Game.Windows.IsOpen} end={play.Story.End ?? "none"} open={play.Board.Gates.Count(gate => gate.IsOpen)} pointed={Game.Hand.Pointed.Target} {Game.Hand.Pointed.Spot.Metres()} cut={Game.Hand.CutHeight}");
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
