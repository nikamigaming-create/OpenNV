using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerController
{
    private RuntimeNativePlayerActor? _trackedArms;

    private void BindTrackedArms()
    {
        if (_trackedArms is { } old)
        {
            old.Visible = false;
            old.QueueFree();
            _trackedArms = null;
        }
        if (_body is null)
        {
            _world.ReportPresentationFailure("Tracked hands require the selected appearance's first-person source.");
            return;
        }

        var arms = _body.TrackedArms();
        try
        {
            if (arms.Error is { } error) throw new NotSupportedException(error);
            arms.SetViewPolicy(true, false);
            arms.EnableTrackedArms();
            arms.ProcessMode = ProcessModeEnum.Always;
            AddChild(arms);
            _trackedArms = arms;
            GD.Print("OPENNV_CLASSIC_XR_ARMS bound=true rig=source-first-person");
        }
        catch
        {
            arms.Free();
            throw;
        }
    }

    internal void PublishTrackedArms(NativeXrRig rig, double delta)
    {
        if (_trackedArms is not { } arms || !IsInsideTree()) return;
        var left = rig.LeftGrip;
        var right = rig.RightGrip;
        // Poses are world transforms in metres. Both observer hands use
        // the same source wrist, elbow and finger solution as the native
        // XR player. The map actor keeps its separate authoritative hex.
        arms.PoseTrackedArms(delta, rig.Camera.GlobalTransform, left.GlobalTransform, right.GlobalTransform,
            left.GetHasTrackingData(), right.GetHasTrackingData(),
            left.GetFloat(NativeXrActions.PipBoy), right.GetFloat(NativeXrActions.Activate),
            left.GetFloat(NativeXrActions.FingerTrigger), right.GetFloat(NativeXrActions.Fire),
            left.IsButtonPressed(NativeXrActions.ThumbTouch), right.IsButtonPressed(NativeXrActions.ThumbTouch),
            weaponHeld: false);
    }
}
