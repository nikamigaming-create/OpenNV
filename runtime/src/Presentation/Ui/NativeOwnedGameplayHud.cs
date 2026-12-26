using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed record NativeHudTarget(string Action, string Name, string? Lock);
internal sealed record NativeHudAmmo(int Loaded, int Reserve);

internal partial class NativeOwnedGameplayHud : Control
{
    private readonly NativeOwnedMenuTree _tiles;
    private readonly FalloutPluginStack _compassRecords;
    private readonly bool _showReticle;
    private readonly XElement _reticle, _info, _prompt, _name;
    private readonly Func<NativeHudTarget?> _target;
    private readonly Func<bool> _shown;
    private readonly Func<FalloutPlayerControlState> _controls;
    private FalloutPlayerControlState? _lastControls;
    private readonly Func<GameplayVitals>? _vitals;
    private readonly XElement? _hp, _ap, _hpMeter, _apMeter;
    private GameplayVitals? _lastVitals;
    private readonly Func<NativeHudAmmo?>? _ammunition;
    private readonly Func<string?>? _notice;
    private readonly XElement? _ammo, _warning;
    private NativeHudAmmo? _lastAmmo;
    private string? _lastNotice;
    private NativeHudTarget? _last;
    private readonly FalloutUiComponentStore? _scriptUi;
    private long _uiRevision = -1;
    internal string? Error { get; private set; }
    internal string? TargetError { get; private set; }
    internal object State => new
    {
        visible = Visible,
        target = _last,
        vitals = _lastVitals,
        ammo = _lastAmmo,
        notice = _lastNotice,
        error = Error,
        targetError = TargetError,
        compass = _lastCompass,
        compassError = _compassError,
        compassBlinkError = _compassBlinkError,
        compassPresentationBoundary = "native-pool-slot-reassignment,source-ui-clock-join-and-final-pixels-unverified",
        scriptUiRevision = _uiRevision,
        sourceControls = _lastControls,
        condition = _lastCondition,
        conditionError = _conditionError,
        status = _lastStatus,
        statusError = _statusError,
        experience = _lastExperience,
        experienceError = _experienceError,
        statusBoundary = "places-of-foe,stealth,radiation,limbs,hit-marks,armor-icons-and-needs-are-our-own;breath-ring-stands-in-for-its-model",
        conditionBoundary = "ammo-abbreviation-offset,opacity-and-warning-cadence-unverified",
        conditionArrow = _conditionArrows is null ? null : new
        {
            position = new[] { _tiles.Number(_conditionArrows, "x"), _tiles.Number(_conditionArrows, "y") },
            size = new[] { _tiles.Number(_conditionArrows, "width"), _tiles.Number(_conditionArrows, "height") },
            visible = _tiles.Number(_conditionArrows, "visible") > 0
        },
        hitPointsVisible = _hp is not null && _tiles.Number(_hp, "visible") > 0,
        actionPointsVisible = _ap is not null && _tiles.Number(_ap, "visible") > 0,
        reticleVisible = _tiles.Number(_reticle, "visible") > 0,
        rolloverVisible = _tiles.Number(_info, "visible") > 0,
        source = "HUDMainMenu/ReticleCenter/Info/HitPoints/ActionPoints/compass_window"
    };

    internal NativeOwnedGameplayHud(FalloutPluginStack records, string activateKey, Func<NativeHudTarget?> target, Func<bool> shown,
        Func<GameplayVitals>? vitals = null, Func<NativeHudAmmo?>? ammunition = null, Func<string?>? notice = null,
        FalloutUiComponentStore? scriptUi = null, Func<FalloutPlayerControlState>? controls = null,
        Func<float, OpenNV.Runtime.World.Cells.FalloutCompassFrame>? compass = null,
        Func<NativeHudCondition?>? condition = null, bool showReticle = true, Func<NativeHudStatus?>? status = null)
    {
        _compassRecords = records;
        Name = "HUDMainMenuGameplay";
        MouseFilter = MouseFilterEnum.Ignore;
        ProcessMode = ProcessModeEnum.Always;
        _showReticle = showReticle;
        _target = target;
        _shown = shown;
        _vitals = vitals;
        _ammunition = ammunition;
        _notice = notice;
        _scriptUi = scriptUi;
        _compassSnapshot = compass;
        _controls = controls ?? (() => FalloutPlayerControlState.AllEnabled);
        var source = FalloutMenuXml.Expand(FalloutMenuXml.Read("menus/main/hud_main_menu.xml")).Elements("menu").Single();
        var menu = new XElement(source.Name, source.Attributes(),
            source.Elements().Where(element => element.Attribute("name") is null).Select(element => new XElement(element)));
        XElement Branch(string name)
        {
            var declaration = source.Elements().SingleOrDefault(element => (string?)element.Attribute("name") == name)
                ?? throw new InvalidDataException($"HUDMainMenu is missing the required {name} branch.");
            var tile = new XElement(declaration);
            menu.Add(tile);
            return tile;
        }
        _reticle = Branch("ReticleCenter");
        _info = Branch("Info");
        XElement Template(string name, XElement parent)
        {
            var tile = new XElement(source.Elements("template").Single(element => (string?)element.Attribute("name") == name).Elements().Single());
            parent.Add(tile);
            return tile;
        }
        var crosshair = Template("template_reticle_center", _reticle);
        _prompt = _info.Elements().Single(element => (string?)element.Attribute("name") == "justify_center_hotrect");
        _name = Template("template_justify_center_text", _info);
        _tiles = new(menu, setting => FalloutGameSettingStrings.Read(records, setting), scriptUi);
        _tiles.Bind(menu, "visible", 1);
        _tiles.Bind(_reticle, "locus", 1);
        _tiles.Bind(_info, "locus", 1);
        _tiles.Bind(crosshair, "x", -32);
        _tiles.Bind(crosshair, "y", -32);
        _tiles.Bind(_prompt, "_y", 0);
        _tiles.Bind(_prompt, "user0", 0);
        _tiles.BindText(_prompt, "_PCButtonText", activateKey);
        _tiles.Bind(_name, "y", 45);
        _tiles.Bind(_info, "visible", 0);
        if (vitals is not null)
        {
            (_hp, _hpMeter) = Meter("HitPoints", "sHitPointsShort", false);
            (_ap, _apMeter) = Meter("ActionPoints", "sActionPointsShort", true);
            if (ammunition is not null)
            {
                _ammo = Template("template_justify_right_text", _ap);
                _tiles.Bind(_ammo, "x", 315);
                _tiles.Bind(_ammo, "y", 80);
                _tiles.Bind(_ammo, "visible", 0);
                _tiles.Bind(_ammo, "alpha", 255);
            }
        }
        // The FO3 HUD has a condition meter without New Vegas' arrow overlay.
        // Honor an installed HUD which supplies the overlay on either engine.
        var wantsArrows = !records.IsStandaloneFallout3 ||
            source.Elements().Any(element => (string?)element.Attribute("name") == "CNDArrows");
        InitializeMeterDetails(records, Template, condition,
            condition is not null && _ap is not null && wantsArrows ? Branch("CNDArrows") : null);
        if (notice is not null)
        {
            _warning = Template("template_justify_center_text", menu);
            _tiles.Bind(_warning, "visible", 0);
            _tiles.Bind(_warning, "alpha", 255);
            _tiles.Bind(_warning, "y", 55);
        }
        if (compass is not null && _hp is not null) InitializeCompass(source, _hp);
        InitializeStatus(records, menu, Branch, Template, status);
        InitializeNewVegasStatus(source, Branch);
        InitializeBreath(source);
        (XElement Branch, XElement Meter) Meter(string branchName, string labelSetting, bool right)
        {
            var branch = Branch(branchName);
            _tiles.Bind(branch, "locus", 1);
            var label = Template("template_justify_right_text", branch);
            _tiles.Bind(label, "visible", 1);
            _tiles.Bind(label, "alpha", 255);
            _tiles.Bind(label, "x", right ? 315 : 53);
            _tiles.Bind(label, "y", 8);
            _tiles.Text[label] = FalloutGameSettingStrings.Read(records, labelSetting);
            var meter = Template("template_meter", branch);
            _tiles.Bind(meter, "_OriginalX", right ? 326 : 20);
            _tiles.Bind(meter, "y", 41);
            _tiles.Bind(meter, "brightness", 175);
            BindMeter(meter, 1, right, 0);
            return (branch, meter);
        }
        SetMeta("opennv_ui_source", "menus/main/hud_main_menu.xml; source-Info-and-reticle-templates");
        SetMeta("opennv_ui_unverified", "retail-placement,compass-unbound-classes-in-state,combat-effects");
    }
    public override void _Ready() { Layout(); }
    private NativeViewportLayout? _viewportLayout;
    public override void _EnterTree() => _viewportLayout = new(this, Layout);
    public override void _ExitTree() => _viewportLayout?.Dispose();
    private void Layout()
    {
        var pixels = GetViewportRect().Size;
        var scale = pixels.Y / 960;
        Scale = Vector2.One * scale;
        Size = _tiles.Screen = pixels / scale;
        _tiles.ResolutionConverter = 1 / scale;
        _tiles.Bind(_reticle, "x", Size.X / 2);
        _tiles.Bind(_reticle, "y", Size.Y / 2);
        _tiles.Bind(_info, "x", Size.X / 2);
        _tiles.Bind(_info, "y", Size.Y / 2 + 72);
        if (_warning is not null) _tiles.Bind(_warning, "x", Size.X / 2);
        if (_hp is not null && _ap is not null)
        {
            LayoutMeterBranches(pixels);
            LayoutStatus();
        }
        _tiles.ValidateDrawing();
        QueueRedraw();
    }
    public override void _Process(double delta)
    {
        if (Error is not null) return;
        try
        {
            Visible = _shown();
            if (!Visible) return;
            UpdateCompass();
            AdvanceCompassBlink((float)delta);
            UpdateCondition();
            UpdateStatus((float)delta);
            UpdateBreath();
            UpdateExperience();
            var controls = _controls();
            if (controls != _lastControls)
            {
                _lastControls = controls;
                // DisablePlayerControls' movement flag suppresses HP, AP and
                // the reticle. Rollover text independently owns the Info branch.
                var movementVisible = controls.Movement ? 1 : 0;
                _tiles.Bind(_reticle, "visible", _showReticle ? movementVisible : 0);
                if (_hp is not null) _tiles.Bind(_hp, "visible", movementVisible);
                if (_ap is not null) _tiles.Bind(_ap, "visible", movementVisible);
                QueueRedraw();
            }
            if (_scriptUi is not null && _uiRevision != _scriptUi.Revision)
            {
                _uiRevision = _scriptUi.Revision;
                _tiles.ValidateDrawing();
                QueueRedraw();
            }
            var ammo = _ammunition?.Invoke();
            if (_ammo is not null && ammo != _lastAmmo)
            {
                _lastAmmo = ammo;
                _tiles.Bind(_ammo, "visible", ammo is null ? 0 : 1);
                _tiles.Text[_ammo] = ammo is null ? "" : $"{ammo.Loaded}/{ammo.Reserve}";
                QueueRedraw();
            }
            var notice = _notice?.Invoke();
            if (_warning is not null && notice != _lastNotice)
            {
                _lastNotice = notice;
                _tiles.Bind(_warning, "visible", notice is null ? 0 : 1);
                _tiles.Text[_warning] = notice ?? "";
                QueueRedraw();
            }
            var vitals = _vitals?.Invoke();
            if (vitals is not null && vitals != _lastVitals)
            {
                vitals.Validate();
                _lastVitals = vitals;
                BindMeter(_hpMeter!, vitals.ExactHitPoints / vitals.MaximumHitPoints, false, vitals.HitPoints > 0 ? 1 : 0);
                BindMeter(_apMeter!, vitals.ExactActionPoints / vitals.MaximumActionPoints, true, 0);
                QueueRedraw();
            }
            // The movement control also disables world activation. A ray hit
            // cannot advertise Talk/Take/Open while that action is unavailable.
            var target = controls.Movement && controls.RolloverText ? ReadTarget() : null;
            if (target == _last) return;
            _last = target;
            _tiles.Bind(_info, "visible", target is null ? 0 : 1);
            _tiles.Bind(_prompt, "visible", target is null ? 0 : 1);
            _tiles.Text[_prompt] = target?.Action ?? "";
            _tiles.Text[_name] = target is null ? "" : target.Name + (target.Lock is { } locked ? "\n" + locked : "");
            _tiles.ValidateDrawing();
            QueueRedraw();
        }
        catch (Exception error)
        {
            Error = error.Message;
            GD.PushError($"OPENNV_GAMEPLAY_HUD_FAIL {error.Message}");
        }
    }

    private NativeHudTarget? ReadTarget()
    {
        try
        {
            var target = _target();
            TargetError = null;
            return target;
        }
        catch (Exception error)
        {
            // A failed source interaction must not advertise an action. It also
            // must not retire HP/AP or every later, unrelated target's prompt.
            // Keep the divergence observable until a target resolves normally.
            if (TargetError != error.Message) GD.PushError($"OPENNV_GAMEPLAY_HUD_TARGET_FAIL {error.Message}");
            TargetError = error.Message;
            return null;
        }
    }
    public override void _Draw()
    {
        if (Error is not null) return;
        try
        {
            _tiles.Draw(this, DrawsUpright);
            DrawBreath();
        }
        catch (Exception error)
        {
            Error = error.Message;
            GD.PushError($"OPENNV_GAMEPLAY_HUD_FAIL {error.Message}");
        }
    }
}
