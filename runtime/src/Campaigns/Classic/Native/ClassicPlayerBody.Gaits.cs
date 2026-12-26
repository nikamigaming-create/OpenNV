using Godot;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal enum ClassicGait { Walk, Run, Crouch, Lie }

/// <summary>Other ways to go than at a walk, and another thing in the hands than at first. Only bodies that need them learn them.</summary>
internal sealed partial class ClassicPlayerBody
{
    private readonly List<Node> _sockets = [];
    private readonly List<Node3D> _covered = [];
    private RuntimeNativeNifAnimation? _run, _heldLow;
    private (RuntimeNativeNifAnimation Idle, RuntimeNativeNifAnimation Walk)? _crouch;
    // Both legs once, as the old games' crawling people move.
    private const float MetresOfCrawling = .84f;

    // Where the clip that was sampled last had brought the body.
    private Vector3 _gone;

    internal ClassicGait Gait { get; set; }

    /// <summary>How far each way of going brings the body before its feet begin again, in metres.</summary>
    internal Dictionary<ClassicGait, float> Strides { get; } = [];

    internal void LearnGaits(bool female)
    {
        const string Folder = "meshes/characters/_male/";
        _run = Loop(Folder + $"locomotion/{(female ? "female" : "male")}/mtfastforward.kf", true);
        _crouch = (Loop(Folder + "sneakmtidle.kf", false), Loop(Folder + "sneakmtforward.kf", true));
        Strides[ClassicGait.Walk] = StrideOf(_walk);
        Strides[ClassicGait.Run] = StrideOf(_run);
        Strides[ClassicGait.Crouch] = StrideOf(_crouch.Value.Walk);
        Strides[ClassicGait.Lie] = MetresOfCrawling;
        LearnLying();
    }

    private float StrideOf(RuntimeNativeNifAnimation walk)
    {
        walk.ApplySourceTime(walk.Sequence.StartTime);
        var from = _gone;
        walk.ApplySourceTime(walk.Sequence.StopTime);
        return _gone.DistanceTo(from) * _actor.Skeleton.UnitsToMetres;
    }

    private RuntimeNativeNifAnimation Going(bool moving) => Gait switch
    {
        ClassicGait.Run when moving => _run ?? _walk,
        ClassicGait.Crouch when _crouch is { } crouch => moving ? crouch.Walk : crouch.Idle,
        ClassicGait.Lie => _idle,
        _ => moving ? _walk : _idle,
    };

    private RuntimeNativeNifAnimation? HeldPose => Gait == ClassicGait.Crouch ? _heldLow ?? _heldPose : _heldPose;

    /// <summary>The owned game has every way of aiming once more for those who crouch.</summary>
    private static string Crouched(string pose)
    {
        var name = pose.LastIndexOf('/') + 1;
        return pose[..name] + "sneak" + pose[name..];
    }

    /// <summary>The pose in which somebody holds themselves from now on. Null for the usual one.</summary>
    internal void Hold(string? stance) => _stance = stance is null ? null : Known(stance);

    /// <summary>What the right hand holds, where it hangs on the body. Null for empty hands.</summary>
    internal Node3D? HeldNode => _sockets.OfType<Node3D>().FirstOrDefault();

    /// <summary>Takes away what the hands hold, so that they can hold something else.</summary>
    internal void EmptyHands()
    {
        foreach (var socket in _sockets) socket.Free();
        foreach (var part in _covered) part.Visible = true;
        foreach (var bone in _curled.Keys) _actor.Skeleton.Node.ResetBonePose(bone);
        _sockets.Clear();
        _covered.Clear();
        _curled.Clear();
        (HeldItem, _heldPose, _heldGrip, _heldLow) = (null, null, null, null);
    }
}
