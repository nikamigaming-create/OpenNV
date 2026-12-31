using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// How somebody is built, against the body they start from. Arms and Legs are how long the limbs are and Girth how thick they and the trunk are;
/// Head, Hands and Feet are sizes. A small adult has short limbs under a full head, which no scaling of the whole gives.
/// </summary>
internal sealed record ClassicBuild(float Head = 1, float Hands = 1, float Feet = 1, float Arms = 1, float Legs = 1, float Girth = 1);

/// <summary>Small source-likeness adjustments on the complete dressed rig, including its hand socket.</summary>
internal sealed class ClassicHumanoidShape
{
    // Below this share of a standing body's height over its feet somebody sits, and short legs dangle instead of bringing them down.
    private const float Seated = .6f, Standing = .85f;

    /// <summary>How far somebody can differ from the body all are built on, across the shoulders and round the waist.</summary>
    internal const float Narrowest = .8f, BroadestShoulders = 1.3f, BroadestWaist = 1.2f;

    private readonly Skeleton3D _node;
    private readonly Vector3[] _sizes;
    private readonly int _pelvis, _waistBone, _leftClavicle, _rightClavicle, _leftFoot, _rightFoot;
    private readonly float _shoulders, _waist, _standingHeight;
    private readonly bool _ordinary, _shortened;
    private readonly Dictionary<int, Transform3D> _before = [];

    internal ClassicHumanoidShape(RuntimeNativeNifSkeleton skeleton, float shoulders, float waist, ClassicBuild? build)
    {
        if (shoulders is < Narrowest or > BroadestShoulders || waist is < Narrowest or > BroadestWaist)
            throw new InvalidDataException("Classic body proportions exceed the supported source-likeness range.");
        (_node, _shoulders, _waist) = (skeleton.Node, shoulders, waist);
        _pelvis = skeleton.BoneIndex("Bip01 Pelvis");
        _waistBone = skeleton.BoneIndex("Bip01 Spine");
        _leftClavicle = skeleton.BoneIndex("Bip01 L Clavicle");
        _rightClavicle = skeleton.BoneIndex("Bip01 R Clavicle");
        _leftFoot = skeleton.BoneIndex("Bip01 L Foot");
        _rightFoot = skeleton.BoneIndex("Bip01 R Foot");
        _standingHeight = _node.GetBoneGlobalRest(_pelvis).Origin.Y - _node.GetBoneGlobalRest(_leftFoot).Origin.Y;
        _ordinary = shoulders == 1 && waist == 1 && build is null;
        _shortened = build is not null;
        _sizes = [.. Enumerable.Range(0, _node.GetBoneCount()).Select(bone => build is null ? Vector3.One : Size(build, _node.GetBoneName(bone)))];
    }

    internal void Restore()
    {
        foreach (var (bone, pose) in _before) _node.SetBonePose(bone, pose);
        _before.Clear();
    }

    internal void Apply()
    {
        if (_ordinary) return;
        var poses = new Transform3D[_sizes.Length];
        var shaped = new Transform3D[_sizes.Length];
        for (var bone = 0; bone < poses.Length; bone++)
        {
            var parent = _node.GetBoneParent(bone);
            var pose = _node.GetBonePose(bone);
            poses[bone] = parent < 0 ? pose : poses[parent] * pose;
            // A bone's own size moves what hangs on it, but is not handed on.
            var origin = parent < 0 ? pose.Origin : shaped[parent].Origin + poses[parent].Basis * (_sizes[parent] * pose.Origin);
            if (bone == _leftClavicle || bone == _rightClavicle) origin.X += poses[bone].Origin.X * (_shoulders - 1);
            shaped[bone] = new Transform3D(poses[bone].Basis * Basis.FromScale(_sizes[bone]), origin);
        }
        shaped[_waistBone].Basis = Basis.FromScale(new Vector3(_waist, 1, 1)) * shaped[_waistBone].Basis;
        if (_shortened) Lower(poses, shaped);
        for (var bone = 0; bone < poses.Length; bone++)
        {
            var parent = _node.GetBoneParent(bone);
            var pose = parent < 0 ? shaped[bone] : shaped[parent].AffineInverse() * shaped[bone];
            var before = _node.GetBonePose(bone);
            if (pose.IsEqualApprox(before)) continue;
            _before.Add(bone, before);
            _node.SetBonePose(bone, pose);
        }
    }

    /// <summary>Short legs would hang in the air: the body comes down until the feet are where they were.</summary>
    private void Lower(Transform3D[] poses, Transform3D[] shaped)
    {
        var foot = poses[_leftFoot].Origin.Y < poses[_rightFoot].Origin.Y ? _leftFoot : _rightFoot;
        var upright = (poses[_pelvis].Origin.Y - poses[foot].Origin.Y) / _standingHeight;
        var drop = (shaped[foot].Origin.Y - poses[foot].Origin.Y) * Mathf.SmoothStep(Seated, Standing, upright);
        for (var bone = 0; bone < shaped.Length; bone++) shaped[bone].Origin += Vector3.Down * drop;
    }

    // The bones of these skeletons lie along their own X.
    private static Vector3 Size(ClassicBuild build, string bone) => bone switch
    {
        _ when bone.Contains("Head") => Vector3.One * build.Head,
        _ when bone.Contains("Hand") || bone.Contains("Finger") || bone.Contains("Thumb") => Vector3.One * build.Hands,
        _ when bone.Contains("Foot") || bone.Contains("Toe") => Vector3.One * build.Feet,
        _ when bone.Contains("Thigh") || bone.Contains("Calf") => new(build.Legs, build.Girth, build.Girth),
        _ when bone.Contains("UpperArm") || bone.Contains("UpArm") || bone.Contains("Fore") => new(build.Arms, build.Girth, build.Girth),
        _ when bone.Contains("Spine") || bone.Contains("Pelvis") => new(1, build.Girth, build.Girth),
        _ => Vector3.One,
    };
}
