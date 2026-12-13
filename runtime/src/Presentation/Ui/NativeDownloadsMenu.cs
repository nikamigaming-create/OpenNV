using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

// The local catalog describes the active installation. No store or network
// operation is implied by the original Downloads entry.
internal sealed partial class NativeDownloadsMenu : ColorRect
{
    private readonly Action _close;
    private readonly Button _back;

    internal NativeDownloadsMenu(FalloutPluginStack stack, IReadOnlyList<string> addons, Action close)
    {
        Name = "DownloadsMenu";
        _close = close;
        var settings = FalloutInstallationSettings.Read(stack.OwnedSource!);
        var font = NativeBitmapFontAsset.Read(settings, 3);
        Theme = new Theme { DefaultFont = font.CreateFontFile(), DefaultFontSize = 26 };
        var tint = FalloutUiSystemColors.Read(settings, "entity_MainMenu");
        Theme.SetColor("font_color", "Label", new Color(tint.X, tint.Y, tint.Z));
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        Color = new Color(0, 0, 0, .95f);
        var margin = new MarginContainer();
        margin.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        foreach (var side in new[] { "top", "bottom", "left", "right" })
            margin.AddThemeConstantOverride("margin_" + side, 32);
        AddChild(margin);
        var body = new VBoxContainer();
        margin.AddChild(body);
        body.AddChild(new Label
        {
            Text = FalloutGameSettingStrings.Read(stack, "sDownloads"),
            HorizontalAlignment = HorizontalAlignment.Center,
        });
        body.AddChild(new Label { Text = $"Active official add-ons ({addons.Count})", HorizontalAlignment = HorizontalAlignment.Center });
        var scroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill, FollowFocus = true };
        body.AddChild(scroll);
        var entries = new VBoxContainer { Name = "ActiveAddons", SizeFlagsHorizontal = SizeFlags.ExpandFill };
        scroll.AddChild(entries);
        foreach (var addon in addons)
            entries.AddChild(new Label { Text = addon, HorizontalAlignment = HorizontalAlignment.Center, FocusMode = FocusModeEnum.All });
        _back = new Button { Name = "Back", Text = "Back" };
        _back.Pressed += Back;
        body.AddChild(_back);
    }

    public override void _Ready() => _back.GrabFocus();

    public override void _UnhandledInput(InputEvent input)
    {
        if (!input.IsActionPressed("ui_cancel")) return;
        GetViewport().SetInputAsHandled();
        Back();
    }

    internal void Back()
    {
        if (IsQueuedForDeletion()) return;
        Hide();
        QueueFree();
        _close();
    }
}
