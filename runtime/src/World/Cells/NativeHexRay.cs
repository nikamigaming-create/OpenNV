using Godot;

namespace OpenNV.Runtime.World.Cells;

/// <summary>Visible portion of the desktop or tracked pointer ray.</summary>
internal readonly record struct NativeHexRay(Vector3 From, Vector3 To)
{
    internal static NativeHexRay? Screen(Camera3D camera, Vector2? pixel, float ceiling) =>
        pixel is { } position ? Trace(camera.ProjectRayOrigin(position), camera.ProjectRayNormal(position), camera.Far, ceiling) : null;

    internal static NativeHexRay? Trace(Vector3 eye, Vector3 forward, float distance, float ceiling)
    {
        if (!eye.IsFinite() || !forward.IsFinite() || !float.IsFinite(distance) || !float.IsFinite(ceiling) ||
            distance <= 0 || forward.LengthSquared() < .0001f) return null;
        var direction = forward.Normalized();
        if (direction.Y >= -.001f) return null;
        var skip = eye.Y > ceiling ? (ceiling - eye.Y) / direction.Y : 0;
        if (skip >= distance) return null;
        return new(eye + direction * skip, eye + direction * distance);
    }
}
