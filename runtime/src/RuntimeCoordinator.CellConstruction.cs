using System.Diagnostics;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private void RejectNativeCellReference(Node3D root, FalloutPlacedReference reference, int previousChildren,
        Exception error)
    {
        while (root.GetChildCount() > previousChildren) root.GetChild(previousChildren).Free();
        _nativeReferenceDivergences[reference.FormKey.ToString()] = error.Message;
        GD.PushError($"OPENNV_NATIVE_REFERENCE_DIVERGENCE reference={reference.FormKey} base={reference.Base}: {error.Message}");
    }

    private async Task AddExteriorLandscapeResponsive(SceneGraph.NativeCellRoot root, FalloutExteriorGridScene grid)
    {
        if (DisplayServer.GetName() == "headless") { AddExteriorLandscape(root, grid); return; }
        var content = RuntimeLiveContentSource.Current!;
        var records = _nativePluginStack!;
        using var cancellation = new CancellationTokenSource();
        var token = cancellation.Token;
        var pending = new Queue<Task<FalloutLandscapeTransport?>>();
        var next = 0;
        var total = Stopwatch.GetTimestamp();
        var slice = total;
        double maximumCellMilliseconds = 0;
        try
        {
            while (next < grid.Cells.Count || pending.Count != 0)
            {
                if (_nativeSessionTransitioning || _retiringNativeSession)
                    throw new OperationCanceledException("Landscape construction session retired.");
                while (next < grid.Cells.Count && pending.Count < FalloutContentWorkers.Concurrency)
                {
                    var cell = grid.Cells[next++];
                    pending.Enqueue(FalloutContentWorkers.Run<FalloutLandscapeTransport?>(() =>
                    {
                        token.ThrowIfCancellationRequested();
                        var landscape = FalloutLandscapeTransportResolver.ResolveCell(records, cell, grid.PersistentCell);
                        if (landscape is null) return null;
                        foreach (var path in landscape.Textures.Values.SelectMany(texture =>
                            new[] { texture.DiffusePath, texture.NormalPath }).OfType<string>().Distinct(StringComparer.OrdinalIgnoreCase))
                        {
                            token.ThrowIfCancellationRequested();
                            _ = content.TryRead(path, null, out _, out _);
                        }
                        RuntimeNativeLandscapeTransportBuilder.Prepare(landscape, _configuration.World.GameUnitsToMeters);
                        return landscape;
                    }, token));
                }
                var source = await pending.Dequeue();
                if (_nativeSessionTransitioning || _retiringNativeSession)
                    throw new OperationCanceledException("Landscape construction session retired.");
                if (source is null) continue;
                using var assembly = new RuntimeNativeLandscapeTransportBuilder.Assembly(source,
                    _configuration.World.GameUnitsToMeters, _nativeLandscapeTextures);
                while (true)
                {
                    if (_nativeSessionTransitioning || _retiringNativeSession)
                        throw new OperationCanceledException("Landscape construction session retired.");
                    var started = Stopwatch.GetTimestamp();
                    var complete = assembly.Advance();
                    maximumCellMilliseconds = Math.Max(maximumCellMilliseconds, Stopwatch.GetElapsedTime(started).TotalMilliseconds);
                    if (complete) { root.AddLandscape(assembly.Take()); break; }
                    if (Stopwatch.GetElapsedTime(slice).TotalMilliseconds < 2) continue;
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    slice = Stopwatch.GetTimestamp();
                }
            }
            if (_nativeSessionTransitioning || _retiringNativeSession)
                throw new OperationCanceledException("Landscape construction session retired.");
            CompleteExteriorLandscape(root, grid);
            GD.Print($"OPENNV_NATIVE_LAND_BUILD cells={grid.Cells.Count} elapsedMs={Stopwatch.GetElapsedTime(total).TotalMilliseconds:F1} " +
                $"maxPublicationStepMs={maximumCellMilliseconds:F1} sourceReads=bounded-workers nativePublication=main-thread");
        }
        finally
        {
            cancellation.Cancel();
            // Source handles cannot retire while an abandoned read still owns
            // them. Only the already rejected/cancelled pending work is drained.
            try { await Task.WhenAll(pending); }
            catch (Exception) when (cancellation.IsCancellationRequested) { }
        }
    }
}
