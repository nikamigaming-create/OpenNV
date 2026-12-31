using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Which ground of a map somebody paved, tilled or built on, and which is simply the land it lies on.</summary>
internal sealed class ClassicCountryYard
{
    private enum Growing : byte { Nothing, Brush, Anything }
    private readonly Growing[] _squares;
    private readonly ClassicGorge? _gorge;
    /// <summary>White where the ground was made, fading out over the squares beside it, and in green how near the open land is.</summary>
    internal ImageTexture Made { get; }

    private ClassicCountryYard(Growing[] squares, ImageTexture made, ClassicGorge? gorge) => (_squares, Made, _gorge) = (squares, made, gorge);

    /// <summary>Whether the ground has fallen away at a spot, or within so many metres of it; metres from the middle of the map.</summary>
    internal bool Open(Vector2 off, float round) => _gorge is not null && _gorge.Inside(new Vector3(off.X, 0, off.Y) + ClassicCountry.Middle) > -round;

    internal static ClassicCountryYard Of(bool[] wild, bool[] standing, IReadOnlySet<int> walkable, ClassicGorge? gorge, bool[] roofed)
    {
        const int width = Fo1HexMath.FloorWidth;
        const float fade = 3.4f;
        const int far = 3;
        var walked = new bool[wild.Length];
        foreach (var tile in walkable) walked[ClassicHexGrid.FloorIndex(tile)] = true;
        var squares = new Growing[wild.Length];
        var shares = new byte[wild.Length * 2];
        for (var index = 0; index < wild.Length; index++)
        {
            float made = far + 1, thing = far + 1, open = far + 1;
            for (var down = -far; down <= far; down++)
                for (var across = -far; across <= far; across++)
                {
                    int x = index % width + across, y = index / width + down;
                    if (x < 0 || y < 0 || x >= width || y >= width) continue;
                    var other = y * width + x;
                    var off = MathF.Sqrt(across * across + down * down);
                    if (!wild[other]) made = Math.Min(made, off); else open = Math.Min(open, off);
                    if (standing[other]) thing = Math.Min(thing, off);
                }
            shares[index * 2] = (byte)(255 * Math.Clamp(1 - made / fade, 0, 1));
            shares[index * 2 + 1] = (byte)(255 * Math.Clamp(1.6f - open / 2.2f, 0, 1));
            // No land runs in under a roof.
            if (roofed[index]) (shares[index * 2], shares[index * 2 + 1]) = (255, 0);
            var near = Math.Min(made - .5f, thing);
            squares[index] = near < 1.3f ? Growing.Nothing : near < 2.9f || walked[index] ? Growing.Brush : Growing.Anything;
        }
        using var picture = Image.CreateFromData(width, width, false, Image.Format.Rg8, shares);
        return new(squares, NativeHold.Keep(ImageTexture.CreateFromImage(picture)), gorge);
    }

    /// <summary>Whether something may grow at a spot given in metres from the middle of the map.</summary>
    internal bool Grows(Vector2 off, bool solid)
    {
        var from = Fo1HexMath.FloorPatchCenter(0);
        var step = Fo1HexMath.FloorPatchCenter(Fo1HexMath.FloorWidth + 1) - from;
        var at = new Vector3(off.X, 0, off.Y) + ClassicCountry.Middle - from;
        int x = Mathf.RoundToInt(at.X / step.X), y = Mathf.RoundToInt(at.Z / step.Z);
        if (x < 0 || y < 0 || x >= Fo1HexMath.FloorWidth || y >= Fo1HexMath.FloorWidth) return true;
        return _squares[y * Fo1HexMath.FloorWidth + x] is var may && (may == Growing.Anything || !solid && may == Growing.Brush);
    }
}
