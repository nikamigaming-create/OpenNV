using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Which ground of a map somebody paved, tilled or built on, and which is simply the land it lies on.</summary>
internal sealed class ClassicCountryYard
{
    private enum Growing : byte { Nothing, Brush, Anything }
    private readonly Growing[] _squares;
    /// <summary>White where the ground was made, fading out over the squares beside it.</summary>
    internal ImageTexture Made { get; }

    private ClassicCountryYard(Growing[] squares, ImageTexture made) => (_squares, Made) = (squares, made);

    internal static ClassicCountryYard Of(bool[] wild, bool[] standing, IReadOnlySet<int> walkable)
    {
        const int width = Fo1HexMath.FloorWidth; const float fade = 3.4f; const int far = 3;
        var walked = new bool[wild.Length]; foreach (var tile in walkable) walked[ClassicHexGrid.FloorIndex(tile)] = true;
        var squares = new Growing[wild.Length]; var shares = new byte[wild.Length];
        for (var index = 0; index < wild.Length; index++)
        {
            float made = far + 1, thing = far + 1;
            for (var down = -far; down <= far; down++)
                for (var across = -far; across <= far; across++)
                {
                    int x = index % width + across, y = index / width + down; if (x < 0 || y < 0 || x >= width || y >= width) continue;
                    var other = y * width + x; var off = MathF.Sqrt(across * across + down * down); if (!wild[other]) made = Math.Min(made, off); if (standing[other]) thing = Math.Min(thing, off);
                }
            shares[index] = (byte)(255 * Math.Clamp(1 - made / fade, 0, 1));
            var near = Math.Min(made - .5f, thing); squares[index] = near < 1.3f ? Growing.Nothing : near < 2.9f || walked[index] ? Growing.Brush : Growing.Anything;
        }
        using var picture = Image.CreateFromData(width, width, false, Image.Format.L8, shares); return new(squares, ImageTexture.CreateFromImage(picture));
    }

    /// <summary>Whether something may grow at a spot given in metres from the middle of the map.</summary>
    internal bool Grows(Vector2 off, bool solid)
    {
        var from = Fo1HexMath.FloorPatchCenter(0); var step = Fo1HexMath.FloorPatchCenter(Fo1HexMath.FloorWidth + 1) - from; var at = new Vector3(off.X, 0, off.Y) + ClassicCountry.Middle - from;
        int x = Mathf.RoundToInt(at.X / step.X), y = Mathf.RoundToInt(at.Z / step.Z); if (x < 0 || y < 0 || x >= Fo1HexMath.FloorWidth || y >= Fo1HexMath.FloorWidth) return true;
        return _squares[y * Fo1HexMath.FloorWidth + x] is var may && (may == Growing.Anything || !solid && may == Growing.Brush);
    }
}
