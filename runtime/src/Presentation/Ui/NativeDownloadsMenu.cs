using Godot;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Presentation.Ui;

// Local content only. Never offer a purchase or install action for mounted files.
internal sealed partial class NativeDownloadsMenu : Control
{
    [GeneratedRegex(@"(?<=\p{Ll})(?=\p{Lu})")]
    private static partial Regex WordBoundary();

    private readonly Action _close;
    private readonly Button _back;

    internal NativeDownloadsMenu(NativeTitleStyle style, IReadOnlyList<string> addons, Action close)
    {
        Name = "DownloadsMenu";
        _close = close;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        var page = new NativeTitlePage(style, "downloads_container");
        AddChild(page);
        page.Caption(style.Text("sDownloads"));
        page.Caption($"Active add-ons ({addons.Count})").Modulate = new Color(1, 1, 1, .8f);
        var entries = new VBoxContainer { Name = "ActiveAddons" };
        entries.AddThemeConstantOverride("separation", 0);
        page.Rows.AddChild(entries);
        foreach (var addon in addons)
            entries.AddChild(new Label
            {
                Text = WordBoundary().Replace(Path.GetFileNameWithoutExtension(addon), " "),
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center,
                CustomMinimumSize = new(0, style.Row),
                AutowrapMode = TextServer.AutowrapMode.WordSmart
            });
        _back = style.Choice("Back", style.Text("sBack"), Back, "main_back_button");
        page.Rows.AddChild(_back);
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
