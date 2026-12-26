using Godot;

namespace OpenNV.Runtime.World.Cells;

internal enum TacticalAction { Inventory, Stats, Data, Use, Vats, Eye, Center, Grid, Pip, Options }

internal partial class RuntimeNativePlayer
{
    internal bool HexPresentation { get; set; }
    internal Func<NativeHexSurvey?>? ReadHexSurvey { get; init; }
    internal Func<IEnumerable<CharacterBody3D>>? HexActors { get; init; }
    internal NativeHexBoard? HexBoard { get; private set; }
    internal float HexDistance => Math.Max(2.5f, _hexDistance * (.55f + .45f * _growthScale));
    /// <summary>Where the top of the hex view points, clockwise from the world's north, in radians.</summary>
    internal float HexBearing => -_hexYaw;
    internal Vector3 HexFocus => GlobalPosition + _hexPan;
    private Camera3D? _hexCamera;
    private AudioListener3D? _hexListener;
    private NativeHexSurvey? _survey;
    private CancellationTokenSource? _surveyCancellation;
    private Task<NativeHexFloor>? _surveyTask;
    private Vector3? _hexTarget;
    private float _hexDistance = 8;
    private float _hexYaw;
    private float _hexPitch = .95f;
    private Vector3 _hexPan;
    private bool _hexSuspended;
    private float _hexBestDistance;
    private float _hexStalled;
    internal TacticalGridPreference GridDisplay { get; } = new();
    private bool? _hexCutaway;
    private bool _hexCutPublished;
    private Vector2? _hexClick, _hexPointer, _hexFire, _hexFace;
    private float _orbitTravel;
    private bool _hexPointerVisible;
    private bool _hexOrbit, _hexDrag;
    internal float CutHeight => (_hexCutaway ?? HexInterior?.Invoke() ?? _survey?.Exterior == false) ? HexFocus.Y + 1.94f : float.MaxValue;

    // Losing permission to walk or opening a menu does not change the player's
    // projection. The first authored camera still runs before control is granted.
    internal bool HexWorldView => _xr is not null ? _xr.BoardActive : HexPresentation && !_hexSuspended &&
        (_sourceCamera is null || FurnitureActive) &&
        (ResumeHexProjection || _movementEnabled && !_modalInput || _hexCamera?.Current == true || _dialogueViewTarget is not null) &&
        !VatsMenuActive && !VatsExecuting && !FatigueOwnsPose && !_aiming && IsDefeated?.Invoke() != true;
    internal bool HexViewActive => HexWorldView && _movementEnabled && !_modalInput && !FurnitureActive && _sourceCamera is null &&
        !VatsMenuActive && !VatsExecuting && !FatigueOwnsPose && IsDefeated?.Invoke() != true;
    private bool HexCanLook => HexWorldView && (_movementEnabled || _lookingEnabled) && !_modalInput &&
        !FurnitureActive && _sourceCamera is null;
    private float _talkBlend;
    private Vector3 _talkPoint;
    private float? _talkYaw;

    private float HorizontalDistance(Vector3 target) =>
        new Vector2(target.X - GlobalPosition.X, target.Z - GlobalPosition.Z).Length();

    private void RetireSurvey()
    {
        _surveyCancellation?.Cancel();
        _surveyCancellation?.Dispose();
        _surveyCancellation = null;
        _surveyTask = null;
        _survey = null;
        HexBoard?.Dispose();
        HexBoard = null;
        _hexTarget = null;
        _hexClick = _hexFire = _hexFace = null;
    }

    private void UpdateSurvey()
    {
        var survey = ReadHexSurvey?.Invoke();
        if (!ReferenceEquals(survey, _survey))
        {
            RetireSurvey();
            if (survey is null) return;
            _survey = survey;
            _surveyCancellation = new();
            var cancellation = _surveyCancellation.Token;
            var minUp = Mathf.Cos(FloorMaxAngle);
            var spacing = Math.Max(.35f, _growthScale);
            // Only source geometry is touched off the main thread. The result
            // is published only while the same set of cells is still resident.
            _surveyTask = Task.Run(() =>
            {
                var floor = new NativeHexFloor(spacing);
                survey.Navigation.AddHexSurfaces(floor, survey.Cells, survey.Unit, minUp, cancellation);
                foreach (var land in survey.Land)
                {
                    cancellation.ThrowIfCancellationRequested();
                    var geometry = Content.RuntimeNativeLandscapeTransportBuilder.Prepare(land, survey.Unit);
                    floor.RefineTerrain(geometry.Faces, minUp, cancellation);
                }
                floor.FindBorders(cancellation);
                return floor;
            }, cancellation);
        }
        if (_surveyTask is not { IsCompleted: true } ready) return;
        _surveyTask = null;
        if (ready.Exception is { } error)
        {
            GD.PushError($"OPENNV_HEX_SURVEY_FAILED {error.GetBaseException().Message}");
            return;
        }
        if (!ready.IsCanceled) SetHexFloor(ready.Result);
    }

    internal void SetHexFloor(NativeHexFloor floor)
    {
        HexBoard?.Dispose();
        HexBoard = new(this, floor);
        GD.Print($"OPENNV_HEX_FLOOR tiles={floor.Count} spacing={floor.Spacing:R} columns={floor.Columns} cells={_survey?.Cells.Count} exterior={_survey?.Exterior}");
    }

    private void ResetHexFocus()
    {
        _hexPan = Vector3.Zero;
        _hexYaw = (IsInsideTree() ? GlobalBasis : Basis).Orthonormalized().GetEuler().Y;
    }

    internal void LeaveHexMap()
    {
        _hexPointer = null;
        HexBoard?.ClearHover();
    }

    internal bool HexGridVisible => GridDisplay.Visible;
    internal bool ToddlerView => _playerPolicy?.Invoke().PlayerToddler == true;
    internal bool HexCanInspect => CanUsePipBoyButton;
    internal bool HexCanActivate => _activationEnabled;
    internal bool HexCanTarget => SourceControls.Fighting && _vatsVitals is not null;

    internal void TacticalCommand(TacticalAction action)
    {
        if (!HexViewActive) return;
        switch (action)
        {
            case TacticalAction.Options:
                OpenPauseMenu?.Invoke();
                break;
            case TacticalAction.Pip when HexCanInspect:
                OpenPipBoy?.Invoke();
                break;
            case TacticalAction.Center:
                ResetHexFocus();
                break;
            case TacticalAction.Grid:
                GridDisplay.Cycle();
                break;
            case TacticalAction.Stats when HexCanInspect:
                OpenPipBoyPage?.Invoke(Gameplay.State.FalloutPipBoyPage.Stats);
                break;
            case TacticalAction.Inventory when HexCanInspect:
                OpenPipBoyPage?.Invoke(Gameplay.State.FalloutPipBoyPage.Items);
                break;
            case TacticalAction.Data when HexCanInspect:
                OpenPipBoyPage?.Invoke(Gameplay.State.FalloutPipBoyPage.Data);
                break;
            case TacticalAction.Vats when HexCanTarget:
                OpenVats();
                break;
            case TacticalAction.Use when HexCanActivate:
                var accepted = TryActivateLiveObject();
                if (!accepted) RejectActivation();
                GD.Print($"OPENNV_NATIVE_PLAYER_ACTION action=activate accepted={accepted} source=console");
                break;
            case TacticalAction.Eye:
                ToggleTacticalMode();
                break;
        }
    }

    private void ToggleTacticalMode()
    {
        var active = HexWorldView;
        HexPresentation = true;
        _hexSuspended = active;
        _thirdPersonMode = false;
        PublishThirdPersonCamera();
        UpdateHexView();
    }

    private bool HexPointerInput(InputEvent input)
    {
        // Desktop shortcuts yield to a configured control, even when its
        // gameplay action is temporarily unavailable or its alias is missing.
        if (input is InputEventKey binding && SourceOwnsKey(binding)) return false;
        // F6 selects the desktop presentation, including during a forced
        // first-person quest. F still follows the source POV permission.
        if (input is InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.F6 } &&
            !VatsMenuActive && !VatsExecuting && !FatigueOwnsPose && !_aiming && IsDefeated?.Invoke() != true)
        {
            ToggleTacticalMode();
            return true;
        }
        if (!HexCanLook || _weaponTriggerHeld || _hexCamera?.Current != true) return false;
        if (input is InputEventKey { Pressed: true, Echo: false } key)
        {
            switch (key.PhysicalKeycode)
            {
                case Key.Home:
                    ResetHexFocus();
                    return true;
                case Key.G:
                    GridDisplay.Cycle();
                    return true;
                case Key.R when key.CtrlPressed:
                    _hexCutaway = CutHeight == float.MaxValue;
                    return true;
            }
        }
        if (input is InputEventMouseMotion motion)
        {
            _hexPointer = motion.Position;
            if (_hexOrbit)
            {
                _orbitTravel += motion.Relative.Length();
                _hexYaw -= motion.Relative.X * .006f;
                _hexPitch = Math.Clamp(_hexPitch + motion.Relative.Y * .006f, .35f, 1.48f);
            }
            else if (_hexDrag)
            {
                var height = Math.Max(1, GetViewport().GetVisibleRect().Size.Y);
                var scale = 2 * HexDistance * Mathf.Tan(Mathf.DegToRad(_hexCamera.Fov) * .5f) / height;
                _hexPan -= new Basis(Vector3.Up, _hexYaw) * new Vector3(motion.Relative.X, 0,
                    motion.Relative.Y / Mathf.Sin(_hexPitch)) * scale;
            }
            return true;
        }
        if (input is not InputEventMouseButton mouse) return false;
        _hexPointer = mouse.Position;
        if (!_movementEnabled && mouse.Pressed && mouse.ButtonIndex != MouseButton.Left)
            _manualSceneCamera = true;
        switch (mouse.ButtonIndex)
        {
            case MouseButton.Left:
                if (HexViewActive && mouse.Pressed && !_hexDrag && !_hexOrbit)
                {
                    _hexFace = null;
                    _hexClick = mouse.ShiftPressed ? null : mouse.Position;
                    _hexFire = mouse.ShiftPressed ? mouse.Position : null;
                }
                return true;
            case MouseButton.Middle:
                _hexDrag = mouse.Pressed;
                return true;
            case MouseButton.Right:
                if (mouse.Pressed) _orbitTravel = 0;
                else if (_hexOrbit && !_hexDrag && _orbitTravel < 3 && HexViewActive)
                {
                    _hexFace = mouse.Position;
                    _hexClick = _hexFire = null;
                }
                _hexOrbit = mouse.Pressed;
                return true;
            case MouseButton.WheelUp or MouseButton.WheelDown:
                if (mouse.Pressed && mouse.CtrlPressed)
                    GridDisplay.Resize(mouse.ButtonIndex == MouseButton.WheelUp ? 1 : -1);
                else if (mouse.Pressed)
                    _hexDistance = Math.Clamp(_hexDistance * (mouse.ButtonIndex == MouseButton.WheelDown ? 1.16f : 1f / 1.16f), 2.5f, 30f);
                return true;
            default: return false;
        }
    }

    private Vector3 HexDirection(Vector3 input, bool allowed, float delta)
    {
        var click = _hexClick;
        var fire = _hexFire;
        var face = _hexFace;
        _hexClick = _hexFire = _hexFace = null;
        if (click is not null) _hexPointer = null;
        if (!allowed || !HexViewActive)
        {
            if (_hexTarget.HasValue || HexBoard?.Remaining > 0) HexBoard?.Cancel();
            _hexTarget = null;
            return allowed ? input : Vector3.Zero;
        }
        UpdateSurvey();
        var camera = _xr?.Camera ?? _hexCamera;
        if (camera?.Current != true || HexBoard is null) return Vector3.Zero;
        var ceiling = CutHeight;
        NativeHexRay? pointerRay, clickRay, fireRay;
        if (_xr is { BoardActive: true } rig)
        {
            (pointerRay, clickRay, fireRay) = rig.ReadBoardRays(ceiling);
            rig.DisplayBoardPointer(pointerRay is { } ray ? HexBoard.AimPoint(ray) : null);
        }
        else
        {
            pointerRay = NativeHexRay.Screen(camera, _hexOrbit || _hexDrag ? null : _hexPointer, ceiling);
            clickRay = NativeHexRay.Screen(camera, click, ceiling);
            fireRay = NativeHexRay.Screen(camera, fire, ceiling);
            // Turning has no interaction or weapon side effects. A drag orbits
            // the observer independently, even if the pointer ends at its start.
            if (NativeHexRay.Screen(camera, face, ceiling) is { } facing &&
                HexBoard.AimPoint(facing) is { } landmark && FaceHexTarget(landmark, turnOnly: true))
            {
                HexBoard.Cancel();
                _hexTarget = null;
                return Vector3.Zero;
            }
        }
        if (fireRay is { } shot)
        {
            // Shift-click picks an aim point only. Use the ordinary actor
            // camera, trigger, muzzle trace, ammunition and hit callbacks.
            HexBoard.Cancel();
            _hexTarget = null;
            if (SourceControls.Fighting && _firstPerson?.Weapon is not null && !_weaponTriggerHeld &&
                HexBoard.AimPoint(shot) is { } point && FaceHexTarget(point))
            {
                GD.Print($"OPENNV_HEX_TRIGGER point={point} drawn={_weaponHandling?.Drawn}");
                try { SetWeaponTrigger(true); }
                finally { SetWeaponTrigger(false); }
            }
            return Vector3.Zero;
        }
        if (!IsOnFloor() && (Velocity.Y > 0 ||
            !NativeCharacterStep.TrySupport(this, GlobalPosition, PhysicalStepHeight, out _, _stepQueries ??= new(this))))
        {
            // Keep an admitted descent moving across the short loss of
            // contact between treads. No new step starts while airborne.
            _hexClick = click;
            if (HexBoard.OffGrid && _hexTarget is null) return input;
            if (_hexTarget is not { } goal || Velocity.Y > 0 || goal.Y >= GlobalPosition.Y ||
                goal.Y + PhysicalStepHeight + HexBoard.Floor.Spacing < GlobalPosition.Y) return Vector3.Zero;
            var fall = goal - GlobalPosition;
            fall.Y = 0;
            return fall.LengthSquared() < .00001f ? Vector3.Zero : fall.Normalized();
        }
        if (_hexTarget is { } previous)
        {
            var remaining = HorizontalDistance(previous);
            if (remaining < _hexBestDistance - .001f)
            {
                _hexBestDistance = remaining;
                _hexStalled = 0;
            }
            else _hexStalled += delta;
            if (_hexStalled > .30f || !CollisionResident)
            {
                HexBoard.Stalled();
                _hexStalled = 0;
            }
        }
        var next = HexBoard.Tick(HexFocus, _xr?.BoardDistance ?? HexDistance, GridDisplay.Visible, pointerRay, clickRay, input);
        if (next != _hexTarget)
        {
            _hexStalled = 0;
            _hexBestDistance = float.MaxValue;
        }
        _hexTarget = next;
        if (StackPicker?.Visible == true) return Vector3.Zero;
        // Off the board the same camera-relative stick and keyboard input
        // still drives the capsule, including a deliberate jump. A surveyed
        // landing returns control to the normal one-hex step on the next tick.
        if (next is not { } target) return HexBoard.OffGrid ? input : Vector3.Zero;
        var direction = target - GlobalPosition;
        direction.Y = 0;
        if (direction.LengthSquared() < .00001f) return Vector3.Zero;
        if (SourceControls.Looking)
            Rotation = new(0, Mathf.Atan2(-direction.X, -direction.Z), 0);
        return direction.Normalized();
    }

    private void ClearHexCutaway()
    {
        if (!_hexCutPublished) return;
        RenderingServer.GlobalShaderParameterSet(CutPlane, Vector4.Zero);
        RenderingServer.GlobalShaderParameterSet(CutSubject, Vector4.Zero);
        RenderingServer.GlobalShaderParameterSet(CutPartner, Vector4.Zero);
        _hexCutPublished = false;
    }

    internal void UpdateHexView()
    {
        if (_xr is { BoardActive: true } rig)
        {
            CheckHexOrigin();
            rig.FollowBoard(HexFocus);
            if (!HexViewActive)
            {
                _hexTarget = null;
                HexBoard?.Hide();
                rig.DisplayBoardPointer(null);
            }
            if (_hexCutaway != false) PublishHexCutaway(rig.Camera.GlobalPosition);
            else ClearHexCutaway();
            return;
        }
        if (!HexWorldView)
        {
            _talkBlend = _panelOffset = 0;
            _talkYaw = _shotYaw = null;
            _scenePartner = null;
            _hexTarget = null;
            _hexClick = _hexFire = _hexFace = _hexPointer = null;
            _hexDrag = _hexOrbit = false;
            ClearHexCutaway();
            if (_hexPointerVisible && !_modalInput && !VatsMenuActive && _movementEnabled && _sourceCamera is null)
            {
                if (DisplayServer.GetName() != "headless") Input.MouseMode = Input.MouseModeEnum.Captured;
                _hexPointerVisible = false;
            }
            if (_hexCamera is not null)
            {
                if (_hexListener?.IsCurrent() == true) _hexListener.ClearCurrent();
                if (_hexCamera.Current) _camera.MakeCurrent();
                HexBoard?.Hide();
            }
            return;
        }
        if (DisplayServer.GetName() != "headless" && Input.MouseMode != Input.MouseModeEnum.Visible)
            Input.MouseMode = Input.MouseModeEnum.Visible;
        _hexPointerVisible = true;
        if (_hexCamera is null)
        {
            _hexCamera = new Camera3D
            {
                Name = "HexCamera",
                TopLevel = true,
                Fov = 46,
                Far = _camera.Far,
                Near = _camera.Near,
                CullMask = _selfCameraSourceMask
            };
            AddChild(_hexCamera);
            _hexListener = new AudioListener3D { Name = "HexPlayerListener" };
            _camera.AddChild(_hexListener);
            ResetHexFocus();
        }
        CheckHexOrigin();
        if (!HexViewActive && (_survey is null || _surveyTask is not null)) UpdateSurvey();
        var pivot = HexFocus + Vector3.Up * .38f;
        var basis = new Basis(Vector3.Up, _hexYaw) * new Basis(Vector3.Right, -_hexPitch);
        var distance = HexDistance;
        if (!HexViewActive)
        {
            _hexClick = _hexFire = _hexFace = _hexPointer = null;
            _hexTarget = null;
            if (!HexCanLook) _hexOrbit = _hexDrag = false;
            HexBoard?.Hide();
        }
        ComposeHexShot(ref basis, ref pivot, ref distance);
        var eye = pivot + basis.Z * distance;
        _hexCamera.GlobalTransform = new(basis, eye);
        if (_camera.Current) _hexCamera.MakeCurrent();
        if (_hexCamera.Current && !_hexListener!.IsCurrent()) _hexListener.MakeCurrent();
        if (_hexCamera.Current && _hexCutaway != false)
            PublishHexCutaway(eye);
        else ClearHexCutaway();
    }
}
