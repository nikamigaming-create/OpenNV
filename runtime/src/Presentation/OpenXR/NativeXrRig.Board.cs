using Godot;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.OpenXR;

internal sealed partial class NativeXrRig
{
    // Keep the reference space upright and at its calibrated scale. Moving
    // the observer above the floor must not pitch the real tracked head or
    // put the player's collision body at the observer's location.
    internal bool BoardRequested { get; set; }
    internal bool BoardActive { get; private set; }
    internal Func<Vector3?>? ClassicSubject { get; set; }
    internal Action<bool>? ClassicViewChanged { get; set; }
    internal Action<double>? ClassicPose { get; set; }
    internal Action<bool>? ClassicPanel { get; set; }
    private bool _classicControls;
    private Transform3D _eyeTransform;
    private Basis _boardBasis;
    private Vector3 _roomCenter;
    private float _distance = 5.25f;
    internal float BoardDistance => _distance;
    private bool _tracking, _boardPointing;
    private readonly Queue<(Transform3D Aim, bool Fire)> _boardInputs = new();
    private NativeXrPointer? _boardPointer;
    internal bool BoardPointing => BoardActive && _tracking && _boardPointing;

    private void SetBoard(bool active, Vector3 subject)
    {
        if (active == BoardActive) return;
        _boardInputs.Clear();
        _boardPointing = false;
        _snapReady = _rightInputReady = JumpRequested = false;
        Movement = Vector2.Zero;
        _player?.XrFire(false);
        _player?.XrReleaseGrab();
        if (active)
        {
            _eyeTransform = Transform;
            var back = Camera.GlobalBasis.Z;
            back.Y = 0;
            if (back.LengthSquared() < .001f) back = GlobalBasis.Z;
            _boardBasis = Basis.LookingAt(-back.Normalized(), Vector3.Up);
            _roomCenter = ToLocal(Camera.GlobalPosition);
            TopLevel = true;
            _boardPointer ??= AddBoardPointer();
        }
        else
        {
            _boardPointer!.Visible = false;
            // Board travel can turn the character through 180 degrees.
            // Rejoin its position without dragging the tracking space around
            // with that turn. Physical head rotation stays relative to the rig.
            var observer = GlobalBasis;
            TopLevel = false;
            Transform = _eyeTransform;
            GlobalBasis = observer;
            if (_player is null) GlobalPosition = subject;
        }
        BoardActive = active;
        if (active) FollowBoard(subject);
        _player?.ChangeTrackedView(active);
        ClassicViewChanged?.Invoke(active);
        SetMeta("opennv_tracked_hex", active);
        GD.Print($"OPENNV_XR_VIEW hex={active} tracked={_tracking} eye={Camera.GlobalPosition} subject={subject}");
    }

    private NativeXrPointer AddBoardPointer()
    {
        var pointer = new NativeXrPointer { Name = "BoardPointer", Visible = false };
        AddChild(pointer);
        return pointer;
    }

    internal void FollowBoard(Vector3 subject)
    {
        if (!BoardActive) return;
        // Only the mount follows the subject. Head translation, lean, yaw
        // and the stereoscopic projection continue to come from OpenXR.
        GlobalTransform = new(GlobalBasis, Mount(subject, _boardBasis, GlobalBasis, _roomCenter, _distance));
    }

    internal static Vector3 Mount(Vector3 subject, Basis orbit, Basis room, Vector3 center, float distance) =>
        subject + orbit.Z * distance + Vector3.Up * (1.25f + distance * .435f) - room * center;

    private void UpdateBoard(bool tracked, bool left, bool right, bool modal, bool aimTracked, double delta)
    {
        _tracking = tracked && aimTracked && right;
        var switchView = Edge("switch-view", right && RightGrip.IsButtonPressed(NativeXrActions.Grab));
        var subject = _player?.GlobalPosition ?? ClassicSubject?.Invoke();
        if (subject is null) return;
        if (!modal && _tracking && PointAtPipBoy is null && (_player?.CanChangeTrackedView ?? true))
        {
            if (switchView && left && LeftGrip.IsButtonPressed(NativeXrActions.Sprint) && _rightInputReady)
                BoardRequested = !BoardRequested;
            if (_player is null || _calibrated) SetBoard(BoardRequested, subject.Value);
        }
        if (!BoardActive) return;
        if (!modal && _tracking && PointAtPipBoy is null)
        {
            var zoom = RightGrip.GetVector2(NativeXrActions.Turn).Y;
            if (Math.Abs(zoom) >= _configuration.Xr.MovementDeadzone)
                _distance = Math.Clamp(_distance - (float)delta * zoom * 5, 2.6f, 14);
        }
        else
        {
            _boardInputs.Clear();
            _boardPointer!.Visible = false;
        }
        FollowBoard(subject.Value);
    }

    private void TurnBoard(float radians)
    {
        var turn = new Basis(Vector3.Up, radians);
        _boardBasis = turn * _boardBasis;
        GlobalBasis = turn * GlobalBasis;
        if ((_player?.GlobalPosition ?? ClassicSubject?.Invoke()) is { } subject) FollowBoard(subject);
    }

    internal (NativeHexRay? Pointer, NativeHexRay? Click, NativeHexRay? Fire) ReadBoardRays(float ceiling)
    {
        if (!BoardPointing)
        {
            _boardInputs.Clear();
            return default;
        }
        var aim = RightAim.GlobalTransform;
        var pointer = NativeHexRay.Trace(aim.Origin, -aim.Basis.Z, 40, ceiling);
        if (!_boardInputs.TryDequeue(out var request)) return (pointer, null, null);
        var ray = NativeHexRay.Trace(request.Aim.Origin, -request.Aim.Basis.Z, 40, ceiling);
        return request.Fire ? (pointer, null, ray) : (pointer, ray, null);
    }

    internal void DisplayBoardPointer(Vector3? contact)
    {
        if (_boardPointer is null) return;
        var aim = RightAim.GlobalTransform;
        _boardPointer.Publish(BoardPointing && contact is not null, aim,
            contact is { } point ? aim.Origin.DistanceTo(point) : 0, null);
    }
}
