using Godot;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>How much of the time for one picture the graphics card needs, so that whatever looks better for more of it can take what is left.</summary>
internal static class RenderingRoom
{
    private const double LookSeconds = 1;
    private static double _since;
    private static Rid _view;

    /// <summary>The share of the time that is used: one when it is all gone.</summary>
    internal static double Busy { get; private set; } = .6;

    /// <summary>There is no time to spare. It stays so until there is clearly some again.</summary>
    internal static bool Tight { get; private set; }

    /// <summary>Called once for each frame with whatever view is looked through. Asking makes the game wait for the renderer, so it is done rarely.</summary>
    internal static bool Advance(Viewport view, double seconds)
    {
        _since += seconds;
        if (_since < LookSeconds) return false;
        _since = 0;
        var looked = view.GetViewportRid();
        if (_view != looked)
        {
            RenderingServer.ViewportSetMeasureRenderTime(looked, true);
            _view = looked;
            return false;
        }
        var picture = 1000 / Math.Clamp(DisplayServer.ScreenGetRefreshRate(), 60, 144);
        Busy = RenderingServer.ViewportGetMeasuredRenderTimeGpu(looked) / picture;
        Tight = Busy > (Tight ? .35 : .8);
        return true;
    }
}
