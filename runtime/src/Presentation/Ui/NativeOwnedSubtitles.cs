using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

// Background SayTo speech uses HUDMainMenu, independently of activation prompts.
internal sealed partial class NativeOwnedSubtitles : Control
{
    private NativeOwnedMenuTree? _tiles;
    private XElement _branch = null!, _text = null!, _info = null!;
    private FalloutHudSubtitleDeclarations _declaration = null!;
    private readonly FalloutPluginStack _records;
    private readonly FalloutInstallationSettings _settings;
    private readonly Func<FalloutSpeechSubtitle?> _speech;
    private readonly Func<bool> _shown;
    private readonly FalloutUiComponentStore? _scriptUi;
    private long _uiRevision = -1;
    private FalloutSpeechSubtitle? _displayed;
    private NativeViewportLayout? _viewportLayout;
    internal Func<FalloutFormKey, Vector3?>? MapLine { get; set; }
    private Vector2? _anchor;
    internal Func<bool>? TacticalVisible { get; set; }
    internal string? Error { get; private set; }
    internal object State => new
    {
        visible = Visible,
        subtitle = _displayed,
        generalEnabled = _settings.Boolean("GamePlay", "bGeneralSubtitles"),
        error = Error,
        source = "owned-HUDMainMenu-Subtitles-template-font-placement",
        unbound = "text-style,queue-hold-fade,matched-timing-and-canvas-scale,XR-final-eye"
    };

    internal NativeOwnedSubtitles(FalloutPluginStack records, Func<FalloutSpeechSubtitle?> speech, Func<bool> shown,
        FalloutUiComponentStore? scriptUi = null)
    {
        Name = "HUDMainMenuSubtitles";
        MouseFilter = MouseFilterEnum.Ignore;
        ProcessMode = ProcessModeEnum.Always;
        _speech = speech;
        _shown = shown;
        _scriptUi = scriptUi;
        Visible = false;
        _records = records;
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned subtitle source is absent.");
        _settings = FalloutInstallationSettings.Read(source);
    }

    private void BindSource()
    {
        if (_tiles is not null) return;
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned subtitle source is absent.");
        _declaration = FalloutExecutableStringTable.ReadHudSubtitleDeclarations(
            source.FalloutExecutablePath);
        var sourceMenu = FalloutMenuXml.Expand(FalloutMenuXml.Read("menus/main/hud_main_menu.xml")).Elements("menu").Single();
        var menu = new XElement(sourceMenu.Name, sourceMenu.Attributes(),
            sourceMenu.Elements().Where(element => element.Attribute("name") is null).Select(element => new XElement(element)));
        _branch = new XElement(sourceMenu.Elements().Single(element => (string?)element.Attribute("name") == "Subtitles"));
        _info = new XElement(sourceMenu.Elements().Single(element => (string?)element.Attribute("name") == "Info"));
        // Its dimensions remain source inputs; activation children have a separate HUD owner.
        foreach (var child in _info.Elements().Where(element => element.Attribute("name") is not null).ToArray()) child.Remove();
        _text = new XElement(sourceMenu.Elements("template").Single(element =>
            (string?)element.Attribute("name") == _declaration.TextTemplate).Elements().Single());
        _branch.Add(_text);
        menu.Add(_info, _branch);
        _tiles = new(menu, setting => FalloutGameSettingStrings.Read(_records, setting), _scriptUi);
        _tiles.Bind(menu, "visible", 1);
        _tiles.Bind(_info, "visible", 0);
        _tiles.Bind(_branch, "locus", 1);
        _tiles.Bind(_branch, "visible", 1);
        _tiles.Bind(_text, "visible", 1);
        _tiles.Bind(_text, "alpha", 255);
        Layout();
    }

    internal void Prepare(FalloutSpeechSubtitle subtitle)
    {
        if (Error is not null) throw new InvalidOperationException(Error);
        if (!Admitted(subtitle)) return;
        try
        {
            BindSource();
            _tiles!.Text[_text] = subtitle.Text;
            _tiles.ValidateDrawing();
        }
        catch (Exception error)
        {
            Error = error.Message;
            throw;
        }
    }
    private bool Admitted(FalloutSpeechSubtitle? subtitle) => subtitle is not null &&
        (subtitle.Forced || _settings.Boolean("GamePlay", "bGeneralSubtitles"));
    public override void _EnterTree() => _viewportLayout = new(this, Layout);
    public override void _ExitTree() => _viewportLayout?.Dispose();
    public override void _Ready() => Layout();
    private void Layout()
    {
        if (_tiles is null) return;
        var size = GetViewportRect().Size;
        var scale = size.Y / 960;
        Scale = Vector2.One * scale;
        Size = _tiles.Screen = size / scale;
        _tiles.ResolutionConverter = 1 / scale;
        var wide = size.X / size.Y >= 16f / 9;
        var width = _tiles.Number(_branch, "width");
        var at = _declaration.Place(Size.X, Size.Y,
            _settings.Number("Interface", wide ? "iSafeZoneYWide" : "iSafeZoneY"), _tiles.Number(_info, "height"),
            width, _tiles.Number(_branch, "height"));
        _tiles.Bind(_branch, "x", at.X);
        _tiles.Bind(_branch, "y", at.Y);
        _tiles.Bind(_text, "x", at.TextX);
        _tiles.Bind(_text, "wrapwidth", width);
        QueueRedraw();
    }
    public override void _Process(double delta)
    {
        if (Error is not null) return;
        try
        {
            var screen = GetViewportRect().Size;
            Position = TacticalVisible?.Invoke() == true
                ? Vector2.Up * MathF.Round(Math.Min(screen.X / NativeTacticalConsole.PanelWidth, screen.Y / 960) * NativeTacticalConsole.Skyline)
                : Vector2.Zero;
            var next = _speech();
            Vector2? anchor = null;
            if (next is not null && MapLine?.Invoke(next.Speaker) is { } point &&
                GetViewport().GetCamera3D() is { } camera && !camera.IsPositionBehind(point) &&
                NativeTacticalLettering.For(RuntimeLiveContentSource.Current!).Font is not null)
            {
                var screenPoint = camera.UnprojectPosition(point);
                if (GetViewportRect().HasPoint(screenPoint))
                {
                    anchor = screenPoint.Round();
                    Position = Vector2.Zero;
                }
            }
            if (anchor != _anchor)
            {
                _anchor = anchor;
                QueueRedraw();
            }
            Visible = _shown() && (anchor is not null || Admitted(next));
            if (Admitted(next) || anchor is not null) BindSource();
            if (_tiles is null) return;
            if (_scriptUi is not null && _uiRevision != _scriptUi.Revision)
            {
                _uiRevision = _scriptUi.Revision;
                Layout();
                if (next is not null) Prepare(next);
            }
            if (next == _displayed) return;
            if (next is not null) Prepare(next);
            _displayed = next;
            _tiles.Text[_text] = next?.Text ?? "";
            QueueRedraw();
        }
        catch (Exception error)
        {
            Error = error.Message;
            Visible = false;
            GD.PushError($"OPENNV_SUBTITLE_DIVERGENCE {Error}");
        }
    }
    public override void _Draw()
    {
        if (_anchor is not { } anchor || _displayed is null ||
            NativeTacticalLettering.For(RuntimeLiveContentSource.Current!).Font is not { } font)
        {
            _tiles?.Draw(this);
            return;
        }
        var screen = GetViewportRect().Size;
        var scale = Math.Min(screen.X / 800, screen.Y / 540);
        var width = Math.Min(304, (int)(screen.X / scale) - 30);
        var text = _displayed.Text;
        var lines = font.Wrap(text, width);
        var height = lines.Count * font.LineHeight;
        var at = anchor / scale;
        var y = Mathf.Clamp(at.Y - height - 21, 12, Math.Max(12, screen.Y / scale - height - 125));
        var x = Mathf.Clamp(at.X - width / 2f, 6, screen.X / scale - width - 6);
        var rect = new Rect2(0, 0, width, height);
        var origin = GetGlobalTransformWithCanvas().AffineInverse() * (new Vector2(x, y) * scale).Round();
        DrawSetTransform(origin, 0, Vector2.One * scale / Scale);
        foreach (var offset in new[] { Vector2.Up, Vector2.Down, Vector2.Left, Vector2.Right, Vector2.One })
            font.Draw(this, text, new(offset, rect.Size), HorizontalAlignment.Center, tint: Colors.Black);
        font.Draw(this, text, rect, HorizontalAlignment.Center, tint: new Color("fff3c8"));
        DrawSetTransform(Vector2.Zero);
    }
}
