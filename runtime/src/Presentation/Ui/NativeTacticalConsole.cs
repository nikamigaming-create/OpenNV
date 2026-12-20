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
    private const int PanelHeight = 200;
    private readonly RuntimeNativePlayer _player;
    private readonly FalloutPluginStack _records;
    private readonly Func<bool> _show;
    private readonly Func<GameplayVitals> _vitals;
    private readonly Func<NativeHudTarget?> _target;
    private readonly Func<FalloutFormKey?> _cell;
    private readonly Func<FalloutQuestState> _quests;
    private readonly FontFile _font;
    private NativeTacticalHardware? _hardware;
    private NativeTacticalLettering? _letters;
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
        string? Notice, bool Inspect, bool Targeting, string Grid, bool Toddler);
    internal object Snapshot => new
    {
        Visible,
        theme = _amber ? "mojave" : "capital",
        _frame?.Health,
        _frame?.Points,
        inventory = _frame?.Inspect,
        target = _frame?.Target?.Name,
        _frame?.Status,
        _frame?.Objective,
        Error
    };

    private static readonly (TacticalAction Id, Rect2 Bounds)[] Zones =
    [
        (TacticalAction.Center, new Rect2(425, 10, 68, 67)),
        (TacticalAction.Inventory, new Rect2(427, 82, 64, 45)),
        (TacticalAction.Options, new Rect2(427, 133, 64, 51)),
        (TacticalAction.Use, new Rect2(524, 45, 369, 120)),
        (TacticalAction.Grid, new Rect2(1032, 10, 68, 67)),
        (TacticalAction.Data, new Rect2(1029, 81, 81, 35)),
        (TacticalAction.Stats, new Rect2(1029, 117, 81, 35)),
        (TacticalAction.Pip, new Rect2(1029, 153, 81, 35)),
        (TacticalAction.Vats, new Rect2(1113, 10, 148, 59)),
        (TacticalAction.Eye, new Rect2(1120, 78, 135, 104))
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
        _ink = new Color(_amber ? "f3b850" : "84ef50");
        _cream = new Color(_amber ? "fff0c5" : "d9ffe2");
        _font = NativeBitmapFontAsset.Read(FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!), 3).CreateFontFile();
        MouseEntered += _player.LeaveHexMap;
        MouseExited += () =>
        {
            if (_pressed is { } pressed) Click(pressed, false);
            _hover = _pressed = null;
            _hardware?.Press(null, null);
            QueueRedraw();
        };
    }

    private NativeViewportLayout? _layout;
    public override void _EnterTree() => _layout = new(this, ResizePanel);
    public override void _ExitTree() => _layout?.Dispose();
    public override void _Ready() => ResizePanel();
    private void ResizePanel()
    {
        var screen = GetViewportRect().Size;
        float ratio = Math.Min(screen.X / PanelWidth, screen.Y / 960);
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
            player.HexCanTarget, player.GridDisplay.Label, player.ToddlerView);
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
                MoveKey();
                _readIn = 0;
                QueueRedraw();
            }
            if (!show || (_readIn -= delta) > 0) return;
            _readIn = .065;
            if (_hardware is null)
            {
                _letters = NativeTacticalLettering.For(RuntimeLiveContentSource.Current!);
                _hardware = new(_amber);
                AddChild(_hardware);
                _hardware.Press(null, null);
            }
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
        TacticalAction.Inventory or TacticalAction.Stats or TacticalAction.Data or TacticalAction.Pip => _frame?.Inspect == true,
        TacticalAction.Vats => _frame?.Targeting == true,
        TacticalAction.Use => _frame?.Target is not null,
        _ => true
    };

    private void Click(TacticalAction id, bool down) =>
        _letters?.Switches?.Play(this, id switch
        {
            TacticalAction.Center or TacticalAction.Grid => 2,
            TacticalAction.Use or TacticalAction.Eye or TacticalAction.Vats => 3,
            _ => 1,
        }, down);

    private void MoveKey() => _hardware?.Press(_hover is { } id && Enabled(id) ? id : null, _pressed);

    public override void _GuiInput(InputEvent input)
    {
        if (input is not InputEventMouse mouse || !Visible) return;
        TacticalAction? id = null;
        foreach (var zone in Zones)
            if (zone.Bounds.HasPoint(mouse.Position)) { id = zone.Id; break; }
        if (id != _hover) { _hover = id; QueueRedraw(); }
        MouseDefaultCursorShape = id is { } hit && Enabled(hit) ? CursorShape.PointingHand : CursorShape.Arrow;
        if (id == TacticalAction.Grid && input is InputEventMouseButton
            {
                Pressed: true,
                ButtonIndex: MouseButton.WheelUp or MouseButton.WheelDown
            } wheel)
        {
            _player.GridDisplay.Resize(wheel.ButtonIndex == MouseButton.WheelUp ? 1 : -1);
            _readIn = 0;
        }
        if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left } button)
        {
            var request = !button.Pressed && id == _pressed ? id : null;
            if (!button.Pressed && _pressed is { } prior) Click(prior, false);
            _pressed = button.Pressed && id is { } press && Enabled(press) ? id : null;
            if (_pressed is { } depressed) Click(depressed, true);
            QueueRedraw();
            if (request is { } command && Enabled(command))
            {
                GD.Print($"OPENNV_TACTICAL_INPUT control={command}");
                _player.TacticalCommand(command);
                _readIn = 0;
            }
        }
        MoveKey();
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

    private void Readout(string text, Rect2 area, int rows, Color tint, bool centered = false)
    {
        if (_letters?.Font is { } font)
        {
            DrawSetTransform(area.Position, 0, Vector2.One * 2);
            var bounds = new Rect2(Vector2.Zero, area.Size * .5f);
            var align = centered ? HorizontalAlignment.Center : HorizontalAlignment.Left;
            var vertical = centered ? VerticalAlignment.Center : VerticalAlignment.Top;
            if (centered) font.Draw(this, text, new Rect2(Vector2.Down, bounds.Size), align, vertical, rows, Colors.Black);
            font.Draw(this, text, bounds, align, vertical, rows, tint);
            DrawSetTransform(Vector2.Zero);
            return;
        }
        var y = area.Position.Y + 11;
        var lines = new List<string>();
        foreach (string section in text.Split('\n'))
        {
            string line = "";
            foreach (var word in section.Split(' '))
            {
                var joined = line.Length == 0 ? word : line + " " + word;
                if (line.Length > 0 && LengthOf(joined, 22) > area.Size.X)
                { lines.Add(line); line = word; }
                else line = joined;
            }
            lines.Add(line);
        }
        if (centered) y += (area.Size.Y - 22 * Math.Min(lines.Count, rows)) * .5f;
        foreach (var line in lines.Take(rows)) { Print(line, area.Position.X, y, area.Size.X, 22, tint, centered); y += 22; }
    }

    private void Journal(Frame frame)
    {
        string tip = _hover switch
        {
            TacticalAction.Stats or TacticalAction.Data or TacticalAction.Inventory or TacticalAction.Pip when !frame.Inspect =>
                "Pip-Boy unavailable",
            TacticalAction.Pip => "Open Pip-Boy",
            TacticalAction.Inventory => "Equipment and supplies",
            TacticalAction.Stats => "Character",
            TacticalAction.Data => "Map and journal",
            TacticalAction.Options => "Game options",
            TacticalAction.Use => frame.Target?.Action ?? "Click a person or object.",
            TacticalAction.Vats => frame.Targeting ? "Select a combat target" : "Targeting unavailable",
            TacticalAction.Grid => $"G   {frame.Grid}   Wheel to size",
            TacticalAction.Center => "Home   Find player",
            TacticalAction.Eye => "F6   Return to ground view",
            _ => frame.Status
        };
        var log = string.IsNullOrWhiteSpace(frame.Objective) ? "Click a hex to move." : frame.Objective;
        Readout(frame.Location + "\n" + log, new(52, 51, 324, 82), 4, _ink);
        if (tip.Length > 0) Readout(tip, new(52, 134, 324, 22), 1, _cream);
    }

    private void Meter(int value, int maximum, int y)
    {
        var c = y == 85 && (long)value * 4 < maximum ? new Color("e4633e") : new Color("d6d2c4");
        if (_letters?.Numbers is { } digits && value is >= 0 and <= 999)
        {
            for (int i = 2; i >= 0; --i)
            {
                DrawTextureRectRegion(digits, new Rect2(936 + 21 * i, y - 13, 16, 27), new Rect2((value % 10) * 9, 0, 9, 17), c);
                value /= 10;
            }
        }
        else Print(value.ToString("D3", System.Globalization.CultureInfo.InvariantCulture), 928, y - 1, 75, 29, c, true);
    }

    private void Command(Frame frame)
    {
        int lights = frame.MaxPoints == 0 ? 0 : (int)Math.Ceiling(10.0 * frame.Points / frame.MaxPoints);
        for (int i = 0; i < Math.Min(10, lights); i++)
        {
            var at = new Vector2(628 + i * 19, 28);
            if (_letters?.Light is { } lamp && !_amber)
                DrawTextureRect(lamp, new Rect2(at - new Vector2(7, 7), new(14, 14)), false);
            else
            {
                DrawCircle(at, 5.4f, _ink.Darkened(.36f));
                DrawCircle(at + new Vector2(-1, -1), 3.5f, _ink);
                DrawCircle(at + new Vector2(-2, -2), 1.6f, _cream);
            }
        }
        string message;
        if (frame.Target is { } target)
            message = (target.Lock ?? target.Action) + "\n" + target.Name;
        else if (frame.Weapon is { } weapon && !frame.Toddler)
            message = Title(weapon.Weapon) + "\n" + (frame.Ammo is { } ammo ? $"{ammo.Loaded} / {ammo.Reserve}   " : "") +
                $"CND {weapon.Fraction:P0}";
        else message = frame.Toddler ? "Walk" : "Unarmed";
        if (!string.IsNullOrWhiteSpace(frame.Notice)) message = frame.Notice;
        else if (_hover is null && !string.IsNullOrEmpty(frame.Status) && frame.Target is null)
            message += "\n" + frame.Status;
        Readout(message, new(551, 63, 316, 83), 4, _hover == TacticalAction.Use ? _cream : _ink, true);
    }

    public override void _Draw()
    {
        if (_frame is not { } frame || _hardware is null) return;
        MoveKey();
        DrawTextureRect(_hardware.GetTexture(), new Rect2(Vector2.Zero, Size), false);
        Journal(frame);
        Command(frame);
        Meter(frame.Health, frame.MaxHealth, 85);
        Meter(frame.Points, frame.MaxPoints, 151);
        foreach (var (id, bounds) in Zones)
        {
            if (id is TacticalAction.Use or TacticalAction.Grid or TacticalAction.Center) continue;
            if (!Enabled(id)) DrawRect(bounds.Grow(-6), new Color(0, 0, 0, .36f));
            else if (_hover == id) DrawRect(bounds.Grow(-7), new Color(_cream, .10f));
        }
    }
}
