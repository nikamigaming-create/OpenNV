using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Plates and keys of our own for the windows whose originals are not built yet.</summary>
internal static class TacticsMakeshift
{
    internal static readonly Color Ink = new(.80f, .77f, .62f), Pale = new(.55f, .54f, .46f), Bright = new(.98f, .86f, .45f), Bad = new(.88f, .33f, .22f), Good = new(.52f, .74f, .36f);
    private static readonly Color Steel = new(.105f, .11f, .10f, .94f), Rim = new(.36f, .35f, .28f);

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
}
