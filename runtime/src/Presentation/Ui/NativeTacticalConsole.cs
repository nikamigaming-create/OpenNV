using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.Ui;

// A live controller for the tactical projection of the current game. The
// equipment, objective and available actions are always read from play.
internal sealed partial class NativeTacticalConsole : Control
{
    internal const int PanelWidth = 1280;
    internal const float PanelHeight = PanelWidth * NativeTacticalHardware.Tall / NativeTacticalHardware.Wide;
    /// <summary>How far up the panel its rim reaches.</summary>
    internal const int Skyline = 208;
    private readonly RuntimeNativePlayer _player;
    private readonly FalloutPluginStack _records;
    private readonly Func<bool> _show;
    private readonly Func<GameplayVitals> _vitals;
    private readonly Func<NativeHudTarget?> _target;
    private readonly Func<FalloutFormKey?> _cell;
    private readonly Func<FalloutQuestState> _quests;
    private readonly Func<FalloutFormKey?, float> _north;
    private readonly Func<TacticalBody> _body;
    private readonly FontFile _font;
    private NativeTacticalHardware? _hardware;
    private NativeTacticalLettering? _letters;
    private readonly Color _ink, _cream;
    private readonly bool _amber;
    private readonly Page _journalPage, _weaponPage;
    private HashSet<TacticalAction> _ready = [];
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
        string? Notice, bool Inspect, bool Targeting, string Grid, bool Toddler, TacticalAction? Hover);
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

    // A glass of the console: drawn as an ordinary page, then seen through the tube.
    private sealed partial class Page(Action<Page> paint) : Control
    {
        public override void _Draw() => paint(this);
    }

    internal NativeTacticalConsole(RuntimeNativePlayer player, FalloutPluginStack records, Func<bool> show,
        Func<GameplayVitals> vitals, Func<NativeHudTarget?> target, Func<FalloutFormKey?> cell, Func<FalloutQuestState> quests,
        Func<FalloutFormKey?, float> north, Func<TacticalBody> body)
    {
        _player = player;
        _records = records;
        _show = show;
        _vitals = vitals;
        _target = target;
        _cell = cell;
        _quests = quests;
        _north = north;
        _body = body;
        _journalPage = new(Journal);
        _weaponPage = new(Command);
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
        _hardware?.Fill((int)MathF.Round(Size.X * ratio * GetViewport().GetFinalTransform().X.X));
        QueueRedraw();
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
            player.WeaponConditionHud, player.CarriedAmmunition, location, _objective,
            player.HexBoard?.Status ?? "Surveying floor", player.WeaponActionNotice, player.HexCanInspect,
            player.HexCanTarget, player.GridDisplay.Label, player.ToddlerView, _hover);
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
            }
            if (!show) return;
            if (_hardware is null)
            {
                _letters = NativeTacticalLettering.For(RuntimeLiveContentSource.Current!);
                _hardware = new(_amber, Metal());
                AddChild(_hardware);
                _hardware.MainScreen.AddChild(_journalPage);
                _hardware.WeaponScreen.AddChild(_weaponPage);
                ResizePanel();
            }
            if (_frame is not null) Turn(_frame);
            if ((_readIn -= delta) > 0) return;
            _readIn = .065;
            var next = Read();
            if (_frame == next) return;
            var arm = next.Toddler ? null : next.Weapon;
            if (_hardware.IsNodeReady() && (arm?.Weapon, arm?.Mods) != _lying)
            {
                _lying = (arm?.Weapon, arm?.Mods);
                _hardware.Lay(arm is null ? null : Model(arm));
            }
            _frame = next;
            _ready = [.. Enum.GetValues<TacticalAction>().Where(Enabled)];
            Turn(next);
            MoveKey();
            _journalPage.QueueRedraw();
            _weaponPage.QueueRedraw();
            _hardware.Paint();
        }
        catch (Exception error)
        {
            Visible = false;
            Error = error.Message;
            GD.PushError($"OPENNV_TACTICAL_CONSOLE_FAIL {error}");
        }
    }

    // The needles and wheels follow the body and the view every frame; only the lettering waits for a change.
    private void Turn(Frame frame)
    {
        var vitals = _vitals();
        _hardware!.Show(new(Math.Max(0, vitals.HitPoints), (float)Math.Round(Share(vitals.ExactActionPoints, vitals.MaximumActionPoints), 2), Math.Max(0, vitals.ActionPoints),
            (int)MathF.Round(vitals.RadiationRads), (float)Math.Round(_player.HexBearing + _north(_cell()), 3), _body().Danger), _ready);

        static double Share(float now, int most) => most <= 0 ? 0 : Math.Clamp(now / most, 0, 1);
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
            TacticalAction.Center or TacticalAction.Eye => 2,
            TacticalAction.Use or TacticalAction.Vats => 3,
            _ => 1,
        }, down);

    private void MoveKey() => _hardware?.Press(_hover is { } id && Enabled(id) ? id : null, _pressed);

    public override void _GuiInput(InputEvent input)
    {
        if (input is not InputEventMouse mouse || !Visible) return;
        var id = _hardware?.Under(mouse.Position / Size);
        if (id != _hover)
        {
            _hover = id;
            _readIn = 0;
        }
        MouseDefaultCursorShape = id is { } hit && Enabled(hit) ? CursorShape.PointingHand : CursorShape.Arrow;
        if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left } button)
        {
            var request = !button.Pressed && id == _pressed ? id : null;
            if (!button.Pressed && _pressed is { } prior) Click(prior, false);
            _pressed = button.Pressed && id is { } press && Enabled(press) ? id : null;
            if (_pressed is { } depressed) Click(depressed, true);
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

    /// <summary>Where on the screen a key of the console is, once the console has been raised.</summary>
    internal Vector2? Reach(TacticalAction action) => Visible && _hardware is { } hardware ? GetGlobalTransformWithCanvas() * (hardware.Middle(action) * Size) : null;

    private float LengthOf(string text, float h) =>
        _font.GetStringSize(text, HorizontalAlignment.Left, -1, _font.FixedSize).X * h / _font.GetHeight(_font.FixedSize);
    // Above the hoods the world is still there to be clicked.
    public override bool _HasPoint(Vector2 point) => _hardware?.Solid(point / Size) ?? true;

    private void Print(Control on, string text, float x, float y, float w, float h, Color ink, bool center = false)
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
        on.DrawSetTransform(new Vector2(x, y - .5f * h + _font.GetAscent(size) * scale).Round(), 0, Vector2.One * scale);
        on.DrawString(_font, Vector2.Down * (1.6f / scale), text, HorizontalAlignment.Left, -1, size, new Color(0, 0, 0, .86f));
        on.DrawString(_font, Vector2.Zero, text, HorizontalAlignment.Left, -1, size, ink);
        on.DrawSetTransform(Vector2.Zero);
    }

    private void Readout(Control on, string text, Rect2 area, int rows, Color tint, bool centered = false)
    {
        if (_letters?.Font is { } font)
        {
            on.DrawSetTransform(area.Position, 0, Vector2.One * 2);
            var bounds = new Rect2(Vector2.Zero, area.Size * .5f);
            var align = centered ? HorizontalAlignment.Center : HorizontalAlignment.Left;
            var vertical = centered ? VerticalAlignment.Center : VerticalAlignment.Top;
            if (centered) font.Draw(on, text, new Rect2(Vector2.Down, bounds.Size), align, vertical, rows, Colors.Black);
            font.Draw(on, text, bounds, align, vertical, rows, tint);
            on.DrawSetTransform(Vector2.Zero);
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
                {
                    lines.Add(line);
                    line = word;
                }
                else line = joined;
            }
            lines.Add(line);
        }
        if (centered) y += (area.Size.Y - 22 * Math.Min(lines.Count, rows)) * .5f;
        foreach (var line in lines.Take(rows))
        {
            Print(on, line, area.Position.X, y, area.Size.X, 22, tint, centered);
            y += 22;
        }
    }

    private void Journal(Page page)
    {
        if (_frame is not { } frame) return;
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
            TacticalAction.Center => "Home   Find player",
            TacticalAction.Eye => "F6   Return to ground view",
            _ when frame.Target is { } target => $"{target.Name}   {target.Lock ?? target.Action}",
            _ => frame.Status
        };
        var log = string.IsNullOrWhiteSpace(frame.Objective) ? "Click a hex to move." : frame.Objective;
        // The hood hangs over the top of the glass, so the lettering starts under its edge.
        Readout(page, frame.Location, new(18, 22, 290, 20), 1, _cream);
        Readout(page, log, new(18, 44, 290, 42), 2, _ink);
        var body = _body();
        if (_hover is null && body.Thirst + body.Hunger + body.Tiredness > 0) tip = $"H2O {body.Thirst * 1000:0}   FOD {body.Hunger * 1000:0}   SLP {body.Tiredness * 1000:0}";
        if (tip.Length > 0) Readout(page, tip, new(18, 88, 290, 20), 1, _cream);
    }

    private void Command(Page page)
    {
        if (_frame is not { } frame) return;
        // The weapon itself lies on the plate, with its name stencilled above, its rounds below and what a click would do at the right.
        var paint = new Color("d8c9a0");
        var wide = HardwareWide - 24;
        var arm = frame.Toddler ? null : frame.Weapon;
        Readout(page, frame.Toddler ? "Walk" : arm is null ? "Unarmed" : Title(arm.Weapon), new(8, 4, wide, 20), 1, paint);
        if (arm is not null && frame.Ammo is { } ammo) Readout(page, $"{ammo.Loaded}/{ammo.Reserve}", new(8, 78, 100, 20), 1, paint);
        var word = !string.IsNullOrWhiteSpace(frame.Notice) ? frame.Notice : frame.Target?.Action ?? "";
        if (word.Length > 0) Readout(page, word, new(110, 78, wide - 100, 20), 1, _hover == TacticalAction.Use ? Colors.White : paint, true);
        if (arm is null) return;
        // A worn-down weapon shows as a short bar at the edge of the plate.
        var bar = new Rect2(HardwareWide - 13, 8, 5, HardwareTall - 16);
        page.DrawRect(bar.Grow(1.5f), new Color(0, 0, 0, .7f));
        var full = Math.Clamp(arm.Fraction, 0, 1);
        page.DrawRect(new Rect2(bar.Position.X, bar.End.Y - bar.Size.Y * full, bar.Size.X, bar.Size.Y * full), full > .25f ? new Color("7f9a3c") : new Color("a8361c"));
    }

    private static float HardwareWide => NativeTacticalHardware.WeaponPage.X;
    private static float HardwareTall => NativeTacticalHardware.WeaponPage.Y;

    private (FalloutFormKey? Weapon, int? Mods) _lying;
    // The same model that lies in the world when the weapon is dropped, with whatever has been fitted to it.
    private Node3D? Model(NativeHudCondition arm)
    {
        var fields = _records.GetEffective(arm.Weapon).ReadSubrecords().ToArray();
        var model = arm.Mods == 0 ? default : fields.FirstOrDefault(row => row.Signature == "MWD" + arm.Mods).Data;
        if (model.IsEmpty) model = fields.FirstOrDefault(row => row.Signature == "MODL").Data;
        if (model.IsEmpty) return null;
        var path = FalloutCellSceneReader.NormalizeModelPath(FalloutDialogueTopic.Text(model.Span), "WEAP");
        var content = RuntimeLiveContentSource.Current!;
        if (!content.TryRead(path, null, out var bytes, out _))
        {
            GD.PushWarning($"OPENNV_TACTICAL_WEAPON_MISSING {path}");
            return null;
        }
        var root = RuntimeNativeNifMeshBuilder.Build(FalloutNifFile.Read(bytes), 1, contentSource: content).Root;
        root.ProcessMode = ProcessModeEnum.Disabled;
        return root;
    }

    // The casing is cut from sheet metal of the game being played: the rusting green of the capital's own machine cases, the grey steel of the desert's lockers.
    private TacticalMetal? Metal() => Owned(_amber ? "textures/clutter/office/metalbox01.dds" : "textures/clutter/metalconsolebase03.dds") is { } sheet
        ? new(sheet, _amber ? new Rect2(.03f, .06f, .38f, .88f) : new Rect2(.53f, .04f, .38f, .92f)) : null;

    private static Texture2D? Owned(string path)
    {
        if (RuntimeLiveContentSource.Current!.TryRead(path, null, out _, out _)) return NativeOwnedMediaLoader.LoadTexture(path);
        GD.PushWarning($"OPENNV_TACTICAL_PICTURE_MISSING {path}");
        return null;
    }

    public override void _Draw()
    {
        if (_hardware is not null) DrawTextureRect(_hardware.GetTexture(), new Rect2(Vector2.Zero, Size), false);
    }
}

/// <summary>What the console shows of the body besides health: needs as shares of the worst, and whether somebody is after it.</summary>
internal readonly record struct TacticalBody(float Thirst, float Hunger, float Tiredness, bool Danger);
