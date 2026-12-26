using Godot;
using Tile = OpenNV.Runtime.World.Cells.NativeHexFloor.Tile;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class NativeHexBoard
{
    private readonly PhysicsRayQueryParameters3D _interact;
    private sealed record Selection(NativeHexAction Action, Vector3 Local)
    {
        internal Vector3 Contact => Action.Root.ToGlobal(Local);
        internal IReadOnlyList<Node3D>? Peers { get; init; }
    }
    private Selection? _selected;
    private Vector3 _approachPoint;
    private int _replans;
    private ulong _inspectAt;
    private NativeHexRay _lastCursor;
    private ulong _resultUntil;
    private Selection? _pointerHit;
    private readonly HashSet<Tile> _tried = [];
    internal NativeHexAction? PointedAction => (_selected ?? _pointerHit)?.Action is { Present: true } action ? action : null;

    internal void ClearHover()
    {
        _pointerHit = null;
        _inspectAt = 0;
    }

    private Selection? PickAction(NativeHexRay ray, PhysicsDirectSpaceState3D space)
    {
        if (_player.HexAction is null || !_player.HexCanActivate) return null;
        using var hit = CastVisible(ray, space, _interact);
        if (!hit.TryGetValue("collider", out var raw) || raw.AsGodotObject() is not Node collider ||
            _player.HexAction(collider) is not { Present: true } action) return null;
        var point = hit["position"].AsVector3();
        // Some animated doors include a stationary threshold or an activation
        // volume across the opening. A supported floor under that part of an
        // open door is a movement target. Its actual leaf still accepts Close.
        if (action.OpenDoor && (collider is Area3D || hit["normal"].AsVector3().Y >= Mathf.Cos(_player.FloorMaxAngle))
            && Pick(ray, space) is not null) return null;
        if (action.Root is CharacterBody3D body)
        {
            // Project a standing character to their live collision body, so a
            // click on the crown also works under a low ceiling.
            var center = body.GlobalPosition;
            var height = Mathf.Clamp(point.Y - center.Y, .12f, 1.35f);
            point = center + Vector3.Up * height;
        }
        return new(action, action.Root.ToLocal(point));
    }

    private bool CanReach(Selection target, Vector3 eye, PhysicsDirectSpaceState3D space)
    {
        var to = target.Contact - eye;
        var reach = _player.HexReach;
        if (to.LengthSquared() < .0001f || to.LengthSquared() > (reach + .85f) * (reach + .85f)) return false;
        if (target.Peers is { } peers)
            return StackAim(target, eye, peers) is not null;
        _interact.From = eye;
        _interact.To = eye + to.Normalized() * reach;
        using var hit = space.IntersectRay(_interact);
        return hit.TryGetValue("collider", out var raw) && raw.AsGodotObject() is Node node &&
            _player.HexAction?.Invoke(node)?.Root == target.Action.Root;
    }

    private void EndAction(Selection selected, bool activate)
    {
        var live = selected.Action.Present;
        var point = activate && live ? selected.Peers is { } peers
            ? StackAim(selected, _player.ActivationOrigin, peers) : selected.Contact : null;
        var accepted = point is { } aim && _player.ActivateHexTarget(selected.Action, aim, selected.Peers);
        GD.Print($"OPENNV_HEX_USE action={selected.Action.Prompt.Action} accepted={accepted} " +
            $"present={live} queued={activate} distance={(live ? _player.ActivationOrigin.DistanceTo(selected.Contact) : -1):F2}");
        Cancel();
        Status = accepted ? selected.Action.Prompt.Action : activate ? "Unavailable" : "No clear approach";
        _resultUntil = Time.GetTicksMsec() + 1250;
    }

    private void Approach(Tile origin, Selection selected, PhysicsDirectSpaceState3D space)
    {
        if (!selected.Action.Present || ++_replans > 16)
        {
            EndAction(selected, false);
            return;
        }
        var eye = _player.ActivationOrigin;
        var actor = selected.Action.Root as CharacterBody3D;
        var desired = actor is null ? 1.34f : Floor.Spacing;
        var reachable = CanReach(selected, eye, space);
        // A short character should come within their own stride of a speaker.
        // The long eye-level activation ray alone can stop them several steps
        // outside the speaker's proximity volume.
        if (selected.Action.Hostile || reachable && (actor is null || _tried.Count > 0 ||
            Horizontal(actor.GlobalPosition, _player.GlobalPosition) <= desired + .12f))
        {
            EndAction(selected, true);
            return;
        }
        var point = _approachPoint = selected.Contact;
        var offset = eye - _player.GlobalPosition;
        // Favor a short, clear approach with about one unoccupied step
        // between the player and speaker. Never relocate either actor.
        var contact = actor?.GlobalPosition ?? point;
        float Score(Tile tile) => Horizontal(tile.Center, _player.GlobalPosition) * (actor is null ? 1 : .10f) +
            MathF.Abs(Horizontal(tile.Center, contact) - desired) * (actor is null ? 1.35f : 1.0f);
        foreach (var tile in Floor.Around(point, _player.HexReach + .8f).OrderBy(Score))
        {
            if (_tried.Contains(tile) || _actors.ContainsKey(tile) ||
                Horizontal(tile.Center, contact) < Math.Min(.48f, _player.PhysicalRadius + .30f) || Math.Abs(tile.Center.Y + offset.Y - point.Y) > _player.HexReach ||
                !Sample(tile, space) || !ClearPad(tile, space) || !CanReach(selected, _support[tile].Center + offset, space)) continue;
            if (!Plan(origin, tile)) continue;
            _tried.Add(tile);
            GD.Print($"OPENNV_HEX_APPROACH from={origin.Address} to={tile.Address} steps={_plan.Count} stance={tile.Center} desired={desired:F2} action={selected.Action.Prompt.Action}");
            return;
        }
        EndAction(selected, reachable);
    }

    private Selection? Inspect(NativeHexRay? pointer, NativeHexRay? click,
        PhysicsDirectSpaceState3D space, ulong now)
    {
        if ((click ?? pointer) is not { } position)
        {
            ClearHover();
            return null;
        }
        if (click is not null || _lastCursor != position || now >= _inspectAt)
        {
            _inspectAt = now + 100;
            _lastCursor = position;
            _pointerHit = PickAction(position, space);
        }
        return _pointerHit;
    }
}
