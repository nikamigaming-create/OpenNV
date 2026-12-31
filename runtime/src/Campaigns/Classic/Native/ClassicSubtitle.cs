using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A spoken line at the foot of a full-screen picture, laid out on the original's 640 by 480 screen.</summary>
internal static class ClassicSubtitle
{
    internal static readonly Vector2 Screen = new(640, 480);

    internal static void Draw(Control canvas, ClassicOwnedFont font, Vector2 size, string text, Color tint)
    {
        if (text.Length == 0) return;
        var scale = Math.Min(size.X / Screen.X, size.Y / Screen.Y);
        canvas.DrawSetTransform((size - Screen * scale) / 2, 0, new(scale, scale));
        canvas.DrawRect(new Rect2(40, 424, 560, 46), new Color(0, 0, 0, .55f));
        font.Draw(canvas, text, new Rect2(50, 426, 540, 42), HorizontalAlignment.Center, VerticalAlignment.Center, 4, tint);
        canvas.DrawSetTransform(Vector2.Zero);
    }
}
