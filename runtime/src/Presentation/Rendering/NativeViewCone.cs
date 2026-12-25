using Godot;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>Roughly what an eye sees: everything around one direction, up to a certain angle.</summary>
internal readonly record struct NativeViewCone(Vector3 Eye, Vector3 Toward, float HalfAngle)
{
    private readonly float _cosine = MathF.Cos(HalfAngle), _sine = MathF.Sin(HalfAngle);

    /// <param name="spare">How much wider than the picture, as an angle.</param>
    internal static NativeViewCone Of(Camera3D camera, float spare)
    {
        var view = camera.GetViewport();
        // Two eyes in a headset see wider than any one picture says, and a map seen from above has no angle at all.
        var half = camera.Projection != Camera3D.ProjectionType.Perspective ? MathF.PI : view.UseXR ? Mathf.DegToRad(65) : Corner(camera.Fov, view.GetVisibleRect().Size);
        return new(camera.GlobalPosition, -camera.GlobalBasis.Z.Normalized(), Math.Min(MathF.PI, half + spare));
    }

    private static float Corner(float fov, Vector2 size) => MathF.Atan(MathF.Tan(Mathf.DegToRad(fov) / 2) * MathF.Sqrt(1 + size.X * size.X / (size.Y * size.Y)));

    /// <summary>Whether anything of a ball can be seen, as far as its direction goes.</summary>
    internal bool Meets(Vector3 middle, float radius)
    {
        var away = middle - Eye; var along = away.Dot(Toward);
        return MathF.Sqrt(Math.Max(0, away.LengthSquared() - along * along)) * _cosine - along * _sine <= radius;
    }
}
