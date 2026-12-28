using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>An animal or a mutant of the owned game. It goes over onto its side when it dies, for there it falls by the laws of nature and not by a clip.</summary>
internal sealed partial class TacticsBeastBody : TacticsBody
{
    private const string Idle = "Idle", Walk = "Walk", Run = "Run", Attack = "Attack", Hit = "Hit";
    // What it plays instead while it has a weapon in its hands.
    private const string Aim = "Aim", Shoot = "Shoot", Reload = "Reload";
    private const float Over = 1.45f, SlowestRun = 3;
    // How long it takes to go over from one clip to the next, in seconds.
    private const double Soon = .15;

    private readonly TacticsLooks _looks;
    private readonly TacticsBeastLook _look;
    private readonly ClassicOwnedWorldAssets _assets;
    private readonly RuntimeNativeNifSkeleton _skeleton;
    private readonly Dictionary<string, RuntimeNativeNifAnimation> _clips = [];
    private readonly Dictionary<string, float> _strides = [];
    private readonly float _size, _girth;
    private readonly Transform3D[] _from;
    private RuntimeNativeNifAnimation? _playing;
    private Node3D? _held;
    private string? _carried, _emptyBecause;
    private Vector3 _root;
    private double _idled, _gone, _settled = Soon;

    internal TacticsBeastBody(TacticsMotions motions, TacticsLooks looks, TacticsBeastLook look, ClassicOwnedWorldAssets assets, int number) : base(motions)
    {
        (_looks, _look, _assets) = (looks, look, assets);
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
        _skeleton = NativeNifMeshBuilder.BuildActorSkeleton(assets.Read(look.Folder + "skeleton.nif"), units);
        _from = new Transform3D[_skeleton.Node.GetBoneCount()];
        AddChild(_skeleton.Node);
        foreach (var model in look.Models)
        {
            var part = NativeNifMeshBuilder.AddActorPart(assets.Read(look.Folder + model), _skeleton, contentSource: assets.NewVegas).Root;
            ClassicDonorPresentation.BindEnvironment(part, new Vector3(.22f, .23f, .20f));
        }
        foreach (var (name, file) in look.Clips) _clips[name] = Clip(assets.Read(look.Folder + file));
        Play(Idle, 0);
        var bounds = Bounds();
        _size = look.Metres * HeightOf(number) / bounds.Size.Y;
        _girth = bounds.Size.X * _size * .4f;
        foreach (var way in new[] { Walk, Run })
            if (_clips.TryGetValue(way, out var clip)) _strides[way] = StrideOf(clip) * units * _size;
        // Not everybody breathes at the same time.
        _idled = number * .37;
    }

    public override Vector3 FacePosition => _skeleton.TryBoneIndex("Bip01 Head", out var head) ? _skeleton.Node.GlobalTransform * _skeleton.Node.GetBoneGlobalPose(head).Origin : base.FacePosition;

    public override string? Missing => _emptyBecause;
    public override Vector3 Muzzle => _held is null ? base.Muzzle : TacticsShapes.FarEnd(_held, Facing);

    public override void Wait(double delta)
    {
        base.Wait(delta);
        _idled += delta;
    }

    protected override void Begin() => Settle();

    protected override void Take(TacticsGear? gear)
    {
        var sprite = gear?.Kind.Sprite;
        if (sprite == _carried) return;
        _carried = sprite;
        // The model hangs in a socket of its own.
        _held?.GetParent().Free();
        (_held, _emptyBecause) = (null, null);
        foreach (var name in new[] { Aim, Shoot, Reload }) _clips.Remove(name);
        if (_look.Holds is not { } holds || gear is not { Kind: { Weapon: not null, Sprite.Length: > 0 } kind }) return;
        if (_looks.Of(kind.Sprite) is not TacticsArmsLook arms || !holds.TryGetValue(arms.Hold, out var hold))
        {
            _emptyBecause = kind.Name;
            return;
        }
        _held = ClassicHeldWeapon.Attach(_skeleton, _assets.NewVegas, arms.Model, "Weapon", _assets.OwnWeapon);
        _clips[Aim] = Clip(_assets.Read(_look.Folder + hold.Aim));
        _clips[Shoot] = Clip(_assets.Read(_look.Folder + hold.Attack));
        if (hold.Reload is { } reload) _clips[Reload] = Clip(_assets.Read(_look.Folder + reload));
    }

    protected override void Show(Vector3 facing, float metresPerSecond, double delta)
    {
        _idled += delta;
        _settled += delta;
        Move(metresPerSecond, delta);
        Blend();
        var share = Course.Death is null ? 0 : (float)Course.Share;
        var fallen = share * share * Over;
        _skeleton.Node.Basis = (Basis.LookingAt(facing, Vector3.Up) * new Basis(Vector3.Back, fallen)).Scaled(Vector3.One * _size);
        _skeleton.Node.Position = Vector3.Up * (MathF.Sin(fallen) * _girth);
    }

    private void Move(float metresPerSecond, double delta)
    {
        if (Course.Death is not null) Play(Idle, 0);
        else if (Course.Deed is { } deed && _clips.ContainsKey(ClipOf(deed))) Play(ClipOf(deed), Course.Share);
        else if (metresPerSecond > 0)
        {
            var gait = metresPerSecond > SlowestRun && _clips.ContainsKey(Run) ? Run : Walk;
            if (_strides[gait] > 0) _gone += metresPerSecond * delta / _strides[gait];
            Play(gait, _gone % 1);
        }
        else Play(Idle, _idled / LengthOf(_clips[Idle]) % 1);
    }

    private string ClipOf(TacticsDeed deed) => deed switch
    {
        TacticsDeed.Reload when _clips.ContainsKey(Reload) => Reload,
        TacticsDeed.Recoil or TacticsDeed.DodgeOne or TacticsDeed.DodgeTwo or TacticsDeed.FallBack or TacticsDeed.FallForward => Hit,
        TacticsDeed.GetUpBack or TacticsDeed.GetUpForward or TacticsDeed.PickUp or TacticsDeed.Use or TacticsDeed.UseLow or TacticsDeed.Reload => Idle,
        _ => _clips.ContainsKey(Shoot) ? Shoot : Attack,
    };

    private void Play(string name, double share)
    {
        var clip = _clips[name];
        var fresh = clip != _playing;
        if (fresh)
        {
            if (_playing is not null) Settle();
            _playing = clip;
        }
        if (_settled < Soon || fresh)
        {
            // A clip may leave out bones that the one before it moved, or that are still on their way.
            _skeleton.ResetSourceBonePoses();
            // Most clips keep the way the body stands in the joint below the root, which then has nothing left to say.
            if (clip.Sequence.ControlledBlocks.Any(block => block.NodeName == clip.Sequence.TargetName + " NonAccum"))
                _skeleton.Node.SetBonePose(_skeleton.BoneIndex(clip.Sequence.TargetName), Transform3D.Identity);
        }
        var time = clip.Sequence.StartTime + (float)share * LengthOf(clip);
        if (name is Idle or Walk or Run && _clips.TryGetValue(Aim, out var aim)) RuntimeNativeNifAnimation.ApplyLayers((clip, time), (aim, aim.Sequence.StopTime));
        else clip.ApplySourceTime(time);
    }

    private void Settle()
    {
        for (var bone = 0; bone < _from.Length; bone++) _from[bone] = _skeleton.Node.GetBonePose(bone);
        _settled = 0;
    }

    private void Blend()
    {
        if (_settled >= Soon) return;
        var share = (float)(_settled / Soon);
        for (var bone = 0; bone < _from.Length; bone++) _skeleton.Node.SetBonePose(bone, _from[bone].InterpolateWith(_skeleton.Node.GetBonePose(bone), share));
    }

    private RuntimeNativeNifAnimation Clip(byte[] bytes)
    {
        var file = FalloutNifFile.Read(bytes);
        var sequence = file.Roots.Select(file.ReadObject).OfType<FalloutNifControllerSequence>().First();
        return new(file, sequence, _skeleton, accumulationRoot: sample =>
        {
            if (sample.Translation is { } gone) _root = new(gone.X, gone.Y, gone.Z);
        }, externalObjectTargets: new HashSet<string>());
    }

    private float StrideOf(RuntimeNativeNifAnimation clip)
    {
        clip.ApplySourceTime(clip.Sequence.StartTime);
        var from = _root;
        clip.ApplySourceTime(clip.Sequence.StopTime);
        return _root.DistanceTo(from);
    }

    private static float LengthOf(RuntimeNativeNifAnimation clip) => clip.Sequence.StopTime - clip.Sequence.StartTime;

    // Animals of one litter are not all as large as one another.
    private static float HeightOf(int number)
    {
        var mixed = unchecked((uint)number * 2654435761u) >> 16;
        return Mathf.Lerp(.92f, 1.08f, mixed / (float)ushort.MaxValue);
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
