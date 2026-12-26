using Godot;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The fonts of the interface.</summary>
internal enum TacticsFace { Lite, Monitor, Outlined, Medium, Large, TallThin }

/// <summary>A thing as the interface shows it. It stands on the lower edge of a field.</summary>
/// <param name="Left">How far its picture is from the left side of the field.</param>
internal sealed record TacticsItemPicture(Texture2D Picture, float Left)
{
    /// <param name="ground">The lower left corner of the field.</param>
    internal void Draw(CanvasItem on, Vector2 ground) => on.DrawTexture(Picture, ground + new Vector2(Left, TacticsFigureSheet.Margin - Picture.GetHeight()));

    internal void DrawInMiddle(CanvasItem on, Vector2 middle) => on.DrawTexture(Picture, (middle - Picture.GetSize() / 2).Floor());
}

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

    /// <summary>Somebody as they stand there, looking down and to the right. This takes a moment and can be done away from the main thread.</summary>
    internal Image? UnpackFigure(string file)
    {
        const int Towards = 4;
        return install.Has(file) && PaintFirst(file, "Stand", Towards) is var (_, sheet) ? ImageOf(sheet) : null;
    }

    private static Image ImageOf(TacticsFigureSheet sheet) => Image.CreateFromData(sheet.Width, sheet.Height, false, Image.Format.Rgba8, sheet.Rgba);

    /// <summary>The first picture of a movement in one direction. Null when the sprite does not have it.</summary>
    private (TacticsSprite Sprite, TacticsFigureSheet Sheet)? PaintFirst(string file, string movement, int direction)
    {
        var reader = new TacticsReader(install.Read(file), file);
        var sprite = TacticsSprite.Read(reader);
        if (sprite.Sequences.FirstOrDefault(sequence => sequence.Name.Equals(movement, StringComparison.OrdinalIgnoreCase)) is not { } shown) return null;
        var animation = sprite.Animations[shown.Animation];
        return (sprite, TacticsFigureSheet.Paint(sprite, TacticsSprite.ReadPictures(reader, animation)[direction % animation.Directions]));
    }

    private TacticsItemPicture? UnpackItem(string file, string name)
    {
        if (PaintFirst(file, name, 0) is not var (sprite, sheet)) return null;
        using var image = ImageOf(sheet);
        return new(NativeHold.Keep(ImageTexture.CreateFromImage(image)), sprite.FootX - sheet.FootX);
    }
}
