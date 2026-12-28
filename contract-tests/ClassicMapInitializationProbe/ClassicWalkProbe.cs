using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Walks of the made-up game's creatures when others stand in the way.</summary>
internal static class ClassicWalkProbe
{
    private const int Goal = 20110, Away = 20120, Player = 20160;

    // The goal has one way in. Somebody steps into it while the walker is under way.
    internal static void Run()
    {
        var game = new ClassicInventedGame();
        var creature = game.AddCreature(hitPoints: 10, skill: 0);
        var gap = ClassicHexGrid.Neighbors(Goal).First();
        var start = Enumerable.Range(0, ClassicHexGrid.Count).First(tile => ClassicHexGrid.Distance(tile, Goal) == 8 && ClassicHexGrid.Distance(tile, gap) == 7);
        foreach (var tile in ClassicHexGrid.Neighbors(Goal).Where(tile => tile != gap).Append(start).Append(Away)) game.Place(creature, tile, team: 1, hitPoints: 10);
        var player = game.Begin(Player, out var restore);
        int Standing(int tile) => player.Level.Objects.TopLevelObjects.Single(row => row.Tile == tile).Serial;
        var (walker, plug) = (Standing(start), Standing(Away));
        player.ActorMotion.Prepare([new(walker + 1, start, Goal, 0)], [])();
        void Walk(int ticks)
        {
            for (var tick = 0; tick < ticks; tick++) player.ActorMotion.Advance(.1);
        }
        Walk(5);
        var stopper = player.Level.Objects.TopLevelObjects.Single(row => row.Serial == plug);
        player.Actors.PreparePlacement(stopper, new(plug + 1, stopper.Pid, gap, 0, true))();
        Walk(100);
        var ended = player.ActorMotion.Pose(walker) ?? throw new InvalidOperationException("The walker never set out.");
        if (ended.Tile == start || ended.Tile == Goal || ended.Remaining.Length != 0 || ended.Destination != ended.Tile || player.ActorMotion.Failures.Count != 0)
            throw new InvalidOperationException("A walk that was cut off did not just end where it was.");
        var path = Path.Combine(Path.GetTempPath(), "opennv-walk-probe-" + Guid.NewGuid().ToString("N") + ".json");
        try
        {
            player.Save(path);
            if (restore(path).ActorMotion.Pose(walker)?.Tile != ended.Tile) throw new InvalidOperationException("A reload moved the walker.");
        }
        finally { File.Delete(path); }
        player.ActorMotion.Prepare([new(walker + 1, ended.Tile, start, 0)], [])();
        Walk(200);
        if (player.ActorMotion.Pose(walker)!.Tile != start) throw new InvalidOperationException("The walker could not go anywhere else afterwards.");
        Console.WriteLine("OPENNV_CLASSIC_WALK_PASS cutOff=true saved=true again=true");
    }
}
