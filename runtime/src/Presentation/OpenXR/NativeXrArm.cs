using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.OpenXR;

/// <summary>One anatomical arm on the player's existing source skeleton.</summary>
internal sealed partial class NativeXrArm
{
    private Skeleton3D _skeleton;
    private readonly int _upper, _forearm, _hand, _foreTwist, _upperTwist;
    private readonly Transform3D _gripFromHand;
    private Transform3D? _aimFromHand;
    private readonly (int Bone, int Input, Transform3D Open, Transform3D Closed, Transform3D Held)[] _fingers;
    private readonly Dictionary<int, Transform3D> _around;
    private readonly float _upperLength, _forearmLength;
    private readonly float[] _amounts = new float[3];
    private Transform3D? _lastTrackedGrip;
    private Basis? _lastTrackedAim;
    private float _reachError, _shoulderShift;
    private float _targetReachError;
    internal float WristErrorMeters { get; private set; }
    private bool _tracked;
    internal bool Left { get; }
    internal Transform3D HandTarget(Transform3D grip, Basis? aim = null)
        => aim is { } basis && _aimFromHand is { } attachment ? new Transform3D(basis, grip.Origin) * attachment : grip * _gripFromHand;
    internal Transform3D GripFromHand(Transform3D hand, bool aiming = false)
        => hand * (aiming ? _aimFromHand ?? _gripFromHand : _gripFromHand).AffineInverse();
    internal Transform3D SourceGrip(bool aiming = false) => GripFromHand(_skeleton.GetBoneGlobalPose(_hand), aiming);
    internal bool CanReach(Transform3D hand)
        => ReachLimit(hand).Error <= .001f;

    /// <summary>The same arm on bones of its own, standing as it stands now, for working out holds beside the game. Whoever asked for it lets it go.</summary>
    internal NativeXrArm Apart()
    {
        var bones = new Skeleton3D { Transform = _skeleton.Transform };
        for (var bone = 0; bone < _skeleton.GetBoneCount(); bone++)
        {
            bones.AddBone(_skeleton.GetBoneName(bone));
            bones.SetBoneRest(bone, _skeleton.GetBoneRest(bone));
        }
        for (var bone = 0; bone < _skeleton.GetBoneCount(); bone++)
        {
            bones.SetBoneParent(bone, _skeleton.GetBoneParent(bone));
            bones.SetBonePose(bone, _skeleton.GetBonePose(bone));
        }
        var apart = (NativeXrArm)MemberwiseClone();
        apart._skeleton = bones;
        apart._elbowSide = null;
        return apart;
    }

    internal void LetGo() => _skeleton.Free();

    internal void ResetTracking()
    {
        _lastTrackedGrip = null;
        _lastTrackedAim = null;
        _tracked = false;
        _reachError = 0;
        _targetReachError = 0;
        _shoulderShift = 0;
        _elbowSide = null;
        _strained = _posed = false;
        WristErrorMeters = 0;
    }

    internal Transform3D ConstrainHandTarget(Transform3D hand)
    {
        var constrained = ReachLimit(hand);
        _targetReachError = constrained.Error;
        return constrained.Pose;
    }
    private (Transform3D Pose, float Error) ReachLimit(Transform3D hand)
    {
        var local = _skeleton.GlobalTransform.AffineInverse() * hand;
        var shoulder = ShoulderFrame * _skeleton.GetBoneGlobalRest(_upper).Origin;
        var offset = local.Origin - shoulder;
        var distance = offset.Length();
        var reach = Math.Clamp(distance, MathF.Abs(_upperLength - _forearmLength) + .001f, _upperLength + _forearmLength + .15f - .001f);
        local.Origin = shoulder + (distance > .00001f ? offset / distance : Vector3.Down) * reach;
        return (_skeleton.GlobalTransform * local, MathF.Abs(distance - reach));
    }
    internal object State => new
    {
        side = Left ? "left" : "right",
        tracked = _tracked,
        grip = _amounts[0],
        trigger = _amounts[1],
        thumb = _amounts[2],
        reachErrorMeters = Math.Max(_reachError, _targetReachError),
        wristErrorMeters = WristErrorMeters,
        shoulderShiftMeters = _shoulderShift,
        forearmTwistDegrees = Joints.Twist,
        wristFlexDegrees = Joints.Flex,
        wristLeanDegrees = Joints.Lean,
        refusedTurnDegrees = Joints.Refused,
        refusedMoveMeters = _refusedMove,
        calibration = "openxr-grip-palmar-normal-v3;weapon-source-muzzle-to-tracked-aim-v2",
        lossPolicy = "hold-last-valid-grip; input-disabled"
    };

    internal NativeXrArm(RuntimeNativeNifSkeleton source, bool left, Transform3D[] closed, Basis? sourceAim = null)
    {
        Left = left;
        _skeleton = source.Node;
        var prefix = left ? "Bip01 L " : "Bip01 R ";
        _upper = source.BoneIndex(prefix + "UpperArm");
        _forearm = source.BoneIndex(prefix + "Forearm");
        _hand = source.BoneIndex(prefix + "Hand");
        _foreTwist = source.BoneIndex(prefix + "ForeTwist");
        _upperTwist = source.BoneIndex(left ? "Bip01 LUpArmTwistBone" : "Bip01 RUpArmTwistBone");
        if (_skeleton.GetBoneParent(_foreTwist) != _forearm || _skeleton.GetBoneParent(_upperTwist) != _upper)
            throw new InvalidDataException("Source arm twist helpers do not belong to their anatomical segments.");
        var shoulder = _skeleton.GetBoneGlobalRest(_upper).Origin;
        var elbow = _skeleton.GetBoneGlobalRest(_forearm).Origin;
        var wrist = _skeleton.GetBoneGlobalRest(_hand);
        _upperLength = shoulder.DistanceTo(elbow);
        _forearmLength = elbow.DistanceTo(wrist.Origin);
        var middle = _skeleton.GetBoneGlobalRest(source.BoneIndex(prefix + "Finger2")).Origin;
        var index = _skeleton.GetBoneGlobalRest(source.BoneIndex(prefix + "Finger1")).Origin;
        var little = _skeleton.GetBoneGlobalRest(source.BoneIndex(prefix + "Finger4")).Origin;
        var skeletonFromGrip = GripFrame(wrist.Origin, middle, index, little, left);
        _gripFromHand = skeletonFromGrip.AffineInverse() * wrist;
        if (sourceAim is { } aim)
        {
            var palmInHand = wrist.AffineInverse() * skeletonFromGrip.Origin;
            wrist = _skeleton.GetBoneGlobalPose(_hand);
            skeletonFromGrip = new(aim.Orthonormalized(), wrist * palmInHand);
            _aimFromHand = skeletonFromGrip.AffineInverse() * wrist;
        }
        _fingers = Enumerable.Range(0, _skeleton.GetBoneCount()).Select(bone =>
        {
            var name = _skeleton.GetBoneName(bone).ToString();
            var input = !name.StartsWith(prefix, StringComparison.Ordinal) ? -1 :
                name[prefix.Length..].StartsWith("Thumb", StringComparison.Ordinal) ? 2 :
                name[prefix.Length..].StartsWith("Finger1", StringComparison.Ordinal) ? 1 :
                name[prefix.Length..].StartsWith("Finger", StringComparison.Ordinal) ? 0 : -1;
            return (Bone: bone, Input: input, Open: _skeleton.GetBoneRest(bone), Closed: closed[bone], Held: _skeleton.GetBonePose(bone));
        }).Where(value => value.Input >= 0).ToArray();
        // The authored fist is empty and drives the thumb through the fingers. This one closes round what the player really has in hand.
        _around = Close(NativeXrSolid.Handle(_gripFromHand.AffineInverse(), left), false);
    }

    internal static Transform3D GripFrame(Vector3 wrist, Vector3 middle, Vector3 index, Vector3 little, bool left)
    {
        // OpenXR grip -Z runs across the curled fingers, little to index.
        // +X points away from the left palm and into the right palm. The
        // metacarpal direction is not grip-forward (nor controller aim).
        var along = (middle - wrist).Normalized();
        var across = (index - little).Normalized();
        // The normal must point out of the palm, not out of the back of the
        // hand. Reversing it rolls both anatomical hands 180 degrees around
        // grip Z even though their wrist positions still match perfectly.
        var palm = along.Cross(across).Normalized() * (left ? 1 : -1);
        var x = palm * (left ? 1 : -1);
        var z = -across;
        var y = z.Cross(x).Normalized();
        x = y.Cross(z).Normalized();
        if (x.LengthSquared() < .99f || y.LengthSquared() < .99f || z.LengthSquared() < .99f)
            throw new InvalidDataException("Source hand has no independent palm and knuckle axes.");
        return new(new Basis(x, y, z), (wrist + middle) / 2);
    }

    internal void Publish(Transform3D worldFromGrip, bool tracked, double delta, float grip, float trigger, bool thumb, bool weaponHeld,
        Basis? worldFromAim = null, Transform3D? contactHand = null)
    {
        _tracked = tracked;
        if (tracked)
        {
            _lastTrackedGrip = worldFromGrip;
            _lastTrackedAim = worldFromAim;
        }
        if (_lastTrackedGrip is not { } retained) return;
        var attachment = _gripFromHand;
        if (weaponHeld && _aimFromHand is { } aimFromHand && _lastTrackedAim is { } aim)
        {
            // The held hand/weapon still has one chain. Aim supplies orientation;
            // the physical grip supplies the palm position, never the ray origin.
            retained.Basis = aim;
            attachment = aimFromHand;
        }
        var target = _skeleton.GlobalTransform.AffineInverse() * (contactHand ?? retained * attachment);
        // The prepared torso owns the clavicle. Keep every arm rest reference
        // in that same frame so skin across the shoulder stays connected.
        var shoulderFrame = ShoulderFrame;
        var shoulderPose = shoulderFrame * _skeleton.GetBoneGlobalRest(_upper);
        var elbowPose = shoulderFrame * _skeleton.GetBoneGlobalRest(_forearm);
        var wristPose = shoulderFrame * _skeleton.GetBoneGlobalRest(_hand);
        var shoulder = shoulderPose.Origin;
        var rest = shoulder;
        if (target.Origin.DistanceTo(shoulder) < .0001f) return;
        var asked = target * _gripFromHand.AffineInverse();
        Vector3 wrist;
        Vector3? side = null;
        Bend bend;
        var unreached = 0f;
        _refusedMove = 0;
        // Twice: a hand that may not turn as far as it was asked to still keeps its palm where it was, and that moves the wrist.
        for (var pass = 0; ; pass++)
        {
            shoulder = rest;
            var direction = target.Origin - shoulder;
            var distance = Math.Max(direction.Length(), .0001f);
            direction /= distance;
            // Explicit, bounded shoulder protraction; source limb lengths remain
            // unchanged. Excess reach is reported instead of silently stretching.
            _shoulderShift = Math.Clamp(distance - (_upperLength + _forearmLength - .001f), 0, .15f);
            shoulder += direction * _shoulderShift;
            distance -= _shoulderShift;
            var reach = Math.Clamp(distance, MathF.Abs(_upperLength - _forearmLength) + .001f, _upperLength + _forearmLength - .001f);
            _reachError = MathF.Abs(distance - reach);
            wrist = shoulder + direction * reach;
            if (pass == 0) unreached = _reachError;
            // A stretched arm cannot make up for the turn as well. The hand got to where it was sent; only its palm lies a little nearer.
            else (_refusedMove, target.Origin, _reachError) = (_reachError, wrist, unreached);
            side = side is { } kept && kept.Slide(direction).LengthSquared() > .01f ? kept.Slide(direction).Normalized() :
                ElbowSide(shoulder, wrist, asked.Basis.Orthonormalized(), shoulderFrame.Basis.Orthonormalized(), delta);
            bend = Bent(shoulder, wrist, side.Value);
            var wants = Measure(bend, asked.Basis.Orthonormalized());
            var may = Kept(Limited(wants), wants, pass == 0 ? delta : 0);
            var turned = Hand(bend, may);
            Joints = (may.Twist, may.Flex, may.Lean, Between(turned, asked.Basis.Orthonormalized()));
            if (Joints.Refused < .05f) break;
            if (pass == 1)
            {
                target.Basis = turned * _gripFromHand.Basis;
                break;
            }
            target = new Transform3D(turned, asked.Origin) * _gripFromHand;
        }
        var elbow = bend.Elbow;
        var sourceUpper = (elbowPose.Origin - shoulderPose.Origin).Normalized();
        var sourceLower = (wristPose.Origin - elbowPose.Origin).Normalized();
        var solvedUpper = (elbow - shoulder).Normalized();
        var forearmAxis = (wrist - elbow).Normalized();
        // Carry the source elbow bend plane through the solve. Independent
        // shortest-arc rotations introduce a different roll on either side of
        // the elbow and tear skin weighted across those bones.
        var upperRotation = BendFrame(solvedUpper, forearmAxis) * BendFrame(sourceUpper, sourceLower).Inverse();
        var lowerRotation = new Basis(new Quaternion(upperRotation * sourceLower, forearmAxis)) * upperRotation;
        var difference = (target.Basis.Orthonormalized() * (lowerRotation * wristPose.Basis).Orthonormalized().Inverse()).GetRotationQuaternion();
        var projected = forearmAxis * new Vector3(difference.X, difference.Y, difference.Z).Dot(forearmAxis);
        var twist = new Quaternion(projected.X, projected.Y, projected.Z, difference.W);
        var wristRotation = twist.LengthSquared() > .00001f ? new Basis(twist.Normalized()) * lowerRotation : lowerRotation;
        SetGlobalPose(_upper, new(upperRotation * shoulderPose.Basis, shoulder));
        SetGlobalPose(_forearm, new(lowerRotation * elbowPose.Basis, elbow));
        // Authored helper weights distribute roll toward the shoulder/wrist.
        // Keep pronation off the elbow's main forearm bone; rolling that whole
        // segment collapses vertices shared with the upper arm.
        var shoulderSwing = new Basis(new Quaternion(sourceUpper, solvedUpper));
        var upperHelper = shoulderFrame * _skeleton.GetBoneGlobalRest(_upperTwist);
        SetGlobalPose(_upperTwist, new(shoulderSwing.Slerp(upperRotation, .5f) * upperHelper.Basis,
            shoulder + upperRotation * (upperHelper.Origin - shoulderPose.Origin)));
        var foreHelper = shoulderFrame * _skeleton.GetBoneGlobalRest(_foreTwist);
        SetGlobalPose(_foreTwist, new(wristRotation * foreHelper.Basis,
            elbow + lowerRotation * (foreHelper.Origin - elbowPose.Origin)));
        SetGlobalPose(_hand, new(target.Basis, wrist));
        Slip = Slipped(target.Basis.Orthonormalized().Inverse() * (asked.Basis * _gripFromHand.Basis).Orthonormalized());
        WristErrorMeters = Math.Max(unreached, (_skeleton.GlobalTransform * _skeleton.GetBoneGlobalPose(_hand)).Origin
            .DistanceTo((_skeleton.GlobalTransform * target).Origin));
        var blend = 1 - MathF.Exp(-30 * (float)delta);
        if (tracked)
        {
            _amounts[0] = Mathf.Lerp(_amounts[0], grip, blend);
            _amounts[1] = Mathf.Lerp(_amounts[1], trigger, blend);
            _amounts[2] = Mathf.Lerp(_amounts[2], thumb ? 1 : 0, blend);
        }
        AdvanceGrasp((float)delta);
        foreach (var finger in _fingers)
        {
            // A held weapon supplies the entire authored grip. Zero trigger
            // or thumb touch must not restore those fingers to the skeleton's
            // open bind pose and lift them off the handle. Independent analog
            // finger motion belongs to the free hand.
            _skeleton.SetBonePose(finger.Bone, Fingered(finger.Bone, weaponHeld ? finger.Held :
                finger.Open.InterpolateWith(finger.Closed, Ease(finger.Bone)).InterpolateWith(_around[finger.Bone], _amounts[finger.Input])));
        }
    }

    private static Basis BendFrame(Vector3 upper, Vector3 lower)
    {
        var normal = upper.Cross(lower).Normalized();
        if (normal.LengthSquared() < .99f) throw new InvalidDataException("Source arm bend plane is degenerate.");
        return new(upper, normal.Cross(upper).Normalized(), normal);
    }

    private Transform3D ShoulderFrame
    {
        get
        {
            var parent = _skeleton.GetBoneParent(_upper);
            return _skeleton.GetBoneGlobalPose(parent) * _skeleton.GetBoneGlobalRest(parent).AffineInverse();
        }
    }

    private void SetGlobalPose(int bone, Transform3D pose)
    {
        var parent = _skeleton.GetBoneParent(bone);
        _skeleton.SetBonePose(bone, parent < 0 ? pose : _skeleton.GetBoneGlobalPose(parent).AffineInverse() * pose);
    }
}
