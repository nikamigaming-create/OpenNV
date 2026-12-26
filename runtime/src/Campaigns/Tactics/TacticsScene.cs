using Godot;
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
    private readonly TacticsMarks _marks = new() { Name = "Marks" };
    private readonly TacticsSoundstage _sounds;
    private readonly TacticsControls _controls;
    private readonly string? _saveFile;
    private readonly HashSet<string> _toldUnsupported = [];
    private bool _paused;

    internal TacticsPlay? Play { get; private set; }
    internal TacticsHand Hand { get; }
    internal TacticsPeople People => _people;
    internal TacticsWindows Windows { get; }

    /// <summary>The player wants to do without this mission from now on.</summary>
    internal event Action? Left;

    /// <param name="saveFile">Where the mission is kept. Null when it cannot be.</param>
    internal TacticsScene(TacticsSetup setup, string? saveFile, bool atEyeLevel)
    {
        (_setup, _saveFile) = (setup, saveFile);
        _world = new(setup.World);
        _sounds = new(setup);
        Windows = new(setup, _sounds);
        _controls = new(Elsewhere, Windows.Say);
        Windows.Asked += function => _controls.Do([function]);
        Hand = new(_controls, TacticsKeys.Read(setup.Content.Install), atEyeLevel);
        foreach (var part in new Node[] { _world, _people, _marks, _sounds, Hand, Windows }) AddChild(part);
    }

    /// <summary>Gives everybody a body and begins, or goes on where the mission was saved. Bodies take long, so somebody can be told how far it is.</summary>
    internal async Task Begin(TacticsBodyMaker maker, Action<int, int> progress)
    {
        const ulong MillisecondsEachPicture = 60;
        var play = NewPlay();
        var colours = _setup.Mission.Actors.ToDictionary(actor => actor.Placed.Slot, actor => TacticsColours.Of(actor.Dyes));
        var (made, begun) = (0, Time.GetTicksMsec());
        foreach (var soldier in play.Soldiers)
        {
            _people.Add(soldier, maker.Make(soldier, colours.GetValueOrDefault(soldier.Slot)));
            made++;
            if (Time.GetTicksMsec() - begun < MillisecondsEachPicture) continue;
            progress(made, play.Soldiers.Count);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            begun = Time.GetTicksMsec();
        }
        foreach (var sprite in maker.StillPainted) GD.Print($"OPENNV_TACTICS_STILL_PAINTED {sprite}");
        if (_saveFile is not null && File.Exists(_saveFile)) Load();
        else
        {
            Take(play);
            Windows.Brief();
        }
    }

    private TacticsPlay NewPlay()
    {
        var play = _setup.Begin((ulong)DateTime.UtcNow.Ticks, what => GD.PushWarning($"OPENNV_TACTICS_MISSING {what}"));
        play.Command.Choose(play.Command.Members);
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
        ShowThings(play);
    }

    public override void _Process(double delta)
    {
        if (Play is null) return;
        if (!_paused && !Windows.IsOpen) Play.Advance(Math.Min(delta, LongestStep));
        foreach (var happening in Play.TakeHappenings()) Hear(Play, happening);
        Windows.Advance(delta);
        // A window may have begun the mission again or loaded another.
        var play = Play;
        Hand.Advance(delta, !Windows.IsOpen);
        _world.CutAbove(Hand.CutHeight);
        _people.Advance(delta, Hand.Camera);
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
            case TacticsBlasted blast: Mark(play, blast.Target, blast.Harm.ToString(), TacticsArt.Bad); break;
            case TacticsSpoke spoke when play.Soldier(spoke.Soldier) is { } speaker && _people.IsShown(speaker): _marks.Speech(_people.PlaceOf(speaker), _setup.TextOf(spoke.Text)); break;
            case TacticsGateMoved moved when _world.Doors.TryGetValue(moved.Gate, out var door): door.Move(moved.Open, Nearest(play, door.Place)); break;
            case TacticsSearched searched:
                ShowThings(play);
                // What lay on the ground by itself is in somebody's pack already.
                if (play.Store(searched.Slot) is not null || play.Soldier(searched.Slot) is not null) Windows.OpenBag(play.Soldier(searched.Soldier)!, searched.Slot);
                break;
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

    /// <summary>Whatever has been taken up lies there no longer.</summary>
    private void ShowThings(TacticsPlay play)
    {
        foreach (var item in _setup.Mission.Items) _world.Figures.Show(item.Placed.Slot, play.Store(item.Placed.Slot) is not null);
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
        _ => "that will not work",
    };

    /// <summary>What belongs to the mission as a whole and not to the squad.</summary>
    private bool Elsewhere(string function)
    {
        switch (function)
        {
            case "pause": _paused = !_paused; Windows.Say(_paused ? "Paused" : "On we go"); return true;
            case "view": Hand.SwitchView(); return true;
            case "inventory":
                if (Play!.Command.Chosen is [var first, ..]) Windows.OpenBag(first, null);
                return true;
            case "save" or "quickSave": Save(); return true;
            case "load" or "quickLoad": Load(); return true;
            case "again": Take(NewPlay()); return true;
            case "menu": Windows.OpenMenu(); return true;
            case "leave": Left?.Invoke(); return true;
            default: return Hand.Do(function);
        }
    }

    internal void Save()
    {
        if (_saveFile is null || Play!.Story.End is not null)
        {
            Windows.Say("This cannot be saved");
            return;
        }
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(_saveFile))!);
        // Half a file would be worth nothing, so the old one stays until the new one is whole.
        var beside = _saveFile + ".new";
        File.WriteAllBytes(beside, Play.Save(_setup.Name, _setup.Squad).Write());
        File.Move(beside, _saveFile, overwrite: true);
        Windows.Say("Saved");
    }

    internal void Load()
    {
        if (_saveFile is null || !File.Exists(_saveFile))
        {
            Windows.Say("Nothing has been saved");
            return;
        }
        var save = TacticsSave.Read(File.ReadAllBytes(_saveFile));
        if (save.Mission != _setup.Name || !save.Squad.SequenceEqual(_setup.Squad)) throw new InvalidDataException($"This was saved in another mission: {save.Mission}.");
        var play = NewPlay();
        play.Restore(save);
        Take(play);
        Windows.Say("Loaded");
    }
}
