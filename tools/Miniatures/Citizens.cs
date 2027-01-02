extern alias Native;
using Godot;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Point3 = System.Numerics.Vector3;

public partial class Atlas
{
    private sealed class Citizen(OblivionSchedule service, OblivionRecords.Row npc, OblivionRig rig, Landscape.Placement spawn)
    {
        internal uint Id => spawn.Reference;
        internal Node3D Root => rig.Root;
        internal string Label => npc.Name;
        internal string? Issue { get; private set; }
        internal uint? Package => choice?.Id;
        private ToeTravel? left, right;

        internal void MeasureContacts()
        {
            left ??= new ToeTravel(rig.Bones, "Bip01 L Toe0");
            right ??= new ToeTravel(rig.Bones, "Bip01 R Toe0");
            left.Sample(Root, Moving);
            right.Sample(Root, Moving);
        }

        internal object? Contacts => left == null ? null : new { left = left.Report, right = right!.Report };
        internal bool Moving => route.Count != 0;
        internal float Walked { get; private set; }
        internal int Changes { get; private set; }
        internal int Arrivals { get; private set; }
        internal bool Diverged { get; private set; }
        private readonly Random random = new(unchecked((int)spawn.Reference));
        private readonly Queue<OblivionPaths.Point> route = [];
        private OblivionPaths.Point? at, previous;
        private Point3 position = spawn.Position;
        private float elapsed, cooldown;
        private OblivionSchedule.Choice? choice;
        private bool animationFailed;
        private int hour = -1;

        private void Plan()
        {
            hour = (int)service.Hour;
            var instruction = service.Select(npc, spawn.Position, position);
            if (instruction == choice && at != null) return;
            var origin = service.Paths.Closest(position);
            var path = new Queue<OblivionPaths.Point>();
            if (instruction.Procedure == 6 || Point3.Distance(instruction.Center, origin.Position) > instruction.Radius)
            {
                var goal = service.Paths.Closest(instruction.Center);
                path = service.Paths.Route(origin, goal);
            }
            if (choice != null && choice.Id != instruction.Id) Changes++;
            choice = instruction;
            Issue = null;
            at = origin;
            elapsed = 0;
            previous = null;
            route.Clear();
            if (position != origin.Position) route.Enqueue(origin);
            foreach (var step in path) route.Enqueue(step);
        }

        private void Wander()
        {
            if (choice is not { Procedure: 5, Radius: > 0 } instruction || at == null || elapsed < rig.IdleTime) return;
            elapsed = 0;
            float distance = instruction.Radius;
            var options = service.Paths.Steps(at).Where(next => !next.Linked &&
                Point3.DistanceSquared(instruction.Center, next.Position) <= distance * distance).ToList();
            if (options.Count > 1 && previous != null) options.Remove(previous);
            if (options.Count != 0) route.Enqueue(options[random.Next(options.Count)]);
        }

        internal void Tick(float dt, bool visible)
        {
            if (animationFailed) return;
            cooldown -= dt;
            if ((hour != (int)service.Hour || cooldown <= 0) && (!Moving || (choice!.Flags & 2) == 0))
            {
                cooldown = 1;
                try { Plan(); }
                catch (Exception e) when (e is NotSupportedException or InvalidDataException)
                {
                    Diverged = true;
                    if (Issue != e.Message) GD.Print($"Package unsupported {Id:x8} {Label} hour={service.Hour:F2} {e.Message}");
                    Issue = e.Message;
                    choice = null;
                    route.Clear();
                }
            }
            if (!Moving)
            {
                elapsed += dt;
                Wander();
            }
            float budget;
            try { budget = rig.Step(Moving, dt, visible); }
            catch (Exception e) when (e is InvalidDataException or NotSupportedException or ArgumentException)
            {
                animationFailed = Diverged = true;
                Issue = e.Message;
                GD.Print($"Motion unsupported {Id:x8} {Label} {Issue}");
                route.Clear();
                return;
            }
            while (budget > 0 && route.TryPeek(out var next))
            {
                var offset = next.Position - position;
                float length = offset.Length();
                float step = MathF.Min(budget, length);
                if (length > 0)
                {
                    position = step >= length ? next.Position : position + offset * (step / length);
                    var forward = OblivionRig.Convert(offset).Slide(Vector3.Up);
                    if (forward.LengthSquared() > 1e-15f)
                        Root.Basis = Basis.LookingAt(forward.Normalized(), Vector3.Up);
                    Root.Position = OblivionRig.Convert(position);
                    budget -= step;
                    Walked += step;
                }
                if (step < length) break;
                if (at != next) previous = at;
                at = route.Dequeue();
                if (!Moving)
                {
                    elapsed = 0;
                    cooldown = 0;
                    Arrivals++;
                }
            }
        }
    }

    private readonly Dictionary<string, FalloutNifFile> citizenFiles = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<Citizen> citizens = [];
    private readonly HashSet<uint> examined = [];
    private OblivionSchedule? routine;
    private Citizen? following;

    private void AddCitizens(Landscape world, Archives library, IEnumerable<Landscape.Placement> actors, HashSet<Vector2I> wanted)
    {
        if (routine == null) return;
        foreach (var actor in actors)
        {
            if (world.Enabled(actor.Reference) != true || !examined.Add(actor.Reference)) continue;
            try
            {
                var owner = routine.Source;
                var npc = owner.Require(actor.Base, "NPC_");
                var outfit = new OblivionRecords.Appearance(owner, npc);
                var rig = new OblivionRig(library, citizenFiles, outfit, actor);
                var person = new Citizen(routine, npc, rig, actor);
                citizens.Add(person);
                AddChild(rig.Root);
                string name = npc.Text("FULL");
                sightNames[rig.Root] = name.Length != 0 ? name : npc.Name;
                GD.Print($"Resident {actor.Reference:x8} {npc.Name} surfaces={rig.Surfaces} outfit={string.Join(", ", outfit.Issues)}");
            }
            catch (Exception e) when (e is IOException or InvalidDataException or NotSupportedException or ArgumentException or
                InvalidOperationException or KeyNotFoundException or OverflowException)
            {
                GD.Print($"Resident unsupported {actor.Reference:x8} base={actor.Base:x8} {e.Message}");
            }
        }
        foreach (var person in citizens)
        {
            var p = person.Root.Position;
            person.Root.Visible = wanted.Contains(new(Mathf.FloorToInt(p.X), Mathf.FloorToInt(-p.Z)));
        }
        GD.Print($"Cyrodiil {citizens.Count} assembled of {examined.Count} enabled placements, hour={routine.Hour:F2}");
    }

    private int residentTicks = 300;

    private void TickCitizens(float delta)
    {
        var time = routine!;
        time.Tick(delta);
        ticks++;
        foreach (var person in citizens)
        {
            if (!person.Root.Visible) continue;
            person.Tick(delta, testing || camera.IsPositionInFrustum(person.Root.GlobalPosition + Vector3.Up * (64f / 4096)));
            if (testing && !checkingSight && !scheduling) person.MeasureContacts();
        }
        if (!testing || checkingSight || (scheduling ? ticks % 120 != 0 : ticks < residentTicks)) return;
        foreach (var person in citizens)
            GD.Print("Schedule " + System.Text.Json.JsonSerializer.Serialize(new
            {
                hour = time.Hour,
                reference = person.Id.ToString("x8"),
                person = person.Label,
                package = person.Package?.ToString("x8"),
                problem = person.Issue,
                walking = person.Moving,
                distance = person.Walked,
                arrivals = person.Arrivals,
                contacts = person.Contacts
            }));
        if (scheduling && ticks < 25 * 120) { time.Advance(1); return; }
        var graph = time.Paths;
        int count = citizens.Count(c => c.Walked > 10);
        GD.Print($"Navigation grids={graph.Grids} crossings={graph.Crossings} unresolved={graph.Unresolved} linked={graph.Linked}");
        GD.Print($"Schedule samples={(scheduling ? 25 : 1)} residents={citizens.Count} walking={count} changing={citizens.Count(c => c.Changes > 0)} divergent={citizens.Count(c => c.Diverged)}");
        GetTree().Quit(count == 0 ? 1 : 0);
    }
}
