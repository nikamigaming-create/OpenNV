using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicCanvas
{
    // Keep the same source controls for desktop and stereo. A redirected
    // canvas can be a different size from the headset's per-eye image.
    internal static Rect2 Bounds(Node control)
    {
        var layer = control as CanvasLayer ?? (control as CanvasItem)?.GetCanvasLayerNode();
        var viewport = layer?.CustomViewport as Viewport ?? control.GetViewport();
        return viewport.GetVisibleRect();
    }
}
