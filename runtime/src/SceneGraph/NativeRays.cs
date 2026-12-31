using Godot;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>Questions to the physics along a straight line. As with <see cref="NativeSurfaces"/>, nothing is left out of the engine's own call.</summary>
internal static class NativeRays
{
    private static readonly Godot.Collections.Array<Rid> Nobody = [];

    internal static PhysicsRayQueryParameters3D Between(Vector3 from, Vector3 to, uint collisionMask = uint.MaxValue, Godot.Collections.Array<Rid>? exclude = null)
    {
        var ray = PhysicsRayQueryParameters3D.Create(from, to, collisionMask, exclude ?? Nobody);
        GC.KeepAlive(exclude);
        return ray;
    }
}
