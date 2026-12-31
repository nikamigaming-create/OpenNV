using Godot;
using Tile = OpenNV.Runtime.World.Cells.NativeHexFloor.Tile;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class NativeHexBoard
{
    private readonly record struct Claim(Tile Tile, Vector3 Goal, ulong Until);
    private readonly Dictionary<CharacterBody3D, Claim> _claims = [];
    private readonly Dictionary<Tile, CharacterBody3D> _reserved = [];
    private readonly List<CharacterBody3D> _retired = [];
    private readonly List<Tile> _pads = [];

    private void Release(CharacterBody3D actor)
    {
        if (!_claims.Remove(actor, out var claim)) return;
        _reserved.Remove(claim.Tile);
        _dirty = true;
    }

    private void RefreshReservations(ulong now)
    {
        _retired.Clear();
        foreach (var (actor, claim) in _claims)
            if (!GodotObject.IsInstanceValid(actor) || !actor.IsInsideTree() ||
                actor.IsQueuedForDeletion() || !actor.IsVisibleInTree() || claim.Until <= now ||
                _actors.TryGetValue(claim.Tile, out var occupant) && occupant != actor)
                _retired.Add(actor);
        foreach (var actor in _retired) Release(actor);
    }

    private bool UnavailableToActor(Tile tile, CharacterBody3D actor) =>
        _actors.TryGetValue(tile, out var occupant) && occupant != actor ||
        _reserved.TryGetValue(tile, out var owner) && owner != actor ||
        tile == _target || _plan.Contains(tile) ||
        Horizontal(tile.Center, _player.GlobalPosition) < Floor.Spacing * .91f &&
            Math.Abs(tile.Center.Y - _player.GlobalPosition.Y) < _player.PhysicalHeight;

    // Reservations are intent only. A mob keeps occupying its actual contact
    // until it has walked to the new point through its own movement owner.
    // Reconstruct them from living bodies after loading or changing views.
    internal Vector3? ClaimActorPad(CharacterBody3D actor, float contactOffset, NativeCapsuleNavigation.EdgeQuery sweep,
        Func<Vector3, bool>? allowed = null)
    {
        var now = Time.GetTicksMsec();
        var origin = actor.GlobalPosition;
        var contact = origin + Vector3.Up * contactOffset;
        var distance = Floor.Spacing * 2.05f;
        var tolerance = Math.Max(actor.SafeMargin * 8, .04f * Floor.Spacing);
        if (_claims.TryGetValue(actor, out var existing))
        {
            if (now < existing.Until && !UnavailableToActor(existing.Tile, actor) &&
                origin.DistanceSquaredTo(existing.Goal) < distance * distance &&
                allowed?.Invoke(existing.Goal) != false)
                return Horizontal(origin, existing.Goal) > tolerance ? existing.Goal : null;
            Release(actor);
        }
        _pads.Clear();
        foreach (var tile in Floor.Around(contact, distance))
            if (Math.Abs(tile.Center.Y - contact.Y) <= Tolerance &&
                tile.Center.DistanceSquaredTo(contact) <= distance * distance && !UnavailableToActor(tile, actor))
                _pads.Add(tile);
        _pads.Sort((a, b) =>
        {
            int compare = a.Center.DistanceSquaredTo(contact).CompareTo(b.Center.DistanceSquaredTo(contact));
            if (compare != 0) return compare;
            compare = a.Address.X.CompareTo(b.Address.X);
            return compare != 0 ? compare : a.Address.Y.CompareTo(b.Address.Y);
        });
        var space = actor.GetWorld3D().DirectSpaceState;
        foreach (var tile in _pads)
        {
            if (!Sample(tile, space) || !ClearPad(tile, space, actor)) continue;
            var point = StandAt(tile) - Vector3.Up * contactOffset;
            if (allowed?.Invoke(point) == false ||
                !sweep.ValidateDirectSegment(origin, point, out var landed, out _) ||
                Horizontal(landed, point) > .06f || Math.Abs(landed.Y - point.Y) > Tolerance) continue;
            _reserved.Add(tile, actor);
            _claims.Add(actor, new(tile, landed, now + 420));
            _dirty = true;
            return Horizontal(origin, landed) > tolerance ? landed : null;
        }
        return null;
    }
}
