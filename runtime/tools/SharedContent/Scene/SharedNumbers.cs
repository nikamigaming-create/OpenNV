using Godot;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Places, turns and colours as the plain rows of numbers that a document holds.</summary>
internal static class SharedNumbers
{
    /// <summary>How many numbers a place and a colour take.</summary>
    internal const int PlaceLength = 12, ToneLength = 4;

    internal static float[] Row(this Vector2 value) => [value.X, value.Y];
    internal static float[] Row(this Vector3 value) => [value.X, value.Y, value.Z];
    internal static float[] Row(this Vector4 value) => [value.X, value.Y, value.Z, value.W];
    internal static float[] Row(this Quaternion value) => [value.X, value.Y, value.Z, value.W];
    internal static float[] Row(this Color value) => [value.R, value.G, value.B, value.A];

    /// <summary>The colour of a light or of the air as amounts of light, where twice the number is twice as bright.</summary>
    internal static float[] Light(this Color value)
    {
        var light = value.SrgbToLinear();
        return [light.R, light.G, light.B];
    }

    /// <summary>Where the three axes of a thing end up, one after the other, and then its middle.</summary>
    internal static float[] Row(this Transform3D value) =>
        [.. value.Basis.X.Row(), .. value.Basis.Y.Row(), .. value.Basis.Z.Row(), .. value.Origin.Row()];
}
