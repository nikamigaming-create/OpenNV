using Godot;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.OpenXR;

/// <summary>Tracked presentation/input adapter for the ordinary native player.</summary>
internal sealed partial class NativeXrRig : Node3D
{
    private readonly RuntimeConfiguration _configuration;
    private readonly Dictionary<string, bool> _buttons = [];
    private readonly NativeXrCanvas _canvas;
    internal Gameplay.Settings.TtwVrPreferences? Preferences { get; set; }
    private RuntimeNativePlayer? _player;
    private bool _snapReady = true;
    private int _stableFrames;
    private bool _calibrated;
    private bool _rightInputReady;
    private bool _pointerPressed;
    private float _previousHeadHeight;
    internal XROrigin3D Origin { get; }
    internal XRCamera3D Camera { get; }
    internal XRController3D LeftGrip { get; }
    internal XRController3D RightGrip { get; }
    internal XRController3D RightAim { get; }
    internal Vector2 Movement { get; private set; }
    internal bool JumpRequested { get; private set; }
    internal bool Sprint { get; private set; }
    internal int TrackedFrames { get; private set; }
    internal int SnapTurns { get; private set; }
    internal float MaximumSnapPivotError { get; private set; }
    internal Func<bool>? Modal { get; set; }
    internal Func<bool>? GameplayCanvasVisible { get; set; }
    internal Func<bool>? StackSelectionVisible { get; set; }
    internal Func<bool>? GridLocomotionActive { get; set; }
    internal bool PreserveCanvasParents
    {
        get => _canvas.PreserveCanvasParents;
        set => _canvas.PreserveCanvasParents = value;
    }
    internal Action<Transform3D, bool>? GridPoint { get; set; }
    internal Action<Key>? GridCommand { get; set; }
    private Func<Transform3D, bool, bool, Vector3?>? _pointAtPipBoy;
    internal Func<Transform3D, bool, bool, Vector3?>? PointAtPipBoy
    {
        get => _pointAtPipBoy;
        set
        {
            if (Equals(_pointAtPipBoy, value)) return;
            _pointAtPipBoy = value;
            // A trigger or stick held over the UI cannot become a world action
            // when that surface closes or changes during an equipment rebuild.
            _rightInputReady = false;
            _pointerPressed = false;
            _snapReady = false;
            WorldPointer = false;
            if (_player is { } player && IsInstanceValid(player))
            {
                player.XrFire(false);
                player.XrReleaseGrab();
            }
        }
    }
    internal Action<Transform3D>? PoseWristDevice { get; set; }
    internal Action<float, double>? ScrollPipBoy { get; set; }
    internal Action<bool>? SetPipBoyHeld { get; set; }
    internal Func<bool>? CanFocusPipBoy { get; set; }
    internal Action? MenuRequested { get; set; }
    internal void CancelModal() => _canvas.Cancel();
    internal void AddModal(CanvasLayer layer) => _canvas.AddModal(layer);
    internal bool WorldPointer { get; private set; }
    internal object State => new
    {
        mode = "native-owned-openxr",
        calibrated = _calibrated,
        boardRequested = BoardRequested,
        boardActive = BoardActive,
        trackedFrames = TrackedFrames,
        referenceSpace = Pose(Origin),
        head = Pose(Camera),
        left = Pose(LeftGrip),
        right = Pose(RightGrip),
        aim = Pose(RightAim),
        leftTracked = LeftGrip.GetHasTrackingData(),
        rightTracked = RightGrip.GetHasTrackingData(),
        movement = new[] { Movement.X, Movement.Y },
        snapTurns = SnapTurns,
        maximumSnapPivotErrorMeters = MaximumSnapPivotError,
        canvas = _canvas.State,
        pipBoyInput = new { requestedFocus = _pipBoyRequestedFocus, activation = "left-X-tap-toggle", failure = _pipBoyInputFailure },
        hands = "owned-gloves-and-hand-skins; analog-grip-trigger-and-thumb-touch",
        physicalAcceptance = "pending"
    };
    private static object Pose(Node3D node) => new
    {
        position = new[] { node.GlobalPosition.X, node.GlobalPosition.Y, node.GlobalPosition.Z },
        rotation = new[] { node.GlobalBasis.GetRotationQuaternion().X, node.GlobalBasis.GetRotationQuaternion().Y,
            node.GlobalBasis.GetRotationQuaternion().Z, node.GlobalBasis.GetRotationQuaternion().W }
    };

    internal NativeXrRig(RuntimeConfiguration configuration)
    {
        Name = "NativeOpenXR";
        ProcessMode = ProcessModeEnum.Always;
        ProcessPriority = -100;
        _configuration = configuration;
        Origin = new XROrigin3D { Name = "TrackingOrigin", WorldScale = configuration.Xr.WorldScale, Current = true };
        AddChild(Origin);
        Camera = new XRCamera3D { Name = "TrackedHead", Current = true, Near = .03f, Far = configuration.Player.CameraFarMeters };
        Camera.CullMask &= ~OpenNV.Runtime.World.Actors.RuntimeNativePlayerActor.SelfHeadLayer;
        Origin.AddChild(Camera);
        LeftGrip = Controller("LeftGrip", "left_hand", "grip");
        RightGrip = Controller("RightGrip", "right_hand", "grip");
        RightAim = Controller("RightAim", "right_hand", "aim");
        _canvas = new(Camera);
        AddChild(_canvas);
    }
    private XRController3D Controller(string name, string tracker, string pose)
    {
        var controller = new XRController3D { Name = name, Tracker = tracker, Pose = pose, ProcessPriority = -200 };
        Origin.AddChild(controller);
        return controller;
    }
    public override void _EnterTree()
    {
        _pipBoyToggleRequested = false;
        _pipBoyRequestedFocus = false;
        GetTree().NodeAdded += RouteCanvas;
    }
    public override void _ExitTree()
    {
        try
        {
            if (PointAtPipBoy is not null) SetPipBoyHeld?.Invoke(false);
        }
        finally
        {
            PointAtPipBoy = null;
            GetTree().NodeAdded -= RouteCanvas;
        }
    }
    private void RouteCanvas(Node node)
    {
        if (node is not CanvasLayer layer || layer.Name.ToString() is "FirstPersonLayer" or "NativePipBoyLayer") return;
        // Reuse the actual menu nodes and their event owners. No duplicate UI
        // state, screen scraping, desktop focus or OS pointer injection.
        if (layer.GetViewport() != GetViewport()) return;
        if (PreserveCanvasParents)
        {
            // Establish the layout target before the screen's Configure()
            // sizes the controls. This path never reparents during entry.
            _canvas.Admit(layer, true);
            return;
        }
        Callable.From(() =>
        {
            if (IsInstanceValid(layer) && !layer.IsQueuedForDeletion())
                _canvas.Admit(layer, layer is OpenNV.Runtime.Presentation.Ui.NativeGamebryoMovie);
        }).CallDeferred();
    }
    internal void Attach(RuntimeNativePlayer player)
    {
        _player = player;
        Reparent(player, false);
        Transform = Transform3D.Identity;
        Origin.Position = Vector3.Zero;
        _calibrated = false;
        _stableFrames = 0;
        Camera.MakeCurrent();
    }
    private bool Edge(string key, bool value)
    {
        var edge = value && !_buttons.GetValueOrDefault(key);
        _buttons[key] = value;
        return edge;
    }
    public override void _Process(double delta)
    {
        var head = XRServer.GetTracker(NativeXrActions.Head) as XRPositionalTracker;
        var pose = head?.GetPose(NativeXrActions.DefaultPose);
        var tracked = pose?.HasTrackingData == true;
        if (tracked) TrackedFrames++;
        if (_player is not null && !_calibrated && tracked)
        {
            var height = Camera.Position.Y;
            _stableFrames = height > .3f && MathF.Abs(height - _previousHeadHeight) < .02f ? _stableFrames + 1 : 0;
            _previousHeadHeight = height;
            if (_stableFrames >= _configuration.Xr.EyeHeightCalibrationTrackedFrames)
            {
                Origin.Position = new(-Camera.Position.X, _configuration.Xr.DesiredEyeHeightMeters - height, -Camera.Position.Z);
                _calibrated = true;
                GD.Print($"OPENNV_NATIVE_XR_CALIBRATED sourceHeight={height:R} desired={_configuration.Xr.DesiredEyeHeightMeters:R}");
            }
        }
        var left = LeftGrip.GetHasTrackingData();
        var right = RightGrip.GetHasTrackingData();
        var aimTracked = RightAim.GetHasTrackingData();
        if (!tracked || !right || !aimTracked)
        {
            _player?.XrReleaseGrab();
            _rightInputReady = false;
        }
        else if (RightGrip.GetFloat(NativeXrActions.Fire) < _configuration.Xr.ActionThreshold && !RightGrip.IsButtonPressed(NativeXrActions.Reload) && !RightGrip.IsButtonPressed(NativeXrActions.Grab))
            _rightInputReady = true;
        if (Edge("menu", LeftGrip.IsButtonPressed(NativeXrActions.Menu) || RightGrip.IsButtonPressed(NativeXrActions.Menu)))
        {
            if (_player?.VatsMenuActive == true || left && right && LeftGrip.IsButtonPressed(NativeXrActions.Sprint))
                _player?.XrVats();
            else if (CombatWheelOpen?.Invoke() == true)
            {
                CloseCombatWheel?.Invoke(false);
                _heldWheel = null;
                _rightInputReady = false;
                _snapReady = false;
            }
            else MenuRequested?.Invoke();
        }
        if (GridLocomotionActive is null) AdvanceCombatWheels(tracked, left, right, delta);
        // Keep the pointer press which opened the list out of the menu.
        var selecting = StackSelectionVisible?.Invoke() == true;
        var modal = selecting || (Modal?.Invoke() ?? _player is null);
        var inventory = Edge("grid-inventory", left && LeftGrip.IsButtonPressed(NativeXrActions.Save));
        if (ClassicPanel is not null)
        {
            var show = _classicControls;
            if (modal || !tracked || ClassicSubject?.Invoke() is null) show = false;
            else if (inventory && (_classicControls || LeftGrip.IsButtonPressed(NativeXrActions.Sprint)))
            {
                show = !show;
                inventory = false;
            }
            if (show != _classicControls)
            {
                _classicControls = show;
                _rightInputReady = false;
                ClassicPanel(show);
            }
            modal |= show;
        }
        if (modal) _player?.XrReleaseGrab();
        UpdateBoard(tracked, left, right, modal, aimTracked, delta);
        var stick = left ? LeftGrip.GetVector2(NativeXrActions.Move) : Vector2.Zero;
        var gridMovement = _player is null && GridLocomotionActive?.Invoke() == true;
        Movement = tracked && (_calibrated || gridMovement) && !modal && stick.Length() >= _configuration.Xr.MovementDeadzone ? stick.LimitLength() : Vector2.Zero;
        Sprint = left && LeftGrip.IsButtonPressed(NativeXrActions.Sprint);
        JumpRequested |= Edge("jump", left && LeftGrip.IsButtonPressed(NativeXrActions.Jump)) && !modal;
        SamplePipBoyInput(tracked && left);
        WorldPointer = right && !modal && PointAtPipBoy is null && RightGrip.GetFloat(NativeXrActions.Activate) >= _configuration.Xr.ActionThreshold;
        var fire = right && _rightInputReady && RightGrip.GetFloat(NativeXrActions.Fire) >= _configuration.Xr.ActionThreshold;
        _pointerPressed = fire;
        var fireEdge = Edge("fire", fire);
        _player?.XrFire(!BoardActive && fire && !modal && PointAtPipBoy is null && !WorldPointer);
        var gameplayCanvas = GameplayCanvasVisible?.Invoke() == true;
        _canvas.SetScale(Preferences?.Current.UiScale ?? 100);
        _canvas.Present(modal && PointAtPipBoy is null, (modal || gameplayCanvas) && PointAtPipBoy is null, tracked);
        if (PointAtPipBoy is null && (modal || gameplayCanvas)) _canvas.Point(RightAim, CombatWheelOpen?.Invoke() != true && right && RightAim.GetHasTrackingData(), CombatWheelOpen?.Invoke() != true && fire);
        else if (PointAtPipBoy is null && fireEdge)
        {
            if (!BoardActive && WorldPointer) _player?.XrActivate();
        }
        _boardPointing = BoardActive && _tracking && _rightInputReady && !modal &&
            PointAtPipBoy is null && !(gameplayCanvas && _canvas.BlocksWorldPointer);
        if (!BoardPointing || _player is { HexViewActive: false })
        {
            _boardInputs.Clear();
            if (_boardPointer is not null) _boardPointer.Visible = false;
        }
        else if (fireEdge && _player is not null && _boardInputs.Count == 0)
            _boardInputs.Enqueue((RightAim.GlobalTransform, WorldPointer));
        if (GridLocomotionActive is not null)
        {
            // Sample held buttons even over menus, so closing a panel never
            // synthesizes another action from the press which dismissed it.
            var stop = Edge("grid-stop", left && LeftGrip.IsButtonPressed(NativeXrActions.Jump));
            var hand = Edge("grid-hand", right && RightGrip.IsButtonPressed(NativeXrActions.Grab));
            var magazine = Edge("grid-reload", right && RightGrip.IsButtonPressed(NativeXrActions.Reload));
            if (gridMovement && tracked && !modal && PointAtPipBoy is null && GridLocomotionActive())
            {
                if (inventory) GridCommand?.Invoke(Key.I);
                else if (stop) GridCommand?.Invoke(Key.Space);
                else if (hand && _rightInputReady) GridCommand?.Invoke(Key.B);
                else if (magazine && _rightInputReady) GridCommand?.Invoke(Key.R);
                else if (fireEdge && aimTracked && !_canvas.BlocksWorldPointer)
                    GridPoint?.Invoke(RightAim.GlobalTransform, WorldPointer);
            }
        }
        if (Edge("grab", right && aimTracked && _rightInputReady && RightGrip.IsButtonPressed(NativeXrActions.Grab)) &&
            !BoardActive && !modal && _player?.VatsExecuting != true && PointAtPipBoy is null) _player?.XrToggleGrab();
        var reload = right && _rightInputReady && RightGrip.IsButtonPressed(NativeXrActions.Reload);
        if (_buttons.GetValueOrDefault("reload") != reload && PointAtPipBoy is null && !modal) _player?.XrReload(reload, WorldPointer);
        _buttons["reload"] = reload;
        var rawTurn = RightGrip.GetVector2(NativeXrActions.Turn).X;
        var turn = tracked && right && !modal && _player?.VatsExecuting != true && PointAtPipBoy is null ? rawTurn : 0;
        if (right && MathF.Abs(rawTurn) <= _configuration.Xr.SnapTurnResetThreshold) _snapReady = true;
        var smooth = Preferences?.Current.Smooth == true;
        var degrees = smooth ? Preferences!.Current.SmoothDegrees(turn, _configuration.Xr.MovementDeadzone, delta) :
            _snapReady && MathF.Abs(turn) >= _configuration.Xr.SnapTurnActivationThreshold ?
                MathF.Sign(turn) * _configuration.Xr.SnapTurnDegrees : 0;
        if ((_player is not null && _calibrated || gridMovement) && degrees != 0)
        {
            if (BoardActive) TurnBoard(-Mathf.DegToRad(degrees));
            else
            {
                var before = Camera.GlobalPosition;
                var pivot = gridMovement ? (Node3D)Origin : _player!;
                pivot.RotateY(-Mathf.DegToRad(degrees));
                var correction = before - Camera.GlobalPosition;
                correction.Y = 0;
                // Rotate the reference space about the HMD, preserving room offset.
                var referenceSpace = gridMovement ? Origin : (Node3D)this;
                referenceSpace.GlobalPosition += correction;
                MaximumSnapPivotError = MathF.Max(MaximumSnapPivotError, new Vector2(Camera.GlobalPosition.X - before.X, Camera.GlobalPosition.Z - before.Z).Length());
            }
            if (!smooth)
            {
                SnapTurns++;
                _snapReady = false;
            }
        }
        // User VR policy: no floating gameplay HUD. Menus remain stereo world
        // surfaces; the wrist device runs without pausing the world or headset.
        ClassicPose?.Invoke(delta);
        _canvas.Scroll(right && PointAtPipBoy is null && modal && CombatWheelOpen?.Invoke() != true ? RightGrip.GetVector2(NativeXrActions.Turn).Y : 0, delta);
        ScrollPipBoy?.Invoke(right && PointAtPipBoy is not null ? RightGrip.GetVector2(NativeXrActions.Turn).Y : 0, delta);
    }
    internal bool ConsumeJump()
    {
        var value = JumpRequested;
        JumpRequested = false;
        return value;
    }
    internal void PublishWristInput()
    {
        PoseWristDevice?.Invoke(Camera.GlobalTransform);
        // Script controls can change after the earlier XR input callback.
        SamplePipBoyInput(LeftGrip.GetHasTrackingData());
        var aim = RightAim.GlobalTransform;
        var tracked = RightGrip.GetHasTrackingData() && RightAim.GetHasTrackingData();
        if (PointAtPipBoy is { } pointAtPipBoy)
        {
            var hit = pointAtPipBoy(aim, tracked, _pointerPressed);
            _player?.PublishXrWristRay(tracked, aim, hit);
        }
    }
}
