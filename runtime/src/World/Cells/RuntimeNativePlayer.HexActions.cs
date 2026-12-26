using Godot;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

internal sealed record NativeHexAction(Node3D Root, NativeHudTarget Prompt, bool Hostile, bool OpenDoor = false, bool Stackable = false)
{
    internal bool Present => GodotObject.IsInstanceValid(Root) && Root.IsInsideTree() &&
        !Root.IsQueuedForDeletion() && Root.IsVisibleInTree();
}

internal partial class RuntimeNativePlayer
{
    internal Func<Node, NativeHexAction?>? HexAction { get; set; }
    internal HexStackFan? StackPicker { get; set; }
    internal Camera3D? StackObserver => _xr?.Camera ?? _hexCamera;
    internal bool StackTracked => _xr is { BoardActive: true };
    internal RuntimeNativeNpc? SpeakingBody => _furniturePhase >= 2 ? _furnitureBody : _thirdPerson?.Actor;
    internal float HexReach => _configuration.Player.ActivationDistanceMeters;
    internal bool FaceHexTarget(Vector3 point, bool turnOnly = false)
    {
        if (!HexViewActive || !SourceControls.Looking) return false;
        var direction = point - ActivationOrigin;
        var range = direction.Length();
        if (!float.IsFinite(range) || range < .001f) return false;
        if (direction.X * direction.X + direction.Z * direction.Z > .00001f)
            Rotation = new(0, Mathf.Atan2(-direction.X, -direction.Z), 0);
        if (!turnOnly)
        {
            var limit = _configuration.Player.VerticalLookLimitRadians;
            _pitchRadians = Math.Clamp(Mathf.Asin(Math.Clamp(direction.Y / range, -1, 1)), -limit, limit);
        }
        PublishThirdPersonCamera();
        return true;
    }

    // Recheck the actual avatar eye and every intervening collider. The
    // only permitted exclusions are still-live loot in the clicked pile.
    internal Node? TraceStackTarget(NativeHexAction selected, Vector3 eye, Vector3 direction,
        IReadOnlyList<Node3D> peers)
    {
        if (!selected.Stackable || !selected.Present || !peers.Contains(selected.Root) ||
            !direction.IsFinite() || direction.LengthSquared() < .000001f || HexBoard is null) return null;
        var space = GetWorld3D().DirectSpaceState;
        var excluded = NativeHold.Keep(new Godot.Collections.Array<Rid>(CombatCollisionRids));
        using var owner = (Godot.Collections.Array)excluded;
        using var probe = NativeRays.Between(eye, eye + direction.Normalized() * HexReach,
            CollisionMask | CollisionLayer, excluded);
        probe.CollideWithAreas = true;
        probe.HitBackFaces = false;
        Vector3? first = null;
        while (true)
        {
            using var hit = space.IntersectRay(probe);
            if (!hit.TryGetValue("collider", out var raw) || raw.AsGodotObject() is not CollisionObject3D shape ||
                HexAction?.Invoke(shape) is not { Present: true, Stackable: true, Hostile: false } action) return null;
            var point = hit["position"].AsVector3();
            first ??= point;
            var difference = point - first.Value;
            if (new Vector2(difference.X, difference.Z).Length() > 1.06f * HexBoard.Floor.Spacing ||
                Math.Abs(difference.Y) > 2.1f) return null;
            if (action.Root == selected.Root) return shape;
            if (!peers.Contains(action.Root) || excluded.Contains(shape.GetRid())) return null;
            excluded.Add(shape.GetRid());
            probe.Exclude = excluded;
        }
    }

    internal bool ActivateHexTarget(NativeHexAction selected, Vector3 point, IReadOnlyList<Node3D>? peers = null)
    {
        if (!HexViewActive || !selected.Present || !HexCanActivate || !FaceHexTarget(point)) return false;
        if (selected.Hostile)
        {
            if (!HexCanTarget) return false;
            // The player still chooses body part and confirms the attack.
            OpenVats();
            return VatsMenuActive;
        }
        // Re-run the exact same eye-level trace as an activate keypress. A
        // moving NPC, closed door or different collider must never be used
        // instead of the selected reference.
        var collider = peers is null ? ActivationObject() :
            TraceStackTarget(selected, ActivationOrigin, -InteractionFrame.Basis.Z, peers);
        if (collider is null || HexAction?.Invoke(collider) is not { } live ||
            live.Root != selected.Root || live.Hostile) return false;
        return ActivateReference?.Invoke(collider) == true;
    }
}
