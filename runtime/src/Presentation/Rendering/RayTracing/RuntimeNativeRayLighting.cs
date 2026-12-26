using Godot;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// Lights one loaded place with rays for as long as it is in the scene. Where the graphics card cannot follow them there is none of these, and
/// shadow maps do all of it.
/// </summary>
internal sealed partial class RuntimeNativeRayLighting : Node
{
    /// <summary>How much of the sun is kept from whatever stands in the shade. The sky still lights it.</summary>
    internal const float Shade = .85f;
    private const float Corners = .75f;
    // Half as wide as the sun looks in the sky, in radians, and a little more for the haze around it.
    private const float SunHalfWidth = .008f;
    private static readonly StringName EyeName = "opennv_ray_eye", StepsName = "opennv_ray_steps";

    private readonly NativeRayScene _place = null!;
    private readonly NativeRayEffect _effect = null!;
    private readonly Func<Vector3>? _towardSun;
    private readonly NativeRayLamps _lamps = new();

    public RuntimeNativeRayLighting() { }

    private RuntimeNativeRayLighting(NativeRayScene place, Func<Vector3>? towardSun)
    {
        Name = "RayLighting";
        (_place, _towardSun, _effect) = (place, towardSun, new NativeRayEffect(place));
    }

    /// <summary>Begins to light a place through the effects of its picture. Rooms have no sun.</summary>
    internal static RuntimeNativeRayLighting? For(NativeRayScene place, Compositor picture, Func<Vector3>? towardSun)
    {
        if (!NativeRayScene.Supported) return null;
        var lighting = new RuntimeNativeRayLighting(place, towardSun);
        picture.CompositorEffects = [.. picture.CompositorEffects, lighting._effect];
        return lighting;
    }

    public override void _EnterTree() => RenderingServer.FramePreDraw += Publish;

    public override void _ExitTree()
    {
        RenderingServer.FramePreDraw -= Publish;
        RenderingServer.GlobalShaderParameterSet(EyeName, Vector4.Zero);
        _lamps.Clear();
        _effect.Retire();
    }

    private void Publish()
    {
        if (GetViewport().GetCamera3D() is not { } camera) return;
        _place.Publish();
        var pictures = _effect.Hang();
        var eye = camera.GlobalPosition;
        var share = RenderingRoom.Tight ? 2 : 1;
        const int lampShare = 2;
        var full = NativeExteriorDetailBlend.FullWorld;
        _effect.Follow(new(_towardSun?.Invoke() ?? Vector3.Up, _towardSun is null ? -1 : SunHalfWidth, full with { Z = NativeExteriorDetailBlend.OwnThings * NativeExteriorDetailBlend.StandInFades },
            NativeExteriorDetailBlend.LoadedLand, _lamps.Around(eye), share, lampShare));
        RenderingServer.GlobalShaderParameterSet(EyeName, new Vector4(eye.X, eye.Y, eye.Z, pictures is null ? 0 : pictures.Of.Eyes > 1 ? -1 : 1));
        if (pictures is not null) RenderingServer.GlobalShaderParameterSet(StepsName, new Vector4(pictures.Of.Share, pictures.Of.LampShare, Shade, Corners));
    }
}
