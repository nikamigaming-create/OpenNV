using Godot;
using OpenNV.Runtime.Presentation;
using OpenNV.Runtime.SceneGraph;
using System.Diagnostics;
using System.Text.Json;

namespace OpenNV.Runtime.Tools;

public sealed partial class FlightAudit
{
    // Match the route, heading and times of the private New Vegas main-loop probe.
    // The camera streams real cells while the player remains where they took off.
    private async Task MeasureTraversal(Vector3 stood)
    {
        if (DisplayServer.GetName() == "headless" || Engine.TimeScale != 1)
            throw new InvalidOperationException("Traversal requires real-time rendering.");
        int[] speeds = [105, 560, 1000, 2000, 4000, 8000, 16000];
        var scale = _game.FlightUnits;
        var look = new Vector3(0, -MathF.Tan(Mathf.DegToRad(18)), 1);
        var screen = GetViewport().GetVisibleRect().Size;
        using var process = Process.GetCurrentProcess();
        using var work = OperatingSystem.IsWindows() && OS.HasEnvironment("OPENNV_TRAVERSAL_COST") ? new ThreadWork(GetTree()) : null;
        var physics = GetViewport().World3D.DirectSpaceState;
        bool HasSurface(Vector3 point)
        {
            using var ray = NativeRays.Between(new(point.X, 900, point.Z), new(point.X, -400, point.Z));
            using var hit = physics.IntersectRay(ray);
            return hit.ContainsKey("position");
        }
        GD.Print($"OPENNV_TRAVERSAL_START resolution={screen} units={scale} camera=free");
        foreach (var straight in new[] { true, false })
            foreach (var speed in speeds)
            {
                const double radius = 2600, south = -46000, north = 62000;
                Vector3 Position(double units) => scale * (straight
                    ? new Vector3(-20000, 17000, (float)Math.Min(-south, units - north))
                    : new Vector3((float)(-20000 + radius * Math.Sin(units / radius)), 17000,
                        (float)(-20000 - radius * Math.Cos(units / radius))));
                var origin = Position(0);
                _game.Flight.Place(origin, origin + look);
                await Frames(2);
                await Until(() => _game.FlightResident(origin), 60, "No near grid at route start");
                await Frames(2);
                var warm = Stopwatch.GetTimestamp();
                while (Stopwatch.GetElapsedTime(warm).TotalSeconds < 5)
                {
                    Answer();
                    await Frames(1);
                }
                if (!_game.FlightResident(origin) || GetTree().Paused)
                    throw new InvalidOperationException("The route did not settle at the requested origin.");

                var times = new List<double>(2048);
                var cells = new HashSet<(int, int)>();
                int missing = 0, behind = 0, voidBelow = 0, voidAhead = 0;
                int arrivals = 0, warmNodes = 0, uploads = 0, duringArrivals = 0, longest = 0, streak = 0;
                double gap = 0, maxGap = 0;
                double distance = 0;
                var at = origin;
                work?.Restart();
                var start = Stopwatch.GetTimestamp();
                var before = start;
                while (true)
                {
                    await Frames(1);
                    var now = Stopwatch.GetTimestamp();
                    work?.EndPicture();
                    if (GetTree().Paused || FreeFlight.Eye is not { } eye || eye.Origin.DistanceTo(at) > .1f)
                        throw new InvalidOperationException("Flight interrupted or camera displaced.");
                    times.Add(Stopwatch.GetElapsedTime(before, now).TotalMilliseconds);
                    before = now;
                    var backlog = _game.FlightBacklog;
                    arrivals = Math.Max(arrivals, backlog.Arrivals);
                    warmNodes = Math.Max(warmNodes, backlog.Warm);
                    uploads = Math.Max(uploads, backlog.Uploads);
                    if (!_game.FlightResident(at))
                    {
                        missing++;
                        if (backlog.Arrivals > 0) duringArrivals++;
                        longest = Math.Max(longest, ++streak);
                        gap += times[^1];
                        maxGap = Math.Max(maxGap, gap);
                    }
                    else
                    {
                        gap = 0;
                        streak = 0;
                    }
                    var ahead = Position(distance + 4096);
                    if (!_game.FlightResident(ahead)) behind++;
                    if (!HasSurface(at)) voidBelow++;
                    if (!HasSurface(ahead)) voidAhead++;
                    cells.Add((Mathf.FloorToInt(at.X / (4096 * scale)), Mathf.FloorToInt(-at.Z / (4096 * scale))));
                    var elapsed = Stopwatch.GetElapsedTime(start, now).TotalSeconds;
                    if (elapsed >= 9 || (straight && distance >= north - south)) break;
                    distance = straight ? Math.Min(north - south, elapsed * speed) : elapsed * speed;
                    at = Position(distance);
                    _game.Flight.Place(at, at + look);
                }
                times.Sort();
                double Percentile(int p) => Math.Round(times[(int)Math.Ceiling(times.Count * p / 100d) - 1], 2);
                var milliseconds = times.Sum();
                process.Refresh();
                var row = new
                {
                    path = straight ? "straight" : "loop",
                    speed,
                    kmh = Math.Round(speed * scale * 3.6, 1),
                    metres = Math.Round(distance * scale, 1),
                    achieved_kmh = Math.Round(distance * scale * 3600 / milliseconds, 1),
                    cells_seen = cells.Count,
                    frames = times.Count,
                    elapsed_s = Math.Round(milliseconds / 1000, 3),
                    p50 = Percentile(50),
                    p95 = Percentile(95),
                    p99 = Percentile(99),
                    worst = Percentile(100),
                    over25 = times.Count(t => t > 25),
                    over50 = times.Count(t => t > 50),
                    over100 = times.Count(t => t > 100),
                    missing,
                    missing_ahead = behind,
                    no_surface = voidBelow,
                    no_surface_ahead = voidAhead,
                    missing_during_arrivals = duringArrivals,
                    longest_gap_frames = longest,
                    longest_gap_ms = Math.Round(maxGap, 2),
                    peak_arrivals = arrivals,
                    peak_warm_nodes = warmNodes,
                    peak_uploads = uploads,
                    working_mib = process.WorkingSet64 >> 20
                };
                GD.Print("OPENNV_TRAVERSAL_RESULT " + JsonSerializer.Serialize(row));
                if (work is not null) GD.Print($"OPENNV_TRAVERSAL_COST {speed} {work}");
            }
        _game.Flight.Land();
        await Until(() => !FreeFlight.Settling, 60, "Ground unavailable on return");
        await Frames(60);
        if (!_game.FlightResident(stood) || GetViewport().GetCamera3D().GlobalPosition.DistanceTo(stood) > 2)
            throw new InvalidOperationException("The camera did not return to a resident start.");
        GD.Print("OPENNV_TRAVERSAL_COMPLETE");
    }
}
