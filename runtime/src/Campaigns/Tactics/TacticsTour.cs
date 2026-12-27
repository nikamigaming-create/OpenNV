using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Campaigns.Tactics.Screens;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A whole game of Tactics: one mission after another with the world map between them.</summary>
internal sealed partial class TacticsTour : Node
{
    private const string WonAll = "Win Screen";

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
        _journey.Begin(companions ?? TacticsSetup.CompanionsOf(mission));
        return Enter(mission, null);
    }

    private async Task Enter(string mission, TacticsSave? saved)
    {
        ClearStage();
        _curtain.Begin();
        if (saved is null) _before = _journey.Save();
        var squad = saved?.Squad ?? _journey.Squad.ToArray();
        var setup = await Task.Run(() => TacticsSetup.Read(_content, mission, squad, _scenery));
        var scene = new TacticsScene(setup, _journey, _desk, _atEyeLevel) { Name = "TacticsScene" };
        AddChild(scene);
        scene.Asked += function => Answer(function);
        await scene.Begin(_maker, static (_, _) => { }, saved);
        Scene = scene;
        _curtain.Hide();
    }

    private void ClearStage()
    {
        Scene?.QueueFree();
        _desk.Pages.Close();
        (Scene, Atlas) = (null, null);
    }

    private async Task ShowMap()
    {
        ClearStage();
        _curtain.Begin();
        if (_map is null)
        {
            using var painting = await Task.Run(() => TacticsAtlas.Paint(_content.Install, _content.Campaign.File));
            _map = ImageTexture.CreateFromImage(painting);
        }
        _roads ??= await Task.Run(() => new TacticsRoads(TacticsProvince.Read(_content.Install, _content.Campaign)));
        Atlas = new(_desk.Pieces, _journey, _roads, _map, pointer => _desk.Pointing = pointer, OpenMenu);
        Atlas.Arrived += place => Do(() => Enter(place.File, null));
        _desk.Pages.Show(Atlas);
        _curtain.Hide();
    }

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
        _journey.Return(scene.Play!, scene.Setup.Name);
        if (scene.Play!.Story.End == WonAll || !_journey.IsPartOf(scene.Setup.Name))
        {
            Left?.Invoke();
            return Task.CompletedTask;
        }
        return _journey.Next is { } next ? Enter(next.File, null) : ShowMap();
    }

    private void Save()
    {
        if (_saveFile is null || Scene?.Play?.Story.End is not null)
        {
            Scene?.Windows.Say(_content.Texts["reason"]["log_cannotDoThat"] ?? "");
            return;
        }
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
        _before = save.Before;
        _journey.Restore(save.Journey);
        if (save.Mission is not { } mission) await ShowMap();
        else if (Scene is { } scene && scene.Setup.Name == mission.Mission && TacticsGameSave.AreSame(scene.Setup.Squad, mission.Squad)) scene.GoOn(mission);
        else await Enter(mission.Mission, mission);
        Scene?.Windows.Say(_desk.Pieces.Text("log_gameLoaded"));
    }
}
