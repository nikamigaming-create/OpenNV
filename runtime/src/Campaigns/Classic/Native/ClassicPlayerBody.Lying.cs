using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What the arms of somebody on their belly do: point a weapon ahead with both hands or with one, or rest on the elbows.</summary>
internal enum ClassicLying { OnElbows, OneHand, Aims }

/// <summary>
/// Lying on the belly and crawling. The owned game has no clip for either. So the legs are those of somebody who stands still, the whole
/// body is laid down, the arms are brought back to where they pointed, and the legs are drawn up one after the other to crawl.
/// </summary>
internal sealed partial class ClassicPlayerBody
{
    // How far a hand stays above the ground, in metres.
    private const float HandAboveGround = .06f;
    // How far somebody lying there lifts their chest when they breathe, in degrees, and how long a breath takes.
    private const float Breath = .9f, SecondsOfBreath = 3.4f;

    private static readonly string[] Torso = ["Bip01 Spine", "Bip01 Spine1", "Bip01 Spine2", "Bip01 Neck", "Bip01 Head"];
    private static readonly string[] LeftArm = ["Bip01 L Clavicle", "Bip01 L UpperArm", "Bip01 L Forearm", "Bip01 L Hand"];
    private static readonly string[] RightArm = ["Bip01 R Clavicle", "Bip01 R UpperArm", "Bip01 R Forearm", "Bip01 R Hand"];

    private (int[] Bones, Transform3D[] Poses)? _straightLegs, _straightTorso, _straightLeft, _straightRight;
    private float _crawled;

    internal ClassicLying Lying { get; set; }
    internal ClassicBodyPose? RestingPose { get; set; }

    private bool LeftArmAims => _heldPose is not null && Lying == ClassicLying.Aims;
    private bool RightArmAims => _heldPose is not null && Lying != ClassicLying.OnElbows;

    /// <summary>Remembers how somebody stands who does nothing.</summary>
    private void LearnLying()
    {
        _idle.ApplySourceTime(_idle.Sequence.StartTime);
        _straightLegs = Straight(CarryingBones);
        _straightTorso = Straight(Torso);
        _straightLeft = Straight(LeftArm);
        _straightRight = Straight(RightArm);

        (int[], Transform3D[]) Straight(string[] names)
        {
            var bones = names.Select(_actor.Skeleton.BoneIndex).ToArray();
            return (bones, Poses(bones));
        }
    }

    /// <summary>Brings everything that does not aim back to how it stands, before the body is laid down.</summary>
    private void Straighten(bool moving, double phase)
    {
        _crawled = moving ? MathF.Sin((float)(phase % 1) * MathF.Tau) : 0;
        if (_straightLegs is not { } legs) throw new InvalidOperationException("This body has not learned to lie.");
        Put(legs.Bones, legs.Poses);
        if (!RightArmAims) Put(_straightTorso!.Value.Bones, _straightTorso.Value.Poses);
        if (!RightArmAims && _deed is null) Put(_straightRight!.Value.Bones, _straightRight.Value.Poses);
        if (!LeftArmAims) Put(_straightLeft!.Value.Bones, _straightLeft.Value.Poses);
    }

    private Vector3 LyingTurn(string bone)
    {
        if (RestingPose is { } rest)
        {
            var still = rest.Turn(bone);
            if (bone == "Bip01 Spine1") still.X += Breath * .48f * MathF.Sin((float)(_idleSeconds % SecondsOfBreath) / SecondsOfBreath * MathF.Tau);
            return still;
        }
        var turn = Known("lie").Turn(bone) + Known(_crawled >= 0 ? "crawl_left" : "crawl_right").Turn(bone) * MathF.Abs(_crawled);
        if (bone.Contains(" L ", StringComparison.Ordinal)) turn += Known(LeftArmAims ? "lie_aiming" : "lie_resting").Turn(bone);
        if (bone.Contains(" R ", StringComparison.Ordinal)) turn += Known(RightArmAims ? "lie_aiming" : "lie_resting").Turn(bone);
        if (bone == "Bip01 Spine1") turn.X += Breath * MathF.Sin((float)(_idleSeconds % SecondsOfBreath) / SecondsOfBreath * MathF.Tau);
        return turn;
    }

    /// <summary>Puts the left hand back to where it held the weapon, and lifts both off the ground.</summary>
    /// <param name="grip">Where the left hand was as seen from the weapon, before the body was laid down.</param>
    private void PlaceHands(Transform3D grip)
    {
        var node = _actor.Skeleton.Node;
        LiftHand("R");
        if (LeftArmAims) BringHand("L", Weapon * grip);
        else LiftHand("L");

        void LiftHand(string side)
        {
            var hand = node.GetBoneGlobalPose(_actor.Skeleton.BoneIndex($"Bip01 {side} Hand"));
            if (hand.Origin.Y >= HandAboveGround) return;
            hand.Origin.Y = HandAboveGround;
            BringHand(side, hand);
        }
    }

    private Transform3D Weapon => _actor.Skeleton.Node.GetBoneGlobalPose(_actor.Skeleton.BoneIndex("Weapon"));

    private Transform3D GripOfLeftHand => Weapon.AffineInverse() * _actor.Skeleton.Node.GetBoneGlobalPose(_actor.Skeleton.BoneIndex("Bip01 L Hand"));

    private void BringHand(string side, Transform3D target)
    {
        var node = _actor.Skeleton.Node;
        int Joint(string name) => _actor.Skeleton.BoneIndex($"Bip01 {side} {name}");
        var (upper, lower, end) = (Joint("UpperArm"), Joint("Forearm"), Joint("Hand"));
        var (shoulder, elbow, hand) = (node.GetBoneGlobalPose(upper), node.GetBoneGlobalPose(lower), node.GetBoneGlobalPose(end));
        var turns = ClassicReach.Turns(shoulder.Origin, elbow.Origin, hand.Origin, target.Origin);
        var elbowAt = shoulder.Origin + turns.Upper * (elbow.Origin - shoulder.Origin);
        var handAt = elbowAt + turns.Lower * (hand.Origin - elbow.Origin);
        Set(upper, new(turns.Upper * shoulder.Basis, shoulder.Origin));
        Set(lower, new(turns.Lower * elbow.Basis, elbowAt));
        Set(end, new(target.Basis, handAt));

        void Set(int bone, Transform3D place) => node.SetBonePose(bone, node.GetBoneGlobalPose(node.GetBoneParent(bone)).AffineInverse() * place);
    }
}
