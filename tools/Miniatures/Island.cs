using Godot;

public partial class Atlas
{
    private readonly WalkSurface streets = new();
    private float? IslandFloor(Vector3 p)
    {
        var ground = Floor(new Vector3(p.X, p.Z, -p.Y) * Units, float.NaN) / Units;
        return streets.Below(p, ground);
    }

    private sealed class Wander(IslandRig rig, Vector3 home, int radius, IslandRecords.Grid? grid, Atlas scene)
    {
        private readonly List<float> contacts = [];
        private int unresolved;
        internal void Report()
        {
            contacts.Sort();
            GD.Print("Footing " + System.Text.Json.JsonSerializer.Serialize(new
            {
                name = scene.sightNames[Root],
                count = contacts.Count,
                unresolved,
                distance = Walked,
                min = contacts.Count == 0 ? (float?)null : contacts[0],
                median = contacts.Count == 0 ? (float?)null : contacts[contacts.Count / 2],
                max = contacts.Count == 0 ? (float?)null : contacts[^1],
                surface = scene.IslandFloor(position),
                origin = position.Z,
                sole = rig.Sole()
            }));
        }
        public Node3D Root => rig.Root;
        public bool Moving { get; private set; }
        public float Walked { get; private set; }
        private readonly Vector3 origin = home;
        // The path grid gives direction and floor selection. A placed reference
        // can start well above its support. Never feed settling back into the
        // package's radius, choice of route or distance travelled.
        private Vector3 position = home;
        private int last = -1, next = -1;
        private float elapsed;
        // Replaying an inspection must not depend on the process hash salt.
        private readonly Random pick = new(unchecked((int)home.X * 73856093 ^ (int)home.Y * 19349663 ^ (int)home.Z * 83492791));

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
                float horizontal = new Vector2(offset.X, offset.Y).Length();
                float advance = Math.Min(horizontal, delta * rig.Stride / rig.Period);
                var step = advance == horizontal ? destination : position + offset * (advance / horizontal);
                Walked += advance;
                position = step;
                if (horizontal > 0) Root.Basis = IslandAxis * new Basis(Vector3.Back, Mathf.Atan2(-offset.X, offset.Y));
                if (position.IsEqualApprox(destination)) { Moving = false; elapsed = 0; }
            }
            Settle();
            if (inView) rig.Sample(Moving, elapsed);
            if (scene.testing)
            {
                if (scene.IslandFloor(position) is { } floor && rig.Sole() is { } sole)
                    contacts.Add(Root.Position.Y * 8192 - floor + sole);
                else unresolved++;
            }
        }

        internal void Settle()
        {
            var standing = position;
            if (scene.IslandFloor(position) is { } z) standing.Z = z;
            Root.Position = IslandAxis * standing;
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
                island.Add(new Wander(rig, home, npc.Orders.SequenceEqual(["AI_W"]) ? npc.Radius : 0, grid, this));
                rig.Root.Transform = new(IslandAxis * new Basis(Vector3.Back, -o.Pose[5]), IslandAxis * home);
                AddChild(rig.Root);
                sightNames[rig.Root] = npc.Id;
            }
            catch (Exception ex) { GD.Print($"Island failed {o.Id} {ex.Message}"); }
        }
        GD.Print($"Island residents {island.Count}");
    }
}
