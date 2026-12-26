using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicStudioAudit
{
    private static bool Measure => OS.GetEnvironment("OPENNV_CLASSIC_PROFILE") == "1";

    // Observe a bounded interval with no viewport readback, captures or file I/O.
    // Wall time includes presentation. Render telemetry is collected separately
    // on the render thread, outside the gameplay update.
    private async Task MeasureView(string name, ClassicWorldPreview world, int frames = 240)
    {
        if (!Measure) return;
        var view = GetViewport().GetViewportRid();
        var after = RenderingServer.SignalName.FramePostDraw;
        var wall = new List<double>(frames);
        var gpu = new List<double>(frames);
        var cpu = new List<double>(frames);
        var draws = new List<double>(frames);
        var primitives = new List<double>(frames);
        int pending = 0;
        var sample = Callable.From(() =>
        {
            cpu.Add(RenderingServer.ViewportGetMeasuredRenderTimeCpu(view));
            gpu.Add(RenderingServer.ViewportGetMeasuredRenderTimeGpu(view));
            Volatile.Write(ref pending, 0);
        });
        RenderingServer.ViewportSetMeasureRenderTime(view, true);
        try
        {
            for (var i = 0; i < 20; i++) await ToSignal(RenderingServer.Singleton, after);
            var t = Time.GetTicksUsec();
            for (var i = 0; i < frames; i++)
            {
                await ToSignal(RenderingServer.Singleton, after);
                var now = Time.GetTicksUsec();
                wall.Add((now - t) / 1000.0);
                t = now;
                draws.Add(Godot.Performance.GetMonitor(Godot.Performance.Monitor.RenderTotalDrawCallsInFrame));
                primitives.Add(Godot.Performance.GetMonitor(Godot.Performance.Monitor.RenderTotalPrimitivesInFrame));
                if (Interlocked.Exchange(ref pending, 1) == 0) RenderingServer.CallOnRenderThread(sample);
            }
            while (Volatile.Read(ref pending) != 0) await ToSignal(RenderingServer.Singleton, after);
        }
        finally { RenderingServer.ViewportSetMeasureRenderTime(view, false); }
        static double P(List<double> values, double p = .5) =>
            values.Order().ElementAt((int)Math.Ceiling(values.Count * p) - 1);
        var size = GetViewport().GetVisibleRect().Size;
        GD.Print($"OPENNV_VIEW profile={name} pixels={size.X}x{size.Y} mode={RenderingServer.GetCurrentRenderingMethod()} " +
            $"frames={frames} fps={1000 / wall.Average():F1} p50={P(wall):F2} p95={P(wall, .95):F2} p99={P(wall, .99):F2} " +
            $"over33={wall.Count(v => v > 33.33)} gpu={P(gpu):F2} renderCpu={P(cpu):F2} gpuSamples={gpu.Count} " +
            $"draws={P(draws)} primitives={P(primitives)} vramMiB={Godot.Performance.GetMonitor(Godot.Performance.Monitor.RenderVideoMemUsed) / 1048576:F0} " +
            $"nodes={world.GetChildCount()} bodies={world.GetChildren().OfType<ClassicPlayerBody>().Count()} " +
            $"vsync={DisplayServer.WindowGetVsyncMode()} cap={Engine.MaxFps}");
    }

    private static void SkinInputs(ClassicWorldPreview world, int serial)
    {
        if (!Measure) return;
        var body = world.GetChildren().OfType<ClassicPlayerBody>()
            .SingleOrDefault(b => b.HasMeta("source_serial") && b.GetMeta("source_serial").AsInt32() == serial);
        if (body is null) return;
        var unique = new HashSet<ulong>();
        foreach (var part in body.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            for (var i = 0; i < part.Mesh.GetSurfaceCount(); i++)
            {
                if (part.GetActiveMaterial(i) is not ShaderMaterial shader || !shader.HasMeta("opennv_facegen_base_mod") ||
                    !unique.Add(shader.GetInstanceId())) continue;
                string Stats(string map)
                {
                    var texture = (Texture2D)shader.GetShaderParameter(map);
                    using var image = texture.GetImage();
                    if (image.IsCompressed() && image.Decompress() != Error.Ok) return "compressed";
                    var min = Vector3.One;
                    var max = Vector3.Zero;
                    var sum = Vector3.Zero;
                    int count = 0;
                    for (int x = 0; x < image.GetWidth(); x += Math.Max(image.GetWidth() / 100, 1))
                        for (int y = 0; y < image.GetHeight(); y += Math.Max(image.GetHeight() / 100, 1))
                        {
                            var c = image.GetPixel(x, y);
                            var rgb = new Vector3(c.R, c.G, c.B);
                            min = min.Min(rgb);
                            max = max.Max(rgb);
                            sum += rgb;
                            count++;
                        }
                    return $"{image.GetWidth()}x{image.GetHeight()} {min:F2}/{sum / count:F2}/{max:F2}";
                }
                GD.Print($"OPENNV_SURFACE {shader.GetMeta("opennv_facegen_base_texture")} {Stats("base_map")} " +
                    $"tone={shader.GetMeta("opennv_facegen_base_mod")} {Stats("base_mod_map")} " +
                    $"detail={shader.GetMeta("opennv_facegen_detail_mod")} {Stats("detail_mod_map")}");
            }
        }
    }
}
