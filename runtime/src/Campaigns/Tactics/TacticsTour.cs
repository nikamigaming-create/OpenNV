using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Campaigns.Tactics.Screens;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A whole game of Tactics: one mission after another with the world map between them.</summary>
internal sealed partial class TacticsTour : Node
{
    private const string WonAll = "Win Screen";
    // Nobody sees how evenly the pictures come while a painting hides everything.
    private const ulong MillisecondsBehindCurtain = 60;

    private readonly TacticsContent _content;
    private readonly TacticsBodyMaker _maker;
    private readonly TacticsSceneryTable? _scenery;
    private readonly string? _saveFile;
    private readonly bool _atEyeLevel;
    private readonly TacticsJourney _journey;
    private readonly TacticsDesk _desk;
    private readonly TacticsWait _curtain;
    private TacticsSavedJourney _before;
    private Texture2D? _map;
    private TacticsRoads? _roads;
    private bool _changes;

    /// <summary>The mission that is played. Null on the world map.</summary>
    internal TacticsScene? Scene { get; private set; }
    internal TacticsAtlas? Atlas { get; private set; }
    internal TacticsJourney Journey => _journey;

    /// <summary>The player has had enough, or the story is over.</summary>
    internal event Action? Left;

    /// <param name="saveFile">Where the game is kept. Null when it cannot be.</param>
    internal TacticsTour(TacticsContent content, TacticsBodyMaker maker, string? saveFile, bool atEyeLevel)
    {
        (_content, _maker, _saveFile, _atEyeLevel) = (content, maker, saveFile, atEyeLevel);
        _journey = new(content.Campaign, new(content));
        _before = _journey.Save();
        _scenery = maker.Assets is null ? null : TacticsSceneryTable.Read(Godot.FileAccess.GetFileAsBytes("res://" + TacticsSceneryTable.Path));
        AddChild(_desk = new(content));
        AddChild(_curtain = new(_desk.Pieces.Art));
    }

    /// <summary>Goes on where the game was saved, or begins with a mission.</summary>
    /// <param name="companions">The files of those who come along. Null when the mission says who does.</param>
    internal Task Begin(string mission, IReadOnlyList<string>? companions = null)
    {
        if (_saveFile is not null && File.Exists(_saveFile)) return Load();
        _journey.Begin(companions ?? TacticsMissionSetup.CompanionsOf(mission));
        return Enter(mission, null);
    }

    /// <param name="arrivals">How the squad comes in. Null when it comes from the world map or from a save.</param>
    private async Task Enter(string mission, TacticsSave? saved, IReadOnlyList<TacticsArrival>? arrivals = null)
    {
        ClearStage();
        _curtain.Begin();
        if (saved is null) _before = _journey.Save();
        await Raise(mission);
        var scene = await Place(mission, saved?.Squad ?? [.. _journey.Squad], arrivals ?? []);
        var play = await Task.Run(scene.NewPlay);
        await Carry(scene.Embody(_maker, play), MillisecondsBehindCurtain);
        foreach (var what in _maker.StillMissing) GD.Print($"OPENNV_TACTICS_NO_MODEL {what}");
        if (saved is not null) scene.GoOn(saved);
        else scene.Start(play);
        SettleCountry(scene);
        Scene = scene;
        _curtain.Hide();
    }

    /// <summary>Sets up a mission with all that stands round it, in the land if it lies in the stretch that is built.</summary>
    private async Task<TacticsScene> Place(string mission, IReadOnlyList<TacticsTraveller> squad, IReadOnlyList<TacticsArrival> arrivals)
    {
        if (InCountry(mission, out var town)) return Stage(SetupOf(town) with { Squad = squad, Arrivals = arrivals }, _country!.Around(town));
        var setup = await Task.Run(() => TacticsMissionSetup.Read(_content, mission, squad, _scenery));
        var world = new TacticsWorld(setup.World);
        var scene = Stage(setup, world);
        scene.AddChild(world);
        await Carry(world.Furnish(_maker, setup.Mission.Fixtures), MillisecondsBehindCurtain);
        return scene;
    }

    private TacticsScene Stage(TacticsSetup setup, ITacticsSurroundings surroundings)
    {
        var scene = new TacticsScene(setup, surroundings, _journey, _desk, _atEyeLevel) { Name = "TacticsScene" };
        AddChild(scene);
        scene.Asked += function => Answer(function);
        return scene;
    }

    /// <summary>Does one step after the other, and lets a picture come whenever they have taken so long.</summary>
    private async Task Carry(IEnumerable<Action> steps, ulong milliseconds)
    {
        var begun = Time.GetTicksMsec();
        foreach (var step in steps)
        {
            step();
            if (Time.GetTicksMsec() - begun < milliseconds) continue;
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            begun = Time.GetTicksMsec();
        }
    }

    private void ClearStage()
    {
        ForgetNext();
        Scene?.QueueFree();
        _desk.Pages.Close();
        (Scene, Atlas) = (null, null);
    }

    private async Task ShowMap()
    {
        ClearStage();
        _curtain.Begin();
        PutAway();
        if (_map is null)
        {
            using var painting = await Task.Run(() => TacticsAtlas.Paint(_content.Install, _content.Campaign.File));
            _map = ImageTexture.CreateFromImage(painting);
        }
        Atlas = new(_desk.Pieces, _journey, await Roads(), _map, pointer => _desk.Pointing = pointer, OpenMenu);
        Atlas.Arrived += place => Do(() => Enter(place.File, null));
        _desk.Pages.Show(Atlas);
        _curtain.Hide();
    }

    private async Task<TacticsRoads> Roads() => _roads ??= await Task.Run(() => new TacticsRoads(TacticsProvince.Read(_content.Install, _content.Campaign)));

    private void OpenMenu()
    {
        _desk.Pointing = TacticsPointing.Plain;
        _desk.Pages.Lay(new TacticsGameMenu(_desk.Pieces, function =>
        {
            _desk.Pages.Back();
            Answer(function);
        }, _desk.Pages.Back));
    }

    private void Answer(string function)
    {
        switch (function)
        {
            case "save": Save(); break;
            case "load": Do(Load); break;
            case "help" or "options": GD.PushWarning($"OPENNV_TACTICS_MISSING {function}"); break;
            case "finish": Do(Finish); break;
            case "leave": Left?.Invoke(); break;
            case "again":
                _journey.Restore(_before);
                Scene!.Restart();
                break;
            default: throw new ArgumentException($"Nobody knows how to {function}.");
        }
    }

    /// <summary>Does something that takes more than one picture. While it does, nothing else can begin.</summary>
    private async void Do(Func<Task> change)
    {
        if (_changes) return;
        _changes = true;
        try
        {
            await change();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_TACTICS_FAILED {error}");
            Left?.Invoke();
        }
        _changes = false;
    }

    /// <summary>The mission is over and the squad comes back from it.</summary>
    private Task Finish()
    {
        var scene = Scene!;
        if (scene.Setup is TacticsAfieldSetup) return LeaveCountry(scene);
        _journey.Return(scene.Play!, scene.Setup.Name);
        if (scene.Play!.Story.End == WonAll || !_journey.IsPartOf(scene.Setup.Name))
        {
            Left?.Invoke();
            return Task.CompletedTask;
        }
        if (_journey.Next is { } next) return Enter(next.File, null);
        return _journey.Squad.Count > 0 && Stretch(scene.Setup.Name) is { } stretch ? WalkOn(scene, stretch) : ShowMap();
    }

    private void Save()
    {
        if (_saveFile is null || Scene?.Play?.Story.End is not null)
        {
            Scene?.Windows.Say(_content.Texts["reason"]["log_cannotDoThat"] ?? "");
            return;
        }
        if (Scene is { Setup: TacticsAfieldSetup } afield) Locate(afield);
        var mission = Scene is { Play: { } play } scene ? play.Save(scene.Setup.Name, scene.Setup.Squad) : null;
        new TacticsGameSave(TacticsGameSave.CurrentVersion, _before, _journey.Save(), mission).Write(_saveFile);
        Scene?.Windows.Say(_desk.Pieces.Text("log_gameSaved"));
    }

    private async Task Load()
    {
        if (_saveFile is null || !File.Exists(_saveFile))
        {
            Scene?.Windows.Say(_desk.Pieces.Text("quickSave_noFile"));
            return;
        }
        var save = TacticsGameSave.Read(_saveFile, _content);
        ForgetNext();
        _before = save.Before;
        _journey.Restore(save.Journey);
        if (save.Mission is not { } mission) await ShowMap();
        else if (Scene is { } scene && scene.Setup.Name == mission.Mission && TacticsGameSave.AreSame(scene.Setup.Squad, mission.Squad)) scene.GoOn(mission);
        else await Enter(mission.Mission, mission);
        Scene?.Windows.Say(_desk.Pieces.Text("log_gameLoaded"));
    }
}
