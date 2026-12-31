using OpenNV.Runtime.SceneGraph;
using Godot;

namespace OpenNV.Runtime.World.Cells;

internal static partial class NativeCharacterStep
{
    private static readonly StringName RootContactOffsetKey = "source_character_root_contact_offset";
    internal static void SetRootContactOffset(CharacterBody3D body, float offset)
    {
        if (!float.IsFinite(offset) || offset < 0) throw new InvalidDataException("Character root contact offset is invalid.");
        body.SetMeta(RootContactOffsetKey, offset);
    }
    /// <summary>How far above its root a body touches the ground. Long, low animals hang a little above theirs.</summary>
    internal static float RootContactOffset(CharacterBody3D body) => body.HasMeta(RootContactOffsetKey)
        ? body.GetMeta(RootContactOffsetKey).AsSingle() : 0;

    private static PhysicsRayQueryParameters3D CreateSupportRay(Vector3 from, Vector3 to, uint mask, Rid excluded)
    {
        var exclusions = new Godot.Collections.Array<Rid>();
        try
        {
            exclusions.Add(excluded);
            return NativeHold.Keep(NativeRays.Between(from, to, mask, exclusions));
        }
        finally
        {
            // The typed wrapper is not disposable. Its explicit conversion
            // exposes the storage allocated above, not a borrowed ray getter.
            ((Godot.Collections.Array)exclusions).Dispose();
        }
    }

    // One planner cursor or mover owns these mutable native query objects.
    // Every support query resolves the body's live world as before.
    internal sealed class QueryResources(CharacterBody3D body) : IDisposable
    {
        internal float ContactOffset { get; } = RootContactOffset(body);
        private readonly ulong _owner = body.GetInstanceId();
        private readonly Rid _rid = body.GetRid();
        private PhysicsTestMotionParameters3D? _parameters;
        private PhysicsTestMotionResult3D? _result;
        private PhysicsRayQueryParameters3D? _ray;
        private bool _disposed;

        private void RequireOwner(CharacterBody3D current)
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            if (!GodotObject.IsInstanceValid(current) || current.GetInstanceId() != _owner || !current.GetRid().Equals(_rid))
                throw new InvalidOperationException("Native step query resources belong to another body.");
        }

        internal PhysicsTestMotionParameters3D MotionParameters(CharacterBody3D current)
        {
            RequireOwner(current);
            _parameters ??= new();
            _parameters.Margin = current.SafeMargin;
            _parameters.MaxCollisions = 4;
            return _parameters;
        }

        internal PhysicsTestMotionResult3D MotionResult(CharacterBody3D current)
        {
            RequireOwner(current);
            return _result ??= new();
        }

        internal PhysicsRayQueryParameters3D SupportRay(CharacterBody3D current)
        {
            RequireOwner(current);
            if (_ray is null)
                _ray = CreateSupportRay(Vector3.Zero, Vector3.Zero, current.CollisionMask, _rid);
            _ray.CollisionMask = current.CollisionMask;
            return _ray;
        }

        public void Dispose()
        {
            if (_disposed) return;
            _disposed = true;
            _ray?.Dispose();
            _result?.Dispose();
            _parameters?.Dispose();
        }
    }
}
