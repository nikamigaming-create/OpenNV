using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed partial class ClassicPlayerBody
{
    private readonly Dictionary<int, Transform3D> _unframed = [];
    private ClassicPortraitPose? _sitting;
    public ClassicPortraitStep PortraitStep { get; set; }
    public int? MouthPicture { get; set; }
    public ClassicMood PortraitMood => _demeanour.Mood;
    private bool SittingForPortrait => _sitting is not null;
    private ClassicPortraitDirection _direction;
    private Basis _lensAxes;
    public Vector3 PortraitTravel { get; private set; }

    public void BeginPortrait(Vector3 from, float size, ClassicFraming camera)
    {
        if (camera.Pose is not { } pose) return;
        pose.Validate();
        // Let Publish unwind the gesture in the same order as the other bone layers.
        // A drop here would forget the underlying pose and leave the scheduler attending.
        _gesturing?.Release();
        _direction = ClassicPortraitDirection.At(camera, size);
        _lensAxes = Basis.LookingAt(-from);
        _sitting = pose;
    }

    public void EndPortrait()
    {
        if (SittingForPortrait && GodotObject.IsInstanceValid(_actor)) _actor.DirectFace([]);
        RestorePortrait();
        _sitting = null;
        PortraitStep = default;
        MouthPicture = null;
    }

    private void RestorePortrait()
    {
        PortraitTravel = Vector3.Zero;
        if (_unframed.Count == 0) return;
        var bones = _actor.Skeleton.Node;
        foreach (var (bone, before) in _unframed) bones.SetBonePose(bone, before);
        _unframed.Clear();
    }

    // Place each rigid part by its joint, preserving joint position and scale. The face morphs
    // remain independent. Never accumulate a correction on top of a previous correction.
    private void DirectPortrait()
    {
        if (_sitting is not { } pose) return;
        if (PortraitStep.Expression is { } expression)
        {
            _actor.DirectFace([("BlinkLeft", expression.Blink), ("BlinkRight", expression.Blink),
                ("Happy", expression.Happy), ("Anger", expression.Anger),
                ("MoodPleasant", Math.Max(0, expression.Mood)), ("MoodAnnoyed", Math.Max(0, -expression.Mood))]);
        }
        else _actor.DirectFace([]);
        var bones = _actor.Skeleton.Node;
        var chest = PortraitStep.Chest;
        var lens = bones.GlobalBasis.Orthonormalized().Inverse() * _lensAxes;
        var shoulder = Rotation(pose.Bend, pose.Chest + Mathf.RadToDeg(MathF.Atan2(chest.X, _direction.Focal * .215f)), pose.Bank + chest.Roll);
        // A weapon pose already supplies a two-handed stance. Turn the common
        // ancestor of both arms and the grip socket as one unit. Keep the arms,
        // fingers and the held item in the same relationship to one another.
        // At a station the hands have a fixed world-space target instead.
        if (_heldPose is not null && _station is null && !Rooted)
            Aim("Bip01 Spine2", shoulder);
        else if (_station is null && !Rooted)
        {
            Aim("Bip01 Spine2", shoulder);
            var before = FacePosition;
            Vector3 Radius(string bone) => _lensAxes.Inverse() * (bones.ToGlobal(
                bones.GetBoneGlobalPose(_actor.Skeleton.BoneIndex(bone)).Origin) - before) / _direction.Stand;
            var turns = _direction.Lean(PortraitStep, Radius("Bip01 Spine"), Radius("Bip01 Spine2"), Radius("Bip01 Neck"));
            if (!turns.IsZeroApprox())
            {
                Basis Offset(float pitch) => lens * new Basis(Vector3.Right, pitch) * lens.Inverse();
                Basis Attitude(string name)
                {
                    var bone = _actor.Skeleton.BoneIndex(name);
                    return bones.GetBoneGlobalPose(bone).Basis.Orthonormalized() * bones.GetBoneGlobalRest(bone).Basis.Orthonormalized().Inverse();
                }
                var neck = Attitude("Bip01 Neck");
                Aim("Bip01 Spine", Offset(turns.X) * Attitude("Bip01 Spine"));
                shoulder = Offset(turns.Y) * shoulder;
                Aim("Bip01 Spine2", shoulder);
                if (pose.Bend == 0) Aim("Bip01 Neck", Offset(turns.Z) * neck);
                var actual = _lensAxes.Inverse() * (FacePosition - before) / _direction.Stand;
                PortraitTravel = _lensAxes * _direction.Framed(chest, actual) * _direction.Stand;
            }
            void Collar(string name) => Aim(name, ClassicPortraitDirection.Clavicle(bones, _actor.Skeleton.BoneIndex(name), shoulder, pose.Shrug));
            Collar("Bip01 L Clavicle");
            Collar("Bip01 R Clavicle");
            // Replacing a clavicle rotation alone can swing the hand up across the face.
            Relax("L", 1);
            Relax("R", -1);
        }
        var motion = _direction.Head(PortraitStep.Head, _lensAxes.Inverse() * PortraitTravel / _direction.Stand);
        var attitude = lens * motion * lens.Inverse() * Rotation(pose.Nod, pose.Turn, pose.Roll);
        // A bent spine and raised head can exceed the motion of the joint at the
        // base of the skull. Share the rotation between neck and occiput.
        if ((pose.Bend != 0 || pose.NeckBend != 0 || _heldPose is not null) && _station is null && !Rooted)
        {
            var share = _heldPose is not null ? 1f : Mathf.SmoothStep(0f, 50f, Math.Abs(pose.Bend));
            Aim("Bip01 Neck", ClassicPortraitDirection.Neck(shoulder, attitude, pose.NeckBend, .24f * share));
            Aim("Bip01 Neck1", ClassicPortraitDirection.Neck(shoulder, attitude, pose.NeckBend, .48f * share));
        }
        Aim("Bip01 Head", attitude);

        void Relax(string side, float sign)
        {
            var upper = _actor.Skeleton.BoneIndex($"Bip01 {side} UpperArm");
            var forearm = _actor.Skeleton.BoneIndex($"Bip01 {side} Forearm");
            var hand = _actor.Skeleton.BoneIndex($"Bip01 {side} Hand");
            // A hand bracing the body stays out in front of the chest as it bends.
            // The lens axes see +Z toward the listener and +X to the listener's right.
            var reach = (shoulder * new Vector3(.27f * sign, -1, .12f))
                .Lerp(lens * new Vector3(sign, -.65f, .33f), pose.ArmSpread);
            var elbow = (shoulder * new Vector3(.05f * sign, -.91f, -.34f))
                .Lerp(lens * new Vector3(.18f * sign, -.31f, .94f), pose.ArmSpread);
            Swing(upper, forearm, reach);
            Swing(forearm, hand, elbow);
        }

        void Swing(int bone, int child, Vector3 along)
        {
            _unframed.Add(bone, bones.GetBonePose(bone));
            var joint = bones.GetBoneGlobalPose(bone);
            var before = bones.GetBoneGlobalPose(child).Origin - joint.Origin;
            var turn = new Basis(new Quaternion(before.Normalized(), along.Normalized()));
            var parent = bones.GetBoneGlobalPose(bones.GetBoneParent(bone)).Basis.Orthonormalized();
            var desired = parent.Inverse() * turn * joint.Basis.Orthonormalized();
            bones.SetBonePoseRotation(bone, desired.Orthonormalized().GetRotationQuaternion());
        }

        void Aim(string joint, Basis attitude)
        {
            var bone = _actor.Skeleton.BoneIndex(joint);
            var before = bones.GetBonePose(bone);
            _unframed.TryAdd(bone, before);
            // Work from the local poses written above, including the new spine.
            // A descendant's previous global pose can still include the weapon stance.
            var parent = Basis.Identity;
            for (var ancestor = bones.GetBoneParent(bone); ancestor >= 0; ancestor = bones.GetBoneParent(ancestor))
                parent = bones.GetBonePose(ancestor).Basis * parent;
            parent = parent.Orthonormalized();
            var rest = bones.GetBoneGlobalRest(bone).Basis.Orthonormalized();
            var local = parent.Inverse() * attitude * rest;
            bones.SetBonePoseRotation(bone, local.Orthonormalized().GetRotationQuaternion());
        }

        static Basis Rotation(float nod, float turn, float roll) =>
            Basis.FromEuler(new Vector3(-Mathf.DegToRad(nod), Mathf.DegToRad(turn), Mathf.DegToRad(roll)));
    }
}
