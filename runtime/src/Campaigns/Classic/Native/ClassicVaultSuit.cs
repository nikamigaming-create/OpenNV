using System.Runtime.CompilerServices;
using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// The first two games dress their vault dwellers for Vault 13. The owned suits are numbered 101, 11 and 3, sewn in one
/// hand at one height, so a 13 is made from the 1 of one and the 3 of another.
/// </summary>
internal static class ClassicVaultSuit
{
    private static readonly ConditionalWeakTable<RuntimeLiveContentSource, Dictionary<string, Texture2D?>> Made = [];

    internal static Material Numbered(Material source, FalloutNifFile file, FalloutNifGeometry geometry, RuntimeLiveContentSource content)
    {
        if (source is not ShaderMaterial shader || source.ResourceName != NativeNifLightingMaterial.ResourceIdentity) return source;
        var suit = geometry.Properties.Where(index => index >= 0).Select(file.ReadObject).OfType<FalloutNifShaderProperty>().Where(row => row.TextureSet >= 0)
            .Select(row => file.ReadObject(row.TextureSet)).OfType<FalloutNifShaderTextureSet>().Select(set => Regex.Match(set.Textures[0].Replace('\\', '/'), @"armor/vaultsuit/outfit101([fm])\.dds$", RegexOptions.IgnoreCase))
            .FirstOrDefault(match => match.Success);
        if (suit is null) return source;
        var female = suit.Groups[1].Value is "f" or "F";
        var letter = female ? "f" : "m";
        if (Sewn(content, letter + ".dds", female, true) is not { } cloth || Sewn(content, letter + "_n.dds", female, false) is not { } relief) return source;
        var numbered = (ShaderMaterial)shader.Duplicate();
        numbered.ResourceName = source.ResourceName;
        numbered.SetShaderParameter("base_map", cloth);
        numbered.SetShaderParameter("normal_map", relief);
        return NativeHold.Keep(numbered);
    }

    private static Texture2D? Sewn(RuntimeLiveContentSource content, string ending, bool female, bool collar)
    {
        var made = Made.GetOrCreateValue(content);
        if (made.TryGetValue(ending, out var known) && (known is null || GodotObject.IsInstanceValid(known))) return known;
        using var one = Read(content, "11" + ending);
        using var three = Read(content, "3" + ending);
        if (one is null || three is null) return made[ending] = null;
        // On the back the 3 stands eight texels further over on the narrower cut.
        var over = female ? 8 : 0;
        var result = (Image)one.Duplicate();
        Lay(three, new(180, 146, 146, 122), new(180, 146), false);
        Lay(one, new(205, 146, 48, 122), new(195, 146), false);
        Lay(three, new(216 + over, 146, 66, 122), new(243, 146), false);
        // The collar folds over, so its number is sewn upside down.
        if (collar) Lay(three, new(70 + over, 20, 17, 27), new(72, 20), true);
        result.GenerateMipmaps();
        var texture = NativeHold.Keep(ImageTexture.CreateFromImage(result));
        result.Dispose();
        return made[ending] = texture;

        void Lay(Image from, Rect2I patch, Vector2I at, bool turned)
        {
            const int hem = 3;
            for (var y = 0; y < patch.Size.Y; y++)
                for (var x = 0; x < patch.Size.X; x++)
                {
                    var taken = turned ? new Vector2I(patch.Size.X - 1 - x, patch.Size.Y - 1 - y) : new Vector2I(x, y);
                    var inside = Math.Min(Math.Min(x, patch.Size.X - 1 - x), Math.Min(y, patch.Size.Y - 1 - y)) + 1;
                    result.SetPixelv(at + new Vector2I(x, y), result.GetPixelv(at + new Vector2I(x, y)).Lerp(from.GetPixelv(patch.Position + taken), Math.Min(1, inside / (float)hem)));
                }
        }
    }

    private static Image? Read(RuntimeLiveContentSource content, string name)
    {
        if (!content.TryRead("textures/armor/vaultsuit/outfit" + name, null, out var bytes, out _)) return null;
        var image = NativeHold.Keep(new Image());
        if (image.LoadDdsFromBuffer(bytes) != Error.Ok || image.IsCompressed() && image.Decompress() != Error.Ok || image.IsEmpty())
            throw new InvalidDataException("The owned vault suit number cannot be read.");
        // Some of its relief maps are drawn at half the size.
        if (image.GetSize() != new Vector2I(1024, 1024))
        {
            image.ClearMipmaps();
            image.Resize(1024, 1024);
        }
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgba8);
        return image;
    }
}
