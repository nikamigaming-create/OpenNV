using OpenNV.Runtime.SceneGraph;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Tools;

public sealed partial class PlayAudit
{
    private void SwitchView(RuntimeNativePlayer player)
    {
        var session = _opening ?? throw new InvalidOperationException("Missing campaign driver.");
        string State() => JsonSerializer.Serialize(new
        {
            session.ActiveCell,
            session.Stage,
            session.Vitals,
            session.InventoryState,
            player.WeaponDrawn,
            player.SourceControls,
            Quests = session.Quests.Capture()
        });
        var start = player.GlobalTransform;
        var before = State();
        var wasHex = player.HexWorldView;
        KeyPress(Key.F6);
        var camera = GetViewport().GetCamera3D();
        if (!ReferenceEquals(_player, player) || !ReferenceEquals(_opening, session) || player.GlobalTransform != start ||
            wasHex == player.HexWorldView || camera is null || (camera.Name == "HexCamera") != player.HexWorldView ||
            !string.Equals(before, State(), StringComparison.Ordinal))
            throw new InvalidOperationException($"View change failed: fromHex={wasHex} toHex={player.HexWorldView} " +
                $"camera={camera?.Name} transform={player.GlobalTransform == start} actor={ReferenceEquals(_player, player)} " +
                $"session={ReferenceEquals(_opening, session)} state={string.Equals(before, State(), StringComparison.Ordinal)}");
        GD.Print($"OPENNV_VIEW_SWITCH hex={player.HexWorldView} camera={camera.Name} position={start.Origin} state=preserved");
    }

    // A Pip-Boy row is rendered on a separate viewport. A raw rectangle
    // center would click a different pixel on the projected arm screen.
    private void ClickInventoryRow(Control pip, int row)
    {
        var device = pip.FindChildren("*", "", true, false).OfType<Presentation.Ui.NativeOwnedRenderedDevice>().Single();
        var visible = pip.FindChildren("*", "BaseButton", true, false).OfType<BaseButton>().Where(button =>
                button.HasMeta("opennv_source_choice_kind") && button.GetMeta("opennv_source_choice_kind").AsString() == "inventory-item" &&
                button.IsVisibleInTree() && !button.Disabled && !button.IsQueuedForDeletion() && button.GetGlobalRect().HasArea())
            .OrderBy(button => button.GetGlobalRect().Position.Y).ToArray();
        if (row <= 0 || row > visible.Length) throw new InvalidOperationException($"Inventory row {row} outside visible list ({visible.Length}).");
        var item = visible[row - 1];
        var rect = item.GetGlobalRect();
        var size = item.GetViewport().GetVisibleRect().Size;
        var uv = rect.GetCenter() / size;
        var surface = device.Surface;
        var screen = device.Geometry(surface.ScreenName);
        var indices = surface.ScreenIndices;
        var coords = surface.ScreenUvs;
        var vertices = surface.ScreenVertices;
        for (int i = 0; i < indices.Length; i += 3)
        {
            int a = indices[i], b = indices[i + 1], c = indices[i + 2];
            var ab = coords[b] - coords[a];
            var ac = coords[c] - coords[a];
            var det = ab.Cross(ac);
            if (Math.Abs(det) < 1e-8f) continue;
            var v = (uv - coords[a]).Cross(ac) / det;
            var w = ab.Cross(uv - coords[a]) / det;
            if (v < 0 || w < 0 || v + w > 1) continue;
            var point = screen.ToGlobal(vertices[a] * (1 - v - w) + vertices[b] * v + vertices[c] * w);
            if (device.Camera.IsPositionBehind(point)) continue;
            var pixel = device.Camera.UnprojectPosition(point);
            if (!device.View.GetVisibleRect().HasPoint(pixel) || device.PickScreen(pixel) is not { } read ||
                !rect.HasPoint(read * size)) continue;
            GD.Print($"OPENNV_WALK_ITEM row={row} id={item.GetMeta("opennv_source_choice_id")} pixel={pixel}");
            ClickAt(pip.GlobalPosition + pixel);
            return;
        }
        throw new InvalidOperationException($"Inventory row {row} is obscured on the device.");
    }

    // Reproject the requested moving body before each mouse gesture. Occlusion,
    // spread, the muzzle trace and damage all remain under gameplay control.
    private void TryAimAtBody(RuntimeNativePlayer player, string suffix)
    {
        if (!player.HexViewActive || player.HexBoard is not { } board ||
            GetViewport().GetCamera3D() is not { } camera || suffix.Length == 0)
            throw new InvalidOperationException("A visible hex view and subject are required.");
        var actor = (player.HexActors?.Invoke() ?? []).SingleOrDefault(n =>
            n.Name.ToString().EndsWith(suffix, StringComparison.OrdinalIgnoreCase));
        if (actor is not null && RuntimeNativeActorCombat.Find(actor) is { Dead: false } subject)
        {
            foreach (var shape in actor.GetChildren().OfType<CollisionShape3D>())
            {
                if (shape.Disabled || camera.IsPositionBehind(shape.GlobalPosition)) continue;
                var center = camera.UnprojectPosition(shape.GlobalPosition);
                var radius = center.DistanceTo(camera.UnprojectPosition(shape.GlobalPosition + camera.GlobalBasis.X * .08f));
                foreach (var offset in new[] { Vector2.Zero, Vector2.Up, Vector2.Down, Vector2.Left, Vector2.Right })
                {
                    var screen = center + offset * radius;
                    if (!GetViewport().GetVisibleRect().HasPoint(screen) ||
                        NativeHexRay.Screen(camera, screen, player.CutHeight) is not { } ray ||
                        board.AimPoint(ray, out var contact) is null || RuntimeNativeActorCombat.Find(contact) != subject) continue;
                    GD.Print($"OPENNV_WALK_AIM body={actor.Name} screen={screen} point={shape.GlobalPosition}");
                    ClickAt(screen, true);
                    return;
                }
            }
        }
        GD.Print($"OPENNV_WALK_NO_SHOT subject={suffix} position={actor?.GlobalPosition} alive={RuntimeNativeActorCombat.Find(actor)?.Dead == false}");
    }

    private void InspectBodies(RuntimeNativePlayer player, float distance)
    {
        var camera = GetViewport().GetCamera3D() ?? throw new InvalidOperationException("Missing gameplay camera.");
        var space = player.GetWorld3D().DirectSpaceState;
        foreach (var body in player.HexActors?.Invoke() ?? [])
        {
            if (body.GlobalPosition.DistanceTo(player.GlobalPosition) > distance) continue;
            if (body is RuntimeNativeCreature { Combat: { Dead: false } combat } creature)
            {
                if (creature.FollowingPlayer)
                    GD.Print($"OPENNV_WALK_FOLLOW actor={body.Name} head={combat.DialogueTargetPoint} view={camera.UnprojectPosition(combat.DialogueTargetPoint)} motion={JsonSerializer.Serialize(combat.MotionObservation)}");
            }
            foreach (var shape in body.GetChildren().OfType<CollisionShape3D>())
            {
                if (shape.Disabled) continue;
                var point = shape.GlobalPosition;
                var screen = camera.UnprojectPosition(point);
                var ray = NativeHexRay.Screen(camera, screen, player.CutHeight);
                var hit = ray.HasValue ? player.HexBoard?.AimPoint(ray.Value) : null;
                var excluded = new Godot.Collections.Array<Rid>(player.CombatCollisionRids);
                using var owner = (Godot.Collections.Array)excluded;
                using var query = NativeRays.Between(player.Camera.GlobalPosition, point,
                    player.CollisionMask | player.CollisionLayer, excluded);
                query.CollideWithAreas = true;
                using var probe = space.IntersectRay(query);
                var collider = probe.TryGetValue("collider", out var value) ? value.AsGodotObject() as Node : null;
                GD.Print($"OPENNV_WALK_BODY name={body.Name} world={body.GlobalPosition} center={point} type={shape.Shape.GetClass()} " +
                    $"layer={body.CollisionLayer} screen={screen} pointer={hit} sight={collider?.Name}");
            }
        }
    }
}
