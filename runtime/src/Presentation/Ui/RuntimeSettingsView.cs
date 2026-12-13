using System.Globalization;
using Godot;
using OpenNV.Runtime.Gameplay.Settings;

namespace OpenNV.Runtime.Presentation.Ui;

internal static class RuntimeSettingsViewNumericContracts
{
    internal const float PresentationFloat0Point92f = 0.92f;
    internal const float PresentationFloat0Point74f = 0.74f;
    internal const float PresentationFloat0Point18f = 0.18f;
    internal const float PresentationFloat0Point34f = 0.34f;
    internal const float PresentationFloat0Point82f = 0.82f;
    internal const float PresentationFloat0Point22f = 0.22f;
    internal const float PresentationFloat0Point88f = 0.88f;
    internal const float PresentationFloat420Point0f = 420.0f;
    internal const float PresentationFloat52Point0f = 52.0f;
    internal const int PresentationInt1 = 1;
    internal const int PresentationInt14 = 14;
    internal const int PresentationInt18 = 18;
    internal const int PresentationInt20 = 20;
    internal const int PresentationInt32 = 32;
    internal const int PresentationInt120 = 120;
}

internal sealed partial class RuntimeSettingsView : CanvasLayer
{
    private static readonly Color Amber = new(
        RuntimeSettingsViewNumericContracts.PresentationFloat0Point92f,
        RuntimeSettingsViewNumericContracts.PresentationFloat0Point74f,
        RuntimeSettingsViewNumericContracts.PresentationFloat0Point18f);
    private static readonly Color Green = new(
        RuntimeSettingsViewNumericContracts.PresentationFloat0Point34f,
        RuntimeSettingsViewNumericContracts.PresentationFloat0Point82f,
        RuntimeSettingsViewNumericContracts.PresentationFloat0Point22f);
    private RuntimeSettingsState _settings = null!;
    private float _configuredRadiansPerPixel;
    private LineEdit _scale = null!;
    private Label _effective = null!;
    private bool _dismissed;
    private bool _previousPause;

    internal event Action? CloseRequested;

    internal void Configure(
        RuntimeSettingsState settings,
        float configuredRadiansPerPixel)
    {
        _settings = settings;
        _configuredRadiansPerPixel = configuredRadiansPerPixel;
        _ = settings.ApplyMouseSensitivity(configuredRadiansPerPixel);
        Name = "OpenNVRuntimeSettings";
        Layer = RuntimeSettingsViewNumericContracts.PresentationInt120;
        ProcessMode = ProcessModeEnum.Always;
    }

    public override void _Ready()
    {
        _previousPause = GetTree().Paused;
        var background = new ColorRect
        {
            Color = new Color(
                Colors.Black,
                RuntimeSettingsViewNumericContracts.PresentationFloat0Point88f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        background.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        AddChild(background);

        var center = new CenterContainer();
        center.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        AddChild(center);
        var stack = new VBoxContainer
        {
            CustomMinimumSize = new Vector2(
                RuntimeSettingsViewNumericContracts.PresentationFloat420Point0f,
                RuntimeSettingsViewNumericContracts.PresentationFloat52Point0f),
            Alignment = BoxContainer.AlignmentMode.Center,
        };
        stack.AddThemeConstantOverride(
            "separation",
            RuntimeSettingsViewNumericContracts.PresentationInt18);
        center.AddChild(stack);

        stack.AddChild(Label("OPENNV OPTIONS", RuntimeSettingsViewNumericContracts.PresentationInt32, Amber));
        stack.AddChild(Label(
            $"CONFIGURED MOUSE LOOK  {_configuredRadiansPerPixel.ToString("G6", CultureInfo.InvariantCulture)} RAD/PIXEL",
            RuntimeSettingsViewNumericContracts.PresentationInt14,
            Green));
        var editor = new HBoxContainer();
        stack.AddChild(editor);
        editor.AddChild(AdjustButton("DecreaseSensitivity", "-", -0.1f));
        _scale = new LineEdit
        {
            Name = "MouseSensitivityScale",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            Text = _settings.MouseSensitivityScale.ToString("R", CultureInfo.InvariantCulture),
            PlaceholderText = "Positive mouse-look multiplier",
        };
        editor.AddChild(_scale);
        editor.AddChild(AdjustButton("IncreaseSensitivity", "+", 0.1f));
        _effective = Label(string.Empty, RuntimeSettingsViewNumericContracts.PresentationInt14, Green);
        stack.AddChild(_effective);
        RefreshEffective();

        var apply = Button("APPLY");
        apply.Name = "ApplyRuntimeSettings";
        apply.Pressed += ApplyText;
        stack.AddChild(apply);
        var restore = Button("RESTORE CONFIGURED DEFAULT");
        restore.Name = "RestoreRuntimeSettings";
        restore.Pressed += () =>
        {
            _scale.Text = RuntimeSettingsState.NeutralMouseSensitivityScale.ToString(
                "G6",
                CultureInfo.InvariantCulture);
            ApplyText();
        };
        stack.AddChild(restore);
        var done = Button("DONE");
        done.Name = "CloseRuntimeSettings";
        done.Pressed += Dismiss;
        stack.AddChild(done);
        _scale.GrabFocus();
        GetTree().Paused = true;
    }

    public override void _UnhandledInput(InputEvent inputEvent)
    {
        if (inputEvent.IsActionPressed("ui_cancel") ||
            inputEvent is InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.Escape })
        {
            GetViewport().SetInputAsHandled();
            Dismiss();
        }
    }

    public override void _ExitTree()
    {
        if (!_dismissed) GetTree().Paused = _previousPause;
    }

    private Button AdjustButton(string name, string caption, float step)
    {
        var button = Button(caption);
        button.Name = name;
        button.CustomMinimumSize = new Vector2(60, 52);
        button.Pressed += () =>
        {
            if (!float.TryParse(_scale.Text, NumberStyles.Float, CultureInfo.InvariantCulture, out var current) ||
                !float.IsFinite(current) || current <= 0) current = _settings.MouseSensitivityScale;
            var next = current + step;
            if (next <= 0 || !float.IsFinite(next)) return;
            _scale.Text = next.ToString("G6", CultureInfo.InvariantCulture);
            _effective.Text = "Press Apply to save this multiplier.";
        };
        return button;
    }

    internal void Dismiss()
    {
        if (_dismissed) return;
        _dismissed = true;
        GetTree().Paused = _previousPause;
        CloseRequested?.Invoke();
    }

    private void ApplyText()
    {
        if (!float.TryParse(
                _scale.Text,
                NumberStyles.Float,
                CultureInfo.InvariantCulture,
                out var scale) || !float.IsFinite(scale) || scale <= 0 ||
            !float.IsFinite(_configuredRadiansPerPixel * scale))
        {
            _effective.Text = "Enter a finite positive multiplier. No changes saved.";
            return;
        }
        try
        {
            _settings.SetMouseSensitivityScale(scale);
            RefreshEffective();
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            _effective.Text = "Could not save settings. Previous value retained.";
            GD.PushError($"OPENNV_SETTINGS_WRITE_FAILED {error.Message}");
        }
    }

    private void RefreshEffective() =>
        _effective.Text =
            $"EFFECTIVE  {_settings.ApplyMouseSensitivity(_configuredRadiansPerPixel).ToString("G6", CultureInfo.InvariantCulture)} RAD/PIXEL  •  SAVED";

    private static Button Button(string text)
    {
        var button = new Button
        {
            Text = text,
            CustomMinimumSize = new Vector2(
                RuntimeSettingsViewNumericContracts.PresentationFloat420Point0f,
                RuntimeSettingsViewNumericContracts.PresentationFloat52Point0f),
        };
        button.AddThemeColorOverride("font_color", Amber);
        button.AddThemeFontSizeOverride("font_size", RuntimeSettingsViewNumericContracts.PresentationInt20);
        return button;
    }

    private static Label Label(string text, int fontSize, Color color)
    {
        var label = new Label { Text = text };
        label.AddThemeColorOverride("font_color", color);
        label.AddThemeFontSizeOverride("font_size", fontSize);
        label.AddThemeColorOverride("font_outline_color", Colors.Black);
        label.AddThemeConstantOverride("outline_size", RuntimeSettingsViewNumericContracts.PresentationInt1);
        return label;
    }
}
