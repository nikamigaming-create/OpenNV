using Godot;
using OpenNV.Runtime.Presentation.OpenXR;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Guns;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerController
{
    private RuntimeNativePlayerActor? _trackedArms;

    private bool _trackedItem;

    private void BindTrackedArms()
    {
        ForgetGun();
        _trackedItem = false;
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
            arms.ProcessMode = ProcessModeEnum.Always;
            if (_body.HeldCopy() is { } held)
            {
                var handling = GunHandling.For(held.Item.Model);
                arms.EnableTrackedArms(held.Model, held.Item.Pose is { } pose ? Path.GetFileNameWithoutExtension(pose) : null,
                    held.Item.Grip is { } grip ? Path.GetFileNameWithoutExtension(grip) : null, held.Item.Socket, held.Other, held.Item.Covers,
                    handling?.Seat is { } seat ? GunHandling.Three(seat) : Vector3.Zero, handling?.Trigger is { } pull ? GunHandling.Three(pull.Pivot) + Vector3.Down * .01f : null);
                _trackedItem = true;
            }
            else arms.EnableTrackedArms();
            AddChild(arms);
            _trackedArms = arms;
            if (_body.HeldItem is { } item && arms.TrackedItem is { } model) BindGun(model, item, arms.LeftTrackedArm);
            GD.Print("OPENNV_CLASSIC_XR_ARMS bound=true rig=source-first-person");
        }
        catch
        {
            _trackedArms = null;
            _trackedItem = false;
            arms.Free();
            throw;
        }
    }

    internal void PublishTrackedArms(NativeXrRig rig, double delta)
    {
        if (_trackedArms is not { } arms || !IsInsideTree()) return;
        var left = rig.LeftGrip;
        var right = rig.RightGrip;
        // The hand lies on what it holds, where the gun had it last.
        var holding = _gun is { Visible: true, OtherPalm: { } palm } && arms.LeftTrackedArm is { } other ? other.HandTarget(palm) : (Transform3D?)null;
        // Poses are world transforms in metres. Both observer hands use
        // the same source wrist, elbow and finger solution as the native
        // XR player. The map actor keeps its separate authoritative hex.
        arms.PoseTrackedArms(delta, rig.Camera.GlobalTransform, left.GlobalTransform, right.GlobalTransform,
            left.GetHasTrackingData(), right.GetHasTrackingData(),
            left.GetFloat(NativeXrActions.PipBoy), right.GetFloat(NativeXrActions.Activate),
            left.GetFloat(NativeXrActions.FingerTrigger), right.GetFloat(NativeXrActions.Fire),
            left.IsButtonPressed(NativeXrActions.ThumbTouch), right.IsButtonPressed(NativeXrActions.ThumbTouch),
            weaponHeld: _trackedItem, _trackedItem ? rig.RightAim.GlobalBasis : null, leftContact: holding);
        AdvanceGun(rig, delta);
    }
}
