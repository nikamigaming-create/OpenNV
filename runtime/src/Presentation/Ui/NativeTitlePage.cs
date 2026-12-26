using OpenNV.Runtime.SceneGraph;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

// The same owned StartMenu supplies the main list and its nested pages.
internal sealed class NativeTitleStyle
{
    private readonly XElement _menu;
    private readonly FalloutPluginStack _records;
    private readonly Node _owner;
    private readonly FalloutSoundRandomState _random = new(unchecked((ulong)Random.Shared.NextInt64()));
    internal Theme Theme { get; }
    internal Color Ink { get; }
    internal float Row { get; }
    internal Texture2D Background { get; }
    internal string Text(string key) => FalloutGameSettingStrings.Read(_records, key);
    internal XElement Tile(string name) => _menu.Descendants().First(element => (string?)element.Attribute("name") == name);
    internal float Width(string name) => Number(Tile(name).Element("width")!);
    internal static float Number(XElement value) => FalloutMenuXml.Number(value,
        (source, trait) => throw new NotSupportedException($"Unbound title field {source}/{trait}."));

    internal NativeTitleStyle(Node owner, XElement menu, FalloutPluginStack records, NativeBitmapFontAsset font, Color ink, float padding)
    {
        _owner = owner;
        _menu = menu;
        _records = records;
        Ink = ink;
        Row = Number(menu.Element("_item_height")!);
        Background = Texture("container_background");
        Theme = new Theme { DefaultFont = font.CreateFontFile(), DefaultFontSize = Mathf.RoundToInt(font.Font.SourceSize) };
        var fill = Number(Tile("main_container").Element("_fill_alpha")!) / 255;
        var selected = new StyleBoxFlat { BgColor = new Color(ink, fill), BorderColor = ink };
        selected.SetBorderWidthAll(1);
        var idle = new StyleBoxEmpty();
        foreach (var type in new[] { "Button", "Label", "LineEdit" })
        {
            foreach (var color in new[] { "font_color", "font_hover_color", "font_focus_color", "font_pressed_color",
                "font_hover_pressed_color", "caret_color" })
                Theme.SetColor(color, type, ink);
            Theme.SetColor("font_disabled_color", type, new Color(ink, .5f));
            Theme.SetColor("font_outline_color", type, Colors.Black);
            Theme.SetConstant("outline_size", type, 1);
            foreach (var state in new[] { "normal", "disabled", "read_only" })
                Theme.SetStylebox(state, type, idle);
            foreach (var state in new[] { "hover", "focus", "pressed", "hover_pressed" })
                Theme.SetStylebox(state, type, selected);
        }
        Theme.SetColor("selection_color", "LineEdit", new Color(ink, .35f));
        Theme.SetColor("font_selected_color", "LineEdit", ink);
        Theme.SetStylebox("scroll", "VScrollBar", NativeHold.Keep(new StyleBoxFlat
        {
            BgColor = new Color(ink, fill),
            ContentMarginRight = padding / 2
        }));
        foreach (var state in new[] { "grabber", "grabber_highlight", "grabber_pressed" })
            Theme.SetStylebox(state, "VScrollBar", NativeHold.Keep(new StyleBoxFlat { BgColor = ink }));
    }

    internal Texture2D Texture(string name)
    {
        var file = Tile(name).Element("filename")?.Value.Trim() ??
            throw new InvalidDataException($"Missing title texture for {name}.");
        return NativeOwnedMediaLoader.LoadTexture("textures\\" + file);
    }

    internal void PlayClick(string tile) => Play(Tile(tile).Element("clicksound")?.Value.Trim());

    internal void BindSounds(BaseButton button, string tile, bool click = true)
    {
        var template = Tile(tile);
        var focus = template.Element("mouseoversound")?.Value.Trim();
        button.FocusEntered += () => Play(focus);
        if (click) button.Pressed += () => PlayClick(tile);
    }

    private void Play(string? sound)
    {
        if (string.IsNullOrEmpty(sound) || sound == "entity_nosound" || !_owner.IsInsideTree()) return;
        var descriptor = FalloutSoundRecordReader.Read(_records, FalloutSoundRecordReader.Find(_records, sound).FormKey);
        if (descriptor.IsLooping) throw new NotSupportedException($"Title event has no loop termination for {sound}.");
        var voice = NativeOwnedSoundPlayback.CreateMenu(descriptor, _records, _records.OwnedSource!, _random);
        voice.ProcessMode = Node.ProcessModeEnum.Always;
        voice.SetMeta("opennv_title_sound", sound);
        voice.Finished += voice.QueueFree;
        _owner.AddChild(voice);
        voice.Play();
    }

    internal Button Choice(string name, string text, Action activate, string tile = "lb_item_hotrect")
    {
        var button = new Button { Name = name, Text = text, CustomMinimumSize = new(0, Row), Flat = false };
        button.MouseEntered += () =>
        {
            if (!button.Disabled) button.GrabFocus();
        };
        BindSounds(button, tile);
        button.Pressed += activate;
        return button;
    }
}

internal sealed partial class NativeTitlePage : Control
{
    private readonly float _width;
    private readonly float _row;
    private readonly TextureRect _background;
    private readonly ScrollContainer _scroll;
    internal VBoxContainer Rows { get; } = new() { SizeFlagsHorizontal = SizeFlags.ExpandFill };
    private NativeViewportLayout? _layout;

    internal NativeTitlePage(NativeTitleStyle style, string container)
    {
        Name = container;
        Theme = style.Theme;
        _width = style.Width(container);
        _row = style.Row;
        MouseFilter = MouseFilterEnum.Stop;
        _background = new TextureRect
        {
            Texture = style.Background,
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
            MouseFilter = MouseFilterEnum.Ignore
        };
        AddChild(_background);
        _scroll = new ScrollContainer { FollowFocus = true, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        AddChild(_scroll);
        Rows.Alignment = BoxContainer.AlignmentMode.Center;
        Rows.SizeFlagsVertical = SizeFlags.ExpandFill;
        Rows.AddThemeConstantOverride("separation", 0);
        _scroll.AddChild(Rows);
    }

    internal Label Caption(string text)
    {
        var label = new Label
        {
            Text = text,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            CustomMinimumSize = new Vector2(0, _row),
            MouseFilter = MouseFilterEnum.Ignore
        };
        Rows.AddChild(label);
        return label;
    }

    public override void _EnterTree() => _layout = new(this, Layout);
    public override void _ExitTree() => _layout?.Dispose();

    private void Layout()
    {
        var viewport = GetViewportRect().Size;
        if (viewport.X <= 0 || viewport.Y <= 0) return;
        var scale = Math.Min(viewport.Y / 960, viewport.X / (_width + 2 * _row));
        Scale = Vector2.One * scale;
        Size = viewport / scale;
        _scroll.Size = new Vector2(_width, 960 - 2 * _row);
        _scroll.Position = (Size - _scroll.Size) / 2;
        _background.Size = new Vector2(_width + 4 * _row, Size.Y + 2 * _row);
        _background.Position = (Size - _background.Size) / 2;
    }
}
