using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>An animal or a mutant of the later game. It goes over onto its side when it dies, for there it falls by the laws of nature and not by a clip.</summary>
internal sealed partial class TacticsBeastBody : TacticsBody
{
    private const string Idle = "Idle", Walk = "Walk", Run = "Run", Attack = "Attack", Hit = "Hit";
    private const float Over = 1.45f;

    private readonly RuntimeNativeNifSkeleton _skeleton;
    private readonly Dictionary<string, RuntimeNativeNifAnimation> _clips = [];
    private readonly Dictionary<string, float> _strides = [];
    private readonly float _size, _girth;
    private RuntimeNativeNifAnimation? _playing;
    private Vector3 _gone;
    private double _idled;

    internal TacticsBeastBody(TacticsBeast beast, ClassicOwnedWorldAssets assets, int number)
    {
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
        _skeleton = NativeNifMeshBuilder.BuildActorSkeleton(assets.Read(beast.Folder + "skeleton.nif"), units);
        AddChild(_skeleton.Node);
        foreach (var model in beast.Models)
        {
            var part = NativeNifMeshBuilder.AddActorPart(assets.Read(beast.Folder + model), _skeleton, contentSource: assets.NewVegas).Root;
            ClassicDonorPresentation.BindEnvironment(part, new Vector3(.22f, .23f, .20f));
        }
        foreach (var (name, file) in beast.Clips) _clips[name] = Clip(assets.Read(beast.Folder + file));
        Play(Idle, 0);
        var bounds = Bounds();
        _size = beast.Metres / bounds.Size.Y;
        _girth = bounds.Size.X * _size * .4f;
        foreach (var way in new[] { Walk, Run })
            if (_clips.TryGetValue(way, out var clip)) _strides[way] = StrideOf(clip) * units * _size;
        // Not everybody breathes at the same time.
        _idled = number * .37;
    }

    private RuntimeNativeNifAnimation Clip(byte[] bytes)
    {
        var file = FalloutNifFile.Read(bytes);
        var sequence = file.Roots.Select(file.ReadObject).OfType<FalloutNifControllerSequence>().First();
        return new(file, sequence, _skeleton, accumulationRoot: sample =>
        {
            if (sample.Translation is { } gone) _gone = new(gone.X, gone.Y, gone.Z);
        }, externalObjectTargets: new HashSet<string>());
    }

    private float StrideOf(RuntimeNativeNifAnimation clip)
    {
        clip.ApplySourceTime(clip.Sequence.StartTime);
        var from = _gone;
        clip.ApplySourceTime(clip.Sequence.StopTime);
        return _gone.DistanceTo(from);
    }

    internal override float SecondsFor(TacticsAct act) => act switch
    {
        TacticsAct.Attack => LengthOf(Attack) ?? base.SecondsFor(act),
        TacticsAct.Hit => LengthOf(Hit) ?? base.SecondsFor(act),
        _ => base.SecondsFor(act),
    };

    private float? LengthOf(string name) => _clips.TryGetValue(name, out var clip) ? clip.Sequence.StopTime - clip.Sequence.StartTime : null;

    internal override void Show(in TacticsPose pose, double delta, bool near)
    {
        _idled += delta;
        if (near || pose.Moves || pose.Act != TacticsAct.None) Move(pose);
        var way = Basis.LookingAt(pose.Ahead, Vector3.Up);
        var fallen = pose.Act == TacticsAct.Fall ? pose.Share * pose.Share * Over : 0;
        _skeleton.Node.Basis = (way * new Basis(Vector3.Back, fallen)).Scaled(Vector3.One * _size);
        _skeleton.Node.Position = Vector3.Up * (MathF.Sin(fallen) * _girth);
    }

    private void Move(in TacticsPose pose)
    {
        if (pose.Act == TacticsAct.Fall) Play(Idle, 0);
        else if (pose.Act == TacticsAct.Attack && _clips.ContainsKey(Attack)) Play(Attack, pose.Share);
        else if (pose.Act == TacticsAct.Hit && _clips.ContainsKey(Hit)) Play(Hit, pose.Share);
        else if (pose.Moves)
        {
            var gait = pose.Runs && _clips.ContainsKey(Run) ? Run : Walk;
            Play(gait, _strides[gait] > 0 ? pose.MetresGone / _strides[gait] % 1 : 0);
        }
        else Play(Idle, _idled / LengthOf(Idle)!.Value % 1);
    }

    private void Play(string name, double share)
    {
        var clip = _clips[name];
        if (clip != _playing)
        {
            // A clip may leave out bones that the one before it moved.
            _skeleton.ResetSourceBonePoses();
            // Most clips keep the way the body stands in the joint below the root, which then has nothing left to say.
            if (clip.Sequence.ControlledBlocks.Any(block => block.NodeName == clip.Sequence.TargetName + " NonAccum"))
                _skeleton.Node.SetBonePose(_skeleton.BoneIndex(clip.Sequence.TargetName), Transform3D.Identity);
            _playing = clip;
        }
        clip.ApplySourceTime(clip.Sequence.StartTime + (float)share * (clip.Sequence.StopTime - clip.Sequence.StartTime));
    }

    /// <summary>How large the skeleton is as it stands now. Skin and fur add little to that.</summary>
    private Aabb Bounds()
    {
        var node = _skeleton.Node;
        var bounds = new Aabb(node.GetBoneGlobalPose(0).Origin, Vector3.Zero);
        for (var bone = 1; bone < node.GetBoneCount(); bone++) bounds = bounds.Expand(node.GetBoneGlobalPose(bone).Origin);
        return bounds;
    }
}
