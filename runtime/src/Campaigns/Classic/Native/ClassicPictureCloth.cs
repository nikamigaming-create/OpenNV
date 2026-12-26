using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What kind of liquid a picture shows, which settles its colour.</summary>
internal enum ClassicSpill { None, Blood, Sludge }

/// <summary>
/// Reads a small picture as the thing it was painted from: soft inside, with the clean edge that paint, a spill or a
/// stripe has. Speckled shading becomes one tone and stepped outlines become curves.
/// </summary>
internal sealed class ClassicPictureCloth
{
    private const int Reach = 2;
    private readonly Color[] _pixels;
    private readonly int _width, _height;
    private readonly float _spread;

    internal ClassicPictureCloth(ImageTexture picture, Fallout1NativeFrmFrame frame, bool[]? mask = null, float spread = .95f, ClassicSpill spill = ClassicSpill.None)
    {
        (_width, _height, _spread) = (frame.Width, frame.Height, spread);
        _pixels = new Color[_width * _height];
        using var source = picture.GetImage();
        source.ClearMipmaps();
        if (source.IsCompressed()) source.Decompress();
        for (var y = 0; y < _height; y++)
            for (var x = 0; x < _width; x++)
                if (mask is null ? frame.PaletteIndexes[y * _width + x] != 0 : mask[y * _width + x]) _pixels[y * _width + x] = Tone(source.GetPixel(x, y), spill) with { A = 1 };
    }

    // The original shimmers through its palette. What it stands for is dark, wet and one colour with a little depth in it.
    private static Color Tone(Color drawn, ClassicSpill spill)
    {
        var light = drawn.Luminance;
        if (spill == ClassicSpill.Blood) return light > .5f ? drawn : new Color(.20f, .016f, .012f).Lerp(new(.30f, .03f, .022f), Math.Clamp(light * 3, 0, 1));
        if (spill != ClassicSpill.Sludge) return drawn;
        // The rim is soaked earth.
        if (light < .75f && drawn.G < Math.Max(drawn.R, drawn.B) * 1.15f) return drawn.Lerp(new(.10f, .17f, .05f), .72f);
        return new Color(.12f, .30f, .06f).Lerp(new(.26f, .50f, .10f), Math.Clamp((light - .3f) * 1.4f, 0, 1));
    }

    /// <summary>The colour at a point measured in pixels, with how surely it lies inside the outline.</summary>
    internal Color At(float x, float y, float ragged = 0)
    {
        x -= .5f;
        y -= .5f;
        int middleX = (int)MathF.Round(x), middleY = (int)MathF.Round(y);
        float r = 0, g = 0, b = 0, inside = 0, all = 0;
        for (var row = middleY - Reach; row <= middleY + Reach; row++)
            for (var column = middleX - Reach; column <= middleX + Reach; column++)
            {
                var away = (column - x) * (column - x) + (row - y) * (row - y);
                var weight = MathF.Exp(-away / (2 * _spread * _spread));
                all += weight;
                if (row < 0 || column < 0 || row >= _height || column >= _width || _pixels[row * _width + column] is not { A: > 0 } colour) continue;
                r += colour.R * weight;
                g += colour.G * weight;
                b += colour.B * weight;
                inside += weight;
            }
        if (inside < .001f) return new(0, 0, 0, 0);
        return new(r / inside, g / inside, b / inside, Mathf.SmoothStep(.35f + ragged, .52f + ragged, inside / all));
    }

    /// <summary>The same picture at a finer grain without its speckle and steps. Everything in it is taken as solid.</summary>
    internal static ImageTexture Smooth(Image drawn, int finer = 3)
    {
        int width = drawn.GetWidth(), height = drawn.GetHeight();
        using var sheet = (Image)drawn.Duplicate();
        sheet.ClearMipmaps();
        // Large pictures are fine enough as they are.
        if (width * height > 60000) finer = 2;
        sheet.Resize(width * finer, height * finer, Image.Interpolation.Cubic);
        var data = sheet.GetData();
        var step = sheet.GetFormat() == Image.Format.Rgba8 ? 4 : 0;
        if (step != 0)
        {
            // A soft pass each way, which keeps lines and takes out single points.
            float[] kernel = finer == 3 ? [.06f, .12f, .2f, .24f, .2f, .12f, .06f] : [0, .1f, .23f, .34f, .23f, .1f, 0];
            int wide = width * finer, tall = height * finer;
            var other = new byte[data.Length];
            void Pass(byte[] from, byte[] to, bool across)
            {
                for (var y = 0; y < tall; y++) for (var x = 0; x < wide; x++) for (var c = 0; c < 4; c++)
                {
                    var sum = 0f;
                    for (var k = -3; k <= 3; k++) sum += kernel[k + 3] * from[((across ? y : Math.Clamp(y + k, 0, tall - 1)) * wide + (across ? Math.Clamp(x + k, 0, wide - 1) : x)) * 4 + c];
                    to[(y * wide + x) * 4 + c] = (byte)Math.Clamp(sum + .5f, 0, 255);
                }
            }
            Pass(data, other, true);
            Pass(other, data, false);
            using var soft = Image.CreateFromData(wide, tall, false, Image.Format.Rgba8, data);
            soft.GenerateMipmaps();
            return NativeHold.Keep(ImageTexture.CreateFromImage(soft));
        }
        sheet.GenerateMipmaps();
        return NativeHold.Keep(ImageTexture.CreateFromImage(sheet));
    }

    /// <summary>The whole picture at a finer grain, for something that lies flat.</summary>
    internal ImageTexture Sheet(int finer = 4)
    {
        using var sheet = Image.CreateEmpty(_width * finer, _height * finer, false, Image.Format.Rgba8);
        for (var y = 0; y < _height * finer; y++) for (var x = 0; x < _width * finer; x++) sheet.SetPixel(x, y, At((x + .5f) / finer, (y + .5f) / finer));
        sheet.FixAlphaEdges();
        sheet.GenerateMipmaps();
        return NativeHold.Keep(ImageTexture.CreateFromImage(sheet));
    }
}
