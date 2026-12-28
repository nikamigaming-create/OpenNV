using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Screens;
using OpenNV.Runtime.Campaigns.Tactics.Views;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A mission as somebody plays it: it lets time go by, shows what comes of it and passes on what the player wants.</summary>
internal sealed partial class TacticsScene : Node3D
{
    // A slow picture must not let the mission jump ahead.
    private const double LongestStep = .2;

    private readonly ITacticsSurroundings _world;
    private readonly TacticsPeople _people = new() { Name = "People" };
    private readonly TacticsFittings _fittings = new() { Name = "Fittings" };
    private readonly TacticsMarks _marks = new() { Name = "Marks" };
    private readonly TacticsSoundstage _sounds;
    private readonly TacticsControls _controls;
    private readonly TacticsJourney _journey;
    private readonly TacticsDesk _desk;
    private readonly TacticsGlance _glance;
    private readonly TacticsChronicle _chronicle;
    private readonly TacticsFloats _floats;
    private readonly HashSet<string> _toldUnsupported = [];
    private readonly Dictionary<int, TacticsActor> _actors;
    private readonly TacticsBodyMaker _maker;
    private bool _paused;
    private int _toldExperience;

    internal TacticsSetup Setup { get; private set; }
    /// <summary>Null until the squad is here.</summary>
    internal TacticsPlay? Play { get; private set; }
    internal TacticsHand Hand { get; }
    internal TacticsPeople People => _people;
    internal TacticsWindows Windows { get; }

    /// <summary>The player wants something that goes beyond this mission: save, load, again, finish or leave.</summary>
    internal event Action<string>? Asked;

    /// <summary>Whether time stands still, whatever the player wants.</summary>
    internal bool IsHeld { get; set; }

    /// <param name="world">What stands around the squad here.</param>
    /// <param name="journey">What went before, and what hears of everything that matters beyond this mission.</param>
    internal TacticsScene(TacticsSetup setup, ITacticsSurroundings world, TacticsBodyMaker maker, TacticsJourney journey, TacticsDesk desk, bool atEyeLevel)
    {
        (Setup, _world, _maker, _journey, _desk) = (setup, world, maker, journey, desk);
        _actors = setup.Mission.Actors.ToDictionary(actor => actor.Placed.Slot);
        _people.Ground = _fittings.Ground = _world.Ground;
        _sounds = new(setup, _people);
        Windows = new(setup, _sounds, journey, desk.Pieces);
        _chronicle = new(setup);
        _floats = new(desk.Pieces.Art);
        _controls = new(Elsewhere, key => Windows.Say(_chronicle.Reason(key)), ReportUnsupported);
        _glance = new(setup, _controls);
        Windows.Asked += Do;
        Hand = new(_controls, TacticsKeys.Read(setup.Content.Install), atEyeLevel);
        Windows.Sought += spot => Hand.LookAt(spot.Metres());
        foreach (var part in new Node[] { _fittings, _people, _marks, _sounds, Hand }) AddChild(part);
        foreach (var part in new Control[] { _floats, Windows })
        {
            // They come up with the squad.
            (part.Visible, part.ProcessMode) = (false, ProcessModeEnum.Disabled);
            desk.Frame.AddChild(part);
        }
    }

    public override void _ExitTree()
    {
        _desk.Pointing = TacticsPointing.Plain;
        foreach (var part in new Control[] { _floats, Windows }) part.QueueFree();
    }

    /// <summary>Does what a key or a button asks for, by the name the game has for it.</summary>
    internal void Do(string function) => _controls.Do([function]);

    /// <summary>Gives everybody a body, in steps.</summary>
    internal IEnumerable<Action> Embody(TacticsPlay play) => play.Soldiers.Select(soldier => (Action)(() => Embody(soldier)));

    /// <summary>Begins for a squad that comes from the world map.</summary>
    internal void Start(TacticsPlay play)
    {
        _journey.Arrive(play, Setup.Name);
        Take(play);
        Windows.Brief();
    }

    /// <summary>Lets everybody but the squad take their places as they stand before anything begins, in steps. Nobody looks at them from here yet.</summary>
    internal IEnumerable<Action> Await(TacticsPlay play)
    {
        foreach (var soldier in play.Squad) soldier.IsAway = true;
        yield return () => _people.Take(play);
        foreach (var step in _people.Rouse()) yield return step;
        yield return () => _fittings.Show(_maker, play);
        _people.Visible = false;
    }

    /// <summary>The same for each picture, as somebody sees them who is elsewhere in the land.</summary>
    /// <param name="isNear">Whether they are near enough to make anybody out.</param>
    internal void AdvanceWaiting(double delta, TacticsHand hand, bool isNear)
    {
        // From above one sees only whom the squad knows of.
        _people.Visible = isNear && !hand.IsAbove;
        if (_people.Visible) _people.Advance(delta, hand.Camera, null);
    }

    /// <summary>All the bodies in it, for whoever clears them away.</summary>
    internal IEnumerable<Node3D> Bodies => _people.Bodies;

    /// <summary>The squad walks in from another space, and the player goes on as they did there.</summary>
    /// <param name="moved">Where the beginning of that space lies here.</param>
    internal void ComeIn(TacticsSetup setup, TacticsPlay play, TacticsScene from, Vector3 moved)
    {
        Setup = setup;
        _people.Visible = true;
        var chosen = from.Play!.Command.Chosen;
        // A mission may have some of the squad itself. They come first.
        var squad = from.Play.Command.Members.Where(soldier => soldier.IsHere).Zip(play.Command.Members.TakeLast(setup.Squad.Count)).ToArray();
        foreach (var (before, now) in squad) _people.Welcome(before, from._people, now);
        _journey.Arrive(play, setup.Name);
        Take(play);
        play.Command.Choose(squad.Where(member => chosen.Contains(member.First)).Select(member => member.Second));
        _people.Advance(0, Hand.Camera, null);
        Hand.GoOnFrom(from.Hand, moved);
        Windows.Brief();
    }

    /// <summary>Whoever is in the squad looks the same in every mission. The others are described by the mission itself.</summary>
    private void Embody(TacticsSoldier soldier)
    {
        var actor = soldier.Sheet.Player == TacticsPlay.Human ? Setup.Content.Actor(soldier.Sheet.File) : _actors[soldier.Slot];
        if (soldier.Sheet.Player == TacticsPlay.Human) actor = actor with { Placed = actor.Placed with { Slot = 0 } };
        _people.Add(soldier, _maker.For(actor), actor.Hands.Armour?.Placed.Sprite);
    }

    /// <summary>Begins the mission once more. The journey has to stand as it did before it.</summary>
    internal void Restart()
    {
        var play = NewPlay();
        _journey.Arrive(play, Setup.Name);
        Take(play);
    }

    /// <summary>Goes on where this mission was saved, with the same squad.</summary>
    internal void GoOn(TacticsSave saved)
    {
        var play = NewPlay();
        play.Restore(saved);
        Take(play);
    }

    internal TacticsPlay NewPlay() => NewPlay(Setup);

    /// <summary>Another play of this mission, with nobody in it whom anybody sees yet. It can be made away from the main thread.</summary>
    internal TacticsPlay NewPlay(TacticsSetup setup)
    {
        var play = setup.Begin((ulong)DateTime.UtcNow.Ticks, what => GD.PushWarning($"OPENNV_TACTICS_MISSING {what}"));
        play.Command.Choose(play.Command.Members);
        play.Turns.Choose(_journey.FightMode);
        return play;
    }

    /// <summary>Shows another play of this mission from now on.</summary>
    private void Take(TacticsPlay play)
    {
        (Play, _toldExperience) = (play, play.Story.Experience);
        foreach (var part in new Control[] { _floats, Windows }) (part.Visible, part.ProcessMode) = (true, ProcessModeEnum.Inherit);
        _floats.Clear();
        _sounds.Hush();
        _people.Take(play);
        _controls.Take(play);
        Windows.Take(play);
        Hand.Take(play, _people);
        foreach (var gate in play.Board.Gates)
            if (_world.Doors.TryGetValue(gate.Slot, out var door)) door.Set(gate.IsOpen);
        _fittings.Show(_maker, play);
    }

    public override void _Process(double delta)
    {
        if (Play is null || IsQueuedForDeletion()) return;
        if (!_paused && !IsHeld && !Windows.IsOpen) Play.Advance(Math.Min(delta, LongestStep));
        _journey.Listen(Play, Setup.Name);
        foreach (var happening in Play.TakeHappenings()) Hear(Play, happening);
        TellExperience(Play);
        Windows.Advance(Hand.Outlook(), _controls.Aims, _paused);
        // A window may have ended the mission, begun it again or loaded another.
        if (IsQueuedForDeletion()) return;
        var play = Play;
        Hand.Advance(delta, !Windows.IsOpen);
        _world.Show(Hand.Camera.GlobalPosition, Hand.IsAbove, Hand.CutHeight);
        _fittings.CutAbove(Hand.CutHeight);
        _maker.PoseFixtures(play.Seconds + play.Between * TacticsPlay.Tick);
        _sounds.Advance();
        _people.Advance(delta, Hand.Camera, Hand.CutHeight);
        _marks.Advance(play, _people, Hand.IsAbove, FoePointedAt(play));
        _floats.Advance(delta);
        var edge = Hand.EdgeUnderMouse();
        if (Windows.IsOpen) _desk.Pointing = TacticsPointing.Plain;
        else _desk.Pointing = edge != Vector2I.Zero ? TacticsGlance.Pushing(edge) : _glance.At(play, Hand.Pointed, Hand.IsAbove);
        foreach (var what in play.Story.Unsupported) ReportUnsupported(what);
    }

    /// <summary>Everything that is missing is written down once.</summary>
    private void ReportUnsupported(string what)
    {
        if (_toldUnsupported.Add(what)) GD.PushWarning($"OPENNV_TACTICS_UNSUPPORTED {what}");
    }

    private void TellExperience(TacticsPlay play)
    {
        var gained = play.Story.Experience - _toldExperience;
        if (gained > 0) Windows.Say(_chronicle.Reason("log_gainExperience", ("amount", gained.ToString())));
        _toldExperience = play.Story.Experience;
    }

    private TacticsSoldier? FoePointedAt(TacticsPlay play) =>
        Hand.IsAbove && Hand.Pointed.Target == TacticsTarget.Person && play.Soldier(Hand.Pointed.Slot) is { IsHere: true } soldier && _controls.IsFoe(soldier) ? soldier : null;

    private void Hear(TacticsPlay play, TacticsHappening happening)
    {
        _people.Hear(happening);
        _sounds.Hear(happening, play);
        if (_chronicle.Of(play, happening) is { } told) Tell(play, told);
        switch (happening)
        {
            case TacticsSpoke spoke when play.Soldier(spoke.Soldier) is { } speaker && _people.IsShown(speaker): _floats.Speak(_people.PlaceOf(speaker), Setup.TextOf(spoke.Text)); break;
            case TacticsGateMoved moved when _world.Doors.TryGetValue(moved.Gate, out var door): door.Move(moved.Open, Nearest(play, door.Place)); break;
            case TacticsSearched searched:
                _fittings.Show(_maker, play);
                // What lay on the ground by itself is in somebody's pack already.
                if (play.Store(searched.Slot) is not null || play.Soldier(searched.Slot) is not null) Windows.OpenBag(play.Soldier(searched.Soldier)!, searched.Slot);
                break;
            case TacticsTalked talked when play.Soldier(talked.Slot) is { Sheet: var host } && (host.Trades || host.Duty == TacticsDuty.Recruiter): Windows.Meet(play.Soldier(talked.Soldier)!, play.Soldier(talked.Slot)!); break;
            case TacticsTurnBegan began:
                _desk.Pieces.Clicks.Play(began.IsPlayers ? "yourTurn" : "endTurn");
                if (began.Soldier is { } slot && play.Soldier(slot) is { } next && _people.IsShown(next)) Hand.LookAt(next.Spot.Metres());
                break;
            case TacticsTurnsEnded: _desk.Pieces.Clicks.Play("combatEnd"); break;
            case TacticsDropped: _fittings.Show(_maker, play); break;
            case TacticsLookHere look when play.Tagged(look.Tag).FirstOrDefault() is { } there: Hand.LookAt(there.Spot.Metres()); break;
        }
    }

    private void Tell(TacticsPlay play, TacticsTold told)
    {
        if (told.Log.Length > 0) Windows.Say(told.Log);
        if (told.Above.Length > 0 && play.Soldier(told.Soldier) is { } soldier && _people.IsShown(soldier)) _floats.Rise(_people.PlaceOf(soldier), told.Above);
    }

    private static Vector3 Nearest(TacticsPlay play, Vector3 place) => play.Soldiers.Where(soldier => soldier.IsHere).Select(soldier => soldier.Spot.Metres()).MinBy(spot => spot.DistanceSquaredTo(place));

    /// <summary>What belongs to the mission as a whole and not to the squad.</summary>
    private bool Elsewhere(string function)
    {
        switch (function)
        {
            case "pause": _paused = !_paused; return true;
            case "skilldex": Windows.ToggleSkilldex(); return true;
            case "pipboy": Windows.Toggle(function, () => Windows.OpenPipboy()); return true;
            // The only map there is of open land is that of the world.
            case "pipboyMap" when Setup is TacticsAfieldSetup: Asked?.Invoke("finish"); return true;
            case "pipboyMap": Windows.Toggle(function, () => Windows.OpenPipboy().ShowMap()); return true;
            case "toggleMinimap": Windows.Display.Toggle(); return true;
            case "zoomInMinimap": Windows.Display.Map.Zoom(1); return true;
            case "zoomOutMinimap": Windows.Display.Map.Zoom(-1); return true;
            case "view": Hand.SwitchView(); return true;
            case "inventory":
                if (Play!.Command.Chosen is [var first, ..]) Windows.Toggle(function, () => Windows.OpenBag(first, null));
                return true;
            case "character":
                if (Play!.Command.Chosen is [var shown, ..]) Windows.Toggle(function, () => Windows.OpenCharacter(shown));
                return true;
            case "save" or "quickSave": Asked?.Invoke("save"); return true;
            case "load" or "quickLoad": Asked?.Invoke("load"); return true;
            case "again" or "finish" or "leave": Asked?.Invoke(function); return true;
            case "menu": Windows.Toggle(function, Windows.OpenMenu); return true;
            default: return Hand.Do(function);
        }
    }
}
