using Godot;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The fonts of the interface.</summary>
internal enum TacticsFace { Lite, Monitor, Outlined, Medium, Large, TallThin }

/// <summary>A thing as the interface shows it, and where its picture lies on a field for it.</summary>
internal sealed record TacticsItemPicture(Texture2D Picture, Vector2 At);

/// <summary>The pictures and fonts of the interface, as the installed game has them. Each is unpacked once.</summary>
internal sealed class TacticsArt(TacticsInstall install)
{
    private const string Folder = "gui/";
    private static readonly string[] Endings = [".zar", ".png", ".jpg"];

    // Every letter carries the dots around it with it only where the font has none of its own.
    private static readonly Dictionary<TacticsFace, (string File, int Gap)> Faces = new()
    {
        [TacticsFace.Lite] = ("font/fnt_Lite", 0),
        [TacticsFace.Monitor] = ("font/fnt_Monitor", 1),
        [TacticsFace.Outlined] = ("font/fnt_Monitor_outline", 0),
        [TacticsFace.Medium] = ("font/fnt_Medium", 1),
        [TacticsFace.Large] = ("font/fnt_Large", 1),
        [TacticsFace.TallThin] = ("font/fnt_tallthin", 1),
    };

    private readonly Dictionary<string, Texture2D> _pictures = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<TacticsFace, TacticsType> _types = [];
    private readonly Dictionary<(string Sprite, bool Large), TacticsItemPicture?> _items = [];

    /// <summary>A picture by its name in the folder of the interface.</summary>
    internal Texture2D Picture(string name)
    {
        if (_pictures.TryGetValue(name, out var known)) return known;
        using var image = Unpack(name);
        return _pictures[name] = NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }

    internal bool Has(string name) => Endings.Any(ending => install.Has(Folder + name + ending));

    internal TacticsType Type(TacticsFace face)
    {
        if (_types.TryGetValue(face, out var known)) return known;
        var (file, gap) = Faces[face];
        using var strip = Unpack(file);
        var font = TacticsFont.Read(new(strip.GetWidth(), strip.GetHeight(), strip.GetData()), gap);
        // The magenta lines must not shine through where the letters are drawn larger.
        strip.FixAlphaEdges();
        return _types[face] = new(font, NativeHold.Keep(ImageTexture.CreateFromImage(strip)));
    }

    /// <summary>What a thing looks like in the interface. Null for what cannot be carried and so was never painted for it.</summary>
    internal TacticsItemPicture? Item(string sprite, bool large)
    {
        if (_items.TryGetValue((sprite, large), out var known)) return known;
        return _items[(sprite, large)] = sprite.Length > 0 && install.Has(sprite) ? UnpackItem(sprite, large ? "guibig" : "guismall") : null;
    }

    private Image Unpack(string name)
    {
        var file = Endings.Select(ending => Folder + name + ending).FirstOrDefault(install.Has) ?? throw new FileNotFoundException($"The interface has no {name}.");
        var bytes = install.Read(file);
        if (file.EndsWith(".zar", StringComparison.Ordinal))
        {
            var picture = TacticsPicture.Read(new TacticsReader(bytes, file));
            return Image.CreateFromData(picture.Width, picture.Height, false, Image.Format.Rgba8, picture.Rgba);
        }
        var image = new Image();
        var error = file.EndsWith(".png", StringComparison.Ordinal) ? image.LoadPngFromBuffer(bytes) : image.LoadJpgFromBuffer(bytes);
        if (error != Error.Ok) throw new InvalidDataException($"{file} cannot be unpacked: {error}.");
        image.Convert(Image.Format.Rgba8);
        return image;
    }

    private TacticsItemPicture? UnpackItem(string file, string name)
    {
        var reader = new TacticsReader(install.Read(file), file);
        var sprite = TacticsSprite.Read(reader);
        if (sprite.Sequences.FirstOrDefault(sequence => sequence.Name.Equals(name, StringComparison.OrdinalIgnoreCase)) is not { } shown) return null;
        var sheet = TacticsFigureSheet.Paint(sprite, TacticsSprite.ReadPictures(reader, sprite.Animations[shown.Animation])[0]);
        using var image = Image.CreateFromData(sheet.Width, sheet.Height, false, Image.Format.Rgba8, sheet.Rgba);
        var corner = new Vector2(sprite.FootX - sheet.FootX, sprite.FootY - sheet.FootY);
        return new(NativeHold.Keep(ImageTexture.CreateFromImage(image)), corner);
    }
}
