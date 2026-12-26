using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One line of a list: what it says, what stands at its right edge, and whether it can be chosen.</summary>
internal sealed record ClassicChoice(string Label, string Detail = "", bool Enabled = true);

/// <summary>A list the player picks from while the world waits. Skills, items, perks, rest and the Pip-Boy all use it.</summary>
internal sealed partial class ClassicChoiceScreen : Control
{
    private const int Width = 420, Margin = 14, Rows = 14;
    private ClassicOwnedFont _font = null!;
    private Func<(string Title, string Note, ClassicChoice[] Choices)> _read = null!;
    private Func<int, bool> _choose = null!;
    private string _title = "", _note = "";
    private ClassicChoice[] _choices = [];
    private int _at, _top;
    private bool _paused;
    private Input.MouseModeEnum _mouse;
    private static readonly Color Green = new("86f498"), Cream = new("fbeabc"), Dim = new("6f8a77");

    /// <summary>Choosing a line returns whether the list stays open. The list is read again after every choice.</summary>
    internal static ClassicChoiceScreen Open(Node owner, ClassicArtCache art, Func<(string, string, ClassicChoice[])> read, Func<int, bool> choose)
    {
        var layer = new CanvasLayer { Name = "ClassicChoiceLayer", Layer = 8, ProcessMode = ProcessModeEnum.Always };
        owner.AddChild(layer);
        var screen = new ClassicChoiceScreen
        {
            Name = "ClassicChoice",
            ProcessMode = ProcessModeEnum.Always,
            TextureFilter = TextureFilterEnum.Nearest,
            MouseFilter = MouseFilterEnum.Stop,
            _font = new(art.Read("font1.aaf"), art.Read("color.pal"), 32767),
            _read = read,
            _choose = choose,
        };
        layer.AddChild(screen);
        screen.TreeExiting += layer.QueueFree;
        screen._paused = screen.GetTree().Paused;
        screen._mouse = Input.MouseMode;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        screen.GetTree().Paused = true;
        screen.GetViewport().SizeChanged += screen.Fit;
        screen.Reload();
        return screen;
    }

    private void Reload()
    {
        (_title, _note, _choices) = _read();
        _at = Math.Clamp(_at, 0, Math.Max(0, _choices.Length - 1));
        Fit();
    }

    private int Head => 12 + _font.LineHeight + 6 + _font.Wrap(_note, Width - 2 * Margin).Count * _font.LineHeight + 6;
    private int Step => _font.LineHeight + 6;
    private Rect2 Line(int index) => new(Margin, Head + (index - _top) * Step, Width - 2 * Margin, Step - 1);
    private Rect2 Leave => new(Width - Margin - 66, 8, 66, Step);

    private void Fit()
    {
        Size = new(Width, Head + Math.Clamp(_choices.Length, 1, Rows) * Step + Margin);
        var canvas = ClassicCanvas.Bounds(this);
        var scale = Math.Max(1, Math.Min(canvas.Size.X / 640, canvas.Size.Y / 480));
        Scale = new(scale, scale);
        Position = (canvas.GetCenter() - Size * scale / 2).Round();
        _top = Math.Clamp(_top, Math.Max(0, _at - Rows + 1), _at);
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (_font is null) return;
        DrawRect(new Rect2(Vector2.Zero, Size), new Color("0d1514f4"));
        DrawRect(new Rect2(Vector2.Zero, Size), new Color("847557"), false);
        _font.Draw(this, _title, new Rect2(Margin, 10, Width - 2 * Margin - 70, _font.LineHeight), maximumLines: 1, tint: Cream);
        DrawRect(Leave, new Color("1c2b20"));
        _font.Draw(this, "Close", Leave, HorizontalAlignment.Center, VerticalAlignment.Center, 1, tint: Green);
        _font.Draw(this, _note, new Rect2(Margin, 16 + _font.LineHeight, Width - 2 * Margin, Head), tint: Dim);
        for (var index = _top; index < Math.Min(_choices.Length, _top + Rows); index++)
        {
            var row = Line(index);
            var choice = _choices[index];
            if (index == _at) DrawRect(row, new Color("384a39"));
            var tint = !choice.Enabled ? Dim : index == _at ? Cream : Green;
            _font.Draw(this, choice.Label, new Rect2(row.Position + new Vector2(6, 2), new(row.Size.X - 100, _font.LineHeight)), maximumLines: 1, tint: tint);
            _font.Draw(this, choice.Detail, new Rect2(row.End.X - 94, row.Position.Y + 2, 88, _font.LineHeight), HorizontalAlignment.Right, maximumLines: 1, tint: tint);
        }
        if (_choices.Length > Rows) _font.Draw(this, $"{_at + 1} / {_choices.Length}", new Rect2(Margin, Size.Y - _font.LineHeight - 2, Width - 2 * Margin, _font.LineHeight), HorizontalAlignment.Right, maximumLines: 1, tint: Dim);
    }

    private void Choose()
    {
        if (_choices.Length == 0 || !_choices[_at].Enabled) return;
        if (_choose(_at)) Reload(); else Close();
    }

    internal void Close()
    {
        if (IsQueuedForDeletion()) return;
        GetTree().Paused = _paused;
        Input.MouseMode = _mouse;
        QueueFree();
    }

    public override void _Input(InputEvent input)
    {
        if (_font is null || IsQueuedForDeletion()) return;
        if (input is InputEventKey { Pressed: true } key)
        {
            GetViewport().SetInputAsHandled();
            switch (key.PhysicalKeycode)
            {
                case Key.Up:
                    _at--;
                    break;
                case Key.Down:
                    _at++;
                    break;
                case Key.Pageup:
                    _at -= Rows;
                    break;
                case Key.Pagedown:
                    _at += Rows;
                    break;
                case Key.Enter or Key.KpEnter or Key.Space:
                    Choose();
                    return;
                case Key.Escape:
                    Close();
                    return;
                case >= Key.Key1 and <= Key.Key9 and var digit when digit - Key.Key1 < _choices.Length:
                    _at = (int)(digit - Key.Key1);
                    Choose();
                    return;
            }
            _at = Math.Clamp(_at, 0, Math.Max(0, _choices.Length - 1));
            Fit();
            return;
        }
        if (input is not InputEventMouse mouse) return;
        GetViewport().SetInputAsHandled();
        var point = GetGlobalTransformWithCanvas().AffineInverse() * mouse.Position;
        var under = Enumerable.Range(_top, Math.Min(Rows, _choices.Length - _top)).Cast<int?>().FirstOrDefault(index => Line(index!.Value).HasPoint(point));
        if (input is InputEventMouseMotion && under is { } over && over != _at)
        {
            _at = over;
            QueueRedraw();
        }
        if (input is not InputEventMouseButton { Pressed: true } click) return;
        if (click.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown)
        {
            _at = Math.Clamp(_at + (click.ButtonIndex == MouseButton.WheelUp ? -1 : 1), 0, Math.Max(0, _choices.Length - 1));
            Fit();
        }
        else if (click.ButtonIndex == MouseButton.Left && Leave.HasPoint(point)) Close();
        else if (click.ButtonIndex == MouseButton.Left && under is { } chosen)
        {
            _at = chosen;
            Choose();
        }
    }

    public override void _ExitTree()
    {
        if (_font is not null) GetViewport().SizeChanged -= Fit;
    }
}
