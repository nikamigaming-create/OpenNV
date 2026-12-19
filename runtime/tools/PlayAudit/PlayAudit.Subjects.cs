using Godot;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Tools;

public sealed partial class PlayAudit
{
    private readonly string[] _watch = OS.GetEnvironment("OPENNV_PLAY_WATCH")
        .Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries);
    private readonly Dictionary<RuntimeNativeNpc, Vector3> _heads = [];
    private Transform3D? _eye;
    private ulong _subjectsDue;
    private RuntimeNativeNpc[] _subjects = [];

    private void ObserveSubjects(ulong now, double elapsed)
    {
        if (_watch.Length == 0 || _player?.HexActors is not { } actors ||
            GetViewport().GetCamera3D() is not { } camera) return;
        bool sample = now >= _subjectsDue;
        if (sample)
        {
            _subjectsDue = now + 1800;
            _subjects = actors().OfType<RuntimeNativeNpc>().Where(n =>
                _watch.Any(id => n.Name.ToString().EndsWith(id, StringComparison.OrdinalIgnoreCase))).ToArray();
        }
        var pose = camera.GlobalTransform.Orthonormalized();
        var moved = _eye is { } eye ? eye.Origin.DistanceTo(pose.Origin) : 0;
        var turned = _eye is { } before ? before.Basis.Z.AngleTo(pose.Basis.Z) : 0;
        _eye = pose;
        foreach (var subject in _subjects)
        {
            if (!IsInstanceValid(subject) || !subject.IsInsideTree()) continue;
            var head = subject.HeadTargetPoint ?? subject.GlobalPosition;
            var step = _heads.TryGetValue(subject, out var old) ? head.DistanceTo(old) : 0;
            _heads[subject] = head;
            if (!(sample || step > .14f || moved > .23f || turned > .18f)) continue;
            var combat = subject.Combat;
            if (sample || step > .14f)
                GD.Print($"OPENNV_WATCH_POSE t={elapsed:F3} actor={subject.Name} step={step:F3} {subject.DescribeAnimationLayers()}");
            if (sample && combat is { PackageMoving: false, PackageRoutePending: false } && subject.Traveling)
                GD.Print($"OPENNV_WATCH_DOOR t={elapsed:F3} actor={subject.Name} " +
                    System.Text.Json.JsonSerializer.Serialize(combat.DoorNavigationObservation));
            GD.Print($"OPENNV_WATCH t={elapsed:F3} actor={subject.Name} pos={subject.GlobalPosition} package={subject.CurrentPackage} " +
                $"moving={combat?.PackageMoving} ready={combat?.PackageMovementReady} floor={subject.IsOnFloor()} goal={combat?.PackageDestination} " +
                $"pending={combat?.PackageRoutePending} route={combat?.PackageRouteRestorable} failed={combat?.PackageRouteFailure} " +
                $"error={subject.AiError ?? subject.PackageEventError ?? subject.AnimationError} visible={subject.IsVisibleInTree()} " +
                $"head={head} jump={step:F3} camera={camera.Name} eye={pose.Origin} move={moved:F3} turn={turned:F3}");
        }
    }
}
