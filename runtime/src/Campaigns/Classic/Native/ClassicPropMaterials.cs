using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicPropPalette(string TexturePattern, string Color, bool BlueClothOnly = false, float Brightness = 1);

/// <summary>Source-art palette on selected donor surfaces, retaining their UVs, wear, alpha and normals.</summary>
internal static class ClassicPropMaterials
{
    internal static Material Surface(Material source, FalloutNifFile file, FalloutNifGeometry geometry, ClassicPropPalette[]? palette)
    {
        if (palette is null) return source;
        var paths = geometry.Properties.Where(index => index >= 0).Select(file.ReadObject).OfType<FalloutNifShaderProperty>()
            .Where(shader => shader.TextureSet >= 0).Select(shader => file.ReadObject(shader.TextureSet))
            .OfType<FalloutNifShaderTextureSet>().Select(set => set.Textures[0].Replace('\\', '/')).ToArray();
        var rule = palette.SingleOrDefault(row => paths.Any(path => Regex.IsMatch(path, row.TexturePattern,
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)));
        return rule is null ? source : Recolor(source, rule);
    }

    private static ShaderMaterial Recolor(Material source, ClassicPropPalette rule)
    {
        if (source is not ShaderMaterial shader || source.ResourceName != NativeNifLightingMaterial.ResourceIdentity ||
            shader.GetShaderParameter("base_map").AsGodotObject() is not Texture2D texture)
            throw new InvalidDataException("Classic palette requires its owned diffuse surface.");
        using var image = texture.GetImage();
        if (image.IsCompressed() && image.Decompress() != Error.Ok) throw new InvalidDataException("Classic diffuse texture cannot be decoded.");
        image.Convert(Image.Format.Rgba8);
        var color = new Color(rule.Color);
        var luminance = color.R * 0.2126f + color.G * 0.7152f + color.B * 0.0722f;
        if (luminance <= 0 || !float.IsFinite(rule.Brightness) || rule.Brightness <= 0) throw new InvalidDataException("Classic palette has invalid colour or brightness.");
        var bytes = image.GetData();
        for (var pixel = 0; pixel < image.GetWidth() * image.GetHeight(); pixel++)
        {
            var offset = pixel * 4;
            // Restrict a vault-cloth dye to the donor's blue fabric. Gold trim,
            // skin, boots, buckles, wear and the original UV map stay distinct.
            if (rule.BlueClothOnly && (bytes[offset + 2] <= bytes[offset] * 1.08f || bytes[offset + 1] <= bytes[offset] * 1.04f)) continue;
            var light = (bytes[offset] * 0.2126f + bytes[offset + 1] * 0.7152f + bytes[offset + 2] * 0.0722f) / luminance * rule.Brightness;
            bytes[offset] = (byte)Math.Clamp(MathF.Round(light * color.R), 0, 255);
            bytes[offset + 1] = (byte)Math.Clamp(MathF.Round(light * color.G), 0, 255);
            bytes[offset + 2] = (byte)Math.Clamp(MathF.Round(light * color.B), 0, 255);
        }
        using var recolored = Image.CreateFromData(image.GetWidth(), image.GetHeight(), image.HasMipmaps(), Image.Format.Rgba8, bytes);
        recolored.GenerateMipmaps();
        var replacement = (ShaderMaterial)shader.Duplicate();
        replacement.SetShaderParameter("base_map", NativeHold.Keep(ImageTexture.CreateFromImage(recolored)));
        replacement.SetMeta("classic_source_palette", rule.Color);
        return NativeHold.Keep(replacement);
    }

    /// <summary>
    /// Gives a model the overall colour of its picture and leaves its own markings as they are.
    /// The tint sets one of a kind apart from the others; white changes nothing.
    /// </summary>
    internal static void Tone(Node3D root, Texture2D picture, bool[] shown, Color? tint = null)
    {
        static float Light(Vector3 color) => Math.Max(1, color.X * .2126f + color.Y * .7152f + color.Z * .0722f);
        using var drawn = picture.GetImage();
        var wanted = Mean(drawn, pixel => shown[pixel]);
        var done = new Dictionary<Material, Material>();
        foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null))
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not ShaderMaterial source || source.GetShaderParameter("base_map").AsGodotObject() is not Texture2D texture) continue;
                if (!done.TryGetValue(source, out var toned))
                {
                    var own = Overall(texture);
                    var light = Math.Clamp(Light(wanted) / Light(own), .75f, 1.35f);
                    var dye = wanted / Light(wanted) / (own / Light(own)).Max(new Vector3(.05f, .05f, .05f));
                    dye = dye.Clamp(new Vector3(.45f, .45f, .45f), new Vector3(2, 2, 2)) * light;
                    if (tint is { } hide) dye *= new Vector3(hide.R, hide.G, hide.B);
                    var copy = (ShaderMaterial)source.Duplicate();
                    copy.SetShaderParameter("own_dye", dye);
                    done.Add(source, toned = copy);
                }
                mesh.SetSurfaceOverrideMaterial(surface, toned);
            }
    }

    /// <summary>The overall colours of pictures that many bodies wear.</summary>
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Texture2D, object> Known = [];

    private static Vector3 Overall(Texture2D texture) => (Vector3)Known.GetValue(texture, static worn =>
    {
        const int enough = 64;
        using var whole = worn.GetImage();
        var level = 0;
        while (level < whole.GetMipmapCount() && Math.Min(whole.GetWidth(), whole.GetHeight()) >> (level + 1) >= enough) level++;
        var from = (int)whole.GetMipmapOffset(level);
        var ends = level < whole.GetMipmapCount() ? (int)whole.GetMipmapOffset(level + 1) : whole.GetData().Length;
        using var small = Image.CreateFromData(whole.GetWidth() >> level, whole.GetHeight() >> level, false, whole.GetFormat(), whole.GetData()[from..ends]);
        return Mean(small, _ => true);
    });

    private static Vector3 Mean(Image image, Func<int, bool> counts)
    {
        if (image.IsCompressed() && image.Decompress() != Error.Ok) throw new InvalidDataException("Classic diffuse texture cannot be decoded.");
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgba8);
        var data = image.GetData();
        var sum = Vector3.Zero;
        var number = 0;
        for (var pixel = 0; pixel * 4 < data.Length; pixel++)
            if (data[pixel * 4 + 3] > 127 && counts(pixel))
            {
                sum += new Vector3(data[pixel * 4], data[pixel * 4 + 1], data[pixel * 4 + 2]);
                number++;
            }
        return number == 0 ? Vector3.One : sum / number;
    }

    internal static void Apply(Node3D root, FalloutNifFile file, ClassicPropPalette[]? palette)
    {
        if (palette is null || palette.Length == 0) return;
        var matched = new HashSet<ClassicPropPalette>();
        var replacements = new Dictionary<(Material, ClassicPropPalette), ShaderMaterial>();
        foreach (var mesh in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (!mesh.HasMeta("opennv_nif_geometry_block") ||
                file.ReadObject(mesh.GetMeta("opennv_nif_geometry_block").AsInt32()) is not FalloutNifGeometry geometry) continue;
            var paths = geometry.Properties.Where(index => index >= 0).Select(file.ReadObject).OfType<FalloutNifShaderProperty>()
                .Where(shader => shader.TextureSet >= 0).Select(shader => file.ReadObject(shader.TextureSet))
                .OfType<FalloutNifShaderTextureSet>().Select(set => set.Textures[0].Replace('\\', '/')).ToArray();
            var rule = palette.SingleOrDefault(row => paths.Any(path => Regex.IsMatch(path, row.TexturePattern,
                RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)));
            if (rule is null) continue;
            matched.Add(rule);
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                var source = mesh.GetActiveMaterial(surface);
                if (!replacements.TryGetValue((source, rule), out var replacement))
                {
                    replacement = Recolor(source, rule);
                    replacements.Add((source, rule), replacement);
                }
                mesh.SetSurfaceOverrideMaterial(surface, replacement);
            }
        }
        if (matched.Count != palette.Length) throw new InvalidDataException("Classic prop palette did not bind every declared source texture.");
    }
}
