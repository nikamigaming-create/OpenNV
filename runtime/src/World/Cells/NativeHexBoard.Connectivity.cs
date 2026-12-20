using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using Tile = OpenNV.Runtime.World.Cells.NativeHexFloor.Tile;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class NativeHexBoard
{
    private readonly record struct Passage(Tile? Parent, int Depth, Vector3 Landing, bool Clear);
    private Dictionary<Tile, Passage> _solved = [], _pending = [];
    private readonly Queue<Tile> _frontier = new();
    private readonly HashSet<Tile> _unavailable = [];
    private Tile? _seed;
    private int _limit = -1;
    private ulong _refreshConnectivity;
    private bool _building;
    private int _side;
    private readonly ConvexPolygonShape3D _prism = new();
    private readonly PhysicsShapeQueryParameters3D _footprint = new();
    private float _prismHeight;
    private string _padReason = "unsampled";
    private readonly HashSet<Tile> _offered = [];
    internal bool Offered(Tile tile) => _grid.Visible && _offered.Contains(tile);
    internal int ReachedTiles => CurrentSolution.Count;

    // A collision-free centre can be beside a wall, on the edge of a void
    // or on a thin beam. Test the actual six-sided area for a clear pad.
    // A narrow passage may still carry a validated capsule between pads.
    private bool ClearPad(Tile tile, PhysicsDirectSpaceState3D space, CharacterBody3D? actor = null)
    {
        _padReason = "occupied";
        if (!_support.TryGetValue(tile, out var sample) || !sample.Free ||
            _actors.TryGetValue(tile, out var occupant) && occupant != actor ||
            _reserved.TryGetValue(tile, out var owner) && owner != actor) return false;
        var center = sample.Center;
        _padReason = "partial-stance";
        if (Horizontal(center, tile.Center) > .025f) return false;
        var rise = _player.PhysicalStepHeight + .045f;
        var height = _player.PhysicalHeight * _player.PhysicalShapeScale;
        if (_prismHeight != height)
        {
            var points = new Vector3[12];
            // Four centimetres past the border of a metre-wide hex. Keep
            // the same proportional breathing room for shorter strides.
            const float clearance = 1.08f;
            for (var i = 0; i < 6; ++i)
            {
                points[i] = Fo1HexMath.CornerOffset(i, Floor.Spacing * clearance);
                points[i + 6] = points[i] + Vector3.Up * (height - .09f);
            }
            _prism.Points = points;
            _footprint.Shape = _prism;
            _prismHeight = height;
        }
        // Follow the terrain normal without tilting the actor capsule. Move
        // the bottom of this test above the interpolated plane's high corner.
        var slope = new Vector3(-sample.Normal.X, 0, -sample.Normal.Z) / sample.Normal.Y;
        var lift = .055f + slope.Length() * Fo1HexMath.CircumradiusMeters * Floor.Spacing * 1.08f;
        _footprint.Transform = new(Basis.Identity, center + Vector3.Up * lift);
        using var hits = (Godot.Collections.Array)space.IntersectShape(_footprint, 1);
        _padReason = "side-clearance";
        if (hits.Count != 0) return false;
        _padReason = "unsupported-corner";
        var minimum = Mathf.Cos(_player.FloorMaxAngle);
        for (var i = 0; i < 6; ++i)
        {
            var corner = Fo1HexMath.CornerOffset(i, Floor.Spacing);
            var point = center + corner + Vector3.Up * slope.Dot(corner);
            if (_player.CanOccupyPosition?.Invoke(point) == false) return false;
            _probe.From = point + Vector3.Up * rise;
            _probe.To = point - Vector3.Up * rise;
            using var hit = space.IntersectRay(_probe);
            if (!hit.TryGetValue("normal", out var normal) || normal.AsVector3().Y < minimum ||
                hit["collider"].AsGodotObject() is not StaticBody3D) return false;
        }
        _padReason = "ok";
        return true;
    }

    private void BeginConnectivity(Tile? start, int limit, PhysicsDirectSpaceState3D space)
    {
        _pending.Clear();
        _frontier.Clear();
        _unavailable.Clear();
        _side = 0;
        if (_seed != start || _limit != limit)
        {
            _solved.Clear();
            _dirty = true;
        }
        _seed = start;
        _limit = limit;
        _building = start is not null && limit >= 0;
        if (!_building) return;
        var live = start!;
        var clear = Sample(live, space) && ClearPad(live, space);
        _pending.Add(live, new(null, 0, _player.GlobalPosition, clear));
        _frontier.Enqueue(live);
    }

    // Build an actual reachable component. Every parent edge starts at the
    // previous capsule landing, not at a projected navmesh midpoint. A failed
    // edge rejects that approach only. Other sides may reach the same tile.
    private void Solve(Tile? start, PhysicsDirectSpaceState3D space, ulong now)
    {
        var limit = _player.GridDisplay.Limit;
        if (_seed != start || _limit != limit || !_building && start is not null && limit >= 0 && now >= _refreshConnectivity)
            BeginConnectivity(start, limit, space);
        if (!_building) return;
        var began = Time.GetTicksUsec();
        while (_frontier.TryPeek(out var current))
        {
            var visit = _pending[current];
            if (visit.Depth >= limit || _side == NativeHexFloor.Sides.Length)
            {
                _frontier.Dequeue();
                _side = 0;
                continue;
            }
            if (Time.GetTicksUsec() - began >= 1150) break;
            var address = current.Address + NativeHexFloor.Sides[_side++];
            var tile = VisibleAt(address);
            if (tile is null || _pending.ContainsKey(tile) || _unavailable.Contains(tile) ||
                Math.Abs(tile.Center.Y - current.Center.Y) > Climb) continue;
            if (_actors.ContainsKey(tile) || _reserved.ContainsKey(tile) || !Sample(tile, space))
            {
                _unavailable.Add(tile);
                continue;
            }
            if (!VerifyStep(tile, visit.Landing, out _, out var landing, out _)) continue;
            _pending.Add(tile, new(current, visit.Depth + 1, landing, ClearPad(tile, space)));
            _frontier.Enqueue(tile);
        }
        if (_frontier.Count != 0)
        {
            // Publish only verified prefixes on a new floor. On periodic
            // refresh keep the previous complete solution until replacement.
            if (_solved.Count == 0) _dirty = true;
            return;
        }
        (_solved, _pending) = (_pending, _solved);
        _pending.Clear();
        _refreshConnectivity = now + 320;
        _building = false;
        _dirty = true;
    }

    private Dictionary<Tile, Passage> CurrentSolution => _solved.Count == 0 && _building ? _pending : _solved;

    private void PlanHeld(Tile origin, int sector, Vector3 direction, PhysicsDirectSpaceState3D space)
    {
        // An axis press means one adjacent step. Do not launch a long A*
        // detour around a room when the player is pressing against a wall.
        _rejected.Clear();
        var from = _player.GlobalPosition;
        var forward = new Vector2(direction.X, direction.Z).Normalized();
        var main = Floor.Ground(NativeHexFloor.Sides[sector]);
        var turn = main.Z * forward.X - main.X * forward.Y;
        for (var attempt = 0; attempt < 2; ++attempt)
        {
            if (attempt == 1 && Math.Abs(turn) < .13f * Floor.Spacing) break;
            var side = attempt == 0 ? sector : (sector + (turn > 0 ? 1 : 5)) % 6;
            var address = origin.Address + NativeHexFloor.Sides[side];
            var next = VisibleAt(address) ?? Floor.At(address, origin.Center.Y, Climb);
            if (next is null || Math.Abs(next.Center.Y - origin.Center.Y) > Climb ||
                _actors.ContainsKey(next) || _reserved.ContainsKey(next) || !Sample(next, space) ||
                !VerifyStep(next, from, out var stance, out _, out _)) continue;
            _plan.Clear();
            _plan.Add(next);
            _highlight.Clear();
            _highlight.Add(next);
            _target = next;
            _admittedTarget = stance;
            _dirty = _ready = true;
            _moved = false;
            return;
        }
    }

    private int PreviewVerifiedPath(Tile goal)
    {
        var paths = CurrentSolution;
        if (!paths.TryGetValue(goal, out var route) || !route.Clear) return 0;
        for (var tile = goal; paths[tile].Parent is { } previous; tile = previous)
            _highlight.Add(tile);
        return route.Depth;
    }
}
