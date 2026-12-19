using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A single elevation can span exposed rock, a blast door and occupied rooms.
/// Interpolate the room finish under the viewer using the same square centers
/// as the visible ceiling. Never change source object lights or combat queries.
/// </summary>
internal sealed class ClassicRoomLighting(
    bool[] covered, Godot.Environment environment, DirectionalLight3D sky, DirectionalLight3D? bounce,
    ReflectionProbe? probe, float ambient, bool masonry)
{
    private float _last = -1;
    private float _script = 1;
    private static readonly Vector3 First = Fo1HexMath.FloorPatchCenter(0);
    private static readonly float Width = Fo1HexMath.FloorPatchCenter(1).X - First.X;
    private static readonly float Depth = Fo1HexMath.FloorPatchCenter(Fo1HexMath.FloorWidth).Z - First.Z;

    internal void SetLight(float factor)
    {
        _script = factor;
        _last = -1;
    }

    internal static float Cover(ReadOnlySpan<bool> roof, Vector3 feet)
    {
        var x = (feet.X - First.X) / Width;
        var z = (feet.Z - First.Z) / Depth;
        var i = Mathf.FloorToInt(x);
        var j = Mathf.FloorToInt(z);
        var sx = Mathf.SmoothStep(0, 1, x - i);
        var sz = Mathf.SmoothStep(0, 1, z - j);
        static float At(ReadOnlySpan<bool> map, int column, int row) =>
            column is >= 0 and < Fo1HexMath.FloorWidth && row is >= 0 and < Fo1HexMath.FloorHeight &&
            map[row * Fo1HexMath.FloorWidth + column] ? 1 : 0;
        return Mathf.Lerp(
            Mathf.Lerp(At(roof, i, j), At(roof, i + 1, j), sx),
            Mathf.Lerp(At(roof, i, j + 1), At(roof, i + 1, j + 1), sx), sz);
    }

    internal void Update(Vector3 feet)
    {
        var fraction = Cover(covered, feet);
        if (Math.Abs(fraction - _last) < .002f) return;
        _last = fraction;
        float Blend(float outside, float inside) => Mathf.Lerp(outside, inside, fraction);
        if (bounce is null)
        {
            // The sun remains outside. Real geometry casts moving shadows
            // into openings while the viewer adapts to the shaded space.
            environment.AmbientLightEnergy = ambient * _script * Blend(1, .57f);
            environment.TonemapExposure = Blend(1.14f, 1.59f);
            environment.VolumetricFogDensity = Blend(.004f, .0025f);
            sky.LightEnergy = _script * 1.52f;
            return;
        }
        environment.AmbientLightEnergy = ambient * _script * Blend(masonry ? .57f : .83f, .52f);
        environment.TonemapExposure = Blend(masonry ? 1.86f : 2.16f, 1.86f);
        environment.VolumetricFogDensity = Blend(.017f, .005f);
        environment.GlowIntensity = Blend(.38f, .28f);
        sky.LightEnergy = _script * Blend(masonry ? .29f : .71f, .18f);
        bounce.LightEnergy = _script * Blend(masonry ? .16f : .29f, .147f);
        if (probe is not null) probe.Intensity = Blend(.83f, .58f);
    }
}
