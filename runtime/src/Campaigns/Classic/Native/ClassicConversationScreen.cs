using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Accessible projection of the current INT turn. Selection carries a source index, never a procedure address.</summary>
internal sealed partial class ClassicConversationScreen : Control
{
    private ClassicOwnedFont _font = null!;
    private Texture2D _plate = null!;
    private Action<int>? _select;
    private Action? _replay;
    private string _speaker = "", _note = "";
    private string[] _words = [];
    private string[][] _answers = [];
    private int _highlight, _first, _offset;
    private readonly List<(int Index, Rect2 Bounds)> _hits = [];
    private bool _running, _previousPause;
    private const int Width = 476, WindowHeight = 115;
    private readonly Color _green = new("86f498"), _cream = new("fbeabc"), _dim = new("96b6a0");
    internal int AnswerCount => _answers.Length;
    internal Action<double>? Animate { get; set; }
    public override void _Process(double delta)
    {
        if (_running) Animate?.Invoke(delta);
    }

    internal void Configure(ClassicArtCache art)
    {
        Name = "ClassicConversation";
        ProcessMode = ProcessModeEnum.Always;
        TextureFilter = TextureFilterEnum.Nearest;
        MouseFilter = MouseFilterEnum.Stop;
        _plate = art.Frame("art/intrface/di_talk.frm").Texture;
        if (_plate.GetWidth() != 640 || _plate.GetHeight() != 190)
            throw new InvalidDataException("Unknown classic dialogue panel extent.");
        _font = new(art.Read("font1.aaf"), art.Read("color.pal"), 32767);
        _previousPause = GetTree().Paused;
        GetViewport().SizeChanged += Resize;
        _running = true;
        GetTree().Paused = true;
    }

    internal void Display(string speaker, string line, IReadOnlyList<string> options, string note,
        Action<int> select, Action? replay)
    {
        _speaker = speaker;
        _note = note;
        _words = _font.Wrap(line, Width - 54).Select(row => row.Text).ToArray();
        _answers = options.Select(option => _font.Wrap(option, 348).Select(row => row.Text).ToArray()).ToArray();
        _select = select;
        _replay = replay;
        _first = _highlight = _offset = 0;
        Resize();
        QueueRedraw();
    }

    internal void Report(string message)
    {
        _note = message;
        _words = _font.Wrap(message, Width - 54).Select(row => row.Text).ToArray();
        _offset = 0;
        Resize();
        QueueRedraw();
    }

    private void Resize()
    {
        var viewport = GetViewport().GetVisibleRect().Size;
        Size = new(Width, 220 + Math.Clamp(_words.Length, 1, 8) * _font.LineHeight);
        var scale = Math.Min(viewport.X / 640f, viewport.Y / 576f);
        Scale = new(scale, scale);
        Position = new Vector2((viewport.X - Size.X * scale) / 2, viewport.Y - Size.Y * scale).Round();
    }

    private void Text(string value, int x, int y, int width, Color tint, HorizontalAlignment align = HorizontalAlignment.Left)
        => _font.Draw(this, value, new Rect2(x, y, width, _font.LineHeight), align, maximumLines: 1, tint: tint);

    public override void _Draw()
    {
        if (!_running) return;
        var y = (int)Size.Y - 190;
        DrawRect(new Rect2(10, 0, Width - 20, y + 9), new Color("0d1514f4"));
        DrawRect(new Rect2(10, 0, Width - 20, y + 9), new Color("847557"), false);
        Text(_speaker, 25, 7, 236, _cream);
        Text(_words.Length > 8 ? $"Page {_offset / 8 + 1} / {(_words.Length + 7) / 8}" : _note,
            260, 7, Width - 285, _dim, HorizontalAlignment.Right);
        for (var n = 0; n < 8 && n + _offset < _words.Length; n++)
            Text(_words[n + _offset], 27, 23 + n * _font.LineHeight, Width - 54, Colors.White);
        // Only the centre section is live. Barter and review buttons require their own gameplay owners.
        DrawTextureRectRegion(_plate, new Rect2(0, y, Width, 190), new Rect2(80, 0, Width, 190));
        _hits.Clear();
        var top = y + 45;
        var at = top;
        for (var index = _first; index < _answers.Length; index++)
        {
            var answer = _answers[index];
            var height = Math.Max(1, answer.Length) * _font.LineHeight + 8;
            if (at + height > top + WindowHeight && index > _first) break;
            var hit = new Rect2(43, at, 385, Math.Min(height - 1, WindowHeight));
            _hits.Add((index, hit));
            var selected = index == _highlight;
            if (selected) DrawRect(hit, new Color("384a39"));
            var color = selected ? _cream : _green;
            Text((index + 1).ToString(), 51, at + 4, 23, color);
            for (var i = 0; i < answer.Length && at + (i + 1) * _font.LineHeight <= top + WindowHeight; i++)
                Text(answer[i], 74, at + 4 + i * _font.LineHeight, 348, color);
            at += height;
        }
        if (_hits.Count < _answers.Length) Text($"{_highlight + 1} / {_answers.Length}", 326, top + 110, 90, _dim, HorizontalAlignment.Right);
    }

    private void Move(int step)
    {
        if (_answers.Length == 0) return;
        _highlight = (_highlight + step + _answers.Length) % _answers.Length;
        if (!_hits.Any(h => h.Index == _highlight)) _first = _highlight;
        QueueRedraw();
    }

    private void Page(int step)
    {
        _offset = Math.Clamp(_offset + step * 8, 0, (Math.Max(0, _words.Length - 1) / 8) * 8);
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent input)
    {
        if (!_running) return;
        if (input is InputEventMouseMotion move)
        {
            foreach (var hit in _hits)
                if (hit.Bounds.HasPoint(move.Position) && _highlight != hit.Index)
                { _highlight = hit.Index; QueueRedraw(); }
        }
        if (input is not InputEventMouseButton { Pressed: true } button) return;
        AcceptEvent();
        var header = button.Position.Y < Size.Y - 190;
        if (button.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown)
        {
            var step = button.ButtonIndex == MouseButton.WheelUp ? -1 : 1;
            if (header) Page(step); else Move(step);
        }
        else if (button.ButtonIndex == MouseButton.Left)
        {
            if (header) { if (_words.Length > 8) Page(_offset + 8 < _words.Length ? 1 : -_words.Length); else _replay?.Invoke(); return; }
            foreach (var hit in _hits)
                if (hit.Bounds.HasPoint(button.Position)) { _select?.Invoke(hit.Index); return; }
        }
    }

    public override void _Input(InputEvent input)
    {
        if (!_running || input is not InputEventKey { Pressed: true, Echo: false } key) return;
        var code = key.Keycode == Key.None ? key.PhysicalKeycode : key.Keycode;
        GetViewport().SetInputAsHandled();
        switch (code)
        {
            case Key.Up: Move(-1); break;
            case Key.Down: Move(1); break;
            case Key.Pageup: Page(-1); break;
            case Key.Pagedown: Page(1); break;
            case Key.R: _replay?.Invoke(); break;
            case Key.Enter or Key.KpEnter or Key.Space: _select?.Invoke(_highlight); break;
            case >= Key.Key1 and <= Key.Key9:
                var index = (int)code - (int)Key.Key1;
                if (index < _answers.Length) _select?.Invoke(index);
                break;
        }
    }

    internal void Finish()
    {
        if (!_running) return;
        _running = false;
        GetTree().Paused = _previousPause;
        QueueFree();
    }

    public override void _ExitTree()
    {
        GetViewport().SizeChanged -= Resize;
        if (_running) GetTree().Paused = _previousPause;
    }
}
