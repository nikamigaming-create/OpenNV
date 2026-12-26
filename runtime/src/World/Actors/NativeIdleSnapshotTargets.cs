using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal static class NativeIdleSnapshotTargets
{
    internal static FalloutActorIdleSnapshotTarget[] Capture(IReadOnlyList<RuntimeNifSnapshotTransform> targets) =>
        targets.Select(value =>
        {
            var p = value.Local.Translation!.Value;
            var q = value.Local.Rotation!.Value;
            return new FalloutActorIdleSnapshotTarget(value.Target, value.Priority, [p.X, p.Y, p.Z],
                [q.X, q.Y, q.Z, q.W], value.Local.Scale!.Value);
        }).ToArray();

    internal static RuntimeNifSnapshotTransform[] Restore(RuntimeNativeNifAnimation incoming, FalloutActorIdleSnapshotTransition saved)
    {
        var targets = (saved.Targets ?? []).Select(value => new RuntimeNifSnapshotTransform(value.Name, value.Priority,
            new(new(value.Position[0], value.Position[1], value.Position[2]),
                new(value.Rotation[3], value.Rotation[0], value.Rotation[1], value.Rotation[2]), value.Scale))).ToArray();
        var actual = incoming.CaptureSnapshotTransforms();
        if (!targets.Select(value => (value.Target, value.Priority)).SequenceEqual(actual.Select(value => (value.Target, value.Priority))))
            throw new InvalidDataException("Idle snapshot external targets differ from their source bindings.");
        return targets;
    }
}
