using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

/// <summary>What the workers are making, one piece for each reference. Whoever takes a piece owns it; the rest are freed.</summary>
internal sealed class NativeWorkerBuilds<T>(Action<T> free) where T : class
{
    private readonly Dictionary<FalloutFormKey, Task<T>> _builds = [];
    private readonly CancellationTokenSource _cancellation = new();

    internal void Begin(FalloutFormKey reference, Func<T> build) =>
        _builds.Add(reference, FalloutContentWorkers.Run(build, _cancellation.Token));

    internal Task? Find(FalloutFormKey reference) => _builds.GetValueOrDefault(reference);

    /// <summary>The finished piece, if one was begun. What went wrong in making it is thrown here.</summary>
    internal T? Take(FalloutFormKey reference) => _builds.Remove(reference, out var build) ? build.GetAwaiter().GetResult() : null;

    /// <summary>Begins nothing more and frees what nobody took. Until this has ended, the workers still read what they build from.</summary>
    internal async Task Discard()
    {
        _cancellation.Cancel();
        var left = _builds.Values.ToArray();
        _builds.Clear();
        foreach (var build in left)
            try { free(await build.ConfigureAwait(false)); }
            catch (OperationCanceledException) { }
            catch (Exception error) { GD.Print($"OPENNV_UNWANTED_BUILD_FAILED {error.Message}"); }
        _cancellation.Dispose();
    }
}
