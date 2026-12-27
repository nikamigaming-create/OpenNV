using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Paint on a wall: graffiti, stencils and drawings. The picture is straightened onto the wall it was drawn for and
/// laid over the plaster, so it follows every crack, goes when the wall is cut away, and has no thickness of its own.
/// </summary>
internal sealed partial class ClassicWallPaint : Decal
{
    private const float Depth = .46f, Rough = 1.7f, Grain = 150;
    private static readonly float AcrossX = 16 * MathF.Sqrt(3);
    private const float AcrossZ = 16, Down = 12;
    private static readonly float UpX = 4 * MathF.Sqrt(3);
    private ImageTexture _picture = null!;
    private Fallout1NativeFrmFrame _frame = null!;
    private Vector3 _anchor;
    private float _pixels;
    private bool _alongX;

    internal static bool Is(string path) => Painted().IsMatch(path[(path.LastIndexOfAny(['/', '\\']) + 1)..]);

    [GeneratedRegex(@"^(gx\d+|gy\d+|graf\d+|caveart\d+|skum|strp\d+)\.frm$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex Painted();

    internal void Configure(string path, ImageTexture picture, Fallout1NativeFrmFrame frame, Vector3 anchor, float pixelsPerMeter)
    {
        (_picture, _frame, _anchor, _pixels) = (picture, frame, anchor, pixelsPerMeter);
        var name = path[(path.LastIndexOfAny(['/', '\\']) + 1)..];
        // The name says which way the wall runs, or else the slope at which the lettering stands level does.
        _alongX = name.StartsWith("gx", StringComparison.OrdinalIgnoreCase) ||
            !name.StartsWith("gy", StringComparison.OrdinalIgnoreCase) && Tall(-.25f) <= Tall(.75f);
        AlbedoMix = .96f;
        NormalFade = .35f;
        UpperFade = .02f;
        LowerFade = .02f;
        Settle(null);
    }

    private float Tall(float slope)
    {
        float top = float.PositiveInfinity, low = float.NegativeInfinity;
        for (var y = 0; y < _frame.Height; y++) for (var x = 0; x < _frame.Width; x++)
            if (_frame.PaletteIndexes[y * _frame.Width + x] != 0)
            {
                top = Math.Min(top, y - slope * x);
                low = Math.Max(low, y - slope * x);
            }
        return low - top;
    }

    /// <summary>Lays the paint on the wall that stands nearest behind it.</summary>
    internal void Settle(ClassicDrawnWall? walls)
    {
        float u0 = -_frame.Width / 2f + _frame.DirectionX + _frame.FrameX, v0 = -_frame.Height + _frame.DirectionY + _frame.FrameY;
        // Where a point of the picture falls on an upright plane this far from the hex.
        Vector2 On(float plane, float x, float y)
        {
            float u = u0 + x, v = v0 + y;
            var along = _alongX ? (u - AcrossZ * plane) / AcrossX : (u - AcrossX * plane) / AcrossZ;
            var ground = _alongX ? Down * plane - UpX * along : Down * along - UpX * plane;
            return new(along, (ground - v) / _pixels);
        }
        var home = _alongX ? _anchor.Z : _anchor.X;
        var plane = 0f;
        var found = false;
        if (walls is not null)
        {
            var strokes = new List<Vector2>();
            var origin = new Vector2(_alongX ? _anchor.X : _anchor.Z, 0);
            for (var y = 0; y < _frame.Height; ++y)
                for (var x = 0; x < _frame.Width; ++x)
                    if (_frame.PaletteIndexes[y * _frame.Width + x] != 0) strokes.Add(origin + On(0, x + .5f, y + .5f));
            var slope = On(1, 0, 0) - On(0, 0, 0);
            if (walls.PaintedFace(_alongX, home, strokes, slope) is { } face) (plane, found) = (face - home, true);
        }
        Vector2 low = Vector2.Inf, high = -Vector2.Inf;
        foreach (var corner in new[] { On(plane, 0, 0), On(plane, _frame.Width, 0), On(plane, 0, _frame.Height), On(plane, _frame.Width, _frame.Height) })
        {
            low = low.Min(corner);
            high = high.Max(corner);
        }
        int wide = Math.Max(1, (int)MathF.Ceiling((high.X - low.X) * Grain)), tall = Math.Max(1, (int)MathF.Ceiling((high.Y - low.Y) * Grain));
        // Strokes a pixel or two wide keep their weight, broad fills lose their speckle.
        var cloth = new ClassicPictureCloth(_picture, _frame, null, .72f);
        var spray = new FastNoiseLite { Seed = _frame.Width * 31 + _frame.Height, Frequency = .11f, FractalOctaves = 3 };
        using var sheet = Image.CreateEmpty(wide, tall, false, Image.Format.Rgba8);
        for (var row = 0; row < tall; row++)
            for (var column = 0; column < wide; column++)
            {
                // Back from the wall to the picture.
                float along = low.X + (column + .5f) / Grain, up = high.Y - (row + .5f) / Grain;
                float ground = _alongX ? Down * plane - UpX * along : Down * along - UpX * plane;
                float px = (_alongX ? AcrossX * along + AcrossZ * plane : AcrossZ * along + AcrossX * plane) - u0, py = ground - up * _pixels - v0;
                // Spray breaks up a little at its edge and lets the wall through where it is thin.
                var grit = spray.GetNoise2D(column, row);
                var paint = cloth.At(px, py, grit * .1f);
                if (paint.A > .004f) sheet.SetPixel(column, row, paint with { A = paint.A * Math.Clamp(.94f + grit * .35f, .55f, 1) });
            }
        sheet.FixAlphaEdges();
        sheet.GenerateMipmaps();
        TextureAlbedo = NativeHold.Keep(ImageTexture.CreateFromImage(sheet));
        // A decal looks down its own Y. The visible faces look towards +Z and towards -X.
        var center = (low + high) / 2;
        Size = new(high.X - low.X, found ? Depth : Rough, high.Y - low.Y);
        // Rock has no flat face. The paint reaches in and out until it meets one.
        NormalFade = found ? .35f : .06f;
        // The picture's X runs right as it is seen: towards +X on one wall, towards +Z on the other. Its Z runs down the wall.
        Basis = _alongX ? new Basis(Vector3.Right, Vector3.Back, Vector3.Down) : new Basis(Vector3.Back, Vector3.Left, Vector3.Down);
        Position = _alongX ? new(_anchor.X + center.X, center.Y, _anchor.Z + plane) : new(_anchor.X + plane, center.Y, _anchor.Z + center.X);
    }
}
