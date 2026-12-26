using System.Xml.Linq;
using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeOwnedMessageMenu : Control
{
    private readonly NativeOwnedMenuTree _tiles;
    private readonly XElement _panel, _title, _body, _list, _scrollbar;
    private readonly List<(XElement Tile, NativeBitmapMenuButton Button)> _buttons = [];
    private bool _submitted;
    private readonly Action<Exception> _failed;
    private bool _faulted;

    internal NativeOwnedMessageMenu(FalloutSourceMessage message, FalloutPluginStack records, Action<int> selected, Action<Exception> failed)
    {
        Name = "MessageMenu";
        ProcessMode = ProcessModeEnum.Always;
        _failed = failed;
        if (message.ConditionalButtons && message.ButtonIndices is null)
            throw new InvalidOperationException("Message buttons require gameplay condition evaluation.");
        var menu = FalloutMenuXml.Expand(FalloutMenuXml.Read("menus/message_menu.xml")).Elements("menu").Single();
        _tiles = new(menu);
        XElement Named(string name) => menu.DescendantsAndSelf().Single(tile => (string?)tile.Attribute("name") == name);
        _panel = Named("MM_MainRect");
        _title = Named("MM_Title");
        _body = Named("MM_MessageText");
        _list = Named("MM_ButtonList");
        _tiles.Text[_title] = message.Title;
        _tiles.Text[_body] = message.Text;
        _tiles.Bind(_title, "justify", 1);
        _tiles.Bind(_body, "justify", 1);
        _tiles.Bind(_title, "visible", message.Title.Length == 0 ? 0 : 1);
        var labels = message.Buttons.Count == 0 ? new[] { FalloutMessageMenuDefaults.Button() } : message.Buttons;
        var template = Named("MM_ButtonTemplate").Elements().Single();
        foreach (var (label, index) in labels.Select((label, index) => (label, index)))
        {
            var tile = new XElement(template);
            tile.SetAttributeValue("name", $"MM_Button_{index}");
            _list.Add(tile);
            var text = tile.Descendants().Single(child => child.Name == "text");
            _tiles.Text[text] = label;
            _tiles.Bind(tile, "listindex", index);
            _tiles.Bind(tile, "_enabled", 1);
            var font = _tiles.Font(text);
            var button = new NativeBitmapMenuButton(font.Font, font.Atlas, _tiles.Color)
            { Name = $"MM_Button_{index}", Text = label, FocusMode = FocusModeEnum.All, DrawText = false };
            var sourceIndex = message.ButtonIndices?[index] ?? index;
            button.SetMeta("opennv_source_choice_kind", "message");
            button.SetMeta("opennv_source_choice_id", sourceIndex);
            button.SetMeta("opennv_source_choice_menu", message.Form.ToString());
            button.Pressed += () =>
            {
                if (_submitted) return;
                _submitted = true;
                selected(sourceIndex);
            };
            button.MouseEntered += () =>
            {
                Select(tile);
                QueueRedraw();
            };
            button.FocusEntered += () =>
            {
                Select(tile);
                QueueRedraw();
            };
            AddChild(button);
            _buttons.Add((tile, button));
        }
        menu.Elements("template").Remove();
        _tiles.Bind(_list, "_enabled", 1);
        _scrollbar = _list.Elements().Single(tile => (string?)tile.Attribute("name") == "lb_scrollbar");
        _tiles.Bind(_scrollbar, "_current_value", 0);
        SetMeta("opennv_ui_source", "menus/message_menu.xml");
        SetMeta("opennv_ui_message", message.Form.ToString());
        SetMeta("opennv_ui_unbound", "scrolling,focus-sound,exact-layout-timing");
    }

    public override void _Ready()
    {
        Layout();
        if (!_faulted) Callable.From(() =>
        {
            if (IsInstanceValid(this) && IsInsideTree() && !IsQueuedForDeletion() && !_faulted)
                _buttons[0].Button.GrabFocus();
        }).CallDeferred();
    }
    private NativeViewportLayout? _viewportLayout;
    public override void _EnterTree() => _viewportLayout = new(this, Layout);
    public override void _ExitTree() => _viewportLayout?.Dispose();
    private void Select(XElement tile)
    {
        _tiles.Bind(_list, "_highlight_y", _tiles.Number(tile, "_y"));
        _tiles.Bind(_list, "_selected_height", _tiles.Number(tile, "height"));
    }
    private void Layout()
    {
        if (_faulted) return;
        try { ApplyLayout(); }
        catch (Exception error) { Fail(error); }
    }
    private void ApplyLayout()
    {
        var scale = GetViewportRect().Size.Y / 960;
        _tiles.ResolutionConverter = 1 / scale;
        Scale = Vector2.One * scale;
        Size = _tiles.Screen = GetViewportRect().Size / scale;
        var maxWidth = _tiles.Number(_tiles.Root, "_MaxMenuWidth");
        var padding = _tiles.Number(_tiles.Root, "_horbuf");
        var textWidth = Math.Max(_tiles.Number(_title, "width"), _tiles.Number(_body, "width"));
        var buttonWidth = _buttons.Max(value => _tiles.Number(value.Tile.Elements("text").Single(), "width")) + padding * 2;
        _tiles.Bind(_panel, "width", Math.Clamp(Math.Max(textWidth + padding * 2, buttonWidth), _tiles.Number(_tiles.Root, "_MinMenuWidth"), maxWidth));
        _tiles.Bind(_list, "width", Math.Min(buttonWidth, maxWidth - padding * 2));
        var height = 0.0f;
        foreach (var (tile, _) in _buttons)
        {
            var size = _tiles.Number(tile.Elements("text").Single(), "height") + _tiles.Number(tile, "_VerticalSpacing");
            _tiles.Bind(tile, "height", size);
            _tiles.Bind(tile, "_y", height);
            height += size;
        }
        // The source height expression clamps the engine-supplied list extent.
        var cap = _list.Element("height")!.Element("min")!;
        var maximum = FalloutMenuXml.Number(cap, (_, _) => throw new NotSupportedException("Message list height cap is unbound."));
        if (height > maximum) throw new NotSupportedException("Message button list requires scrolling.");
        _tiles.Bind(_list, "height", height);
        // The prefab measures both extents in source scroll units. Publishing
        // a button count with its default one-unit viewport invented overflow
        // for every multi-button dialog, including character confirmation.
        var scrollUnit = _tiles.Number(_list, "_scroll_delta");
        if (!float.IsFinite(scrollUnit) || scrollUnit <= 0) throw new InvalidDataException("Message list scroll unit is invalid.");
        _tiles.Bind(_scrollbar, "_number_of_items", height / scrollUnit);
        _tiles.Bind(_scrollbar, "_number_of_visible_items", _tiles.Number(_list, "height") / scrollUnit);
        Select(_buttons[0].Tile);
        foreach (var (tile, button) in _buttons)
        {
            button.Size = new Vector2(_tiles.Number(tile, "width"), _tiles.Number(tile, "height"));
            button.Position = _tiles.Position(tile);
        }
        _tiles.ValidateDrawing();
        QueueRedraw();
    }
    private void Fail(Exception error)
    {
        _faulted = true;
        foreach (var (_, button) in _buttons) button.Disabled = true;
        Hide();
        _failed(error);
    }
    public override void _Draw()
    {
        if (_faulted) return;
        try { _tiles.Draw(this); }
        catch (Exception error) { Fail(error); }
    }
}

// Shared interpretation of owned tile layout, prefab art and bitmap glyphs.
internal sealed class NativeOwnedMenuTree
{
    internal XElement Root { get; }
    internal Vector2 Screen { get; set; }
    internal bool? Widescreen { get; set; }
    internal float ResolutionConverter { get; set; } = 1;
    internal Color Color { get; }
    internal readonly Dictionary<XElement, string> Text = [];
    private readonly Dictionary<(XElement, string), string> _textValues = [];
    private readonly Dictionary<(XElement, string), float> _values = [];
    private readonly HashSet<(XElement, string)> _evaluating = [];
    private readonly HashSet<(XElement, string)> _evaluatingText = [];
    private readonly Dictionary<XElement, (string Filename, NativeOwnedUiArt Art)> _art = [];
    private readonly Dictionary<XElement, Vector2> _textureOffsets = [];
    private readonly Dictionary<int, NativeBitmapFontAsset> _fonts = [];
    private readonly NativeOwnedMenuNamedSources _named;
    private readonly FalloutInstallationSettings _settings;
    private readonly Func<string, string>? _stringSetting;
    private readonly FalloutUiComponentStore? _scriptUi;
    private readonly Dictionary<XElement, string?> _sourcePaths = [];
    private readonly XElement _globals = FalloutMenuXml.Read("menus/globals.xml").Elements().Single();
    internal NativeOwnedMenuTree(XElement root, Func<string, string>? stringSetting = null,
        FalloutUiComponentStore? scriptUi = null)
    {
        Root = root;
        _named = new(root);
        _stringSetting = stringSetting;
        _scriptUi = scriptUi;
        _settings = FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!);
        var backgroundOpacity = _settings.Number("Interface", "fMenuBackgroundOpacity");
        if (!float.IsFinite(backgroundOpacity) || backgroundOpacity is < 0 or > 1)
            throw new InvalidDataException("Owned menu background opacity is outside its unit interval.");
        Bind(_globals, "_background_fill_alpha", backgroundOpacity * 255);
        var color = FalloutUiSystemColors.Read(_settings, "entity_HUDMain");
        Color = new Color(color.X, color.Y, color.Z);
    }
    internal void Bind(XElement tile, string trait, float value) => _values[(tile, trait)] = value;
    internal void BindTextureOffset(XElement tile, Vector2 value)
    {
        if (!value.IsFinite()) throw new InvalidDataException("Owned image texture offset is not finite.");
        _textureOffsets[tile] = value;
    }
    internal void BindText(XElement tile, string trait, string value) => _textValues[(tile, trait)] = value;
    internal void Forget(XElement tile) => Forget([tile]);
    internal void Forget(IEnumerable<XElement> tiles)
    {
        // Forget a whole refresh/measurement batch with one pass over the
        // binding caches, rather than scanning them once for every row.
        var removed = tiles.SelectMany(tile => tile.DescendantsAndSelf()).ToHashSet();
        if (removed.Count == 0) return;
        foreach (var key in Text.Keys.Where(removed.Contains).ToArray()) Text.Remove(key);
        foreach (var key in _art.Keys.Where(removed.Contains).ToArray()) _art.Remove(key);
        foreach (var key in _textureOffsets.Keys.Where(removed.Contains).ToArray()) _textureOffsets.Remove(key);
        foreach (var key in _values.Keys.Where(key => removed.Contains(key.Item1)).ToArray()) _values.Remove(key);
        foreach (var key in _textValues.Keys.Where(key => removed.Contains(key.Item1)).ToArray()) _textValues.Remove(key);
        _named.Clear();
        foreach (var key in _sourcePaths.Keys.Where(removed.Contains).ToArray()) _sourcePaths.Remove(key);
    }
    internal void SetFilename(XElement tile, string value)
    {
        tile.SetElementValue("filename", value);
        _art.Remove(tile);
    }
    internal string String(XElement tile, string trait = "string")
    {
        if (trait == "string" && Text.TryGetValue(tile, out var text)) return text;
        if (_textValues.TryGetValue((tile, trait), out var boundText)) return boundText;
        if (_values.ContainsKey((tile, trait))) return FalloutMenuXml.NumericText(Number(tile, trait));
        var property = tile.Element(trait);
        if (property is null) return "";
        if (!property.HasElements)
        {
            var literal = property.Value.Trim();
            if (literal.StartsWith("entity_-", StringComparison.Ordinal))
                return (_stringSetting ?? throw new NotSupportedException("Owned string setting has no record owner."))(literal[8..]);
            return trait != "string" && float.TryParse(literal, NumberStyles.Float, CultureInfo.InvariantCulture, out var numeric)
                ? FalloutMenuXml.NumericText(numeric) : literal;
        }
        var operations = property.Elements().ToArray();
        var copy = operations.LastOrDefault();
        if (copy?.Name != "copy" || copy.Attribute("src") is not { } source || copy.Attribute("trait") is not { } key ||
            operations.Length > 1 && !key.Value.EndsWith('_'))
        {
            if (!_evaluatingText.Add((tile, trait))) throw new InvalidDataException("Owned text expression contains a cycle.");
            try { return FalloutMenuXml.NumericText(FalloutMenuXml.Number(property, (owner, name) => Number(Owner(tile, owner), name))); }
            finally { _evaluatingText.Remove((tile, trait)); }
        }
        if (!_evaluatingText.Add((tile, trait))) throw new InvalidDataException("Owned text expression contains a cycle.");
        try
        {
            var selectedTrait = key.Value;
            if (operations.Length > 1)
            {
                // Native menus select strings using a numeric expression
                // followed by a copy of a trait prefix, e.g. _Title_3.
                if (!selectedTrait.EndsWith('_'))
                    throw new NotSupportedException("Owned text expression has no indexed trait selector.");
                var selector = FalloutMenuXml.Number(new XElement("selector", operations[..^1]),
                    (owner, name) => Number(Owner(tile, owner), name));
                if (!float.IsFinite(selector) || selector != MathF.Truncate(selector) || selector < int.MinValue || (double)selector > int.MaxValue)
                    throw new InvalidDataException("Owned text selector is not an integral trait index.");
                selectedTrait += ((int)selector).ToString(CultureInfo.InvariantCulture);
            }
            return String(Owner(tile, source.Value), selectedTrait);
        }
        finally { _evaluatingText.Remove((tile, trait)); }
    }

    private XElement Owner(XElement tile, string source) => source switch
    {
        "me()" => tile,
        "parent()" => tile.Parent!,
        "grandparent()" => tile.Parent?.Parent ?? throw new InvalidDataException("Owned tile has no grandparent."),
        "child()" => FalloutMenuXml.TileChildren(tile).LastOrDefault()
            ?? throw new NotSupportedException("Owned child() reference has no actual child tile."),
        "sibling()" => FalloutMenuXml.UnnamedSibling(tile),
        "io()" => Root,
        "globals()" => _globals,
        _ when string.Equals(source, (string?)Root.Attribute("name"), StringComparison.OrdinalIgnoreCase) => Root,
        _ when FalloutMenuXml.RelativeName(source, "parent") is { } above => tile.Ancestors().FirstOrDefault(value => string.Equals((string?)value.Attribute("name"), above, StringComparison.OrdinalIgnoreCase)) ??
            throw new NotSupportedException($"Owned tile source {source} is not above its tile."),
        _ when FalloutMenuXml.RelativeName(source, "sibling") is { } sibling => tile.Parent!.Elements().Single(value => string.Equals((string?)value.Attribute("name"), sibling, StringComparison.OrdinalIgnoreCase)),
        _ when FalloutMenuXml.RelativeName(source, "child") is { } childName => tile.Elements().Single(value => string.Equals((string?)value.Attribute("name"), childName, StringComparison.OrdinalIgnoreCase)),
        _ => _named.Resolve(tile, source),
    };
    internal Color TileColor(XElement tile)
    {
        var value = tile.Element("systemcolor")?.Value.Trim().ToLowerInvariant();
        if (value is null) return tile.Parent is { } parent ? TileColor(parent) : Color;
        var color = FalloutUiSystemColors.Read(_settings, value);
        return new Color(color.X, color.Y, color.Z);
    }
    internal NativeBitmapFontAsset Font(XElement tile)
    {
        // An absent font trait is native slot zero, which selects the first
        // configured bitmap font. It is not a system-font fallback.
        var declared = checked((int)Number(tile, "font"));
        var id = declared == 0 ? 1 : declared;
        if (!_fonts.TryGetValue(id, out var font)) _fonts[id] = font = NativeBitmapFontAsset.Read(_settings, id);
        return font;
    }
    private string[] Lines(XElement tile)
    {
        var text = String(tile);
        var width = tile.Element("wrapwidth") is null ? float.PositiveInfinity : Number(tile, "wrapwidth");
        if (width <= 0) width = float.PositiveInfinity;
        var lines = new List<string>();
        foreach (var paragraph in text.Replace("\r", "").Split('\n'))
        {
            var line = "";
            foreach (var word in paragraph.Split(' '))
            {
                var next = line.Length == 0 ? word : line + " " + word;
                if (line.Length != 0 && Font(tile).Font.Measure(next) > width)
                {
                    lines.Add(line);
                    line = word;
                }
                else line = next;
            }
            lines.Add(line);
        }
        return lines.ToArray();
    }
    internal float Number(XElement tile, string trait, bool bindings = true)
    {
        if (bindings && _scriptUi is not null)
        {
            if (!_sourcePaths.TryGetValue(tile, out var path)) _sourcePaths[tile] = path = SourcePath(Root, tile);
            if (path is not null && _scriptUi.TryFloatOverride(path + "/" + trait, out var scriptValue)) return scriptValue;
        }
        if (bindings && _values.TryGetValue((tile, trait), out var bound)) return bound;
        if (trait is "string" or "_PCButtonText") return String(tile, trait).Length == 0 ? 0 : 1;
        if (trait == "childcount") return FalloutMenuXml.TileChildren(tile).Count();
        if (trait is "filewidth" or "fileheight")
        {
            var art = Art(tile);
            var zoom = Number(tile, "zoom");
            return zoom <= 0 ? 0 : (trait == "filewidth" ? art.Texture.GetWidth() : art.Texture.GetHeight()) * zoom / 100;
        }
        if (tile.Name == "text" && trait is "width" or "height")
            return trait == "width" ? Lines(tile).Max(line => Font(tile).Font.Measure(line)) : Lines(tile).Length * Font(tile).Font.Height;
        var property = tile.Element(trait);
        if (property is null || string.IsNullOrWhiteSpace(property.Value) && !property.HasElements)
            return trait switch
            {
                "alpha" or "brightness" => 255,
                // TileImage initializes these traits before XML application.
                "red" or "green" or "blue" when tile.Name == "image" => 255,
                "zoom" => 100,
                "cropx" or "cropy" => 0,
                "visible" => 1,
                "justify" or "mouseover" or "target" or "clicked" => 0,
                "font" => tile.Parent is { } parent ? Number(parent, trait) : 0,
                "x" or "y" or "width" or "height" or "locus" or "_glow" => 0,
                _ => throw new NotSupportedException($"Owned tile {(string?)tile.Attribute("name")}/{trait} needs a runtime binding.")
            };
        if (!_evaluating.Add((tile, trait))) throw new InvalidDataException($"Owned tile expression cycle: {(string?)tile.Attribute("name")}/{trait}.");
        try
        {
            return FalloutMenuXml.Number(property, (source, key) =>
            {
                if (source == "screen()") return key switch
                {
                    "width" => Screen.X,
                    "height" => Screen.Y,
                    "resolutionconverter" => ResolutionConverter,
                    "cropx" => _settings.Number("Interface", (Widescreen ?? (double)Screen.Y / Screen.X != .75) ? "iSafeZoneXWide" : "iSafeZoneX"),
                    "cropy" => _settings.Number("Interface", (Widescreen ?? (double)Screen.Y / Screen.X != .75) ? "iSafeZoneYWide" : "iSafeZoneY"),
                    _ => throw new NotSupportedException($"Screen trait {key} is unbound."),
                };
                return Number(Owner(tile, source), key);
            });
        }
        finally { _evaluating.Remove((tile, trait)); }
    }

    internal static string? SourcePath(XElement root, XElement tile)
    {
        var segments = new Stack<string>();
        for (var current = tile; current is not null; current = current.Parent)
        {
            if (current.Attribute("name") is not { } name) return null;
            var ordinal = current.ElementsBeforeSelf().Count(sibling =>
                string.Equals((string?)sibling.Attribute("name"), name.Value, StringComparison.OrdinalIgnoreCase));
            segments.Push(ordinal == 0 || current == root ? name.Value : $"{name.Value}:{ordinal}");
            if (current == root) return string.Join('/', segments);
        }
        return null;
    }
    internal Vector2 Position(XElement tile)
    {
        var position = new Vector2(Number(tile, "x"), Number(tile, "y"));
        for (var parent = tile.Parent; parent is not null; parent = parent.Parent)
            if (Number(parent, "locus") != 0) position += new Vector2(Number(parent, "x"), Number(parent, "y"));
        return position;
    }
    internal NativeOwnedUiArt Art(XElement tile)
    {
        // A source expression can change through another tile's bound trait.
        // Cache the evaluated filename as well as the tile, including during
        // measurement and validation, so arrows and icons share one owner.
        var filename = Filename(tile);
        if (!_art.TryGetValue(tile, out var cached) ||
            !string.Equals(cached.Filename, filename, StringComparison.Ordinal))
            _art[tile] = cached = (filename, NativeOwnedUiArt.Read(tile, filename));
        return cached.Art;
    }
    private string Filename(XElement tile, string trait = "filename")
    {
        var property = tile.Element(trait) ?? throw new NotSupportedException($"Owned texture trait {trait} is unbound.");
        if (!property.HasElements) return property.Value.Trim();
        if (!_evaluating.Add((tile, trait)))
            throw new InvalidDataException($"Owned texture expression cycle: {(string?)tile.Attribute("name")}/{trait}.");
        try
        {
            return FalloutMenuXml.Filename(property,
                (source, key) => Number(Owner(tile, source), key),
                (source, key) => Filename(Owner(tile, source), key));
        }
        finally { _evaluating.Remove((tile, trait)); }
    }

    internal void ValidateDrawing()
    {
        var errors = new List<string>();
        void Validate(XElement tile)
        {
            try
            {
                if (Number(tile, "visible") == 0) return;
            }
            catch (Exception error) { errors.Add($"{(string?)tile.Attribute("name")}: {error.Message}"); }
            try
            {
                _ = Position(tile);
                if (tile.Element("filename") is not null)
                {
                    _ = Art(tile);
                    _ = Number(tile, "width");
                    _ = Number(tile, "height");
                    _ = Number(tile, "brightness");
                    _ = Number(tile, "alpha");
                    _ = DrawingColor(tile);
                }
                if (tile.Name == "text")
                {
                    _ = Font(tile);
                    _ = Lines(tile);
                    _ = Number(tile, "justify");
                    _ = DrawingColor(tile);
                }
            }
            catch (Exception error) { errors.Add($"{(string?)tile.Attribute("name")}: {error.Message}"); }
            foreach (var child in tile.Elements().Where(child => child.Attribute("name") is not null && child.Name != "template")) Validate(child);
        }
        Validate(Root);
        if (errors.Count != 0) throw new NotSupportedException("Owned menu drawing is unbound: " + string.Join(" | ", errors.Distinct()));
    }
    internal Color DrawingColor(XElement tile)
    {
        var brightness = Number(tile, "brightness");
        var alpha = Number(tile, "alpha") / 255;
        if (brightness == -1)
        {
            return new(Number(tile, "red") / 255, Number(tile, "green") / 255, Number(tile, "blue") / 255, alpha);
        }
        if (brightness < 0) throw new NotSupportedException($"Owned brightness {brightness} has no color owner.");
        var color = TileColor(tile);
        return new(color.R * brightness / 255, color.G * brightness / 255, color.B * brightness / 255, alpha);
    }
    internal void Draw(CanvasItem canvas, Func<XElement, bool>? drawTile = null)
    {
        Rect2? Clip(XElement tile)
        {
            if (!tile.AncestorsAndSelf().Any(branch => branch.Element("clips") is not null && Number(branch, "clips") != 0)) return null;
            Rect2? result = null;
            foreach (var parent in tile.Ancestors().Where(parent => parent.Element("clipwindow") is not null && Number(parent, "clipwindow") != 0))
            {
                var bounds = new Rect2(Position(parent), new(Number(parent, "width"), Number(parent, "height")));
                result = result?.Intersection(bounds) ?? bounds;
            }
            return result;
        }
        void Render(XElement tile, bool visible)
        {
            visible &= Number(tile, "visible") != 0;
            if (!visible) return;
            var color = DrawingColor(tile);
            var clip = Clip(tile);
            if (drawTile?.Invoke(tile) != false && tile.Element("filename") is not null)
            {
                var art = Art(tile);
                var size = new Vector2(Number(tile, "width"), Number(tile, "height"));
                if (size.X > 0 && size.Y > 0)
                {
                    var tint = color;
                    var position = Position(tile);
                    // Atlas members already declare their texture rectangle.
                    // Keep that mapping for members without an explicit zoom.
                    var zoom = tile.Element("texatlas") is not null && tile.Element("zoom") is null ? -1 : Number(tile, "zoom");
                    var crop = new Vector2(Number(tile, "cropx"), Number(tile, "cropy"));
                    if ((tile.Element("tile") is not null && Number(tile, "tile") != 0 || _textureOffsets.ContainsKey(tile)) && zoom > 0)
                    {
                        // Atlas bounds include a half-texel sampling guard;
                        // they are not the native texture's pixel period.
                        // Positive zoom advances UVs in physical texture pixels
                        // from the atlas origin, then wraps the whole texture.
                        var textureSize = art.Texture.GetSize();
                        var repeat = textureSize * zoom / 100;
                        if (repeat.X <= 0 || repeat.Y <= 0) throw new InvalidDataException("Owned tiled image has no positive period.");
                        // Crop is normalized before the atlas transform; its
                        // displacement retains the authored atlas extent.
                        crop *= art.Region.Size / textureSize;
                        crop += art.Region.Position * zoom / 100;
                        if (_textureOffsets.TryGetValue(tile, out var textureOffset)) crop += textureOffset * repeat;
                        var window = new Rect2(position, size);
                        var bounds = clip?.Intersection(window) ?? window;
                        for (var y = -Mathf.PosMod(crop.Y, repeat.Y); y < size.Y; y += repeat.Y)
                            for (var x = -Mathf.PosMod(crop.X, repeat.X); x < size.X; x += repeat.X)
                            {
                                NativeUiClip.Draw(canvas, art.Texture, new Rect2(position + new Vector2(x, y), repeat),
                                    new Rect2(Vector2.Zero, textureSize), tint, bounds);
                            }
                    }
                    else if (NativeUiImage.Sample(new(position, size), art.Region, zoom, crop) is { } sample)
                        NativeUiClip.Draw(canvas, art.Texture, sample.Destination, sample.Source, tint, clip);
                }
            }
            if (drawTile?.Invoke(tile) != false && tile.Name == "text")
            {
                var font = Font(tile);
                var origin = Position(tile);
                var justify = Number(tile, "justify");
                var textColor = color;
                foreach (var line in Lines(tile))
                {
                    font.Draw(canvas, origin - new Vector2(MathF.Truncate(font.Font.Measure(line) * justify / 2), 0),
                        line, textColor, font.Font.TileBaseline, clip);
                    origin.Y += font.Font.Height;
                }
            }
            foreach (var child in tile.Elements().Where(child => child.Attribute("name") is not null && child.Name != "template")) Render(child, visible);
        }
        Render(Root, true);
    }
}
