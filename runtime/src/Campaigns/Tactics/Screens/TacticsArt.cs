using Godot;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The pictures and colours of the screens. The pictures are those of the installed game, each unpacked once.</summary>
internal sealed class TacticsArt(TacticsInstall install)
{
    internal static readonly Color Ink = new(.80f, .77f, .62f), Pale = new(.55f, .54f, .46f), Bright = new(.98f, .86f, .45f), Bad = new(.88f, .33f, .22f), Good = new(.52f, .74f, .36f);
    private static readonly Color Steel = new(.105f, .11f, .10f, .94f), Rim = new(.36f, .35f, .28f);

    private readonly Dictionary<string, ImageTexture?> _pictures = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>A picture by its name in the folder of the interface. Null when the game has none.</summary>
    internal ImageTexture? Picture(string name)
    {
        if (_pictures.TryGetValue(name, out var known)) return known;
        var file = $"gui/{name}.zar";
        return _pictures[name] = install.Has(file) ? Unpack(file) : null;
    }

    private ImageTexture Unpack(string file)
    {
        var picture = TacticsPicture.Read(new TacticsReader(install.Read(file), file));
        using var image = Image.CreateFromData(picture.Width, picture.Height, false, Image.Format.Rgba8, picture.Rgba);
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }

    internal static PanelContainer Plate(int margin = 12)
    {
        var plate = new PanelContainer();
        plate.AddThemeStyleboxOverride("panel", Box(Steel, Rim, margin));
        return plate;
    }

    private static StyleBoxFlat Box(Color fill, Color rim, int margin)
    {
        var box = new StyleBoxFlat { BgColor = fill, BorderColor = rim, ContentMarginLeft = margin, ContentMarginRight = margin, ContentMarginTop = margin, ContentMarginBottom = margin };
        box.SetBorderWidthAll(2);
        box.SetCornerRadiusAll(3);
        return box;
    }

    internal static Label Line(string text = "", int size = 15, Color? colour = null)
    {
        var line = new Label { Text = text, MouseFilter = Control.MouseFilterEnum.Ignore };
        line.AddThemeFontSizeOverride("font_size", size);
        line.AddThemeColorOverride("font_color", colour ?? Ink);
        return line;
    }

    internal static Button Key(string text, Action pressed, int size = 15)
    {
        // The keys of the game stay with the game.
        var key = new Button { Text = text, FocusMode = Control.FocusModeEnum.None };
        key.AddThemeFontSizeOverride("font_size", size);
        key.AddThemeColorOverride("font_color", Ink);
        key.AddThemeColorOverride("font_hover_color", Bright);
        key.AddThemeStyleboxOverride("normal", Box(new(.17f, .17f, .145f), Rim, 6));
        key.AddThemeStyleboxOverride("hover", Box(new(.24f, .23f, .18f), Bright, 6));
        key.AddThemeStyleboxOverride("pressed", Box(new(.09f, .09f, .08f), Bright, 6));
        key.Pressed += pressed;
        return key;
    }

    /// <summary>A button with the game's own picture on it, one for up and one for down.</summary>
    internal BaseButton Switch(string picture, string hint, Action pressed)
    {
        if (Picture($"btn/{picture}_up") is not { } up) return Key(hint, pressed);
        var button = new TextureButton { TextureNormal = up, TexturePressed = Picture($"btn/{picture}_dn"), ToggleMode = true, FocusMode = Control.FocusModeEnum.None, TooltipText = hint };
        button.Pressed += pressed;
        return button;
    }
}
