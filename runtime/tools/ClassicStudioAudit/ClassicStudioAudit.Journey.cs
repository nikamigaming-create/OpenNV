using System.Globalization;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicStudioAudit
{
    // Test input describes desired map indices only. No selection, movement,
    // quest, spawn or transition is injected into the session.
    private async Task CheckJourney(ClassicPlayerController active, Action<Key> key, Func<Task> settle, Action<Control> click)
    {
        var player = active.Player;
        var requests = OS.GetEnvironment("OPENNV_CLASSIC_TRIP").Split(',', StringSplitOptions.TrimEntries);
        if (requests.Length == 0 || requests.Any(string.IsNullOrWhiteSpace))
            throw new ArgumentException("Provide a sequence of local or world: map indices.");
        var first = player.MapPath;
        var steps = player.CompletedSteps;
        var committed = 0;
        ClassicPlayerController Current() =>
            FindChildren("*", "", true, false).OfType<ClassicPlayerController>().Single();
        using var excerpt = PlayExcerpt.Begin(this);
        foreach (var request in requests)
        {
            var before = player.MapPath;
            var at = player.Tile;
            var priorSteps = player.CompletedSteps;
            var overland = request.StartsWith("world:", StringComparison.Ordinal);
            var index = int.Parse(overland ? request[6..] : request, NumberStyles.None, CultureInfo.InvariantCulture);
            var destination = player.Catalog.ResolveMap(index);
            var target = overland ? ClassicMapCatalog.WorldExitIndex : index;
            var exits = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == player.Elevation &&
                (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype)).ToArray();
            var borders = exits.Select(row => row.Tile).ToHashSet();
            var paths = exits.Where(row => row.InstanceValues.Count == 4 && row.InstanceValues[0] == target &&
                    player.Walkable.Contains(row.Tile))
                .Select(row => ClassicHexGrid.Path(at, row.Tile, tile =>
                    player.Walkable.Contains(tile) && (!borders.Contains(tile) || tile == row.Tile)))
                .Where(path => path.Length > 0).OrderBy(path => path.Length).ToArray();
            GD.Print($"OPENNV_JOURNEY_LEG map={before} at={at} desired={destination} world={overland} " +
                $"paths={paths.Length} nearest={paths.FirstOrDefault()?.Length} exits={borders.Count} " +
                $"walkable={player.Walkable.Count} steps={priorSteps} mode={player.Combat.Phase}");
            if (paths.Length == 0) throw new InvalidDataException($"No reachable exit to {request} from {before} at {at}.");
            await ApproachOnFoot(active, paths[0][^1], key, settle, true);
            await settle();
            if (overland)
            {
                if (FindChild("ClassicWorldTravel", true, false) is not ClassicWorldTravelScreen ||
                    !GetTree().Paused || player.MapPath != before)
                    throw new InvalidOperationException($"Missing world menu at {player.Tile}: {player.Status}");
                var stops = player.WorldDestinations();
                var offered = Array.FindIndex(stops, stop => stop.MapPath == destination);
                if (offered < 0) throw new InvalidDataException($"No offered entrance for {destination}.");
                for (var i = 0; i < offered; ++i) key(Key.Down);
                await settle();
                GD.Print($"OPENNV_JOURNEY_WORLD exit={player.Tile} count={stops.Length} pick={offered} " +
                    $"area={stops[offered].Area} entrance={stops[offered].Name}");
                if (excerpt is not null) await HoldJourneyFrame(1550);
                key(Key.Enter);
                await settle();
            }
            active = Current();
            if (GetTree().Paused || !ReferenceEquals(active.Player, player) || player.MapPath != destination ||
                player.CompletedSteps <= priorSteps || player.Moving || player.HitPoints <= 0)
                throw new InvalidDataException($"Uncommitted route {before} to {destination}, at {player.MapPath} " +
                    $"{player.Tile}, paused={GetTree().Paused}, {player.Status}");
            committed++;
            var scene = active.GetParent<ClassicWorldPreview>();
            GD.Print("OPENNV_JOURNEY_ENTER " + JsonSerializer.Serialize(new
            {
                before,
                destination,
                player.Tile,
                player.Elevation,
                player.CompletedSteps,
                player.HitPoints,
                scene.SourceSha256,
                visualFailures = scene.Unresolved.Count,
                mapFailures = player.CampaignEvents.Failures.Take(2),
                timerFailures = player.Doors.Failures.Take(2),
                actorFailures = player.Actors.Failures.Take(2)
            }));
            if (excerpt is not null) await HoldJourneyFrame(850);
        }
        // Exercise both perspectives at the destination and land a real step.
        var last = active.GetParent<ClassicWorldPreview>();
        key(Key.V);
        await settle();
        if (!last.Camera.FirstPerson) throw new InvalidDataException("Destination first person failed.");
        if (excerpt is not null) await HoldJourneyFrame(1780);
        key(Key.V);
        await settle();
        if (last.Camera.FirstPerson) throw new InvalidDataException("Destination hex view failed.");
        var grids = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == player.Elevation &&
            Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype)).Select(row => row.Tile).ToHashSet();
        var goal = player.Walkable.Where(tile => ClassicHexGrid.Distance(player.Tile, tile) == 6 && !grids.Contains(tile))
            .Select(tile => ClassicHexGrid.Path(player.Tile, tile, player.Walkable))
            .Where(path => path.Length == 6 && !path.Any(grids.Contains))
            .OrderBy(path => path[^1]).FirstOrDefault() ?? throw new InvalidDataException("No six-step approach at destination.");
        await ApproachOnFoot(active, goal[^1], key, settle);
        await settle();
        var snapshot = (player.MapPath, player.Elevation, player.Tile, player.HitPoints, player.CompletedSteps,
            player.Choice.Character.Name, Items: JsonSerializer.Serialize(player.Inventory.State));
        key(Key.Escape);
        await settle();
        var leave = FindChild("ClassicReturnToBrowser", true, false) as Button;
        if (leave?.IsVisibleInTree() != true || leave.Disabled) throw new InvalidOperationException("No save and return action.");
        click(leave);
        await settle();
        var resume = FindChild("ClassicContinue", true, false) as Button;
        if (resume?.IsVisibleInTree() != true || resume.Disabled) throw new InvalidOperationException("No committed Continue.");
        click(resume);
        await settle();
        var loaded = Current().Player;
        if (ReferenceEquals(loaded, player) || snapshot != (loaded.MapPath, loaded.Elevation, loaded.Tile, loaded.HitPoints,
            loaded.CompletedSteps, loaded.Choice.Character.Name, JsonSerializer.Serialize(loaded.Inventory.State)))
            throw new InvalidDataException("Continue changed character, location, steps, health or inventory.");
        GD.Print($"OPENNV_CLASSIC_JOURNEY_PASS from={first} to={loaded.MapPath} legs={committed} " +
            $"steps={loaded.CompletedSteps - steps} at={loaded.Tile} pointer=true continue=true views=true " +
            "campaignComplete=false travelTime=unverified");
    }

    private async Task HoldJourneyFrame(ulong milliseconds)
    {
        var deadline = Time.GetTicksMsec() + milliseconds;
        do { await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); }
        while (Time.GetTicksMsec() < deadline);
    }
}
