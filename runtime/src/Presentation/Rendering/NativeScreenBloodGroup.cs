using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Rendering;

internal sealed partial class NativeScreenBloodGroup(IReadOnlyList<FalloutScreenBloodDrop> drops) : Node2D
{
    private Vector2 _size;
    public override void _Process(double delta)
    {
        var size = GetViewportRect().Size;
        if (_size == size) return;
        _size = size;
        QueueRedraw();
    }
    public override void _Draw()
    {
        var size = GetViewportRect().Size;
        foreach (var drop in drops)
        {
            var center = new Vector2((drop.X * .5f + .5f) * size.X, (.5f - drop.Y * .5f) * size.Y);
            var radius = drop.HalfSize * size.Y;
            Vector2[] points = [center + new Vector2(-radius, -radius), center + new Vector2(radius, -radius),
                center + new Vector2(radius, radius), center + new Vector2(-radius, radius)];
            Vector2[] uv = [new(drop.AtlasU + .5f, drop.AtlasV + .5f), new(drop.AtlasU, drop.AtlasV + .5f),
                new(drop.AtlasU, drop.AtlasV), new(drop.AtlasU + .5f, drop.AtlasV)];
            DrawPolygon(points, [new Color(1, 1, 1, drop.Opacity)], uv);
        }
    }
    public override void _Notification(int what)
    {
        if (what == NotificationPredelete) Material?.Dispose();
    }
}
