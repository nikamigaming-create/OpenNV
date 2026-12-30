using Godot;

public partial class Atlas
{
    private sealed class Wander(IslandRig rig, Vector3 home, int radius, IslandRecords.Grid? grid)
    {
        public Node3D Root => rig.Root;
        public bool Moving { get; private set; }
        public float Walked { get; private set; }
        private readonly Vector3 origin = home;
        private Vector3 position = home;
        private int last = -1, next = -1;
        private float elapsed;
        private readonly Random pick = new(home.GetHashCode());

        public void Tick(float delta, bool inView)
        {
            elapsed += delta;
            if (grid != null && radius > 0 && !Moving && elapsed >= rig.IdleDuration)
            {
                elapsed = 0;
                bool Inside(int i) => grid.Points[i].DistanceTo(origin) <= radius;
                if (next < 0)
                {
                    next = Enumerable.Range(0, grid.Points.Length).Where(Inside)
                        .Where(i => grid.Neighbors[i].Any(Inside)).OrderBy(i => grid.Points[i].DistanceSquaredTo(origin)).FirstOrDefault(-1);
                }
                else
                {
                    var options = grid.Neighbors[next].Where(Inside).ToList();
                    if (options.Count > 1) options.Remove(last);
                    last = next;
                    next = options.Count == 0 ? -1 : options[pick.Next(options.Count)];
                }
                Moving = next >= 0;
            }
            if (grid != null && Moving)
            {
                var destination = grid.Points[next];
                var offset = destination - position;
                var step = position.MoveToward(destination, delta * rig.Stride / rig.Period);
                Walked += position.DistanceTo(step);
                position = step;
                Root.Transform = new(IslandAxis * new Basis(Vector3.Back, Mathf.Atan2(-offset.X, offset.Y)), IslandAxis * position);
                if (position.IsEqualApprox(destination)) { Moving = false; elapsed = 0; }
            }
            if (inView) rig.Sample(Moving, elapsed);
        }
    }

    private static readonly Basis IslandAxis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(Vector3.One / 8192);
    private readonly List<Wander> island = [];
    private readonly List<IslandSurface> movingSurfaces = [];
    private double islandTime;
    private int watchingIsland = -1;
    private void LoadIsland(Landscape map, MorrowindArt art, (float X, float Y) target)
    {
        var records = map.Island;
        foreach (var o in map.Objects.Where(o => records.Npcs.ContainsKey(o.Id) && stops.Any(stop => Math.Abs(o.Pose[0] / 8192 - stop.Value.X) < 2 && Math.Abs(o.Pose[1] / 8192 - stop.Value.Y) < 2)))
        {
            var npc = records.Npcs[o.Id];
            try
            {
                var rig = new IslandRig(art, records, npc, o.Scale);
                var home = new Vector3(o.Pose[0], o.Pose[1], o.Pose[2]);
                var grid = records.Grids.GetValueOrDefault((Mathf.FloorToInt(home.X / 8192), Mathf.FloorToInt(home.Y / 8192)));
                island.Add(new Wander(rig, home, npc.Orders.SequenceEqual(["AI_W"]) ? npc.Radius : 0, grid));
                rig.Root.Transform = new(IslandAxis * new Basis(Vector3.Back, -o.Pose[5]), IslandAxis * home);
                AddChild(rig.Root);
                sightNames[rig.Root] = npc.Id;
            }
            catch (Exception ex) { GD.Print($"Island failed {o.Id} {ex.Message}"); }
        }
        GD.Print($"Island residents {island.Count}");
    }
}
