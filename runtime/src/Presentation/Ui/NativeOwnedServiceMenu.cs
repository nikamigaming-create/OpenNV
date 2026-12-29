using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>
/// One of the game's own menus, drawn from its layout file and fitted to the window, with its buttons and the keys that the file gives them.
/// What the menu is about belongs to whoever builds on this.
/// </summary>
internal abstract partial class NativeOwnedServiceMenu : Control
{
    private readonly List<(XElement Tile, Control Control)> _targets = [];
    private readonly Dictionary<XElement, Action> _actions = [];
    private FalloutMenuPcButtonBindings<Key>? _keys;
    private NativeViewportLayout? _layout;
    private readonly Action _close;
    private bool _closed;
    protected FalloutPluginStack Records { get; }
    protected NativeOwnedMenuTree Tiles { get; }
    protected XElement Source { get; }
    internal uint MenuId { get; }
    internal string? Error { get; private set; }

    protected NativeOwnedServiceMenu(FalloutPluginStack records, string path, uint menuId, Action close)
    {
        Name = GetType().Name;
        ProcessMode = ProcessModeEnum.Always;
        MouseFilter = MouseFilterEnum.Stop;
        Records = records;
        MenuId = menuId;
        _close = close;
        Source = FalloutMenuXml.Expand(FalloutMenuXml.Read(path)).Elements("menu").Single();
        // The layout files write this prefix in two ways.
        foreach (var key in Source.Elements().Where(value => value.Name.LocalName.StartsWith("_PCBUTTON_", StringComparison.Ordinal)).ToArray())
            key.Name = "_PCButton_" + key.Name.LocalName[10..];
        Tiles = new(Source, Text);
        SetMeta("opennv_menu_id", menuId);
        SetMeta("opennv_ui_source", path);
    }

    protected string Text(string setting) => FalloutGameSettingStrings.Read(Records, setting);
    protected XElement Named(string name) => Source.DescendantsAndSelf().Single(tile => (string?)tile.Attribute("name") == name);
    protected static XElement Within(XElement tile, string name) => tile.Descendants().Single(value => (string?)value.Attribute("name") == name);

    protected BaseButton AddButton(string name, Action action)
    {
        var tile = Named(name);
        var button = new NativeOwnedTileTarget { Name = name, FocusMode = FocusModeEnum.None };
        _actions.Add(tile, action);
        button.Pressed += () => Try(action);
        button.MouseEntered += () =>
        {
            Tiles.Bind(tile, "mouseover", 1);
            QueueRedraw();
        };
        button.MouseExited += () =>
        {
            Tiles.Bind(tile, "mouseover", 0);
            QueueRedraw();
        };
        AddArea(tile, button);
        return button;
    }

    /// <summary>Does what a button would do, for a key or a pad that stands for it.</summary>
    protected bool Press(string name)
    {
        var tile = Named(name);
        if (Enabled(tile)) Try(_actions[tile]);
        return true;
    }

    protected void AddArea(XElement tile, Control control)
    {
        AddChild(control);
        _targets.Add((tile, control));
    }

    protected bool Enabled(XElement tile) => Tiles.Number(tile, "target") != 0 && tile.AncestorsAndSelf()
        .Where(owner => owner.Attribute("name") is not null).All(owner => Tiles.Number(owner, "visible") != 0);

    /// <summary>Puts what the menu knows into its tiles, before every drawing.</summary>
    protected virtual void Publish() { }

    internal void Refresh() => Try(() =>
    {
        if (!IsInsideTree() || _closed) return;
        var scale = GetViewportRect().Size.Y / 960;
        Scale = Vector2.One * scale;
        Position = Vector2.Zero;
        Size = Tiles.Screen = GetViewportRect().Size / scale;
        Tiles.ResolutionConverter = 1 / scale;
        Publish();
        foreach (var (tile, control) in _targets)
        {
            control.Visible = Enabled(tile);
            if (!control.Visible) continue;
            control.Position = Tiles.Position(tile);
            control.Size = new(Tiles.Number(tile, "width"), Tiles.Number(tile, "height"));
        }
        Tiles.ValidateDrawing();
        QueueRedraw();
    });

    protected void Try(Action action)
    {
        if (Error is not null) return;
        try { action(); }
        catch (Exception error)
        {
            Error = error.Message;
            GD.PushError($"OPENNV_MENU_FAIL {Name}: {error}");
            Close();
        }
    }

    internal void Close()
    {
        if (_closed) return;
        _closed = true;
        _close();
    }

    public override void _EnterTree() => _layout = new(this, Refresh);
    public override void _ExitTree() => _layout?.Dispose();
    public override void _Ready()
    {
        Try(() => _keys = NativeMenuPcButtons.Bind(Source, declaration => declaration.Target is { } tile && _actions.TryGetValue(tile, out var action) ?
            () =>
            {
                if (Enabled(tile)) action();
            }
        : () => { }));
        Refresh();
    }
    public override void _Draw() => Try(() => Tiles.Draw(this));

    protected virtual bool OnInput(InputEvent input) => false;
    public override void _Input(InputEvent input)
    {
        if (_closed || !Visible) return;
        var taken = false;
        var viewport = GetViewport();
        Try(() => taken = input is InputEventKey { Pressed: true, Echo: false, Keycode: Key.Escape } ? Leave() : OnInput(input) ||
            input is InputEventKey { Pressed: true } key && (_keys?.TryDispatch(key.Keycode, key.Pressed, key.Echo) == true || true));
        if (taken) viewport.SetInputAsHandled();
    }
    protected virtual bool Leave()
    {
        Close();
        return true;
    }
}
