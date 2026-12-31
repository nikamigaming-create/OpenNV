using System.Text;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>Material settings shared by Fallout 4 terrain and NIF surfaces. Texture names are archive-relative.</summary>
internal sealed record Fallout4Material(string Diffuse, float OffsetU, float OffsetV, float ScaleU, float ScaleV,
    bool TwoSided, bool Cutout, float Threshold, bool Blend, float Opacity, bool Write, bool Test, bool Decal,
    string Palette, float PaletteRow, string Normal = "", bool ModelSpaceNormals = false)
{
    internal static Fallout4Material Read(byte[] bytes)
    {
        if (bytes.Length < 67 || !bytes.AsSpan(0, 4).SequenceEqual("BGSM"u8) || BitConverter.ToInt32(bytes, 4) != 2)
            throw new InvalidDataException("Unsupported BGSM layout");
        using var input = new BinaryReader(new MemoryStream(bytes, false));
        string Name()
        {
            var length = input.ReadInt32();
            if ((uint)length > 65536 || length > bytes.Length - input.BaseStream.Position)
                throw new InvalidDataException("Invalid BGSM path");
            return Encoding.Latin1.GetString(input.ReadBytes(length)).TrimEnd('\0');
        }
        float Value(int offset)
        {
            float number = BitConverter.ToSingle(bytes, offset);
            return float.IsFinite(number) ? number : throw new InvalidDataException("Non-finite BGSM parameter");
        }
        input.BaseStream.Position = 63;
        string diffuse = Name(), palette = "";
        string normal = Name();
        _ = Name(); // smoothness/specular
        string gradient = Name();
        for (int i = 4; i < 9; i++) _ = Name();
        input.BaseStream.Position += 64; // v2 lighting and wetness
        _ = Name(); // root material
        input.ReadByte();
        bool emissive = input.ReadBoolean();
        input.BaseStream.Position += 4 + (emissive ? 12 : 0);
        bool modelSpaceNormals = input.ReadBoolean();
        input.BaseStream.Position += 47;
        float row = input.ReadSingle();
        if (input.BaseStream.Length - input.BaseStream.Position != 1)
            throw new InvalidDataException("Unsupported BGSM tail");
        if (bytes[62] != 0)
        {
            if (!float.IsFinite(row) || row < 0 || row > 1 || gradient.Length == 0)
                throw new InvalidDataException("Invalid BGSM gradient");
            palette = gradient;
        }
        return new(diffuse, Value(12), Value(16), Value(20), Value(24), bytes[48] != 0, bytes[42] != 0,
            bytes[41] / 255f, bytes[32] != 0, Value(28), bytes[43] != 0, bytes[44] != 0, bytes[47] != 0, palette, row, normal, modelSpaceNormals);
    }

    // Remap the source samples before generating any smaller mip levels. Otherwise a mip containing
    // two different materials can select a third swatch in the middle of the palette.
    internal static void ApplyPalette(Span<byte> rgba, byte[] palette, int width, int height, float row)
    {
        if (rgba.Length % 4 != 0 || width <= 0 || height <= 0 || (long)width * height * 4 != palette.Length
            || !float.IsFinite(row) || row < 0 || row > 1)
            throw new InvalidDataException("Invalid gradient inputs");
        float y = Math.Clamp(row * height - .5f, 0, height - 1);
        int y0 = (int)y, y1 = Math.Min(y0 + 1, height - 1);
        Span<byte> lookup = stackalloc byte[256 * 3];
        for (int code = 0; code < 256; code++)
        {
            // Sample in linear light. The green channel carries six bits in the installed BC1 ramp masks.
            float g = code / 255f;
            float index = g <= .04045f ? g / 12.92f : MathF.Pow((g + .055f) / 1.055f, 2.4f);
            float x = Math.Clamp(index * width - .5f, 0, width - 1);
            int x0 = (int)x, x1 = Math.Min(x0 + 1, width - 1);
            for (int c = 0; c < 3; c++)
            {
                float Sample(int v)
                {
                    int start = v * width * 4 + c;
                    return float.Lerp(palette[start + x0 * 4], palette[start + x1 * 4], x - x0);
                }
                lookup[code * 3 + c] = (byte)MathF.Round(float.Lerp(Sample(y0), Sample(y1), y - y0));
            }
        }
        for (int p = 0; p < rgba.Length; p += 4)
        {
            int i = rgba[p + 1] * 3;
            rgba[p] = lookup[i];
            rgba[p + 1] = lookup[i + 1];
            rgba[p + 2] = lookup[i + 2];
        }
    }
}
