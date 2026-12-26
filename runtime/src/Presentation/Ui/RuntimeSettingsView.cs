using System.Globalization;
using Godot;
using OpenNV.Runtime.Gameplay.Settings;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class RuntimeSettingsView : CanvasLayer
{
    private readonly RuntimeSettingsState _settings;
    private readonly float _configured;
    private readonly LineEdit _scale;
    private readonly Label _feedback;
    private bool _dismissed;
    private bool _previousPause;
    private Action? _backFromVr;
    private Button? _vr;
    internal event Action? CloseRequested;
    internal event Action<FalloutDifficultyLevel>? DifficultyChanged;

    internal RuntimeSettingsView(NativeTitleStyle style, RuntimeSettingsState settings, float configured, TtwVrPreferences? preferences)
    {
        _settings = settings;
        _configured = configured;
        _ = settings.ApplyMouseSensitivity(configured);
        Name = "OpenNVRuntimeSettings";
        Layer = 120;
        ProcessMode = ProcessModeEnum.Always;
        var page = new NativeTitlePage(style, "options_container");
        AddChild(page);
        page.Caption(style.Text("sSettings"));
        var caption = page.Caption(style.Text("sMouseSensitivity"));
        caption.Modulate = new Color(1, 1, 1, .8f);
        var editor = new HBoxContainer();
        page.Rows.AddChild(editor);
        _scale = new LineEdit
        {
            Name = "MouseSensitivityScale",
            Alignment = HorizontalAlignment.Center,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            Text = settings.MouseSensitivityScale.ToString("R", CultureInfo.InvariantCulture),
            SelectAllOnFocus = true,
        };
        editor.AddChild(Arrow("DecreaseSensitivity", "lb_meter_left", -1));
        editor.AddChild(_scale);
        editor.AddChild(Arrow("IncreaseSensitivity", "lb_meter_right", 1));
        _feedback = page.Caption("");
        _scale.TextChanged += _ => Preview();
        _scale.TextSubmitted += _ => Apply();
        page.Rows.AddChild(style.Choice("ApplyRuntimeSettings", style.Text("sAccept"), Apply));
        page.Rows.AddChild(style.Choice("RestoreRuntimeSettings", style.Text("sDefaults"), () =>
        {
            _scale.Text = RuntimeSettingsState.NeutralMouseSensitivityScale.ToString("R", CultureInfo.InvariantCulture);
            Apply();
        }));
        Button hard = null!;
        string Hard() => style.Text("sDifficulty") + "   " + FalloutDifficulty.Label(settings.Difficulty);
        page.Rows.AddChild(hard = style.Choice("Difficulty", Hard(), () =>
        {
            settings.SetDifficulty(FalloutDifficulty.After(settings.Difficulty));
            hard.Text = Hard();
            DifficultyChanged?.Invoke(settings.Difficulty);
        }));
        Button met = null!;
        string Met() => "Encounters on the road   " + settings.Encounters switch { RoadEncounterChoice.Always => "Always", RoadEncounterChoice.Never => "Never", _ => "In hex view" };
        page.Rows.AddChild(met = style.Choice("RoadEncounters", Met(), () =>
        {
            settings.SetEncounters((RoadEncounterChoice)(((int)settings.Encounters + 1) % 3));
            met.Text = Met();
        }));
        if (preferences is not null)
        {
            _vr = style.Choice("VRSettings", "VR Settings", () => OpenVr(style, page, preferences));
            page.Rows.AddChild(_vr);
        }
        page.Rows.AddChild(style.Choice("CloseRuntimeSettings", style.Text("sBack"), Dismiss, "main_back_button"));
        Preview();

        Button Arrow(string name, string tile, int direction)
        {
            var button = style.Choice(name, "", () => Adjust(direction), tile);
            button.CustomMinimumSize = new Vector2(style.Row * 1.5f, style.Row);
            button.Icon = style.Texture(tile);
            button.IconAlignment = HorizontalAlignment.Center;
            button.SelfModulate = style.Ink;
            return button;
        }
    }

    private void OpenVr(NativeTitleStyle style, NativeTitlePage parent, TtwVrPreferences preferences)
    {
        var page = new NativeTitlePage(style, "options_container") { Name = "TtwVrSettings" };
        var draft = preferences.Current;
        page.Caption("VR Settings");
        page.Caption("TTWVR   /   OpenNV").Modulate = new Color(1, 1, 1, .8f);
        Action refresh = null!;
        var turning = style.Choice("Turning", "", () =>
        {
            draft = draft with { Smooth = !draft.Smooth };
            refresh();
        });
        page.Rows.AddChild(turning);
        var speed = Meter("TurnSpeed", step => draft = draft with { TurnSpeed = draft.TurnSpeed + step });
        var scale = Meter("UiScale", step => draft = draft with { UiScale = draft.UiScale + step });
        var feedback = page.Caption("");
        refresh = Refresh;
        page.Rows.AddChild(style.Choice("AcceptVR", style.Text("sAccept"), () =>
        {
            try
            {
                preferences.Save(draft);
                feedback.Text = "Saved";
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                feedback.Text = "Could not save changes.";
                GD.PushError($"OPENNV_VR_SETTINGS_WRITE_FAILED {error.Message}");
            }
        }));
        page.Rows.AddChild(style.Choice("RestoreVR", "Restore TTWVR profile", () =>
        {
            draft = preferences.Installed;
            Refresh();
        }));
        page.Rows.AddChild(style.Choice("BackVR", style.Text("sBack"), Dismiss, "main_back_button"));
        _backFromVr = () =>
        {
            _backFromVr = null;
            page.Hide();
            page.QueueFree();
            parent.Show();
            _vr!.GrabFocus();
        };
        parent.Hide();
        AddChild(page);
        Refresh();
        turning.GrabFocus();

        (Button Down, Label Text, Button Up) Meter(string key, Action<int> change)
        {
            var row = new HBoxContainer();
            page.Rows.AddChild(row);
            var down = style.Choice(key + "Down", "-", () =>
            {
                change(-5);
                refresh();
            });
            var up = style.Choice(key + "Up", "+", () =>
            {
                change(5);
                refresh();
            });
            down.CustomMinimumSize = up.CustomMinimumSize = new Vector2(style.Row * 1.5f, style.Row);
            var label = new Label { HorizontalAlignment = HorizontalAlignment.Center, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
            row.AddChild(down);
            row.AddChild(label);
            row.AddChild(up);
            return (down, label, up);
        }

        void Refresh()
        {
            turning.Text = draft.Smooth ? "Turning   Smooth" : "Turning   Snap";
            speed.Text.Text = $"Turn Speed   {draft.TurnSpeed} deg/s";
            speed.Down.Disabled = !draft.Smooth || draft.TurnSpeed <= 5;
            speed.Up.Disabled = !draft.Smooth || draft.TurnSpeed >= 360;
            scale.Text.Text = $"UI Scale   {draft.UiScale}%";
            scale.Down.Disabled = draft.UiScale <= 50;
            scale.Up.Disabled = draft.UiScale >= 100;
            feedback.Text = draft == preferences.Current ? "" : "Unsaved changes";
        }
    }

    public override void _Ready()
    {
        _previousPause = GetTree().Paused;
        GetTree().Paused = true;
        if (_vr is not null) _vr.GrabFocus();
        else _scale.GrabFocus();
    }

    public override void _UnhandledInput(InputEvent inputEvent)
    {
        if (!inputEvent.IsActionPressed("ui_cancel") &&
            inputEvent is not InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.Escape }) return;
        GetViewport().SetInputAsHandled();
        Dismiss();
    }

    public override void _ExitTree()
    {
        if (!_dismissed) GetTree().Paused = _previousPause;
    }

    internal void Dismiss()
    {
        if (_backFromVr is not null)
        {
            _backFromVr();
            return;
        }
        if (_dismissed) return;
        _dismissed = true;
        GetTree().Paused = _previousPause;
        CloseRequested?.Invoke();
    }

    private bool Read(out float scale) => float.TryParse(_scale.Text, NumberStyles.Float, CultureInfo.InvariantCulture,
        out scale) && float.IsFinite(scale) && scale > 0 && float.IsFinite(scale * _configured);

    private void Adjust(int direction)
    {
        if (!Read(out var current)) current = _settings.MouseSensitivityScale;
        var next = current + direction * .1f;
        if (next <= 0 || !float.IsFinite(next)) return;
        _scale.Text = next.ToString("G6", CultureInfo.InvariantCulture);
        Preview();
    }

    private void Preview()
    {
        _feedback.Text = !Read(out var scale) ? "Enter a positive multiplier." :
            scale == _settings.MouseSensitivityScale ? $"Current multiplier   {scale:G6}x" :
            $"Unsaved multiplier   {scale:G6}x";
    }

    private void Apply()
    {
        if (!Read(out var scale))
        {
            Preview();
            return;
        }
        try
        {
            _settings.SetMouseSensitivityScale(scale);
            _feedback.Text = $"Saved   {scale:G6}x";
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            _feedback.Text = "Could not save. Previous value retained.";
            GD.PushError($"OPENNV_SETTINGS_WRITE_FAILED {error.Message}");
        }
    }
}
