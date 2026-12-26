using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Something to read in the middle of the screen, with answers below it: a briefing, somebody speaking, or how it ended.</summary>
internal sealed partial class TacticsPage : CenterContainer
{
    private const int Wide = 640, Tall = 330;

    /// <param name="portrait">Who speaks, if somebody does.</param>
    internal TacticsPage(string title, string text, ImageTexture? portrait, params (string Text, Action Pressed)[] answers)
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        var plate = TacticsMakeshift.Plate(18);
        AddChild(plate);
        var rows = new VBoxContainer();
        rows.AddThemeConstantOverride("separation", 12);
        plate.AddChild(rows);
        var head = new HBoxContainer();
        head.AddThemeConstantOverride("separation", 14);
        if (portrait is not null) head.AddChild(new TextureRect { Texture = portrait, StretchMode = TextureRect.StretchModeEnum.KeepCentered });
        head.AddChild(TacticsMakeshift.Line(title, 22, TacticsMakeshift.Bright));
        head.Visible = title.Length > 0 || portrait is not null;
        rows.AddChild(head);
        var body = new RichTextLabel { Text = text, CustomMinimumSize = new(Wide, Tall), FocusMode = FocusModeEnum.None };
        body.AddThemeFontSizeOverride("normal_font_size", 17);
        body.AddThemeColorOverride("default_color", TacticsMakeshift.Ink);
        rows.AddChild(body);
        var keys = new HBoxContainer { Alignment = BoxContainer.AlignmentMode.End };
        keys.AddThemeConstantOverride("separation", 10);
        foreach (var (answer, pressed) in answers) keys.AddChild(TacticsMakeshift.Key(answer, pressed, 17));
        rows.AddChild(keys);
    }
}
