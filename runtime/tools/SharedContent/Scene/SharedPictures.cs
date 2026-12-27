using System.ComponentModel;
using System.Security.Cryptography;
using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("One picture. Either Owned is its path inside the player's New Vegas data, or File is a copy beside the document. With neither it is what a film sees of another " +
    "world, which the film's Views tell.")]
internal sealed record SharedPicture(
    int Width,
    int Height,
    string? Owned = null,
    string? File = null,
    [property: Description("Where in runtime/assets the picture comes from, when it is one of ours.")] string? Asset = null);

/// <summary>Collects the pictures that surfaces are painted with, each once, and copies only those that no owned file holds.</summary>
internal sealed class SharedPictures(SharedPart part, StageFiles stage)
{
    private const string OurAssets = "res://assets/";
    // The two places where a picture remembers the file it was read from.
    private static readonly string[] Sources = ["owned_source", "opennv_source_texture"];

    private readonly Dictionary<ulong, int?> _known = [];
    private readonly Dictionary<string, int> _same = [];
    private readonly List<Texture> _held = [];
    private readonly Dictionary<ulong, SharedPictureNumber[]> _layers = [];
    internal List<SharedPicture> All { get; } = [];

    /// <summary>The number of a picture, or nothing where it holds none.</summary>
    internal int Number(Image image) => Copied(image, string.Empty);

    internal int? Number(Texture2D texture)
    {
        if (_known.TryGetValue(texture.GetInstanceId(), out var known)) return known;
        _held.Add(texture);
        return _known[texture.GetInstanceId()] = texture is ViewportTexture ? Seen(texture) : Owned(texture) is { } path ? Named(texture, path) : Copied(texture);
    }

    /// <summary>Array samplers address the individual pictures by layer, including repeated layers.</summary>
    internal SharedPictureNumber[] Layers(TextureLayered texture)
    {
        if (_layers.TryGetValue(texture.GetInstanceId(), out var known)) return known;
        _held.Add(texture);
        var layers = new SharedPictureNumber[texture.GetLayers()];
        if (layers.Length == 0) throw new InvalidDataException($"Empty layered texture {texture.ResourcePath}.");
        for (var i = 0; i < layers.Length; i++)
        {
            using var image = texture.GetLayerData(i);
            if (image is null || image.IsEmpty() || image.GetWidth() != texture.GetWidth() || image.GetHeight() != texture.GetHeight())
                throw new InvalidDataException($"Missing layer {i} of {texture.ResourcePath}.");
            layers[i] = new(Copied(image, texture.ResourcePath));
        }
        return _layers[texture.GetInstanceId()] = layers;
    }

    private int Seen(Texture2D view) => Once($"view {view.GetInstanceId()}", () => new(view.GetWidth(), view.GetHeight()));

    private int Named(Texture2D texture, string path) => Once(path, () =>
    {
        stage.Note(part, path);
        return new(texture.GetWidth(), texture.GetHeight(), Owned: path);
    });

    private int? Copied(Texture2D texture)
    {
        using var image = texture.GetImage();
        if (image is null || image.IsEmpty()) return null;
        return Copied(image, texture.ResourcePath);
    }

    private int Copied(Image image, string resourcePath)
    {
        var data = image.GetData();
        var hash = Convert.ToHexStringLower(SHA256.HashData(data))[..20];
        // A projected material uses signed depth in metres. The background
        // sentinel and negative depths would both become black in a PNG.
        var depth = image.GetFormat() == Image.Format.Rf;
        var dds = image.IsCompressed() || depth;
        var key = depth ? $"{hash}-{image.GetWidth()}x{image.GetHeight()}-depth" : hash;
        return Once(key, () => new(image.GetWidth(), image.GetHeight(),
            File: part.File($"pictures/{key}{(dds ? ".dds" : ".png")}", dds ? Dds() : image.SavePngToBuffer(), SharedOrigin.Local),
            Asset: resourcePath.StartsWith(OurAssets, StringComparison.Ordinal) ? resourcePath[OurAssets.Length..] : null));

        byte[] Dds()
        {
            var bytes = image.SaveDdsToBuffer();
            if (bytes.Length < 128 || !bytes.AsSpan(0, 4).SequenceEqual("DDS "u8))
                throw new InvalidDataException($"Invalid DDS for {resourcePath}.");
            var offset = bytes.AsSpan(84, 4).SequenceEqual("DX10"u8) ? 148 : 128;
            if (depth && (bytes.Length != offset + data.Length || !bytes.AsSpan(offset).SequenceEqual(data)))
                throw new InvalidDataException($"Lost projection depth for {resourcePath}.");
            return bytes;
        }
    }

    private int Once(string key, Func<SharedPicture> make)
    {
        if (_same.TryGetValue(key, out var number)) return number;
        All.Add(make());
        return _same[key] = All.Count - 1;
    }

    private string? Owned(Texture2D texture) =>
        Sources.FirstOrDefault(name => texture.HasMeta(name)) is { } kept ? stage.Inside(texture.GetMeta(kept).AsString()) : null;
}
