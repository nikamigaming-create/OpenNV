using Godot;
using Tile = OpenNV.Runtime.World.Cells.NativeHexFloor.Tile;

namespace OpenNV.Runtime.World.Cells;

internal sealed record NativeHexSurvey(CellNavigationGraph Navigation, IReadOnlySet<string> Cells,
    bool Exterior, float Unit);

internal sealed partial class NativeHexBoard : IDisposable
{
    private readonly RuntimeNativePlayer _player;
    private readonly MultiMeshInstance3D _grid;
    private readonly MultiMesh _mesh;
    private readonly NativeCapsuleNavigation.EdgeQuery _clearance;
    private readonly PhysicsRayQueryParameters3D _probe;
    private readonly PhysicsShapeQueryParameters3D _overlap;
    private readonly Shape3D _body;
    private readonly Vector3 _offset;
    private readonly Dictionary<Tile, (Vector3 Center, Vector3 Normal, bool Free)> _support = [];
    private Dictionary<Tile, CharacterBody3D> _actors = [], _nextActors = [];
    private readonly List<Tile> _visible = [];
    private readonly HashSet<(Tile From, Tile To)> _rejected = [];
    private readonly HashSet<Tile> _highlight = [];
    private readonly List<Tile> _plan = [];
    private Tile? _target, _hover;
    private Vector3 _drawFocus;
    private float _radius;
    private int _sample;
    private bool _dirty = true;
    private ulong _refresh, _actorsDue;
    private bool _moved;
    internal NativeHexFloor Floor { get; }
    internal int VisibleTiles => _mesh.VisibleInstanceCount;
    internal int Occupants => _actors.Count;
    internal int Remaining => _plan.Count;
    internal string Status { get; private set; } = "";
    internal string? Rejection { get; private set; }
    private float Climb => Math.Max(_player.PhysicalStepHeight,
        Mathf.Tan(_player.FloorMaxAngle) * Floor.Spacing) + .04f;
    private float Tolerance => Math.Max(.34f, _player.PhysicalStepHeight + .10f);
    internal Vector3? Destination => _target?.Center;

    internal NativeHexBoard(RuntimeNativePlayer player, NativeHexFloor floor)
    {
        _player = player;
        Floor = floor;
        _grid = TacticalGridMesh.Create("WalkableHexFloor");
        _grid.TopLevel = true;
        player.AddChild(_grid);
        _grid.GlobalTransform = Transform3D.Identity;
        _mesh = _grid.Multimesh;
        _clearance = new(player, player.PhysicalStepHeight, .2f, p => player.CanOccupyPosition?.Invoke(p) != false);
        var exclude = new Godot.Collections.Array<Rid>(player.CombatCollisionRids);
        using var exclusionOwner = (Godot.Collections.Array)exclude;
        _probe = PhysicsRayQueryParameters3D.Create(Vector3.Up, Vector3.Down, player.CollisionMask, exclude);
        _interact = PhysicsRayQueryParameters3D.Create(Vector3.Up, Vector3.Down,
            player.CollisionMask | player.CollisionLayer, exclude);
        _interact.CollideWithAreas = true;
        _interact.HitBackFaces = false;
        _body = player.CreatePhysicalQueryShape(out _offset);
        _overlap = new() { Shape = _body, CollisionMask = player.CollisionMask, Exclude = exclude };
    }

    internal void Hide()
    {
        if (!_grid.Visible && _selected is null && _target is null && _pointerHit is null && _hover is null && Status.Length == 0) return;
        _grid.Visible = false;
        Cancel();
    }

    internal void Cancel()
    {
        _target = _hover = null;
        _selected = null;
        _resultUntil = 0;
        _tried.Clear();
        _replans = 0;
        ClearHover();
        _plan.Clear();
        _highlight.Clear();
        _rejected.Clear();
        _dirty = true;
        _moved = false;
        Status = "";
    }

    internal string Describe(Tile tile) => _actors.TryGetValue(tile, out var actor) ? actor.Name.ToString()
        : _support.TryGetValue(tile, out var sample) ? sample.Free ? "clear" : "obstructed" : "unsampled";

    private bool Occupied(Tile tile) => _actors.ContainsKey(tile) ||
        _support.TryGetValue(tile, out var sample) && !sample.Free;

    private bool Sample(Tile tile, PhysicsDirectSpaceState3D space)
    {
        var at = tile.Center;
        var normal = tile.Normal;
        bool free = false;
        if (_player.CanOccupyPosition?.Invoke(at) != false)
        {
            _probe.From = at + Vector3.Up * Tolerance;
            _probe.To = at - Vector3.Up * Tolerance;
            using var hit = space.IntersectRay(_probe);
            if (hit.TryGetValue("position", out var p) && hit["normal"].AsVector3().Y >= Mathf.Cos(_player.FloorMaxAngle))
            {
                at = p.AsVector3();
                normal = hit["normal"].AsVector3();
                var scale = _player.PhysicalShapeScale;
                _overlap.Transform = new(_player.GlobalBasis.Orthonormalized().Scaled(Vector3.One * scale),
                    at + _offset * scale + Vector3.Up * (_player.PhysicalSupportLift(normal) + .04f));
                var bodies = space.IntersectShape(_overlap, 1);
                using var bodiesOwner = (Godot.Collections.Array)bodies;
                free = bodies.Count == 0;
            }
        }
        if (!_support.TryGetValue(tile, out var previous) || previous.Free != free ||
            !at.IsEqualApprox(previous.Center) || !normal.IsEqualApprox(previous.Normal)) _dirty = true;
        _support[tile] = (at, normal, free);
        return free;
    }

    private void UpdateActors()
    {
        _nextActors.Clear();
        if (_player.HexActors is not null)
            foreach (var actor in _player.HexActors())
                if (Floor.Near(actor.GlobalPosition, .86f) is { } tile) _nextActors.TryAdd(tile, actor);
        if (_actors.Count != _nextActors.Count || _actors.Keys.Any(tile => !_nextActors.ContainsKey(tile))) _dirty = true;
        (_actors, _nextActors) = (_nextActors, _actors);
    }

    private int _borderIndex;
    private readonly Queue<(Tile Tile, int Depth)> _boundary = new();
    private readonly HashSet<(Vector2I Address, int Height)> _surveyed = [];

    private void InspectBorders(PhysicsDirectSpaceState3D space)
    {
        // Do not turn a roof, actor, water plane or loose prop into a path.
        // Only a stationary surface continuous in height with an existing
        // floor qualifies. Live overlaps and full-body sweeps still own access.
        if (_borderIndex == Floor.Border.Count && _boundary.Count == 0) return;
        var start = Time.GetTicksUsec();
        var minUp = Mathf.Cos(_player.FloorMaxAngle);
        var rise = _player.PhysicalStepHeight + .045f;
        do
        {
            var (seed, depth) = _boundary.Count > 0 ? _boundary.Dequeue() : (Floor.Border[_borderIndex++], 0);
            foreach (var side in NativeHexFloor.Sides)
            {
                var next = seed.Address + side;
                var y = seed.Center.Y;
                if (Floor.At(next, y, Tolerance) is not null || !_surveyed.Add((next, Mathf.RoundToInt(y / rise)))) continue;
                var ground = Floor.Ground(next);
                if (_player.CanOccupyPosition?.Invoke(ground + Vector3.Up * y) == false) continue;
                _probe.From = ground + Vector3.Up * (y + rise);
                _probe.To = ground + Vector3.Up * (y - rise);
                using var hit = space.IntersectRay(_probe);
                if (!hit.TryGetValue("collider", out var obj) || obj.AsGodotObject() is not StaticBody3D) continue;
                var normal = hit["normal"].AsVector3();
                if (normal.Y < minUp) continue;
                var point = hit["position"].AsVector3();
                if (Floor.AddFloor(next, point, normal) is not { } floor) continue;
                // Limit outward growth to one activation range from the source
                // mesh. Do not flood into other cells via a distant plane.
                if ((depth + 1) * Floor.Spacing < _player.HexReach) _boundary.Enqueue((floor, depth + 1));
                if (Math.Abs(point.X - _drawFocus.X) < _radius && Math.Abs(point.Z - _drawFocus.Z) < _radius &&
                    Math.Abs(point.Y - _drawFocus.Y) < 1.65f)
                {
                    _visible.Add(floor);
                    _refresh = 0;
                    _dirty = true;
                }
            }
        } while ((_borderIndex < Floor.Border.Count || _boundary.Count != 0) && Time.GetTicksUsec() - start < 550);
    }

    private void InspectTiles(Vector3 focus, float radius, ulong now, PhysicsDirectSpaceState3D space)
    {
        if (_radius != radius || focus.DistanceSquaredTo(_drawFocus) > .25f || Math.Abs(_drawFocus.Y - focus.Y) > .15f)
        {
            _drawFocus = focus;
            _radius = radius;
            _visible.Clear();
            foreach (var tile in Floor.Around(focus, radius))
                if (tile.Center.Y - focus.Y is > -1.65f and < 1.65f) _visible.Add(tile);
            _visible.Sort((a, b) => a.Center.DistanceSquaredTo(focus).CompareTo(b.Center.DistanceSquaredTo(focus)));
            _sample = 0;
            _dirty = true;
            _refresh = 0;
        }
        if (now >= _actorsDue)
        {
            _actorsDue = now + 145;
            UpdateActors();
        }
        if (now < _refresh) return;
        // Physics reads only run on the physics thread. Work is spread across
        // ticks even on a large outdoor floor or when panning across a cell seam.
        var began = Time.GetTicksUsec();
        while (_sample < _visible.Count)
        {
            Sample(_visible[_sample++], space);
            if ((_sample & 7) == 0 && Time.GetTicksUsec() - began >= 900) break;
        }
        if (_sample == _visible.Count) { _sample = 0; _refresh = now + 330; }
    }

    private Tile? Pick(Camera3D camera, Vector2 screen, float cutHeight, PhysicsDirectSpaceState3D space)
    {
        var from = camera.ProjectRayOrigin(screen);
        var direction = camera.ProjectRayNormal(screen);
        if (direction.Y >= -.001f) return null;
        // The same ceiling plane is used for visual cutaway and selection.
        if (from.Y > cutHeight) from += direction * ((cutHeight - from.Y) / direction.Y);
        _probe.From = from;
        _probe.To = from + direction * camera.Far;
        using var hit = space.IntersectRay(_probe);
        if (!hit.TryGetValue("position", out var ground) || hit["normal"].AsVector3().Y < Mathf.Cos(_player.FloorMaxAngle))
            return null;
        var p = ground.AsVector3();
        var tile = Floor.At(Floor.AddressFor(p), p.Y, Tolerance);
        if (tile is null || Math.Abs(tile.Center.Y - _drawFocus.Y) >= 1.65f) return null;
        return tile;
    }

    private void Draw(Tile? start)
    {
        if (!_dirty) return;
        _dirty = false;
        TacticalGridMesh.Capacity(_mesh, _visible.Count);
        int shown = 0;
        foreach (var cell in _visible)
        {
            bool actor = _actors.ContainsKey(cell);
            if (!_support.TryGetValue(cell, out var point)) continue;
            if (!point.Free && !actor && cell != start && cell != _hover) continue;
            Color color = cell == start ? new(.26f, .96f, .48f, .98f)
                : actor ? new(.99f, .51f, .10f, .9f)
                : cell == _target ? new(.47f, 1, .78f, 1f)
                : cell == _hover ? (_highlight.Contains(cell) ? new(.69f, 1, .81f, .95f) : new Color(1, .16f, .07f, .88f))
                : _highlight.Contains(cell) ? new(.18f, .9f, .6f, .81f) : new(.29f, .82f, .49f, .35f);
            TacticalGridMesh.Set(_mesh, shown++, point.Center, point.Normal, color, Floor.Spacing);
        }
        _mesh.VisibleInstanceCount = shown;
    }

    private Tile? _previousStart;
    private int _validationIndex;
    private int _validationLength;
    private Vector3 _checkedFrom;
    private bool _ready;

    private bool Plan(Tile origin, Tile destination)
    {
        var route = Floor.Route(origin, destination, Climb, Occupied, _rejected);
        _plan.Clear();
        _highlight.Clear();
        _dirty = true;
        _ready = false;
        if (route is null) { Status = "No open route"; _target = null; return false; }
        if (route.Length == 0 && Horizontal(_player.GlobalPosition, destination.Center) > .03f)
            _plan.Add(destination);
        else _plan.AddRange(route);
        _highlight.UnionWith(_plan);
        _target = _plan.Count == 0 ? null : destination;
        _checkedFrom = _player.GlobalPosition;
        _validationIndex = 0;
        _validationLength = _plan.Count;
        Status = _target is null ? "" : "Checking path";
        return _target is not null;
    }

    private static float Horizontal(Vector3 a, Vector3 b) => new Vector2(a.X - b.X, a.Z - b.Z).Length();

    private bool Admit(Tile origin)
    {
        // A destination is not committed until the entire current route has
        // passed full-body sweeps. Work resumes next physics tick if necessary.
        ulong started = Time.GetTicksUsec();
        while (_validationIndex < _validationLength)
        {
            var next = _plan[_validationIndex];
            var from = _validationIndex == 0 ? origin : _plan[_validationIndex - 1];
            if (!_clearance.ValidateDirectSegment(_checkedFrom, next.Center, out var landing, out var reason) ||
                Math.Abs(landing.Y - next.Center.Y) > Tolerance || Horizontal(landing, next.Center) > .06f)
            {
                Rejection = reason ?? "landing-outside-tile";
                if (from == next || !_rejected.Add((from, next)))
                {
                    Cancel();
                    Status = "Path blocked";
                    return false;
                }
                if (!Plan(origin, _target!)) return false;
            }
            else
            {
                _checkedFrom = landing;
                ++_validationIndex;
            }
            if (Time.GetTicksUsec() - started > 1500) return false;
        }
        _ready = true;
        return true;
    }

    internal void Stalled()
    {
        if (_target is null || _plan.Count == 0) return;
        var current = Floor.Near(_player.GlobalPosition, 1f);
        if (current is null || current == _plan[0] || !_rejected.Add((current, _plan[0])))
        {
            Cancel(); Status = "Path blocked"; return;
        }
        Plan(current, _target);
    }

    internal Vector3? Tick(Camera3D camera, Vector3 focus, float distance, float cutHeight, bool visible,
        Vector2? pointer, Vector2? click, Vector3 direction)
    {
        var now = Time.GetTicksMsec();
        var space = _player.GetWorld3D().DirectSpaceState;
        _grid.Visible = visible;
        InspectBorders(space);
        InspectTiles(focus, Math.Max(5, distance * 1.45f), now, space);
        var origin = Floor.Near(_player.GlobalPosition, 1.05f);
        var changed = _previousStart != origin;
        if (changed)
        {
            _previousStart = origin;
            _dirty = true;
        }
        var previousAction = _pointerHit;
        var action = Inspect(camera, pointer, click, cutHeight, space, now);
        var hovered = action is null && (click ?? pointer) is { } cursor ? Pick(camera, cursor, cutHeight, space) : null;
        var preview = hovered != _hover || previousAction?.Action.Root != action?.Action.Root || changed || _dirty;
        _hover = hovered;
        if (origin is null)
        {
            if (_target is not null) Cancel();
            Status = "Outside navigation";
            Draw(null);
            return null;
        }
        if (click is not null)
        {
            Cancel();
            _hover = hovered;
            UpdateActors();
            if (action is not null)
            {
                _selected = action;
                Approach(origin, action, space);
            }
            else if (hovered is not null && Sample(hovered, space) && !Occupied(hovered))
            {
                Plan(origin, hovered);
                GD.Print($"OPENNV_HEX_ROUTE from={origin.Address} to={hovered.Address} steps={_plan.Count} floor={Floor.Count}");
            }
            else
            {
                Status = hovered is not null && _actors.ContainsKey(hovered) ? "Occupied" : "Blocked";
                _resultUntil = now + 950;
                GD.Print($"OPENNV_HEX_BLOCKED from={origin.Address} tile={hovered?.Address} status={Status}");
            }
        }
        else if (direction.LengthSquared() > .01f && _target is null)
        {
            var sector = ((Mathf.RoundToInt(Mathf.Atan2(-direction.X, -direction.Z) * 6 / Mathf.Tau) % 6) + 6) % 6;
            var next = Floor.At(origin.Address + NativeHexFloor.Sides[sector], origin.Center.Y, Climb);
            if (next is not null && !Occupied(next))
            {
                _rejected.Clear();
                Plan(origin, next);
            }
        }

        if (_plan.Count > 0 && _ready && Horizontal(_player.GlobalPosition, _plan[0].Center) <= .016f)
        {
            _highlight.Remove(_plan[0]);
            _plan.RemoveAt(0);
            _dirty = true;
            if (_plan.Count == 0)
            {
                _target = null;
                Status = "Arrived";
                GD.Print($"OPENNV_HEX_ARRIVED tile={origin.Address} position={_player.GlobalPosition}");
            }
            else
            {
                // Recheck a moving actor or door before entering the next tile.
                _checkedFrom = _player.GlobalPosition;
                _validationIndex = 0;
                _validationLength = 1;
                _ready = false;
            }
        }
        if (_target is not null && _plan.Count > 0 && _actors.ContainsKey(_plan[0]))
            Plan(origin, _target);
        if (_target is not null && !_ready) Admit(origin);
        if (_selected is { } pending && (_target is null || !pending.Action.Present ||
            pending.Contact.DistanceSquaredTo(_approachPoint) > .85f * .85f))
        {
            if (!pending.Action.Present) EndAction(pending, false);
            else
            {
                if (pending.Contact.DistanceSquaredTo(_approachPoint) > .85f * .85f) _tried.Clear();
                Approach(origin, pending, space);
            }
        }
        if (_target is null && _resultUntil != 0 && now > _resultUntil)
        {
            _resultUntil = 0;
            preview = true;
        }
        if (_target is null && preview && click is null && _resultUntil == 0)
        {
            _highlight.Clear();
            if (action is { Action.Prompt: var prompt }) Status = prompt.Action;
            else if (hovered is not null && hovered != origin)
            {
                _rejected.Clear();
                var path = Floor.Route(origin, hovered, Climb, Occupied, _rejected);
                if (path is not null) _highlight.UnionWith(path);
                Status = path is null ? (_actors.ContainsKey(hovered) ? "Occupied" : "No open route") :
                    path.Length == 1 ? "1 hex" : $"{path.Length} hexes";
            }
            else Status = "";
            _dirty = true;
        }
        Draw(origin);
        if (!_ready || _plan.Count == 0) return null;
        if (!_moved)
        {
            GD.Print($"OPENNV_HEX_PATH steps={_plan.Count} rejected={_rejected.Count} checks=body-and-floor");
            _moved = true;
        }
        Status = _plan.Count == 1 ? "1 hex" : $"{_plan.Count} hexes";
        return _plan[0].Center;
    }

    public void Dispose()
    {
        _clearance.Dispose();
        _probe.Dispose();
        _interact.Dispose();
        _overlap.Dispose();
        _body.Dispose();
        if (GodotObject.IsInstanceValid(_grid)) { _grid.Visible = false; _grid.QueueFree(); }
    }
}
