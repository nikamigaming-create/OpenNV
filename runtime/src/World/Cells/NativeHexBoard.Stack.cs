using Godot;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class NativeHexBoard
{
    private Selection? _choice;
    private NativeHexRay? _choiceRay;
    private bool _choosing;

    private static IEnumerable<Vector3> StackPoints(Vector3 hit, Node3D root)
    {
        yield return hit;
        var center = root.GlobalPosition;
        if (!center.IsEqualApprox(hit)) yield return center;
        foreach (var axis in new[] { Vector3.Up, Vector3.Right, Vector3.Left, Vector3.Forward, Vector3.Back })
            yield return center + axis * .21f;
    }

    private Vector3? StackAim(Selection target, Vector3 eye, IReadOnlyList<Node3D> peers)
    {
        foreach (var point in StackPoints(target.Contact, target.Action.Root))
            if (_player.TraceStackTarget(target.Action, eye, point - eye, peers) is not null)
                return point;
        return null;
    }

    private void CloseStack()
    {
        if (_choosing) _player.StackPicker?.DismissStack();
        _choosing = false;
        _choice = null;
        _choiceRay = null;
    }

    private bool ChooseStack(Selection hit, NativeHexRay ray, PhysicsDirectSpaceState3D space)
    {
        if (!hit.Action.Stackable || _player.StackPicker is not { } picker ||
            _player.StackObserver is not { Current: true } camera) return false;
        var rows = StackHits(hit, ray, space);
        if (rows.Count == 1) return false;
        var peers = rows.Select(row => row.Action.Root).ToArray();
        var choices = rows.Select(row => new HexStackChoice(row.Action.Prompt.Name,
            row.Action.Prompt.Lock ?? row.Action.Prompt.Action, row.Action.Root.GlobalPosition)).ToArray();
        _choosing = true;
        picker.Open(choices, camera, _player.StackTracked,
            () => _choosing && _player.HexBoard == this && _player.HexViewActive && _player.HexCanActivate &&
                rows.All(row => row.Action.Present), index =>
            {
                if (!_choosing || !rows[index].Action.Present) return;
                _choice = rows[index] with { Peers = peers };
                _choiceRay = ray;
            });
        return true;
    }

    // Recast only when the player clicks loot. Bypass individual shapes in the
    // same small stack, never a wall, the table, a living actor or a closed door.
    private List<Selection> StackHits(Selection first, NativeHexRay ray, PhysicsDirectSpaceState3D space)
    {
        var found = new Dictionary<Node3D, Selection> { [first.Action.Root] = first };
        var contact = first.Action.Root.GlobalPosition;
        if (Horizontal(contact, first.Contact) > Floor.Spacing) contact = first.Contact;
        var excluded = NativeHold.Keep(new Godot.Collections.Array<Rid>(_player.CombatCollisionRids));
        using var owner = (Godot.Collections.Array)excluded;
        using var probe = NativeRays.Between(ray.From, ray.To, _interact.CollisionMask, excluded);
        probe.CollideWithAreas = true;
        probe.HitBackFaces = true;
        bool InPile(Vector3 p) => Horizontal(p, contact) <= Floor.Spacing * 1.06f &&
            Math.Abs(p.Y - contact.Y) <= Math.Min(2.1f, _player.HexReach);

        void Trace(NativeHexRay sample, bool local = false)
        {
            while (true)
            {
                if (local)
                {
                    probe.From = sample.From;
                    probe.To = sample.To;
                }
                using var hit = local ? space.IntersectRay(probe) : CastVisible(sample, space, probe);
                if (!hit.TryGetValue("collider", out var raw) || raw.AsGodotObject() is not CollisionObject3D shape ||
                    _player.HexAction?.Invoke(shape) is not { Present: true, Stackable: true } action) return;
                var point = hit["position"].AsVector3();
                if (!InPile(point)) return;
                found.TryAdd(action.Root, new(action, action.Root.ToLocal(point)));
                var id = shape.GetRid();
                if (excluded.Contains(id)) return;
                excluded.Add(id);
                probe.Exclude = excluded;
            }
        }

        Trace(ray);
        // A lower shelf or box can share a footprint while missing the
        // exact pixel of the lid above. Query nearby shapes only as ray
        // proposals. A shape overlap alone cannot make an item selectable.
        using var volume = new CylinderShape3D { Radius = Floor.Spacing * 1.08f, Height = 4.2f };
        using var neighborhood = new PhysicsShapeQueryParameters3D
        {
            Shape = volume,
            Transform = new Transform3D(Basis.Identity, contact),
            CollisionMask = probe.CollisionMask,
            CollideWithAreas = true,
            Exclude = excluded
        };
        var nearby = space.IntersectShape(neighborhood, 128);
        using var results = (Godot.Collections.Array)nearby;
        foreach (var result in nearby)
        {
            if (result["collider"].AsGodotObject() is not CollisionObject3D body ||
                _player.HexAction?.Invoke(body) is not { Present: true, Stackable: true } target ||
                found.ContainsKey(target.Root)) continue;
            var shape = body.ShapeFindOwner(result["shape"].AsInt32());
            var center = body.GlobalTransform * body.ShapeOwnerGetTransform(shape).Origin;
            if (!InPile(center)) center = target.Root.GlobalPosition;
            if (!InPile(center)) continue;
            var camera = _player.StackObserver!;
            foreach (var aim in StackPoints(center, target.Root))
            {
                if (found.ContainsKey(target.Root)) break;
                if (!InPile(aim)) continue;
                // Work out from the actual lid or item that was hit. This
                // sees the near side of a box even if the camera sees only
                // its hollow interior. No cutaway en route between objects.
                if (first.Contact.DistanceSquaredTo(aim) > .0001f)
                    Trace(new(first.Contact, aim), true);
                if (found.ContainsKey(target.Root)) break;
                if (NativeHexRay.Screen(camera, camera.UnprojectPosition(aim), _player.CutHeight) is { } segment)
                    Trace(segment);
            }
        }
        return found.Values.OrderByDescending(row => row.Action.Root.GlobalPosition.Y)
            .ThenBy(row => row.Contact.DistanceSquaredTo(ray.From))
            .ThenBy(row => row.Action.Root.GetInstanceId()).ToList();
    }
}
