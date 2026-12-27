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
    private bool _running, _previousPause, _ownPause;
    private readonly List<(string Name, string Line)> _transcript = [];
    private string[]? _beforeReview;
    private int _beforePage;
    private const int Width = 476, WindowHeight = 115;
    private Color _green = new("86f498"), _cream = new("fbeabc"), _dim = new("96b6a0");
    internal int AnswerCount => _answers.Length;
    /// <summary>The answers that were given before, by their place in the list.</summary>
    internal IReadOnlySet<int> Used { get; set; } = new HashSet<int>();
    internal Action<double>? Animate { get; set; }

    // The set of the originals with the hole for its screen, as it lies in their picture of the whole window.
    private static readonly Rect2I Cabinet = new(80, 0, Width, 227), Glass = new(127, 12, 388, 202);
    private Texture2D? _set;
    private SubViewport? _portrait;
    private static readonly Rect2 ViewButton = new(218, 2, 145, 20);
    private ClassicTalkingHead? Views => _portrait is ClassicTalkingHead { Switchable: true } head ? head : null;
    private void NextView()
    {
        Views?.NextPortrait();
        QueueRedraw();
    }

    /// <summary>Puts a picture behind the glass of the set above the words.</summary>
    internal void Show(SubViewport portrait, Texture2D set)
    {
        (_portrait, _set) = (portrait, set);
        AddChild(portrait);
        Resize();
    }

    private const int LongestQuestion = 24;
    private string _question = "";
    private Action<string>? _ask;
    /// <summary>Takes a question in the player's own words. While somebody waits for one, letters are written and are not commands.</summary>
    internal Action<string>? Ask
    {
        get => _ask;
        set
        {
            _ask = value;
            _question = "";
            QueueRedraw();
        }
    }

    public override void _Process(double delta)
    {
        if (!_running) return;
        Animate?.Invoke(delta);
        if (Views is { Style: ClassicPortraitStyle.Original }) QueueRedraw();
    }

    internal void Configure(ClassicArtCache art) =>
        Configure(art.Frame("art/intrface/di_talk.frm").Texture, new(art.Read("font1.aaf"), art.Read("color.pal"), 32767), true);

    internal void Configure(Texture2D panel, ClassicOwnedFont font, bool pause, Color? ink = null)
    {
        _ownPause = pause;
        if (ink.HasValue) _green = ink.Value;
        Name = pause ? "ClassicConversation" : "HexDialogue";
        ProcessMode = ProcessModeEnum.Always;
        TextureFilter = TextureFilterEnum.Nearest;
        MouseFilter = MouseFilterEnum.Stop;
        _plate = panel;
        if (_plate.GetWidth() != 640 || _plate.GetHeight() != 190)
            throw new InvalidDataException("Unknown classic dialogue panel extent.");
        _font = font;
        _previousPause = GetTree().Paused;
        GetViewport().SizeChanged += Resize;
        _running = true;
        if (_ownPause) GetTree().Paused = true;
    }

    internal void Display(string speaker, string line, IReadOnlyList<string> options, string note,
        Action<int> select, Action? replay)
    {
        _speaker = speaker;
        _note = note;
        _beforeReview = null;
        Remember(speaker, line);
        _words = _font.Wrap(line, Width - 54).Select(row => row.Text).ToArray();
        _answers = options.Select(option => _font.Wrap(option, 348).Select(row => row.Text).ToArray()).ToArray();
        _select = select;
        _replay = replay;
        _first = _highlight = _offset = 0;
        Resize();
        QueueRedraw();
    }

    internal void Remember(string name, string line)
    {
        if (line.Length > 0 && (_transcript.Count == 0 || _transcript[^1] != (name, line))) _transcript.Add((name, line));
    }

    private void Review()
    {
        if (_beforeReview is not null)
        {
            _words = _beforeReview;
            _offset = _beforePage;
            _beforeReview = null;
        }
        else
        {
            _beforeReview = _words;
            _beforePage = _offset;
            _words = _transcript.SelectMany(turn => _font.Wrap(turn.Name + "   " + turn.Line, Width - 54))
                .Select(row => row.Text).ToArray();
            _offset = Math.Max(0, (_words.Length - 1) / 8 * 8);
        }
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
        var viewport = ClassicCanvas.Bounds(this).Size;
        Size = new(Width, 220 + Math.Clamp(_words.Length, 1, 8) * _font.LineHeight);
        var scale = Math.Min(viewport.X / 640f, viewport.Y / 576f);
        Scale = new(scale, scale);
        if (_portrait is not null) _portrait.Size = (Vector2I)((Vector2)Glass.Size * scale).Ceil();
        Position = new Vector2((viewport.X - Size.X * scale) / 2, viewport.Y - Size.Y * scale).Round();
    }

    private void Text(string value, int x, int y, int width, Color tint, HorizontalAlignment align = HorizontalAlignment.Left)
        => _font.Draw(this, value, new Rect2(x, y, width, _font.LineHeight), align, maximumLines: 1, tint: tint);

    public override void _Draw()
    {
        if (!_running) return;
        var y = (int)Size.Y - 190;
        if (_portrait is not null && _set is not null)
        {
            var above = new Vector2I(Cabinet.Position.X, Cabinet.Size.Y);
            var glass = new Rect2(Glass.Position - above, Glass.Size);
            if (_portrait is ClassicTalkingHead { Style: ClassicPortraitStyle.Original } original)
                original.DrawOriginal(this, glass);
            else
            {
                if (_portrait is ClassicTalkingHead { Backdrop: { } backdrop }) DrawTextureRect(backdrop, glass, false);
                DrawTextureRect(_portrait.GetTexture(), glass, false);
            }
            DrawTextureRectRegion(_set, new Rect2(0, -Cabinet.Size.Y, Cabinet.Size), Cabinet);
        }
        DrawRect(new Rect2(10, 0, Width - 20, y + 9), new Color("0d1514f4"));
        DrawRect(new Rect2(10, 0, Width - 20, y + 9), new Color("847557"), false);
        Text(_beforeReview is null ? _speaker : "Conversation   [Tab]   Back", 25, 7, Views is null ? 236 : 191, _cream);
        if (_ask is not null && _beforeReview is null) Text("Ask about: " + _question + "_", 260, 7, Width - 285, _cream, HorizontalAlignment.Right);
        else if (_beforeReview is null && Views is { } available)
        {
            Text("[F6] " + available.Label, 218, 7, 145, _green, HorizontalAlignment.Center);
            Text(_words.Length > 8 ? $"Page {_offset / 8 + 1} / {(_words.Length + 7) / 8}" : "[Tab] Review",
                364, 7, Width - 387, _dim, HorizontalAlignment.Right);
        }
        else Text(_words.Length > 8 ? $"Page {_offset / 8 + 1} / {(_words.Length + 7) / 8}" : _note + "   [Tab] Review",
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
            var color = selected ? _cream : Used.Contains(index) ? _dim : _green;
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
        if (_beforeReview is not null && input is InputEventMouseButton { Pressed: true } review)
        {
            if (review.ButtonIndex == MouseButton.Left) Review();
            else if (review.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown)
                Page(review.ButtonIndex == MouseButton.WheelUp ? -1 : 1);
            AcceptEvent();
            return;
        }
        if (input is InputEventMouseMotion move)
        {
            foreach (var hit in _hits)
                if (hit.Bounds.HasPoint(move.Position) && _highlight != hit.Index)
                {
                    _highlight = hit.Index;
                    QueueRedraw();
                }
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
            if (header)
            {
                if (Views is not null && _ask is null && ViewButton.HasPoint(button.Position))
                {
                    NextView();
                    return;
                }
                if (_words.Length > 8) Page(_offset + 8 < _words.Length ? 1 : -_words.Length); else _replay?.Invoke();
                return;
            }
            foreach (var hit in _hits)
                if (hit.Bounds.HasPoint(button.Position))
                {
                    _select?.Invoke(hit.Index);
                    return;
                }
        }
    }

    public override void _Input(InputEvent input)
    {
        if (!_running || input is not InputEventKey { Pressed: true, Echo: false } key) return;
        var code = key.Keycode == Key.None ? key.PhysicalKeycode : key.Keycode;
        GetViewport().SetInputAsHandled();
        if (code == Key.Tab)
        {
            Review();
            return;
        }
        if (_beforeReview is not null)
        {
            if (code is Key.Up or Key.Pageup) Page(-1);
            else if (code is Key.Down or Key.Pagedown) Page(1);
            else if (code is Key.Escape or Key.Enter) Review();
            return;
        }
        if (_ask is not null && Write(key, code)) return;
        switch (code)
        {
            case Key.Up:
                Move(-1);
                break;
            case Key.Down:
                Move(1);
                break;
            case Key.Pageup:
                Page(-1);
                break;
            case Key.Pagedown:
                Page(1);
                break;
            case Key.F6 when Views is not null:
                NextView();
                break;
            case Key.R:
                _replay?.Invoke();
                break;
            case Key.Enter or Key.KpEnter or Key.Space:
                _select?.Invoke(_highlight);
                break;
            case >= Key.Key1 and <= Key.Key9:
                var index = (int)code - (int)Key.Key1;
                if (index < _answers.Length) _select?.Invoke(index);
                break;
        }
    }

    /// <summary>One key of a question. False when the key is none, and does what it does elsewhere: a number picks an answer until something is written.</summary>
    private bool Write(InputEventKey key, Key code)
    {
        var writing = _question.Length > 0;
        if (code is Key.Enter or Key.KpEnter && writing)
        {
            var question = _question;
            _question = "";
            _ask!(question);
        }
        else if (code == Key.Backspace) _question = writing ? _question[..^1] : "";
        else if (code == Key.Escape && writing) _question = "";
        else if (code == Key.Escape) _select?.Invoke(_answers.Length - 1);
        else if (key.Unicode is > ' ' and < 127 or > 160 and < 256 && (writing || !char.IsAsciiDigit((char)key.Unicode)) || key.Unicode == ' ' && writing)
        {
            if (_question.Length < LongestQuestion) _question += (char)key.Unicode;
        }
        else return false;
        QueueRedraw();
        return true;
    }

    internal void Finish()
    {
        if (!_running) return;
        _running = false;
        if (_ownPause) GetTree().Paused = _previousPause;
        QueueFree();
    }

    public override void _ExitTree()
    {
        GetViewport().SizeChanged -= Resize;
        if (_running && _ownPause) GetTree().Paused = _previousPause;
    }
}
