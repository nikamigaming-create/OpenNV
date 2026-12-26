using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private async void LoadTacticsInstall(string installRoot)
    {
        try
        {
            SetLoadingStatus("READING THE MISSION");
            var mission = _options.GetValueOrDefault("tactics-mission", TacticsSetup.FirstMission);
            var setup = await Task.Run(() => TacticsSetup.Read(new TacticsContent(new TacticsInstall(installRoot)), mission, TacticsSetup.CompanionsOf(mission)));
            TreeExited += setup.Content.Install.Dispose;
            var game = new TacticsScene(setup, _options.GetValueOrDefault("save-path"), _options.GetValueOrDefault("presentation") == "first-person") { Name = "TacticsScene" };
            AddChild(game);
            var maker = new TacticsBodyMaker(setup.Content.Install, _options.GetValueOrDefault("appearance-data-root"));
            TreeExited += maker.Dispose;
            await game.Begin(maker, (made, all) => SetLoadingStatus($"GATHERING THE PEOPLE {made * 10 / all * 10} %"));
            game.Left += () => GetTree().Quit();
            DismissLoadingScreen();
            GD.Print($"OPENNV_TACTICS_READY mission={mission} tiles={setup.Mission.File.Map.Placements.Count} people={game.Play!.Soldiers.Count} squad={game.Play.Command.Members.Count}");
            if (DisplayServer.GetName() == "headless") GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_TACTICS_FAILED {error}");
            GetTree().Quit(1);
        }
    }
}
