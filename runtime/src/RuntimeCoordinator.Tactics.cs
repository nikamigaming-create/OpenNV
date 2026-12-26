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
            SetLoadingStatus("READING THE GAME");
            var mission = _options.GetValueOrDefault("tactics-mission", TacticsSetup.FirstMission);
            var content = await Task.Run(() => new TacticsContent(new TacticsInstall(installRoot)));
            TreeExited += content.Install.Dispose;
            var maker = new TacticsBodyMaker(content.Install, _options.GetValueOrDefault("appearance-data-root"));
            TreeExited += maker.Dispose;
            var tour = new TacticsTour(content, maker, _options.GetValueOrDefault("save-path"), _options.GetValueOrDefault("presentation") == "first-person") { Name = "TacticsTour" };
            AddChild(tour);
            tour.Left += () => GetTree().Quit();
            // From here on the tour says by itself what it is waiting for.
            DismissLoadingScreen();
            await tour.Begin(mission);
            GD.Print($"OPENNV_TACTICS_READY mission={tour.Scene?.Setup.Name ?? "world map"} people={tour.Scene?.Play!.Soldiers.Count} squad={tour.Scene?.Play!.Command.Members.Count}");
            if (DisplayServer.GetName() == "headless") GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_TACTICS_FAILED {error}");
            GetTree().Quit(1);
        }
    }
}
