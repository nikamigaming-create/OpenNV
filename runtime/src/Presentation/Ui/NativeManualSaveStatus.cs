using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeManualSaveStatus(Action cancel, Action dismiss) : Control
{
    private Label _status = null!;
    private Button _cancel = null!;
    private RuntimeManualSaveReceipt? _receipt;
    private ulong _changed;
    private double _visibleSeconds;
    private bool _released;

    public override void _Ready()
    {
        Name = "ManualSaveStatus";
        ProcessMode = ProcessModeEnum.Always;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;
        var source = RuntimeLiveContentSource.Current;
        var ink = new Color(source?.Game == RuntimeLiveContentSource.FalloutNewVegasGame ? "f3b850" : "84ef50");
        if (source is not null)
        {
            var font = NativeBitmapFontAsset.Read(FalloutInstallationSettings.Read(source), 3);
            Theme = NativeHold.Keep(new Theme { DefaultFont = font.CreateFontFile(), DefaultFontSize = 22 });
        }
        var row = new HBoxContainer
        {
            Alignment = BoxContainer.AlignmentMode.End,
            MouseFilter = MouseFilterEnum.Ignore
        };
        AddChild(row);
        row.SetAnchorsAndOffsetsPreset(LayoutPreset.TopWide);
        row.OffsetLeft = 24;
        row.OffsetRight = -24;
        row.OffsetTop = 28;
        var panel = new PanelContainer { MouseFilter = MouseFilterEnum.Ignore };
        panel.AddThemeStyleboxOverride("panel", NativeHold.Keep(new StyleBoxFlat
        {
            BgColor = new Color("10150fed"),
            BorderColor = ink,
            BorderWidthLeft = 3,
            ContentMarginLeft = 14,
            ContentMarginRight = 14,
            ContentMarginTop = 8,
            ContentMarginBottom = 8
        }));
        row.AddChild(panel);
        var body = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        body.AddThemeConstantOverride("separation", 16);
        panel.AddChild(body);
        _status = new Label { MouseFilter = MouseFilterEnum.Ignore };
        _status.AddThemeColorOverride("font_color", ink);
        body.AddChild(_status);
        _cancel = new Button { Name = "CancelSave", Text = "Cancel", Flat = true, FocusMode = FocusModeEnum.None };
        _cancel.AddThemeColorOverride("font_color", ink);
        _cancel.Pressed += cancel;
        body.AddChild(_cancel);
        if (_receipt is not null) ShowReceipt(_receipt);
    }

    internal void ShowReceipt(RuntimeManualSaveReceipt receipt)
    {
        _receipt = receipt;
        if (_status is null) return;
        _released = false;
        _status.Text = RuntimeManualSaveFeedback.Describe(receipt);
        var pending = receipt.Disposition == "pending";
        // The world keeps running while dialogue finishes. A waiting
        // notification must never eat the walk, camera, or dialogue input.
        MouseFilter = pending && receipt.Preparation is not null ? MouseFilterEnum.Stop : MouseFilterEnum.Ignore;
        _cancel.Visible = pending && receipt.Preparation?.Phase != RuntimeManualSavePreparationPhase.Writing;
        _changed = Time.GetTicksMsec();
        _visibleSeconds = pending ? 0 : receipt.Disposition == "failed" ? 5 : 2;
        Modulate = Colors.White;
    }

    public override void _Process(double delta)
    {
        if (_released || _visibleSeconds <= 0) return;
        var remaining = _visibleSeconds - (Time.GetTicksMsec() - _changed) * .001;
        Modulate = new Color(1, 1, 1, (float)Math.Clamp(remaining / .28, 0, 1));
        if (remaining > 0) return;
        _released = true;
        dismiss();
    }

    public override void _UnhandledInput(InputEvent input)
    {
        if (_receipt?.Disposition != "pending" ||
            input is not InputEventKey { Pressed: true, Echo: false } key ||
            key.PhysicalKeycode != Key.Escape && key.Keycode != Key.Escape) return;
        GetViewport().SetInputAsHandled();
        if (_receipt.Preparation?.Phase != RuntimeManualSavePreparationPhase.Writing) cancel();
    }
}
