using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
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

    private readonly TacticsSetup _setup;
    private readonly TacticsWorld _world;
    private readonly TacticsPeople _people = new() { Name = "People" };
    private readonly TacticsFittings _fittings = new() { Name = "Fittings" };
    private readonly TacticsMarks _marks = new() { Name = "Marks" };
    private readonly TacticsSoundstage _sounds;
    private readonly TacticsControls _controls;
    private readonly TacticsJourney _journey;
    private readonly HashSet<string> _toldUnsupported = [];
    private readonly Dictionary<int, TacticsActor> _actors;
    private TacticsBodyMaker _maker = null!;
    private bool _paused;

    internal TacticsPlay? Play { get; private set; }
    internal TacticsHand Hand { get; }
    internal TacticsPeople People => _people;
    internal TacticsWindows Windows { get; }

    /// <summary>The player wants something that goes beyond this mission: save, load, again, finish or leave.</summary>
    internal event Action<string>? Asked;

    /// <param name="journey">What went before, and what hears of everything that matters beyond this mission.</param>
    internal TacticsScene(TacticsSetup setup, TacticsJourney journey, bool atEyeLevel)
    {
        (_setup, _journey) = (setup, journey);
        _actors = setup.Mission.Actors.ToDictionary(actor => actor.Placed.Slot);
        _world = new(setup.World);
        _sounds = new(setup);
        Windows = new(setup, _sounds, journey);
        _controls = new(Elsewhere, Windows.Say);
        Windows.Asked += Do;
        Hand = new(_controls, TacticsKeys.Read(setup.Content.Install), atEyeLevel);
        foreach (var part in new Node[] { _world, _fittings, _people, _marks, _sounds, Hand, Windows }) AddChild(part);
    }

    internal TacticsSetup Setup => _setup;

    /// <summary>Does what a key or a button asks for, by the name the game has for it.</summary>
    internal void Do(string function) => _controls.Do([function]);

    /// <summary>Gives everybody a body and begins, or goes on where the mission was saved. Bodies take long, so somebody can be told how far it is.</summary>
    internal async Task Begin(TacticsBodyMaker maker, Action<int, int> progress, TacticsSave? saved)
    {
        const ulong MillisecondsEachPicture = 60;
        _maker = maker;
        var play = NewPlay();
        var steps = _setup.Mission.Fixtures.Select(fixture => (Action)(() => _fittings.Add(maker, fixture))).Concat(_world.Doors.Values.Select(door => (Action)(() => door.Take(maker)))).Concat(play.Soldiers.Select(soldier => (Action)(() => Embody(maker, soldier)))).ToArray();
        var begun = Time.GetTicksMsec();
        for (var step = 0; step < steps.Length; step++)
        {
            steps[step]();
            if (Time.GetTicksMsec() - begun < MillisecondsEachPicture) continue;
            progress(step, steps.Length);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            begun = Time.GetTicksMsec();
        }
        foreach (var what in maker.StillMissing) GD.Print($"OPENNV_TACTICS_NO_MODEL {what}");
        if (saved is not null)
        {
            GoOn(saved);
            return;
        }
        _journey.Arrive(play, _setup.Name);
        Take(play);
        Windows.Brief();
    }

    /// <summary>Whoever is in the squad looks the same in every mission. The others are described by the mission itself.</summary>
    private void Embody(TacticsBodyMaker maker, TacticsSoldier soldier)
    {
        var actor = soldier.Sheet.Player == TacticsPlay.Human ? _setup.Content.Actor(soldier.Sheet.File) : _actors[soldier.Slot];
        if (soldier.Sheet.Player == TacticsPlay.Human) actor = actor with { Placed = actor.Placed with { Slot = 0 } };
        _people.Add(soldier, maker.For(actor), actor.Hands.Armour?.Placed.Sprite);
    }

    /// <summary>Begins the mission once more. The journey has to stand as it did before it.</summary>
    internal void Restart()
    {
        var play = NewPlay();
        _journey.Arrive(play, _setup.Name);
        Take(play);
    }

    /// <summary>Goes on where this mission was saved, with the same squad.</summary>
    internal void GoOn(TacticsSave saved)
    {
        var play = NewPlay();
        play.Restore(saved);
        Take(play);
    }

    private TacticsPlay NewPlay()
    {
        var play = _setup.Begin((ulong)DateTime.UtcNow.Ticks, what => GD.PushWarning($"OPENNV_TACTICS_MISSING {what}"));
        play.Command.Choose(play.Command.Members);
        play.Turns.Choose(_journey.FightMode);
        return play;
    }

    /// <summary>Shows another play of this mission from now on.</summary>
    private void Take(TacticsPlay play)
    {
        Play = play;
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
        if (Play is null) return;
        if (!_paused && !Windows.IsOpen) Play.Advance(Math.Min(delta, LongestStep));
        _journey.Listen(Play, _setup.Name);
        foreach (var happening in Play.TakeHappenings()) Hear(Play, happening);
        Windows.Advance(delta);
        // A window may have begun the mission again or loaded another.
        var play = Play;
        Hand.Advance(delta, !Windows.IsOpen);
        _world.CutAbove(Hand.CutHeight);
        _world.ShowSky(!Hand.IsAbove);
        _fittings.CutAbove(Hand.CutHeight);
        _people.Advance(delta, Hand.Camera, Hand.CutHeight);
        _marks.Advance(play, _people, Hand.IsAbove);
        Windows.Point(Windows.IsOpen ? "" : Told(play, Hand.Pointed), Hand.PointedAt);
        foreach (var what in play.Story.Unsupported)
            if (_toldUnsupported.Add(what)) GD.PushWarning($"OPENNV_TACTICS_UNSUPPORTED {what}");
    }

    private void Hear(TacticsPlay play, TacticsHappening happening)
    {
        _people.Hear(happening);
        _sounds.Hear(happening, play);
        switch (happening)
        {
            case TacticsAttacked attack: Mark(play, attack.Target, attack.Hit ? attack.Harm.ToString() : "miss", attack.Critical ? TacticsArt.Bright : attack.Hit ? TacticsArt.Bad : TacticsArt.Pale); break;
            case TacticsInjured injured: Mark(play, injured.Soldier, _setup.Content.Texts["combat"][injured.Injury.HasFlag(TacticsInjury.KnockedOut) ? "POPUP_knockOut" : $"POPUP_injury{injured.Part}"] ?? injured.Injury.ToString(), TacticsArt.Bright); break;
            case TacticsBlasted blast: Mark(play, blast.Target, blast.Harm.ToString(), TacticsArt.Bad); break;
            case TacticsSpoke spoke when play.Soldier(spoke.Soldier) is { } speaker && _people.IsShown(speaker): _marks.Speech(_people.PlaceOf(speaker), _setup.TextOf(spoke.Text)); break;
            case TacticsGateMoved moved when _world.Doors.TryGetValue(moved.Gate, out var door): door.Move(moved.Open, Nearest(play, door.Place)); break;
            case TacticsSearched searched:
                _fittings.Show(_maker, play);
                // What lay on the ground by itself is in somebody's pack already.
                if (play.Store(searched.Slot) is not null || play.Soldier(searched.Slot) is not null) Windows.OpenBag(play.Soldier(searched.Soldier)!, searched.Slot);
                break;
            case TacticsTalked talked when play.Soldier(talked.Slot) is { Sheet: var host } && (host.Trades || host.Duty == TacticsDuty.Recruiter): Windows.Meet(play.Soldier(talked.Soldier)!, play.Soldier(talked.Slot)!); break;
            case TacticsTurnBegan { Soldier: { } slot } when play.Soldier(slot) is { } next && _people.IsShown(next): Hand.LookAt(next.Spot.Metres()); break;
            case TacticsTurnsEnded: Windows.Say("The fight is over"); break;
            case TacticsDropped: _fittings.Show(_maker, play); break;
            case TacticsRefused refused: Report(play, refused.Soldier, Why(refused.Why)); break;
            case TacticsSkillUsed used: Report(play, used.Soldier, $"{used.Skill} {(used.Worked ? "worked" : "failed")}"); break;
            case TacticsDied died: Windows.Say($"{_setup.NameOf(play.Soldier(died.Soldier)!.Sheet.Name)} is dead"); break;
            case TacticsLookHere look when play.Tagged(look.Tag).FirstOrDefault() is { } there: Hand.LookAt(there.Spot.Metres()); break;
        }
    }

    /// <summary>What one of the squad has to say. Nobody hears what others mutter.</summary>
    private void Report(TacticsPlay play, int slot, string text)
    {
        if (play.Soldier(slot) is { Sheet.Player: TacticsPlay.Human } soldier) Windows.Say($"{_setup.NameOf(soldier.Sheet.Name)}: {text}");
    }

    private static Vector3 Nearest(TacticsPlay play, Vector3 place) => play.Soldiers.Where(soldier => soldier.IsHere).Select(soldier => soldier.Spot.Metres()).MinBy(spot => spot.DistanceSquaredTo(place));

    private void Mark(TacticsPlay play, int soldier, string text, Color colour)
    {
        if (play.Soldier(soldier) is { } hurt && _people.IsShown(hurt)) _marks.Number(_people.PlaceOf(hurt), text, colour);
    }

    /// <summary>What there is to know of whatever is pointed at.</summary>
    private string Told(TacticsPlay play, TacticsPointed at)
    {
        if (at.Target != TacticsTarget.Person || play.Soldier(at.Slot) is not { } soldier) return _controls.Skill?.ToString() ?? "";
        var name = _setup.NameOf(soldier.Sheet.Name);
        if (soldier.IsDead) return $"{name}, dead";
        if (!_controls.IsFoe(soldier) || play.Command.Chosen is not [var first, ..]) return name;
        var aims = _controls.Aims || !Hand.IsAbove;
        return $"{name}  {play.Fight.ChanceToHit(first, soldier, aims ? at.Part : TacticsBodyPart.Torso)} %{(aims ? $"  {at.Part}" : "")}";
    }

    private static string Why(TacticsRefusal why) => why switch
    {
        TacticsRefusal.NoWay => "there is no way there",
        TacticsRefusal.Locked => "it is locked",
        TacticsRefusal.NoWeapon => "I have nothing to fight with",
        TacticsRefusal.NoAmmunition => "I have no rounds for this",
        TacticsRefusal.TooFar => "it is too far away",
        TacticsRefusal.NotSeen => "I cannot see them",
        TacticsRefusal.TooHeavy => "I cannot carry more",
        TacticsRefusal.WrongStance => "there is no room for that",
        TacticsRefusal.NoKit => "I need a kit for that",
        TacticsRefusal.NoPoints => "I have too few action points left",
        TacticsRefusal.NotNow => "not now",
        TacticsRefusal.Crippled => "I cannot walk",
        _ => "that will not work",
    };

    /// <summary>What belongs to the mission as a whole and not to the squad.</summary>
    private bool Elsewhere(string function)
    {
        switch (function)
        {
            case "pause": _paused = !_paused; Windows.Say(_paused ? "Paused" : "On we go"); return true;
            case "fightMode":
                _journey.FightMode = (TacticsFightMode)(((int)_journey.FightMode + 1) % Enum.GetValues<TacticsFightMode>().Length);
                Play!.Turns.Choose(_journey.FightMode);
                Windows.Say($"Fights: {TacticsWindows.Named(_journey.FightMode)}");
                return true;
            case "view": Hand.SwitchView(); return true;
            case "inventory":
                if (Play!.Command.Chosen is [var first, ..]) Windows.OpenBag(first, null);
                return true;
            case "save" or "quickSave": Asked?.Invoke("save"); return true;
            case "load" or "quickLoad": Asked?.Invoke("load"); return true;
            case "again" or "finish" or "leave": Asked?.Invoke(function); return true;
            case "menu": Windows.OpenMenu(); return true;
            default: return Hand.Do(function);
        }
    }
}
