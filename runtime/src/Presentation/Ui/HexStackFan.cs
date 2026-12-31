using Godot;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>One entry per live reference. The order stays fixed until the player chooses or dismisses.</summary>
internal sealed record HexStackChoice(string Name, string Detail, Vector3 Contact);

/// <summary>Shared by desktop and the tracked game canvas. No inventory state lives here.</summary>
internal sealed partial class HexStackFan : Control
{
    private const int PageSize = 5;
    private const int Back = -2, More = -3, Dismiss = -4;
    private IReadOnlyList<HexStackChoice> _items = [];
    private Action<int>? _choose;
    private Func<bool>? _valid;
    private Camera3D? _observer;
    private Vector2 _anchor;
    private readonly Color _ink;
    private float _elapsed;
    private int _first, _hot = -1;
    private bool _released;
    private bool _tracked;
    private int Count => Math.Min(PageSize, _items.Count - _first);
    private float Unit => Math.Clamp(Math.Min(Size.X / 1030, Size.Y / 690), .45f, 2);
    internal int Choices => _items.Count;

    internal HexStackFan(bool amber)
    {
        _ink = new Color(amber ? "ffbf5a" : "99eb82");
        Name = "HexStackFan";
        MouseFilter = MouseFilterEnum.Stop;
        MouseForcePassScrollEvents = false;
        Visible = false;
    }

    public override void _Ready() => SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);

    internal void Open(IReadOnlyList<HexStackChoice> items, Camera3D camera, bool tracked,
        Func<bool> valid, Action<int> choose)
    {
        if (items.Count < 2) throw new ArgumentException("At least two choices are required.", nameof(items));
        _observer = camera;
        _tracked = tracked;
        _items = items.Select((row, index) =>
        {
            var same = items.Where(other => other.Name == row.Name).ToArray();
            if (same.Length < 2) return row;
            var top = same.Max(other => other.Contact.Y);
            var bottom = same.Min(other => other.Contact.Y);
            var height = top - bottom < .16f ? "" : row.Contact.Y >= top - .10f ? "Upper" :
                row.Contact.Y <= bottom + .10f ? "Lower" : "Middle";
            float Across(HexStackChoice item) => camera.GlobalBasis.X.Dot(item.Contact);
            var level = same.Where(other => Math.Abs(other.Contact.Y - row.Contact.Y) < .16f).ToArray();
            var side = level.Length < 2 || level.Max(Across) - level.Min(Across) < .08f ? "" :
                Across(row) == level.Min(Across) ? "left" : Across(row) == level.Max(Across) ? "right" : "center";
            if (level.Length > 1 && side.Length == 0)
            {
                float Depth(HexStackChoice item) => camera.GlobalBasis.Z.Dot(item.Contact);
                if (level.Max(Depth) - level.Min(Depth) >= .05f)
                    side = Depth(row) == level.Min(Depth) ? "far" : Depth(row) == level.Max(Depth) ? "near" : "center";
            }
            var position = (height + " " + side).Trim();
            if (position.Length == 0) position = $"Object {index + 1} of {items.Count}";
            return row with { Detail = $"{row.Detail}   /   {position}" };
        }).ToArray();
        // Same-name, same-height objects can also occupy the very same
        // position. Retain one distinct button for each live reference.
        for (var i = 0; i < _items.Count; i++)
        {
            var entry = _items[i];
            if (_items.Count(row => row.Name == entry.Name && row.Detail == entry.Detail) > 1)
            {
                _items = _items.Select((row, j) => row.Name == entry.Name && row.Detail == entry.Detail
                    ? row with { Detail = $"{row.Detail}  #{j + 1}" } : row).ToArray();
            }
        }
        _choose = choose;
        _valid = valid;
        _first = 0;
        _elapsed = 0;
        _hot = -1;
        _released = !tracked;
        _anchor = tracked ? new Vector2(.5f, .43f) :
            camera.UnprojectPosition(items[0].Contact) / camera.GetViewport().GetVisibleRect().Size;
        Show();
        QueueRedraw();
        GD.Print($"OPENNV_HEX_STACK_OPEN count={_items.Count} tracked={tracked}");
    }

    internal void DismissStack()
    {
        if (!Visible) return;
        Hide();
        _items = [];
        _observer = null;
        _choose = null;
        _valid = null;
    }

    public override void _Process(double delta)
    {
        if (!Visible) return;
        if (_valid?.Invoke() != true || !IsInstanceValid(_observer) || !_observer!.Current)
        {
            DismissStack();
            return;
        }
        if (_elapsed < 1)
        {
            _elapsed = Math.Min(1, _elapsed + (float)delta * 6.5f);
            QueueRedraw();
        }
    }

    private Rect2 Bounds(int item)
    {
        float unit = Unit;
        var anchor = _anchor * Size;
        var sign = anchor.X < Size.X * .5f ? 1 : -1;
        float x = Math.Clamp(anchor.X + sign * 283 * unit, 172 * unit, Math.Max(172 * unit, Size.X - 172 * unit));
        var height = (Count * 64 + 46) * unit;
        float y = Math.Clamp(anchor.Y - height / 2, 9 * unit, Math.Max(9 * unit, Size.Y - height - 128 * unit));
        if (item < 0)
        {
            var start = new Vector2(x - 148 * unit, y + Count * 64 * unit);
            if (item == Dismiss)
                return new(start + Vector2.Right * 194 * unit, new Vector2(102, 37) * unit);
            return new(start + Vector2.Right * (item == Back ? 0 : 95) * unit, new Vector2(89, 37) * unit);
        }
        float offset = item - _first - (Count - 1) * .5f;
        var center = new Vector2(x - sign * offset * offset * 6 * unit, y + ((item - _first) * 64 + 30) * unit);
        var size = new Vector2(296, 57) * unit;
        return new(center - size / 2, size);
    }

    internal Vector2? ChoicePoint(int index) => Visible && index >= _first && index < _first + Count
        ? Bounds(index).GetCenter() : null;

    private IEnumerable<int> Buttons()
    {
        for (int i = _first; i < _first + Count; i++) yield return i;
        if (_first > 0) yield return Back;
        if (_first + Count < _items.Count) yield return More;
        yield return Dismiss;
    }

    private void Select(int item)
    {
        if (item is Back or More)
        {
            if (item == Back && _first > 0) _first -= PageSize;
            if (item == More && _first + Count < _items.Count) _first += PageSize;
            _hot = -1;
            QueueRedraw();
            return;
        }
        var choose = _choose;
        var selected = item >= _first && item < _first + Count && _valid?.Invoke() == true;
        DismissStack();
        if (!selected) return;
        GD.Print($"OPENNV_HEX_STACK_PICK index={item}");
        choose?.Invoke(item);
    }

    public override void _GuiInput(InputEvent input)
    {
        if (!Visible || input is not InputEventMouse mouse) return;
        AcceptEvent();
        int hit = Buttons().FirstOrDefault(button => Bounds(button).HasPoint(mouse.Position), -1);
        if (hit != _hot)
        {
            _hot = hit;
            QueueRedraw();
        }
        if (_elapsed > 0 && input is InputEventMouseMotion { ButtonMask: 0 } ||
            input is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: false }) _released = true;
        if (mouse is not InputEventMouseButton { Pressed: true } press) return;
        switch (press.ButtonIndex)
        {
            case MouseButton.Right:
                DismissStack();
                break;
            case MouseButton.Left when _released:
                Select(hit);
                break;
            case MouseButton.WheelUp:
                Select(Back);
                break;
            case MouseButton.WheelDown:
                Select(More);
                break;
        }
    }

    public override void _Input(InputEvent input)
    {
        if (!Visible || input is not InputEventKey key) return;
        var code = key.PhysicalKeycode == Key.None ? key.Keycode : key.PhysicalKeycode;
        int index = (int)code - '1';
        if (index >= 0 && index < Count || code is Key.Escape or Key.Pageup or Key.Pagedown)
        {
            GetViewport().SetInputAsHandled();
            if (key.Pressed && !key.Echo) Select(code switch
            {
                Key.Escape => Dismiss,
                Key.Pageup => Back,
                Key.Pagedown => More,
                _ => _first + index
            });
        }
        else if (key.Pressed) DismissStack();
    }

    private static readonly Color Housing = new("1a211e");
    private static readonly Color Shadow = new(0, 0, 0, .62f);
    private static readonly Color Cream = new("ffefce");
    private void LabelAt(Rect2 card, string line, float left, float baseline, float size, Color ink)
    {
        var font = GetThemeDefaultFont();
        var height = Math.Max(9, Mathf.RoundToInt(size * Unit));
        var text = line.Replace('\n', ' ').Replace('\r', ' ').Trim();
        var width = card.Size.X - (left + 10) * Unit;
        while (text.Length > 1 && font.GetStringSize(text, fontSize: height).X > width)
        {
            var part = text.TrimEnd('…');
            if (part.Length < 2) break;
            text = part[..^1] + "…";
        }
        DrawString(font, (card.Position + new Vector2(left, baseline) * Unit).Round(), text,
            HorizontalAlignment.Left, width, height, ink);
    }

    public override void _Draw()
    {
        if (!Visible || _items.Count == 0 || _observer is null) return;
        var u = Unit;
        var t = 1 - MathF.Pow(1 - _elapsed, 3);
        var anchor = _anchor * Size;
        foreach (var item in Buttons())
        {
            if (item < 0) continue;
            var contact = _tracked ? anchor : _observer.UnprojectPosition(_items[item].Contact) /
                _observer.GetViewport().GetVisibleRect().Size * Size;
            var color = item == _hot ? Cream : _ink with { A = .54f };
            var point = contact.Lerp(Bounds(item).GetCenter(), t);
            DrawLine(contact, point, Shadow, 4 * u, true);
            DrawLine(contact, point, color, 1.7f * u, true);
            DrawCircle(contact, item == _hot ? 6 * u : 3 * u, color, true, -1, true);
        }
        foreach (int item in Buttons())
        {
            var card = Bounds(item);
            card.Position = anchor.Lerp(card.GetCenter(), t) - card.Size / 2;
            var hot = item == _hot;
            DrawRect(new Rect2(card.Position + Vector2.Down * 4 * u, card.Size), Shadow);
            DrawRect(card, hot ? new Color("42483b") : Housing);
            DrawRect(card.Grow(-2 * u), hot ? Cream : _ink.Darkened(.46f), false, 1.4f * u);
            if (item < 0)
            {
                LabelAt(card, item == Back ? "< Prev" : item == More ? "More >" : "Close", 16, 25, 17, hot ? Cream : _ink);
                continue;
            }
            var entry = _items[item];
            DrawRect(new Rect2(card.Position + new Vector2(10, 12) * u, new Vector2(31, 32) * u), hot ? Cream : _ink);
            LabelAt(card, $"{item - _first + 1}", 20, 35, 19, Housing);
            LabelAt(card, entry.Name, 49, 25, 19, Cream);
            LabelAt(card, entry.Detail, 49, 46, 15, _ink);
        }
    }
}
