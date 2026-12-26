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
    private readonly List<Texture2D> _held = [];
    internal List<SharedPicture> All { get; } = [];

    /// <summary>The number of a picture, or nothing where it holds none.</summary>
    internal int? Number(Texture2D texture)
    {
        if (_known.TryGetValue(texture.GetInstanceId(), out var known)) return known;
        _held.Add(texture);
        return _known[texture.GetInstanceId()] = texture is ViewportTexture ? Seen(texture) : Owned(texture) is { } path ? Named(texture, path) : Copied(texture);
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
        var hash = Convert.ToHexStringLower(SHA256.HashData(image.GetData()))[..20];
        return Once(hash, () => new(image.GetWidth(), image.GetHeight(),
            File: part.File($"pictures/{hash}{(image.IsCompressed() ? ".dds" : ".png")}", image.IsCompressed() ? image.SaveDdsToBuffer() : image.SavePngToBuffer(), SharedOrigin.Local),
            Asset: texture.ResourcePath.StartsWith(OurAssets, StringComparison.Ordinal) ? texture.ResourcePath[OurAssets.Length..] : null));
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
