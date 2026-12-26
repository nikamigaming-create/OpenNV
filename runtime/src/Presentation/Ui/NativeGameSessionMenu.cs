using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

// The shared save/session controls use the owned font. Layout is OpenNV's;
// this is not a claim of reproducing the retail save-browser pixels.
internal sealed partial class NativeGameSessionMenu : Control
{
    private readonly RuntimeSaveSlotCatalog _catalog;
    private readonly Action _resume, _cancelSave, _title, _quit;
    private readonly Func<RuntimeManualSaveReceipt> _save;
    private readonly Action<RuntimeSaveSlotMetadata> _load;
    private readonly Func<RuntimeSaveSlotMetadata, string> _describe;
    private readonly bool _inGame;
    private readonly bool _defeated;
    private readonly NativeTitleStyle? _titleStyle;
    private VBoxContainer _body = null!;
    private Label _status = null!;
    private bool _browser, _confirming, _busy, _saving;
    private string? _retiredFailure;
    private RuntimeManualSaveReceipt? _manualSaveReceipt;
    private readonly Dictionary<Button, bool> _saveDisabledButtons = [];
    private Button? _cancelSaveButton;
    private int _page;
    private string? _selected;
    private readonly List<Button> _rows = [];
    private IReadOnlyList<RuntimeSaveSlotMetadata> _slots = [];
    /// <summary>What can be switched in the middle of a game: what it says now, and the step to the next.</summary>
    internal IReadOnlyList<(string Name, Func<string> Label, Action Next)> Switches { get; init; } = [];
    private int PageSize => _inGame && !_defeated ? 3 : 4;

    internal NativeGameSessionMenu(RuntimeSaveSlotCatalog catalog, bool inGame, bool showSaves, bool defeated,
        Action resume, Func<RuntimeManualSaveReceipt> save, Action cancelSave,
        Action<RuntimeSaveSlotMetadata> load, Action title, Action quit,
        Func<RuntimeSaveSlotMetadata, string> describe, NativeTitleStyle? titleStyle = null)
    {
        _titleStyle = titleStyle;
        Name = "SessionMenu";
        ProcessMode = ProcessModeEnum.Always;
        _catalog = catalog;
        _inGame = inGame;
        _browser = showSaves;
        _defeated = defeated;
        _resume = resume;
        _save = save;
        _cancelSave = cancelSave;
        _load = load;
        _title = title;
        _quit = quit;
        _describe = describe;
    }

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        if (_titleStyle is not null)
        {
            var page = new NativeTitlePage(_titleStyle, "saveload_container");
            AddChild(page);
            _body = page.Rows;
            ShowSaves();
            return;
        }
        var font = NativeBitmapFontAsset.Read(FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!), 3);
        Theme = NativeHold.Keep(new Theme { DefaultFont = font.CreateFontFile(), DefaultFontSize = 26 });
        var background = new ColorRect { Color = new(0.035f, .025f, .015f, .96f), MouseFilter = MouseFilterEnum.Stop };
        background.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(background);
        var center = new CenterContainer();
        center.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(center);
        _body = new VBoxContainer { CustomMinimumSize = new(780, 0) };
        _body.AddThemeConstantOverride("separation", 10);
        center.AddChild(_body);
        if (_browser) ShowSaves(); else ShowPause();
    }

    public override void _UnhandledInput(InputEvent input)
    {
        if (input is not InputEventKey { Pressed: true, Echo: false } key ||
            key.PhysicalKeycode != Key.Escape && key.Keycode != Key.Escape) return;
        GetViewport().SetInputAsHandled();
        Back();
    }

    internal void Back()
    {
        if (_saving)
        {
            _cancelSave();
            return;
        }
        if (_busy)
        {
            _status.Text = "Loading is still in progress.";
            return;
        }
        if (_confirming)
        {
            if (_browser) ShowSaves(); else ShowPause();
        }
        else if (_browser && _inGame) ShowPause();
        else if (!_defeated && _retiredFailure is null) _resume();
    }

    private void BeginPage(string title)
    {
        _confirming = false;
        _rows.Clear();
        _cancelSaveButton = null;
        foreach (var node in _body.GetChildren())
        {
            _body.RemoveChild(node);
            node.QueueFree();
        }
        _body.AddChild(new Label { Text = title, HorizontalAlignment = HorizontalAlignment.Center });
        _status = new Label
        {
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            HorizontalAlignment = HorizontalAlignment.Center,
            CustomMinimumSize = new(_titleStyle is null ? 760 : 0, 36)
        };
        _body.AddChild(_status);
    }

    private Button AddButton(string name, string text, Action action)
    {
        void Submit()
        {
            if (!_busy || name == "CancelSave" && _saving) Run(action);
        }
        var button = _titleStyle?.Choice(name, text, Submit, name == "Back" ? "main_back_button" : "lb_saveload_template_item") ??
            new Button { Name = name, Text = text, CustomMinimumSize = new(760, 50) };
        if (_titleStyle is null) button.Pressed += Submit;
        else button.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _body.AddChild(button);
        return button;
    }

    private void Run(Action action)
    {
        try { action(); }
        catch (Exception error)
        {
            _busy = false;
            _status.Text = "Unable to complete this action: " + error.Message;
            GD.PushError($"OPENNV_SESSION_MENU_FAILURE {error}");
        }
    }

    internal void ShowFailure(string message)
    {
        if (_retiredFailure is not null)
        {
            ShowRetiredFailure(message);
            return;
        }
        _busy = false;
        _status.Text = "Unable to load: " + message;
    }

    internal void ShowRetiredFailure(string message)
    {
        _retiredFailure = "This session has ended and cannot be resumed or saved. Return to the main menu or quit. " + message;
        _busy = false;
        _saving = false;
        _manualSaveReceipt = null;
        _saveDisabledButtons.Clear();
        ShowPause();
    }

    internal void ShowManualSaveReceipt(RuntimeManualSaveReceipt? receipt)
    {
        if (receipt is null || _retiredFailure is not null) return;
        _manualSaveReceipt = receipt;
        if (_status is null || _confirming || _busy && !_saving) return;
        var wasSaving = _saving;
        _saving = receipt.Disposition == "pending";
        _busy = _saving;
        if (_saving)
        {
            foreach (var button in _body.FindChildren("*", "", true, false).OfType<Button>().Where(button => button != _cancelSaveButton))
            {
                _saveDisabledButtons.TryAdd(button, button.Disabled);
                button.Disabled = true;
            }
        }
        else if (wasSaving)
        {
            foreach (var (button, disabled) in _saveDisabledButtons)
                if (GodotObject.IsInstanceValid(button)) button.Disabled = disabled;
            _saveDisabledButtons.Clear();
            if (receipt.Disposition == "completed" && _browser)
            {
                _page = 0;
                _selected = receipt.CommittedSlot!.Id;
                ShowSaves();
            }
        }
        if (_cancelSaveButton is { } cancel)
        {
            cancel.Visible = _saving;
            cancel.Disabled = !_saving || receipt.Preparation?.Phase == RuntimeManualSavePreparationPhase.Writing;
            if (_saving && !cancel.Disabled && !cancel.HasFocus()) cancel.GrabFocus();
        }
        _status.Text = RuntimeManualSaveFeedback.Describe(receipt);
    }

    private void AddSaveCancel()
    {
        _cancelSaveButton = AddButton("CancelSave", "CANCEL SAVE", _cancelSave);
        _cancelSaveButton.Visible = false;
        _cancelSaveButton.Disabled = true;
    }

    private void ShowPause()
    {
        _browser = false;
        BeginPage(_retiredFailure is not null ? "SESSION ENDED" : _defeated ? "YOU DIED" : "PAUSED");
        if (_retiredFailure is null)
        {
            if (!_defeated) AddButton("Resume", "RESUME", _resume).GrabFocus();
            if (_inGame && !_defeated) AddSaveCancel();
            var saves = AddButton("SaveLoad", _defeated ? "LOAD GAME" : "SAVE / LOAD", ShowSaves);
            if (_defeated) saves.GrabFocus();
            if (_inGame && !_defeated)
                foreach (var (name, label, next) in Switches)
                {
                    Button row = null!;
                    row = AddButton(name, label(), () =>
                    {
                        next();
                        row.Text = label();
                    });
                }
        }
        var title = AddButton("Title", "MAIN MENU", () => Confirm("Return to the title screen? Unsaved progress will be lost.", _title));
        if (_retiredFailure is not null) title.GrabFocus();
        AddButton("Quit", "QUIT GAME", () => Confirm("Quit the game? Unsaved progress will be lost.", _quit));
        _status.Text = _retiredFailure ?? (_defeated ? "Health reached zero. Load an earlier save to continue." :
            "Escape / controller Menu / right stick click: back");
        ShowManualSaveReceipt(_manualSaveReceipt);
    }

    private void ShowSaves()
    {
        if (_retiredFailure is not null)
        {
            ShowPause();
            return;
        }
        _browser = true;
        BeginPage(_titleStyle?.Text("sLoad") ?? "SAVE / LOAD");
        var failures = new List<string>();
        _slots = _catalog.ReadSlots(includeCurrent: true, (path, error) => failures.Add(Path.GetFileName(path) + ": " + error.Message));
        var page = RuntimeSaveSlotCatalog.Page(_slots, _page, PageSize, _selected);
        _page = page.Index;
        _selected = page.Selected;
        if (_inGame && !_defeated) AddButton("CreateSave", "CREATE NEW SAVE", () =>
        {
            ShowManualSaveReceipt(_save());
        });
        if (_inGame && !_defeated) AddSaveCancel();
        foreach (var slot in page.Visible)
        {
            var row = AddButton("Slot_" + slot.Id, _describe(slot), () =>
            {
                _selected = slot.Id;
                foreach (var button in _rows) button.ButtonPressed = button.Name == "Slot_" + slot.Id;
            });
            row.ToggleMode = true;
            row.ButtonPressed = slot.Id == _selected;
            _rows.Add(row);
        }
        if (_slots.Count > PageSize)
        {
            var navigation = new HBoxContainer();
            _body.AddChild(navigation);
            void Page(string text, int step)
            {
                void Move()
                {
                    if (!_busy) Run(() =>
                {
                    _page += step;
                    ShowSaves();
                });
                }
                var key = step < 0 ? "sPrevious" : "sNext";
                var button = _titleStyle?.Choice(key, _titleStyle.Text(key), Move) ??
                    new Button { Text = text, CustomMinimumSize = new(375, 45) };
                if (_titleStyle is null) button.Pressed += Move;
                button.SizeFlagsHorizontal = SizeFlags.ExpandFill;
                button.Disabled = _page + step < 0 || (_page + step) * PageSize >= _slots.Count;
                navigation.AddChild(button);
            }
            Page("PREVIOUS", -1);
            Page("NEXT", 1);
        }
        var loadSelected = AddButton("LoadSelected", _titleStyle?.Text("sLoad") ?? "LOAD SELECTED", () =>
        {
            var slot = page.Visible.Single(value => value.Id == _selected);
            void Load()
            {
                _status.Text = "Loading saved game...";
                _busy = true;
                _load(slot);
            }
            if (_inGame) Confirm("Load this save? Unsaved progress will be lost.", Load); else Load();
        });
        loadSelected.Disabled = page.Visible.Length == 0;
        loadSelected.Visible = _titleStyle is null || !loadSelected.Disabled;
        var back = AddButton("Back", _titleStyle?.Text("sBack") ?? "BACK", Back);
        if (_titleStyle is not null) (_rows.FirstOrDefault(row => row.ButtonPressed) ?? back).GrabFocus();
        _status.Text = failures.Count > 0 ? $"{failures.Count} unavailable save(s): {failures[0]}" :
            _slots.Count == 0 ? _titleStyle?.Text("sNoSaves") ?? "No saved games yet." : $"{_slots.Count} saved games / page {_page + 1}";
        ShowManualSaveReceipt(_manualSaveReceipt);
    }

    private void Confirm(string question, Action action)
    {
        BeginPage(question);
        _confirming = true;
        AddButton("Confirm", "YES", action);
        AddButton("Cancel", "CANCEL", Back).GrabFocus();
    }
}
