using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicStudioAudit
{
    private async Task ApproachOnFoot(ClassicPlayerController controller, int goal, Action<Key> key, Func<Task> settle, bool allowExit = false)
    {
        var world = controller.GetParent<ClassicWorldPreview>();
        var camera = world.Camera;
        var player = controller.Player;
        var viewport = GetViewport();
        key(Key.Home);
        await settle();
        var until = Time.GetTicksMsec() + (allowExit ? 140000UL : 45000UL);
        while (player.Tile != goal)
        {
            if (allowExit)
            {
                key(Key.Home);
                await settle();
                if (!IsInstanceValid(controller) || !controller.IsInsideTree()) return;
            }
            var from = player.Tile;
            var path = ClassicHexGrid.Path(from, goal, player.Walkable);
            var clicked = false;
            var screen = viewport.GetVisibleRect();
            var low = screen.End.Y - controller.Hud.Size.Y * controller.Hud.Scale.Y - 16;
            foreach (var step in path.Take(8).Reverse())
            {
                var foot = world.Relief.Foot(Fo1HexMath.Center(step));
                if (camera.IsPositionBehind(foot)) continue;
                var point = camera.UnprojectPosition(foot);
                if (point.Y > low || !screen.Grow(-16).HasPoint(point) ||
                    world.Relief.Pick(camera.ProjectRayOrigin(point), camera.ProjectRayNormal(point)) != step ||
                    ClassicWorldPicking.Actor(world, player, point) is not null ||
                    ClassicWorldPicking.Item(world, player, point) is not null) continue;
                viewport.PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
                foreach (var pressed in new[] { true, false })
                    viewport.PushInput(new InputEventMouseButton
                    {
                        Position = point,
                        GlobalPosition = point,
                        ButtonIndex = MouseButton.Left,
                        Pressed = pressed
                    }, true);
                clicked = true;
                GD.Print($"OPENNV_ENCOUNTER_WALK from={from} pointer={step} goal={goal} moving={player.Moving}");
                break;
            }
            if (!clicked)
                throw new InvalidOperationException($"No unobstructed approach click from {from} to {goal}, steps={path.Length}.");
            do
            {
                if (Time.GetTicksMsec() > until)
                    throw new TimeoutException($"Encounter approach stopped at {player.Tile} before {goal}: {player.Status}");
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            } while (player.Moving);
            if (allowExit && (!IsInstanceValid(controller) || !controller.IsInsideTree() ||
                FindChild("ClassicWorldTravel", true, false) is not null)) return;
            if (player.Tile == from)
                throw new InvalidOperationException($"Movement from {from} to {goal} refused: {player.Status}");
        }
    }

    private async Task CheckViews(ClassicPlayerController controller, Action<Key> key, Func<Task> settle)
    {
        var player = controller.Player;
        var world = controller.GetParent<ClassicWorldPreview>();
        var camera = world.Camera;
        var viewport = GetViewport();
        var exits = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == player.Elevation &&
            Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype)).Select(row => row.Tile).ToHashSet();

        // Assert immediately around a keypress, before the world has another tick.
        string State() => JsonSerializer.Serialize(new
        {
            player.MapPath,
            player.Tile,
            player.Elevation,
            player.Rotation,
            player.Moving,
            player.StepFraction,
            player.HitPoints,
            player.Experience,
            player.CompletedSteps,
            player.NextTile,
            player.Inventory.State,
            Scripts = player.Doors.Save(),
            Events = player.CampaignEvents.Save()
        });
        void Switch()
        {
            var before = State();
            var first = camera.FirstPerson;
            key(Key.F6);
            if (camera.FirstPerson == first || controller.Player != player || State() != before)
                throw new InvalidOperationException("A view switch changed the active character, walk, inventory or script state.");
            GD.Print($"OPENNV_CLASSIC_SWITCH first={camera.FirstPerson} moving={player.Moving} tile={player.Tile} steps={player.CompletedSteps} inventory={player.Inventory.Carried.Count} preserved=true");
        }
        async Task Hold(ulong milliseconds)
        {
            var until = Time.GetTicksMsec() + milliseconds;
            do { await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); }
            while (Time.GetTicksMsec() < until);
        }
        async Task Walk(int preferred, bool switchDuringWalk)
        {
            var screen = viewport.GetVisibleRect();
            var bounds = screen.Grow(-22);
            var low = screen.End.Y - controller.Hud.Size.Y * controller.Hud.Scale.Y - 18;
            var feet = controller.PlayerPosition;
            var candidates = player.Walkable.Where(t => ClassicHexGrid.Distance(t, player.Tile) is >= 2 and <= 9)
                .Select(t => (Tile: t, Foot: world.Relief.Foot(Fo1HexMath.Center(t))))
                .Where(c => !camera.IsPositionBehind(c.Foot))
                .Select(c => (c.Tile, Point: camera.UnprojectPosition(c.Foot), Score:
                    2 * Math.Abs(ClassicHexGrid.Distance(player.Tile, c.Tile) - preferred) +
                    (camera.GlobalBasis.Z.Dot(c.Foot - feet) + Math.Abs(camera.GlobalBasis.X.Dot(c.Foot - feet))) * .15f))
                .Where(c => bounds.HasPoint(c.Point) && c.Point.Y < low)
                .OrderBy(c => c.Score).ThenBy(c => c.Tile);
            foreach (var candidate in candidates)
            {
                var (tile, point, _) = candidate;
                var path = ClassicHexGrid.Path(player.Tile, tile, player.Walkable);
                if (path.Length is < 2 or > 11 || path.Any(exits.Contains) ||
                    world.Relief.Pick(camera.ProjectRayOrigin(point), camera.ProjectRayNormal(point)) != tile ||
                    ClassicWorldPicking.Item(world, player, point) is not null || ClassicWorldPicking.Actor(world, player, point) is not null)
                    continue;
                var before = player.CompletedSteps;
                viewport.PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
                await Hold(180);
                foreach (var pressed in new[] { true, false })
                    viewport.PushInput(new InputEventMouseButton
                    {
                        Position = point,
                        GlobalPosition = point,
                        ButtonIndex = MouseButton.Left,
                        Pressed = pressed
                    }, true);
                var until = Time.GetTicksMsec() + 13000;
                var switched = false;
                while (player.Moving && Time.GetTicksMsec() < until)
                {
                    if (switchDuringWalk && !switched && player.CompletedSteps > before)
                    {
                        Switch();
                        switched = true;
                    }
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                }
                if (player.Tile != tile || player.Moving || switchDuringWalk && !switched)
                    throw new InvalidOperationException($"Ordinary floor click did not finish to {tile} at {player.Tile}. {player.Status}");
                GD.Print($"OPENNV_CLASSIC_ARRIVED tile={tile} steps={player.CompletedSteps - before} first={camera.FirstPerson}");
                return;
            }
            throw new InvalidOperationException($"No visible reachable floor for a multi-step click. first={camera.FirstPerson}");
        }

        if (camera.FirstPerson)
        {
            Switch();
            await settle();
        }
        using var excerpt = PlayExcerpt.Begin(this);
        await Walk(6, false);
        await Hold(260);
        await Walk(5, true);
        await Hold(400);
        // Sweep the first-person view back along the path with the same
        // right-drag events used in the desktop session.
        var center = viewport.GetVisibleRect().GetCenter();
        for (var step = 0; step < 42; step++)
        {
            viewport.PushInput(new InputEventMouseMotion
            {
                Position = center,
                GlobalPosition = center,
                Relative = new Vector2(Mathf.Pi / (.005f * 42), 1.3f),
                ButtonMask = MouseButtonMask.Right
            }, true);
            await Hold(29);
        }
        await settle();
        await Walk(4, false);
        await Hold(260);
        Switch();
        await settle();
        key(Key.I);
        await settle();
        if (!GetTree().Paused || !controller.FindChildren("*", "", true, false).OfType<ClassicInventoryScreen>().Any())
            throw new InvalidOperationException("Shared inventory did not open after the view change.");
        await Hold(1150);
        key(Key.Escape);
        await settle();
        if (GetTree().Paused) throw new InvalidOperationException("Inventory did not return control.");
        await Walk(4, false);
        await Hold(480);
        GD.Print($"OPENNV_CLASSIC_VIEWS_PASS game={player.Choice.Campaign} steps={player.CompletedSteps} inventory=true first=false contacts={controller.PlayedFootfalls}");
    }
}
