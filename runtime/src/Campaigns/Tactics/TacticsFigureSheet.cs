using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>All pictures of one movement in one set of colours: a column for each direction and a row for each frame.</summary>
/// <param name="Width">How many dots wide one picture is.</param>
/// <param name="FootX">The dot of a picture that lies on the nearest lower corner of the box the figure fills.</param>
/// <param name="Order">The frames in the order they show, one after another.</param>
internal sealed record TacticsFigureSheet(byte[] Rgba, int Width, int Height, int FootX, int FootY, int Directions, int Frames, int[] Order)
{
    // Keeps neighbours apart when they are seen from afar.
    internal const int Margin = 4;

    internal static TacticsFigureSheet Paint(TacticsSprite sprite, TacticsSequence movement, TacticsLayer?[][] pictures, TacticsColours dyes)
    {
        var animation = sprite.Animations[movement.Animation];
        return Paint(sprite, animation.Directions, animation.Frames, movement.Frames.Count > 0 ? [.. movement.Frames] : [0], pictures, dyes.Layers);
    }

    /// <summary>A single picture, such as that of a closed door.</summary>
    internal static TacticsFigureSheet Paint(TacticsSprite sprite, TacticsLayer?[] picture) =>
        Paint(sprite, 1, 1, [0], [picture], new TacticsDye[TacticsSprite.Layers.Length]);

    private static TacticsFigureSheet Paint(TacticsSprite sprite, int directions, int frames, int[] order, TacticsLayer?[][] pictures, TacticsDye[] dyes)
    {
        var layers = pictures.SelectMany(picture => picture).OfType<TacticsLayer>().ToArray();
        if (layers.Length == 0) return new(new byte[4], 1, 1, 0, 0, 1, 1, [0]);
        var (left, top) = (layers.Min(layer => layer.Left) - Margin, layers.Min(layer => layer.Top) - Margin);
        var (width, height) = (layers.Max(layer => layer.Left + layer.Picture.Width) + Margin - left, layers.Max(layer => layer.Top + layer.Picture.Height) + Margin - top);
        var across = width * directions;
        var rgba = new byte[across * height * frames * 4];
        for (var number = 0; number < pictures.Length; number++)
        {
            var (direction, frame) = (number % directions, number / directions);
            for (var layer = 0; layer < dyes.Length; layer++)
                if (pictures[number][layer] is { } painted)
                    Lay(painted.Picture, dyes[layer], rgba, across, direction * width + painted.Left - left, frame * height + painted.Top - top);
        }
        return new(rgba, width, height, sprite.FootX - left, sprite.FootY - top, directions, frames, order);
    }

    private static void Lay(TacticsPicture picture, TacticsDye dye, byte[] rgba, int across, int left, int top)
    {
        for (var dot = 0; dot < picture.Width * picture.Height; dot++)
        {
            var from = picture.Rgba.AsSpan(dot * 4, 4);
            if (from[3] == 0) continue;
            var to = rgba.AsSpan(((top + dot / picture.Width) * across + left + dot % picture.Width) * 4, 4);
            var (red, green, blue) = dye.On(from[0], from[1], from[2]);
            // What lies under a clear dot is black, and would darken the edge.
            var share = to[3] == 0 ? 1 : from[3] / 255f;
            (to[0], to[1], to[2]) = (Mix(to[0], red, share), Mix(to[1], green, share), Mix(to[2], blue, share));
            to[3] = Math.Max(to[3], from[3]);
        }
    }

    private static byte Mix(byte below, byte above, float share) => (byte)(below + (above - below) * share);
}
