using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.Ui;

// A live controller for the tactical projection of the current game. The
// equipment, objective and available actions are always read from play.
internal sealed partial class NativeTacticalConsole : Control
{
    internal const int PanelWidth = 1280;
    private const int PanelHeight = 164;
    private readonly RuntimeNativePlayer _player;
    private readonly FalloutPluginStack _records;
    private readonly Func<bool> _show;
    private readonly Func<GameplayVitals> _vitals;
    private readonly Func<NativeHudTarget?> _target;
    private readonly Func<FalloutFormKey?> _cell;
    private readonly Func<FalloutQuestState> _quests;
    private readonly FontFile _font;
    private readonly Texture2D _base;
    private readonly Color _ink, _cream;
    private readonly bool _amber;
    private TacticalAction? _hover, _pressed;
    private long _journalRevision = -1;
    private FalloutQuestState? _journal;
    private string _objective = "";
    private readonly Dictionary<FalloutFormKey, string> _names = [];
    private double _readIn;
    private Frame? _frame;
    internal string? Error { get; private set; }
    private sealed record Frame(int Health, int MaxHealth, int Points, int MaxPoints, NativeHudTarget? Target,
        NativeHudCondition? Weapon, NativeHudAmmo? Ammo, string Location, string Objective, string Status,
        string? Notice, bool Inspect, bool Targeting, bool Grid, bool Toddler);
    internal object Snapshot => new
    {
        Visible, theme = _amber ? "mojave" : "capital", _frame?.Health, _frame?.Points,
        inventory = _frame?.Inspect, target = _frame?.Target?.Name, _frame?.Status, _frame?.Objective, Error
    };

    private static readonly (TacticalAction Id, Rect2 Bounds)[] Zones =
    [
        (TacticalAction.Data, new Rect2(55, 32, 319, 105)),
        (TacticalAction.Inventory, new Rect2(406, 29, 110, 48)),
        (TacticalAction.Stats, new Rect2(406, 91, 110, 48)),
        (TacticalAction.Use, new Rect2(552, 23, 242, 118)),
        (TacticalAction.Vats, new Rect2(1015, 29, 163, 48)),
        (TacticalAction.Eye, new Rect2(1015, 91, 163, 48)),
        (TacticalAction.Center, new Rect2(1203, 25, 52, 52)),
        (TacticalAction.Grid, new Rect2(1203, 92, 52, 52))
    ];

    internal NativeTacticalConsole(RuntimeNativePlayer player, FalloutPluginStack records, Func<bool> show,
        Func<GameplayVitals> vitals, Func<NativeHudTarget?> target, Func<FalloutFormKey?> cell, Func<FalloutQuestState> quests)
    {
        _player = player; _records = records; _show = show; _vitals = vitals; _target = target; _cell = cell; _quests = quests;
        Name = "TacticalConsole";
        Visible = false;
        MouseFilter = MouseFilterEnum.Stop;
        MouseForcePassScrollEvents = false;
        TextureFilter = TextureFilterEnum.LinearWithMipmaps;
        ProcessMode = ProcessModeEnum.Always;
        _amber = RuntimeLiveContentSource.Current!.Game == RuntimeLiveContentSource.FalloutNewVegasGame;
        _ink = new Color(_amber ? "ffc358" : "72ff96");
        _cream = new Color(_amber ? "fff0c5" : "d9ffe2");
        _base = GD.Load<Texture2D>($"res://assets/interface/{(_amber ? "mojave" : "capital")}.png");
        _font = NativeBitmapFontAsset.Read(FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!), 3).CreateFontFile();
        MouseExited += () => { _hover = null; QueueRedraw(); };
    }

    private NativeViewportLayout? _layout;
    public override void _EnterTree() => _layout = new(this, ResizePanel);
    public override void _ExitTree() => _layout?.Dispose();
    public override void _Ready() => ResizePanel();
    private void ResizePanel()
    {
        var screen = GetViewportRect().Size;
        float ratio = Math.Min(screen.X / PanelWidth, screen.Y / 855);
        Size = new(PanelWidth, PanelHeight);
        Scale = Vector2.One * ratio;
        Position = new Vector2((screen.X - Size.X * ratio) * .5f, screen.Y - Size.Y * ratio).Round();
    }

    private string Title(FalloutFormKey? form)
    {
        if (form is not { } key) return "";
        if (_names.TryGetValue(key, out var title)) return title;
        var field = _records.GetEffective(key).ReadSubrecords().SingleOrDefault(row => row.Signature == "FULL");
        title = field.Data.IsEmpty ? "" : FalloutDialogueTopic.Text(field.Data.Span);
        _names[key] = title;
        return title;
    }

    private Frame Read()
    {
        var vitals = _vitals();
        var journal = _quests();
        if (!ReferenceEquals(journal, _journal) || _journalRevision != journal.ProgressRevision)
        {
            _journal = journal;
            _journalRevision = journal.ProgressRevision;
            _objective = journal.ActiveObjectiveText() ?? "";
        }
        var location = Title(_cell());
        if (location.Length == 0) location = Title(journal.ActiveQuest);
        var player = _player;
        return new(vitals.HitPoints, vitals.MaximumHitPoints, vitals.ActionPoints, vitals.MaximumActionPoints,
            player.SourceControls.RolloverText && player.HexCanActivate ? _target() : null,
            player.WeaponConditionHud, player.AmmunitionHud, location, _objective,
            player.HexBoard?.Status ?? "Surveying floor", player.WeaponActionNotice, player.HexCanInspect,
            player.HexCanTarget, player.HexGridVisible, player.ToddlerView);
    }

    public override void _Process(double delta)
    {
        if (Error is not null) return;
        try
        {
            var show = _show() && _player.HexViewActive;
            if (show != Visible)
            {
                Visible = show;
                _hover = _pressed = null;
                _readIn = 0;
                QueueRedraw();
            }
            if (!show || (_readIn -= delta) > 0) return;
            _readIn = .065;
            var next = Read();
            if (_frame == next) return;
            _frame = next;
            QueueRedraw();
        }
        catch (Exception error)
        {
            Visible = false;
            Error = error.Message;
            GD.PushError($"OPENNV_TACTICAL_CONSOLE_FAIL {error}");
        }
    }

    private bool Enabled(TacticalAction id) => id switch
    {
        TacticalAction.Inventory or TacticalAction.Stats or TacticalAction.Data => _frame?.Inspect == true,
        TacticalAction.Vats => _frame?.Targeting == true,
        TacticalAction.Use => _frame?.Target is not null,
        _ => true
    };

    public override void _GuiInput(InputEvent input)
    {
        if (input is not InputEventMouse mouse || !Visible) return;
        TacticalAction? id = null;
        foreach (var zone in Zones)
            if (zone.Bounds.HasPoint(mouse.Position)) { id = zone.Id; break; }
        if (id != _hover) { _hover = id; QueueRedraw(); }
        MouseDefaultCursorShape = id is { } hit && Enabled(hit) ? CursorShape.PointingHand : CursorShape.Arrow;
        if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left } button)
        {
            var request = !button.Pressed && id == _pressed ? id : null;
            _pressed = button.Pressed ? id : null;
            QueueRedraw();
            if (request is { } command && Enabled(command))
            {
                GD.Print($"OPENNV_TACTICAL_INPUT control={command}");
                _player.TacticalCommand(command);
                _readIn = 0;
            }
        }
        AcceptEvent();
    }

    private float LengthOf(string text, float h) =>
        _font.GetStringSize(text, HorizontalAlignment.Left, -1, _font.FixedSize).X * h / _font.GetHeight(_font.FixedSize);
    private void Print(string text, float x, float y, float w, float h, Color ink, bool center = false)
    {
        if (string.IsNullOrEmpty(text)) return;
        var size = _font.FixedSize;
        float scale = h / _font.GetHeight(size);
        if (LengthOf(text, h) > w)
        {
            int lo = 0, hi = text.Length;
            while (lo + 1 < hi)
            {
                int i = (lo + hi) / 2;
                if (LengthOf(text[..i] + "...", h) < w) lo = i;
                else hi = i;
            }
            text = text[..lo] + "...";
        }
        if (center) x += (w - LengthOf(text, h)) * .5f;
        DrawSetTransform(new Vector2(x, y - .5f * h + _font.GetAscent(size) * scale).Round(), 0, Vector2.One * scale);
        DrawString(_font, Vector2.Down * (1.6f / scale), text, HorizontalAlignment.Left, -1, size, new Color(0, 0, 0, .86f));
        DrawString(_font, Vector2.Zero, text, HorizontalAlignment.Left, -1, size, ink);
        DrawSetTransform(Vector2.Zero);
    }

    private void Journal(Frame frame)
    {
        string title = frame.Location.ToUpperInvariant();
        Print(title, 66, 47, 294, 24, _cream);
        DrawLine(new(66, 61), new(362, 61), new Color(_ink, .38f), 1);
        var objective = string.IsNullOrWhiteSpace(frame.Objective) ? "Select a hex to walk" :
            frame.Objective.Replace('\n', ' ').Replace('\r', ' ');
        int split = objective.Length;
        while (split > 0 && LengthOf(objective[..split], 22) > 296)
        {
            int space = objective.LastIndexOf(' ', split - 1);
            if (space <= 0) break;
            split = space;
        }
        Print(objective[..split], 66, 76, 296, 22, _ink);
        Print(split == objective.Length ? "" : objective[split..].TrimStart(), 66, 97, 296, 22, _ink);
        var hint = _hover switch
        {
            TacticalAction.Stats or TacticalAction.Data or TacticalAction.Inventory when !frame.Inspect => "Pip-Boy unavailable",
            TacticalAction.Inventory => "Pip-Boy  /  Items",
            TacticalAction.Stats => "Pip-Boy  /  Statistics",
            TacticalAction.Data => "Pip-Boy  /  Data",
            TacticalAction.Use => frame.Target?.Action ?? "Face an object to interact",
            TacticalAction.Vats => frame.Targeting ? "Select a combat target" : "Targeting unavailable",
            TacticalAction.Grid => "G  /  Toggle grid",
            TacticalAction.Center => "Home  /  Center on player",
            TacticalAction.Eye => "F6  /  Return to ground view",
            _ => "Wheel  Zoom     Middle  Pan"
        };
        Print(hint, 66, 121, 296, 20, new Color(_ink, .8f));
    }

    private void Meter(string key, int value, int maximum, int y)
    {
        var c = key == "HP" && (long)value * 4 < maximum ? new Color("ff7950") : _ink;
        Print(key, 843, y, 44, 23, c);
        Print($"{value} / {maximum}", 882, y, 99, 25, _cream, true);
        float charge = Math.Clamp((float)value / Math.Max(1, maximum), 0, 1);
        for (int i = 0; i < 16; i++)
        {
            float x = 843 + i * 8.6f;
            DrawRect(new(x, y + 15, 7, 4), new Color(c, .12f));
            float span = Math.Clamp(charge * 16 - i, 0, 1);
            if (span > 0) DrawRect(new(x, y + 15, span * 7, 4), c);
        }
    }

    private void Command(Frame frame)
    {
        for (int i = 0; i < 10; i++)
        {
            var at = new Vector2(581 + i * 20.5f, 41);
            bool lit = (long)i * frame.MaxPoints < frame.Points * 10L;
            if (lit) DrawCircle(at, 7, new Color(_ink, .13f));
            DrawCircle(at, 4.2f, new Color(_ink, lit ? 1 : .13f));
            if (lit) DrawCircle(at + Vector2.Up, 2, _cream);
        }
        string top, middle;
        if (frame.Target is { } target)
        {
            top = target.Action;
            middle = target.Name;
        }
        else if (!frame.Toddler && frame.Weapon is { } weapon)
        {
            top = frame.Ammo is { } ammo ? $"{ammo.Loaded} / {ammo.Reserve}    CND {weapon.Fraction:P0}" : $"CND {weapon.Fraction:P0}";
            middle = Title(weapon.Weapon);
        }
        else
        {
            top = frame.Toddler ? "MOVEMENT" : "EQUIPMENT";
            middle = frame.Toddler ? "Walk" : "Unarmed";
        }
        string detail = frame.Notice ?? frame.Target?.Lock ?? frame.Status;
        if (string.IsNullOrWhiteSpace(detail)) detail = frame.Grid ? "GRID   ON" : "GRID   OFF";
        Print(top.ToUpperInvariant(), 563, 62, 220, 21, _ink, true);
        Print(middle, 563, 87, 220, 29, _cream, true);
        Print(detail, 563, 117, 220, 22, _ink, true);
    }

    public override void _Draw()
    {
        if (_frame is not { } frame) return;
        DrawTextureRect(_base, new Rect2(Vector2.Zero, Size), false);
        Journal(frame);
        Command(frame);
        Meter("HP", frame.Health, frame.MaxHealth, 49);
        Meter("AP", frame.Points, frame.MaxPoints, 109);
        foreach (var (id, bounds) in Zones)
        {
            bool enabled = Enabled(id);
            bool hot = enabled && _hover == id;
            bool down = hot && _pressed == id;
            var ink = hot ? _cream : _ink;
            if (!enabled) ink = new Color(_cream, .47f);
            var point = bounds.GetCenter();
            if (id is TacticalAction.Grid or TacticalAction.Center)
            {
                if (hot || (id == TacticalAction.Grid && frame.Grid))
                    DrawCircle(point, 17, new Color(_ink, down ? .4f : .14f));
                if (id == TacticalAction.Center)
                {
                    DrawArc(point, 8.5f, 0, Mathf.Tau, 28, ink, 2, true);
                    for (int i = 0; i < 4; i++)
                    {
                        var direction = Vector2.Right.Rotated(i * MathF.PI / 2);
                        DrawLine(point + direction * 5, point + direction * 13, ink, 2, true);
                    }
                }
                else
                {
                    for (int i = 0; i < 6; i++)
                        DrawLine(point + Vector2.Up.Rotated(Mathf.Tau * i / 6) * 11,
                            point + Vector2.Up.Rotated(Mathf.Tau * (i + 1) / 6) * 11, ink, 2, true);
                    if (frame.Grid) DrawCircle(point, 4, ink);
                }
                continue;
            }
            if (hot) DrawRect(bounds.Grow(-6), new Color(ink, down ? .27f : .11f));
            string label = id switch
            {
                TacticalAction.Inventory => "INV",
                TacticalAction.Stats => "STAT",
                TacticalAction.Vats => "V.A.T.S.",
                TacticalAction.Eye => "VIEW  F6",
                _ => ""
            };
            Print(label, bounds.Position.X + 6, point.Y + (down ? 2 : 0), bounds.Size.X - 12, 27, ink, true);
        }
    }
}
