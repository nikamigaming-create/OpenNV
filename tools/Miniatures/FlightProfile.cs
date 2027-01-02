using System.Diagnostics;
using System.Text.Json;
using Godot;

public partial class Atlas
{
    // This measures delivery of rendered frames without encoding or GPU readback.
    // Game time may be fixed for identical camera paths. Use a wall clock here.
    private readonly Stopwatch loadTime = Stopwatch.StartNew();
    private int profileFrames;
    private double previousFrame, firstFrame, peakVideo;
    private readonly List<double> intervals = [], calls = [], triangles = [];

    private void Profile(string[] args)
    {
        if (args.SingleOrDefault(s => s.StartsWith("--profile=")) is not { } option) return;
        if (encoder != null || !observing || testing || DisplayServer.GetName() == "headless" ||
            !int.TryParse(option[10..], out profileFrames) || profileFrames is < 2 or > 36000)
            throw new ArgumentException("Specify 2–36000 frames for an unrecorded, rendered observation");
        GetWindow().Unfocusable = true;
        RenderingServer.FramePostDraw += SampleDelivery;
    }

    private void SampleDelivery()
    {
        double now = loadTime.Elapsed.TotalMilliseconds;
        if (previousFrame > 0) intervals.Add(now - previousFrame);
        else firstFrame = now;
        previousFrame = now;
        peakVideo = Math.Max(peakVideo, Godot.Performance.GetMonitor(Godot.Performance.Monitor.RenderVideoMemUsed));
        calls.Add(Godot.Performance.GetMonitor(Godot.Performance.Monitor.RenderTotalDrawCallsInFrame));
        triangles.Add(Godot.Performance.GetMonitor(Godot.Performance.Monitor.RenderTotalPrimitivesInFrame));
        if (calls.Count < profileFrames) return;
        RenderingServer.FramePostDraw -= SampleDelivery;
        profileFrames = 0;
        static double Rank(List<double> values, double rank) =>
            values[(int)Math.Ceiling(values.Count * rank) - 1];
        intervals.Sort();
        calls.Sort();
        triangles.Sort();
        using var process = Process.GetCurrentProcess();
        var viewport = GetViewport().GetVisibleRect().Size;
        GD.Print("Performance " + JsonSerializer.Serialize(new
        {
            world = country.Name,
            place = stops[0].Key,
            width = viewport.X,
            height = viewport.Y,
            frames = calls.Count,
            firstFrameMs = firstFrame,
            medianMs = Rank(intervals, .5),
            p95Ms = Rank(intervals, .95),
            p99Ms = Rank(intervals, .99),
            worstMs = intervals[^1],
            videoBytes = peakVideo,
            workingSetPeakBytes = process.PeakWorkingSet64,
            medianDraws = Rank(calls, .5),
            medianPrimitives = Rank(triangles, .5)
        }));
        GetTree().Quit();
    }
}
