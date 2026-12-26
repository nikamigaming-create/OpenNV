using Godot;
using Tile = OpenNV.Runtime.World.Cells.NativeHexFloor.Tile;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

internal sealed record NativeHexSurvey(CellNavigationGraph Navigation, IReadOnlySet<string> Cells,
    bool Exterior, float Unit)
{
    internal IReadOnlyList<Content.FalloutLandscapeTransport> Land { get; init; } = [];
}

internal sealed partial class NativeHexBoard : IDisposable
{
    private readonly RuntimeNativePlayer _player;
    private readonly MultiMeshInstance3D _grid;
    private readonly MultiMesh _mesh;
    private readonly NativeHexSurface _drawing;
    private readonly NativeCapsuleNavigation.EdgeQuery _clearance;
    private readonly PhysicsRayQueryParameters3D _probe, _aim;
    private readonly PhysicsShapeQueryParameters3D _overlap;
    private readonly Shape3D _body;
    private readonly Vector3 _offset;
    private readonly Dictionary<Tile, (Vector3 Center, Vector3 Normal, bool Free)> _support = [];
    private Dictionary<Tile, CharacterBody3D> _actors = [], _nextActors = [];
    private readonly List<Tile> _visible = [];
    private readonly Dictionary<Vector2I, Tile> _surface = [];
    internal Tile? VisibleAt(Vector2I address) => _surface.GetValueOrDefault(address);
    private readonly HashSet<(Tile From, Tile To)> _rejected = [];
    // Replanning around a late obstruction can propose the same prefix
    // many times. Share only exact, positive sweep results within that
    // search. The immediate step always uses the live body and scene.
    private readonly Dictionary<(Vector3 From, Tile To, Vector3 Stance), Vector3> _trialLandings = [];
    internal int ReusedSweeps { get; private set; }
    private readonly HashSet<Tile> _highlight = [];
    private readonly List<Tile> _plan = [];
    private Tile? _target, _hover;
    private Tile? _entry;
    internal bool OffGrid { get; private set; }
    private Vector3 _drawFocus;
    private float _radius, _surfaceCeiling;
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
        _drawing = new(floor);
        _grid = TacticalGridMesh.Create("WalkableHexFloor");
        _grid.TopLevel = true;
        player.AddChild(_grid);
        _grid.GlobalTransform = Transform3D.Identity;
        _mesh = _grid.Multimesh;
        _clearance = new(player, player.PhysicalStepHeight, .2f, p => player.CanOccupyPosition?.Invoke(p) != false);
        var exclude = NativeHold.Keep(new Godot.Collections.Array<Rid>(player.CombatCollisionRids));
        using var exclusionOwner = (Godot.Collections.Array)exclude;
        _probe = NativeRays.Between(Vector3.Up, Vector3.Down, player.CollisionMask, exclude);
        _aim = NativeRays.Between(Vector3.Up, Vector3.Down,
            player.CollisionMask | player.CollisionLayer, exclude);
        _interact = NativeRays.Between(Vector3.Up, Vector3.Down,
            player.CollisionMask | player.CollisionLayer, exclude);
        _aim.CollideWithAreas = true;
        _interact.CollideWithAreas = true;
        _interact.HitBackFaces = false;
        _footprint.CollisionMask = player.CollisionMask;
        _footprint.Exclude = exclude;
        _body = player.CreatePhysicalQueryShape(out _offset);
        _overlap = new() { Shape = _body, CollisionMask = player.CollisionMask, Exclude = exclude };
        player.PresentationChanged += RefreshContactExclusions;
    }

    internal void Hide()
    {
        if (!_choosing && _claims.Count == 0 && !_grid.Visible && _selected is null && _target is null && _pointerHit is null && _hover is null && Status.Length == 0) return;
        _grid.Visible = false;
        _claims.Clear();
        _reserved.Clear();
        Cancel();
    }

    internal void Cancel()
    {
        CloseStack();
        _target = _hover = _entry = null;
        _selected = null;
        _resultUntil = 0;
        _tried.Clear();
        _replans = 0;
        ClearHover();
        _plan.Clear();
        _highlight.Clear();
        _rejected.Clear();
        _trialLandings.Clear();
        Rejection = null;
        _ready = false;
        _dirty = true;
        _moved = false;
        Status = "";
    }

    internal string Describe(Tile tile) => _actors.TryGetValue(tile, out var actor) ? actor.Name.ToString()
        : _support.TryGetValue(tile, out var sample) ? sample.Free ? "clear" : "obstructed" : "unsampled";

    private bool Occupied(Tile tile) => _actors.ContainsKey(tile) || _reserved.ContainsKey(tile) ||
        _support.TryGetValue(tile, out var sample) && !sample.Free;

    // A hex is an area. A viable foot placement need not be at its exact
    // center. Keep the grid fixed and move only the candidate stance, away
    // from a static contact. A second overlap and full sweep still have to pass.
    private bool FitBesideWall(Vector3 center, Vector3 wall, Vector3 contact,
        PhysicsDirectSpaceState3D space, out Vector3 at, out Vector3 normal)
    {
        at = center;
        normal = Vector3.Up;
        if (Math.Abs(wall.Y) > .16f || !wall.IsNormalized()) return false;
        var away = new Vector3(wall.X, 0, wall.Z).Normalized();
        var radius = _player.PhysicalRadius * _player.PhysicalShapeScale;
        var limit = Math.Min(.19f * Floor.Spacing, .6f * radius);
        var separation = (center - contact).Dot(away);
        if (separation < radius - limit) return false;
        var offset = Math.Min(limit, Math.Max(radius * .28f, radius - separation + .04f));
        return FindSupport(center + away * offset, space, out at, out normal) &&
            Math.Abs(at.Y - center.Y) <= Tolerance && Floor.AddressFor(at) == Floor.AddressFor(center);
    }

    private bool VerifyStep(Tile tile, Vector3 from, out Vector3 stance, out Vector3 landing, out string? reason)
    {
        stance = StandAt(tile);
        if (SweepTo(from, stance, out landing, out reason)) return true;
        // IntersectShape and the controller sweep have different margins.
        // A center that was free at rest can graze a wall en route.
        if (_clearance.RejectedContact is not { } hit ||
            GodotObject.InstanceFromId(hit.Collider) is not StaticBody3D ||
            hit.Normal.Dot((stance - from).Normalized()) < -.35f && Horizontal(hit.From, stance) > .2f ||
            !FitBesideWall(tile.Center, hit.Normal, hit.Point, _player.GetWorld3D().DirectSpaceState,
                out var adjusted, out _) || adjusted.IsEqualApprox(stance) ||
            !SweepTo(from, adjusted, out landing, out reason)) return false;
        stance = adjusted;
        return true;
    }

    private bool SweepTo(Vector3 from, Vector3 stance, out Vector3 landing, out string? reason) =>
        _clearance.ValidateDirectSegment(from, stance, out landing, out reason) &&
        Math.Abs(landing.Y - stance.Y) <= Tolerance && Horizontal(landing, stance) <= .06f;

    private bool FindSupport(Vector3 seed, PhysicsDirectSpaceState3D space, out Vector3 at, out Vector3 normal, bool allowInset = false)
    {
        at = seed;
        normal = Vector3.Up;
        if (_player.CanOccupyPosition?.Invoke(seed) == false) return false;
        _probe.From = seed + Vector3.Up * Tolerance;
        _probe.To = seed - Vector3.Up * Tolerance;
        using var hit = space.IntersectRay(_probe);
        if (!hit.TryGetValue("position", out var p)) return false;
        normal = hit["normal"].AsVector3();
        if (normal.Y < Mathf.Cos(_player.FloorMaxAngle)) return false;
        at = p.AsVector3();
        var scale = _player.PhysicalShapeScale;
        _overlap.Transform = new(_player.GlobalBasis.Orthonormalized().Scaled(Vector3.One * scale),
            at + _offset * scale + Vector3.Up * (_player.PhysicalSupportLift(normal) + .04f));
        var bodies = space.IntersectShape(_overlap, 1);
        using var bodiesOwner = (Godot.Collections.Array)bodies;
        if (bodies.Count == 0) return true;
        if (!allowInset || bodies[0]["collider"].AsGodotObject() is not StaticBody3D) return false;
        using var contact = space.GetRestInfo(_overlap);
        return contact.TryGetValue("normal", out var wall) && contact.TryGetValue("point", out var point) &&
            contact.TryGetValue("collider_id", out var collider) && GodotObject.InstanceFromId(collider.AsUInt64()) is StaticBody3D &&
            FitBesideWall(seed, wall.AsVector3(), point.AsVector3(), space, out at, out normal);
    }

    private bool Sample(Tile tile, PhysicsDirectSpaceState3D space)
    {
        var free = FindSupport(tile.Center, space, out var at, out var normal, allowInset: true);
        var gradient = !free && tile.Normal.Y > 0 ? Floor.Downhill(tile, Climb, _surface) : Vector3.Zero;
        if (gradient != Vector3.Zero)
        {
            // The next riser can intersect the capsule even when the ray
            // hits a perfectly flat tread. Search inside this tile, alternating
            // downhill and uphill. Require a supported, unoccupied landing
            // within one physical step and keep the drawn grid stationary.
            var span = Math.Min(.36f * Floor.Spacing, _player.PhysicalRadius * _player.PhysicalShapeScale);
            for (var index = 0; index < 8 && !free; ++index)
            {
                var shift = gradient * (span * ((index / 2 + 1) * .25f) * (index % 2 == 0 ? 1 : -1));
                shift.Y = -shift.Dot(tile.Normal) / tile.Normal.Y;
                free = FindSupport(tile.Center + shift, space, out at, out normal) &&
                    Math.Abs(at.Y - tile.Center.Y) <= _player.PhysicalStepHeight + .045f &&
                    Floor.AddressFor(at) == tile.Address;
            }
        }
        if (!free)
        {
            at = tile.Center;
            normal = tile.Normal;
        }
        if (!_support.TryGetValue(tile, out var previous) || previous.Free != free ||
            !at.IsEqualApprox(previous.Center) || !normal.IsEqualApprox(previous.Normal)) _dirty = true;
        _support[tile] = (at, normal, free);
        return free;
    }

    internal Vector3 StandAt(Tile tile) =>
        _support.TryGetValue(tile, out var stance) && stance.Free ? stance.Center : tile.Center;

    private void UpdateActors()
    {
        _nextActors.Clear();
        if (_player.HexActors is not null)
            foreach (var actor in _player.HexActors())
                if (Floor.Near(actor.GlobalPosition, .86f) is { } tile) _nextActors.TryAdd(tile, actor);
        if (_actors.Count != _nextActors.Count || _actors.Keys.Any(tile => !_nextActors.ContainsKey(tile))) _dirty = true;
        (_actors, _nextActors) = (_nextActors, _actors);
        RefreshReservations(Time.GetTicksMsec());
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
                    Math.Abs(point.Y - _drawFocus.Y) < 1.65f && _surface.TryAdd(next, floor))
                {
                    _visible.Add(floor);
                    _refresh = 0;
                    _dirty = true;
                }
            }
        } while ((_borderIndex < Floor.Border.Count || _boundary.Count != 0) && Time.GetTicksUsec() - start < 550);
    }

    private void SampleColumn(int index, PhysicsDirectSpaceState3D space)
    {
        var current = _visible[index];
        var free = Sample(current, space);
        var column = Floor.Column(current.Address);
        if (column.Count < 2 || _actors.ContainsKey(current)) return;

        // A hatch may have moved since the last survey. Resample both
        // the uncovered step and any nearer surface that can close over
        // it. Never substitute a different storey across a ceiling.
        var best = current;
        var gap = free ? Math.Abs(current.Center.Y - _drawFocus.Y) : float.PositiveInfinity;
        for (var i = 0; i < column.Count; i++)
        {
            var candidate = column[i];
            var distance = Math.Abs(candidate.Center.Y - _drawFocus.Y);
            if (candidate == current || candidate.Center.Y > _surfaceCeiling || distance >= gap ||
                Math.Abs(candidate.Center.Y - current.Center.Y) > Climb || !Sample(candidate, space)) continue;
            best = candidate;
            gap = distance;
        }
        if (best == current) return;
        _surface[current.Address] = _visible[index] = best;
        _dirty = true;
        // A flat tread sampled earlier in this pass may need the exposed
        // neighbor to find its downhill stance beside the next riser.
        foreach (var side in NativeHexFloor.Sides)
            if (VisibleAt(best.Address + side) is { } neighbor &&
                _support.TryGetValue(neighbor, out var sample) && !sample.Free)
                Sample(neighbor, space);
        // The first uncovered tread can bring the rest of a descending
        // flight into view. Append only new columns to the bounded survey.
        Floor.ExtendSurface(_drawFocus, _radius, Climb, _surface, _visible, _surfaceCeiling, index);
    }

    private void InspectTiles(Vector3 focus, float radius, ulong now, PhysicsDirectSpaceState3D space)
    {
        var ceiling = _player.CutHeight;
        if (_radius != radius || Math.Abs(ceiling - _surfaceCeiling) > .15f || focus.DistanceSquaredTo(_drawFocus) > .25f || Math.Abs(_drawFocus.Y - focus.Y) > .15f)
        {
            _drawFocus = focus;
            _radius = radius;
            _surfaceCeiling = ceiling;
            Floor.SelectSurface(focus, radius, Climb, _surface, _visible, ceiling);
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
            SampleColumn(_sample++, space);
            if ((_sample & 7) == 0 && Time.GetTicksUsec() - began >= 900) break;
        }
        if (_sample == _visible.Count)
        {
            _sample = 0;
            _refresh = now + 330;
        }
    }

    private void RefreshContactExclusions()
    {
        // Replacing an outfit rebuilds the player's contact areas, including
        // on the way into a tracked board. Retired RIDs cannot filter them.
        var current = NativeHold.Keep(new Godot.Collections.Array<Rid>(_player.CombatCollisionRids));
        using var owner = (Godot.Collections.Array)current;
        _aim.Exclude = current;
        _interact.Exclude = current;
        _probe.Exclude = current;
        _overlap.Exclude = current;
        _footprint.Exclude = current;
    }

    internal Vector3? AimPoint(NativeHexRay ray) => AimPoint(ray, out _);

    internal Vector3? AimPoint(NativeHexRay ray, out Node? contact)
    {
        contact = null;
        // Living actors use posed Havok areas. Their movement controllers
        // can have layer zero. Ignore unrelated triggers without discarding
        // the intervening world or the actor's actual bone shape.
        _aim.From = ray.From;
        _aim.To = ray.To;
        var space = _player.GetWorld3D().DirectSpaceState;
        Godot.Collections.Array<Rid>? ignored = null;
        try
        {
            while (true)
            {
                using var hit = CastVisible(ray, space, _aim);
                if (!hit.TryGetValue("position", out var point)) return null;
                var collider = hit["collider"].AsGodotObject() as Node;
                if (collider is not Area3D area || area.HasMeta("opennv_nif_collision_bone"))
                {
                    contact = collider;
                    return point.AsVector3();
                }
                ignored ??= new(_player.CombatCollisionRids);
                if (ignored.Contains(area.GetRid())) throw new InvalidOperationException("Aim query repeated an excluded trigger.");
                ignored.Add(area.GetRid());
                _aim.Exclude = ignored;
            }
        }
        finally
        {
            if (ignored is not null)
            {
                ((Godot.Collections.Array)ignored).Dispose();
                RefreshContactExclusions();
            }
        }
    }

    private Godot.Collections.Dictionary CastVisible(NativeHexRay ray, PhysicsDirectSpaceState3D space,
        PhysicsRayQueryParameters3D query)
    {
        query.From = ray.From;
        query.To = ray.To;
        var forward = (ray.To - ray.From).Normalized();
        for (int pass = 0; ; pass++)
        {
            var hit = space.IntersectRay(query);
            if (!hit.TryGetValue("position", out var value) || pass >= 16 ||
                hit["collider"].AsGodotObject() is not StaticBody3D wall ||
                hit["normal"].AsVector3().Y >= Mathf.Cos(_player.FloorMaxAngle) ||
                !_player.HexFragmentHidden(value.AsVector3()) ||
                _player.HexAction?.Invoke(wall) is { Present: true }) return hit;
            // Advance through the clipped face only. One body can contain
            // the walls, ceiling and floor of a whole room.
            var next = value.AsVector3() + forward * .006f;
            if ((query.To - next).Dot(forward) <= 0) return hit;
            hit.Dispose();
            query.From = next;
        }
    }

    private Tile? Pick(NativeHexRay ray, PhysicsDirectSpaceState3D space)
    {
        using var hit = CastVisible(ray, space, _probe);
        if (!hit.TryGetValue("position", out var ground)) return null;
        var p = ground.AsVector3();
        var tile = VisibleAt(Floor.AddressFor(p));
        if (tile is null) return null;
        // NAVM heights are approximations. Test the actual rendered stance
        // and account for the slope from its centre to the contact point.
        var supported = _support.TryGetValue(tile, out var sample) && sample.Free;
        var center = supported ? sample.Center : tile.Center;
        var normal = supported ? sample.Normal : tile.Normal;
        if (Math.Abs((p - center).Dot(normal)) > Tolerance) return null;
        if (hit["normal"].AsVector3().Y < Mathf.Cos(_player.FloorMaxAngle) &&
            (tile.Normal.Y >= .97f || Math.Abs((p - tile.Center).Dot(tile.Normal)) > .18f)) return null;
        return tile;
    }

    private void Draw(Tile? start)
    {
        if (!_dirty) return;
        _dirty = false;
        _drawing.Clear();
        _offered.Clear();
        _connected.Clear();
        // Solve appends parents before children. A newly occupied passage
        // invalidates its descendants immediately, including on a refresh
        // that has not completed yet. Transit does not imply a valid stop.
        foreach (var (cell, path) in CurrentSolution)
        {
            if (path.Parent is { } parent && !_connected.Contains(parent)) continue;
            if (cell != VisibleAt(cell.Address) || Occupied(cell) ||
                !_support.TryGetValue(cell, out var point) || !point.Free) continue;
            _connected.Add(cell);
            if (!path.Clear || Horizontal(point.Center, cell.Center) > .025f) continue;
            _offered.Add(cell);
            Color color = cell == start ? new(.26f, .96f, .48f, .98f)
                : _ready && cell == _target ? new(.47f, 1, .78f, 1f)
                : cell == _hover && _highlight.Contains(cell) ? new(.69f, 1, .81f, .95f)
                : _highlight.Contains(cell) ? new(.18f, .9f, .6f, .81f) : new(.25f, .81f, .46f, .52f);
            // Follow the pitch of the stair flight instead of the flat top
            // of one physical tread. Keep the lattice at its surveyed X/Z.
            if (cell.Normal.Y is > 0 and < .97f && point.Normal.Y > .985f)
                _drawing.Add(cell.Address, cell.Center + Vector3.Up * Math.Min(.10f, Tolerance * .25f), cell.Normal, color, path.Contact);
            else
                _drawing.Add(cell.Address, point.Center, point.Normal, color, path.Contact);
        }
        _drawing.Draw(_mesh, Tolerance);
    }

    private Tile? _previousStart;
    private int _validationIndex;
    private int _validationLength;
    private Vector3 _checkedFrom, _admittedTarget;
    private bool _ready;

    // Read-only preview for a surveyed destination. A route never authorizes
    // a step. Admit still tests every edge with the player's active capsule.
    internal Tile[]? PreviewRoute(Vector3 target, bool staticOnly = false)
    {
        var start = Floor.Near(_player.GlobalPosition, 1.05f);
        var end = Floor.Near(target, 1.65f);
        if (start is null || end is null) return null;
        return staticOnly
            ? Floor.Route(start, end, Climb, static _ => false, new HashSet<(Tile, Tile)>())
            : Floor.Route(start, end, Climb, Occupied, _rejected);
    }

    // A real landing after knockback need not have a navmesh triangle.
    // Only join a nearby surveyed tile over continuous, sweepable ground.
    // Never assume that the nearest column is on the player's deck.
    private Tile? FindEntry(PhysicsDirectSpaceState3D space)
    {
        var from = _player.GlobalPosition;
        var reach = 2 * Floor.Spacing + _player.PhysicalRadius * _player.PhysicalShapeScale;
        foreach (var tile in Floor.Around(from, reach)
            .Where(tile => tile.Center.DistanceSquaredTo(from) <= reach * reach)
            .OrderBy(tile => tile.Center.DistanceSquaredTo(from)))
        {
            if (_actors.ContainsKey(tile) || !Sample(tile, space)) continue;
            if (VerifyStep(tile, from, out _, out _, out _)) return tile;
        }
        return null;
    }

    private bool Plan(Tile origin, Tile destination, bool retry = false)
    {
        if (!retry) _trialLandings.Clear();
        var route = (!retry ? VerifiedRoute(origin, destination) : null) ??
            Floor.Route(origin, destination, Climb, Occupied, _rejected);
        _plan.Clear();
        _highlight.Clear();
        _dirty = true;
        _ready = false;
        if (route is null)
        {
            Status = "No open route";
            _target = null;
            return false;
        }
        if (_entry == origin || route.Length == 0 && Horizontal(_player.GlobalPosition, StandAt(destination)) > .03f)
            _plan.Add(origin);
        _plan.AddRange(route);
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
            if (next == _target)
            {
                var space = _player.GetWorld3D().DirectSpaceState;
                if (!Sample(next, space) || !ClearPad(next, space))
                {
                    _plan.Clear();
                    _highlight.Clear();
                    _tried.Add(next);
                    _target = null;
                    _dirty = true;
                    Status = "Blocked";
                    return false;
                }
            }
            var key = (_checkedFrom, next, StandAt(next));
            if (_validationIndex > 0 && next != _target && _trialLandings.TryGetValue(key, out var prior))
            {
                ++ReusedSweeps;
                _checkedFrom = prior;
                ++_validationIndex;
            }
            else if (!VerifyStep(next, _checkedFrom, out var stance, out var landing, out var reason) ||
                next == _target && Horizontal(stance, next.Center) > .025f)
            {
                Rejection = reason ?? "landing-outside-tile";
                if (_rejected.Count < 4)
                    GD.Print($"OPENNV_HEX_EDGE_REJECTED from={_checkedFrom} to={next.Center} reached={landing} " +
                        $"reason={Rejection} step={_player.PhysicalStepHeight} contact={_clearance.RejectedContact}");
                if (from == next || !_rejected.Add((from, next)))
                {
                    Cancel();
                    Status = "Path blocked";
                    return false;
                }
                if (!Plan(origin, _target!, retry: true))
                {
                    _trialLandings.Clear();
                    return false;
                }
            }
            else
            {
                if (_validationIndex == 0) _admittedTarget = stance;
                else _trialLandings[key] = landing;
                _checkedFrom = landing;
                ++_validationIndex;
            }
            if (Time.GetTicksUsec() - started > 1500) return false;
        }
        _trialLandings.Clear();
        Rejection = null;
        _highlight.UnionWith(_plan);
        _dirty = true;
        _ready = true;
        return true;
    }

    internal void Stalled()
    {
        if (_target is null || _plan.Count == 0) return;
        var current = Floor.Near(_player.GlobalPosition, 1f);
        if (current is null || current == _plan[0] || !_rejected.Add((current, _plan[0])))
        {
            Cancel();
            Status = "Path blocked";
            return;
        }
        Plan(current, _target);
    }

    internal Vector3? Tick(Vector3 focus, float distance, bool visible,
        NativeHexRay? pointer, NativeHexRay? click, Vector3 direction)
    {
        var now = Time.GetTicksMsec();
        var space = _player.GetWorld3D().DirectSpaceState;
        _grid.Visible = visible;
        InspectBorders(space);
        InspectTiles(focus, Math.Max(5, distance * 1.45f), now, space);
        var origin = Floor.Near(_player.GlobalPosition, 1.05f);
        Solve(origin, space, now);
        OffGrid = origin is null;
        if (!OffGrid) _entry = null;
        var changed = _previousStart != origin;
        if (changed)
        {
            _previousStart = origin;
            _dirty = true;
        }
        var choice = _choice;
        if (_choosing && choice is null)
        {
            if (_player.StackPicker?.Visible == true) return null;
            CloseStack();
        }
        if (choice is not null)
        {
            click = _choiceRay;
            CloseStack();
            if (!choice.Action.Present) return null;
        }
        var previousAction = _pointerHit;
        var action = choice ?? Inspect(pointer, click, space, now);
        var hovered = action is null && (click ?? pointer) is { } cursor ? Pick(cursor, space) : null;
        var preview = hovered != _hover || previousAction?.Action.Root != action?.Action.Root || changed || _dirty;
        _hover = hovered;
        if (click is not null)
        {
            Cancel();
            _hover = hovered;
            UpdateActors();
            if (OffGrid && (action is not null || hovered is not null)) _entry = FindEntry(space);
        }
        else if (OffGrid && (_target is null || direction.LengthSquared() > .01f))
            _entry = null;
        origin ??= _entry;
        if (origin is null)
        {
            if (_target is not null) Cancel();
            Status = "Move or jump back to the grid";
            Draw(null);
            return null;
        }
        if (click is not null)
        {
            _padReason = hovered is null ? "no-floor-hit" : "no-stance";
            if (action is not null)
            {
                if (choice is null && ChooseStack(action, click.Value, space))
                {
                    Status = "Choose an object";
                    Draw(origin);
                    return null;
                }
                _selected = action;
                Approach(origin, action, space);
            }
            else if (hovered is not null && Sample(hovered, space) && ClearPad(hovered, space))
            {
                Plan(origin, hovered);
                GD.Print($"OPENNV_HEX_ROUTE from={origin.Address} to={hovered.Address} steps={_plan.Count} floor={Floor.Count}");
            }
            else
            {
                Status = hovered is not null && _actors.ContainsKey(hovered) ? "Occupied" : "Blocked";
                _resultUntil = now + 950;
                GD.Print($"OPENNV_HEX_BLOCKED from={origin.Address} tile={hovered?.Address} status={Status} " +
                    $"surface={hovered?.Center} normal={hovered?.Normal} pad={_padReason}");
            }
        }
        else if (direction.LengthSquared() > .01f && _target is null)
        {
            var sector = ((Mathf.RoundToInt(Mathf.Atan2(-direction.X, -direction.Z) * 6 / Mathf.Tau) % 6) + 6) % 6;
            PlanHeld(origin, sector, direction, space);
        }

        if (_plan.Count > 0 && _ready && Horizontal(_player.GlobalPosition, _admittedTarget) <= .025f)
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
        if (_target is not null && _plan.Count > 0 && Occupied(_plan[0]))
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
                var steps = PreviewVerifiedPath(hovered);
                Status = steps == 0 ? (_actors.ContainsKey(hovered) ? "Occupied" : "") :
                    steps == 1 ? "1 hex" : $"{steps} hexes";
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
        return _admittedTarget;
    }

    public void Dispose()
    {
        CloseStack();
        _player.PresentationChanged -= RefreshContactExclusions;
        _clearance.Dispose();
        _probe.Dispose();
        _aim.Dispose();
        _interact.Dispose();
        _overlap.Dispose();
        _footprint.Dispose();
        _prism.Dispose();
        _body.Dispose();
        if (GodotObject.IsInstanceValid(_grid))
        {
            _grid.Visible = false;
            _grid.QueueFree();
        }
    }
}
