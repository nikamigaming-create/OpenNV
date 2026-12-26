using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private const string FirstTacticsMission = "campaigns/missions/core/mission01.mis";

    private async void LoadTacticsInstall(string installRoot)
    {
        try
        {
            SetLoadingStatus("READING THE MISSION");
            var mission = _options.GetValueOrDefault("tactics-mission", FirstTacticsMission);
            var newVegasRoot = _options.GetValueOrDefault("appearance-data-root");
            var prepared = await Task.Run(() =>
            {
                using var install = new TacticsInstall(installRoot);
                return TacticsWorld.Prepare(install, mission, newVegasRoot);
            });
            var world = new TacticsWorld(prepared, newVegasRoot);
            AddChild(world);
            AddChild(new TacticsWalker(_configuration.Player.DesktopInput, world));
            DismissLoadingScreen();
            GD.Print($"OPENNV_TACTICS_READY mission={mission} tiles={prepared.Mission.Map.Placements.Count} entities={prepared.Mission.Entities.Count} movement=available campaign=unimplemented");
            if (DisplayServer.GetName() == "headless") GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_TACTICS_FAILED {error}");
            GetTree().Quit(1);
        }
    }
}
