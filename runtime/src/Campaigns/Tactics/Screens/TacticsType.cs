using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A font of the interface, ready to write with.</summary>
internal sealed class TacticsType(TacticsFont font, Texture2D strip)
{
    internal TacticsFont Font => font;

    /// <param name="at">The upper left corner of the first letter.</param>
    internal void Write(CanvasItem on, Vector2 at, string text, Color ink)
    {
        foreach (var sign in text)
        {
            var letter = font[sign];
            on.DrawTextureRectRegion(strip, new(at, letter.Width, font.Height), new(letter.Left, 0, letter.Width, font.Height), ink);
            at.X += letter.Width + font.Gap;
        }
    }

    /// <summary>Writes a row of a text that was laid out before.</summary>
    internal void Write(CanvasItem on, Vector2 at, IReadOnlyList<TacticsRun> row, Color ink)
    {
        foreach (var run in row) Write(on, at + new Vector2(run.Left, 0), run.Text, run.Ink is { } own ? Color.Color8(own.Red, own.Green, own.Blue) : ink);
    }
}
