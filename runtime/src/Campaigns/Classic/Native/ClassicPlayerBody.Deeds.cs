using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A part of an owned clip that the body plays once over whatever else it does.</summary>
/// <param name="From">In seconds, up to <paramref name="To"/>. Nothing for both means the whole clip, and it runs backwards when it ends before it begins.</param>
/// <param name="Times">How often it is played in the time of the deed.</param>
/// <param name="InPlace">The body stays where it is, for somebody else moves it.</param>
internal sealed record ClassicMove(string Clip, float From = 0, float To = 0, int Times = 1, bool InPlace = false);

/// <summary>Deeds by the clips of the later games, and going over softly from one posture to another.</summary>
internal sealed partial class ClassicPlayerBody
{
    // What carries the body. It goes on doing that while the arms do something else.
    private static readonly string[] CarryingBones = ["Bip01 NonAccum", "Bip01 Pelvis", "Bip01 L Thigh", "Bip01 L Calf", "Bip01 L Foot", "Bip01 L Toe0", "Bip01 R Thigh", "Bip01 R Calf", "Bip01 R Foot", "Bip01 R Toe0"];

    private readonly Dictionary<string, RuntimeNativeNifAnimation?> _moves = [];
    private int[]? _carrying;
    private (ClassicMove Move, float Share)? _deed;
    private Transform3D[]? _from;
    private Transform3D[]? _whole;
    private double _settling, _settled;

    /// <summary>A pose that is added to whatever the body does, and how much of it.</summary>
    internal (ClassicBodyPose Pose, float Share)? Besides { get; set; }

    /// <summary>Reads the clips of these moves now, so that nobody has to wait for them in the middle of a fight.</summary>
    internal void Learn(IEnumerable<ClassicMove> moves)
    {
        foreach (var move in moves)
        {
            _ = Move(move.Clip) ?? throw new FileNotFoundException(move.Clip);
            _ = Move(Crouched(move.Clip));
        }
    }

    /// <summary>What the body does from the next publish on, and how much of that is done. Null for nothing.</summary>
    internal void Perform(ClassicMove? move, double share) => _deed = move is null ? null : (move, (float)Math.Clamp(share, 0, 1));

    /// <summary>Goes over from the posture of this moment to whatever comes next, in so many seconds.</summary>
    internal void Settle(double seconds)
    {
        var node = _actor.Skeleton.Node;
        _from ??= new Transform3D[node.GetBoneCount()];
        for (var bone = 0; bone < _from.Length; bone++) _from[bone] = node.GetBonePose(bone);
        (_settling, _settled) = (seconds, 0);
    }

    private RuntimeNativeNifAnimation? Move(string path)
    {
        if (_moves.TryGetValue(path, out var known)) return known;
        if (!_source.TryRead(path, null, out var bytes, out _)) return _moves[path] = null;
        var nif = FalloutNifFile.Read(bytes);
        var sequence = nif.Roots.Select(nif.ReadControllerSequence).Single();
        // The clip also moves parts of the weapon it was made with, which is not always the one that is held.
        var animation = new RuntimeNativeNifAnimation(nif, sequence, _actor.Skeleton, accumulationRoot: _ => { }, externalObjectTargets: new HashSet<string>());
        return _moves[path] = animation.UnboundChannels.Count == 0 ? animation : throw new NotSupportedException($"{path} moves joints this body does not have.");
    }

    /// <summary>Lays what goes, what is held and what is done over one another.</summary>
    private void Layer(RuntimeNativeNifAnimation going, float seconds, bool moving)
    {
        var held = HeldPose;
        if (_deed is not { } deed)
        {
            if (held is null) going.ApplySourceTime(seconds);
            else if (_heldGrip is null) RuntimeNativeNifAnimation.ApplyLayers((going, seconds), (held, held.Sequence.StopTime));
            else RuntimeNativeNifAnimation.ApplyLayers((going, seconds), (held, held.Sequence.StopTime), (_heldGrip, _heldGrip.Sequence.StopTime));
        }
        else Layer(going, seconds, held, deed.Move, deed.Share, moving);
        // The fingers of an empty hand belong to the clip that goes, or to what lies in the palm.
        foreach (var (bone, pose) in _curled) _actor.Skeleton.Node.SetBonePose(bone, pose);
    }

    private void Layer(RuntimeNativeNifAnimation going, float seconds, RuntimeNativeNifAnimation? held, ClassicMove move, float share, bool moving)
    {
        var low = Gait == ClassicGait.Crouch ? Move(Crouched(move.Clip)) : null;
        var clip = low ?? Move(move.Clip) ?? throw new FileNotFoundException(move.Clip);
        var layers = new List<(RuntimeNativeNifAnimation, float)> { (going, seconds) };
        if (held is not null) layers.Add((held, held.Sequence.StopTime));
        if (_heldGrip is not null) layers.Add((_heldGrip, _heldGrip.Sequence.StopTime));
        layers.Add((clip, TimeIn(clip, move, share)));

        // Whoever goes or crouches keeps their legs under them, for the clip was made for somebody who stands.
        var keepsLegs = moving || Gait == ClassicGait.Crouch && low is null;
        going.ApplySourceTime(seconds);
        var legs = Poses(Carrying);
        RuntimeNativeNifAnimation.ApplyLayers([.. layers]);
        if (keepsLegs) Put(Carrying, legs);
        else if (move.InPlace) _actor.Skeleton.Node.SetBonePose(Carrying[0], legs[0]);
    }

    private static float TimeIn(RuntimeNativeNifAnimation clip, ClassicMove move, float share)
    {
        var (from, to) = move.From == move.To ? (clip.Sequence.StartTime, clip.Sequence.StopTime) : (move.From, move.To);
        var played = share * move.Times;
        return Mathf.Lerp(from, to, share >= 1 ? 1 : played - MathF.Floor(played));
    }

    private int[] Carrying => _carrying ??= [.. CarryingBones.Select(_actor.Skeleton.BoneIndex)];

    private Transform3D[] Poses(int[] bones) => [.. bones.Select(_actor.Skeleton.Node.GetBonePose)];

    private void Put(int[] bones, Transform3D[] poses)
    {
        for (var number = 0; number < bones.Length; number++) _actor.Skeleton.Node.SetBonePose(bones[number], poses[number]);
    }

    /// <summary>Shows a part of the way from the earlier posture to this one, and keeps this one for the next time.</summary>
    private void Blend(double delta)
    {
        if (_settled >= _settling || _from is null) return;
        _settled += delta;
        var share = (float)Math.Min(1, _settled / _settling);
        share = share * share * (3 - 2 * share);
        var node = _actor.Skeleton.Node;
        _whole = new Transform3D[_from.Length];
        for (var bone = 0; bone < _whole.Length; bone++)
        {
            _whole[bone] = node.GetBonePose(bone);
            node.SetBonePose(bone, _from[bone].InterpolateWith(_whole[bone], share));
        }
    }

    private void Unblend()
    {
        if (_whole is null) return;
        for (var bone = 0; bone < _whole.Length; bone++) _actor.Skeleton.Node.SetBonePose(bone, _whole[bone]);
        _whole = null;
    }
}
