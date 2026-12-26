using Godot;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>A lamp or the sun. It shines along the -Z of its turn.</summary>
/// <param name="Kind">"lamp" shines to all sides, "spot" into a cone, "sun" everywhere alike.</param>
/// <param name="Colour">Amounts of red, green and blue light.</param>
/// <param name="Energy">What the colour is multiplied by. A white surface that a sun of 1 falls on squarely is shown white.</param>
/// <param name="Range">Metres to where the light ends.</param>
/// <param name="Fade">At the share d of the range is left (1 - d^4)^2 x (distance in metres)^-Fade of a lamp's light.</param>
/// <param name="Angle">From the middle of a spot's cone to its edge.</param>
/// <param name="Thing">The placed thing that shines.</param>
internal sealed record SharedLight(string Kind, float[] At, float[] Turn, float[] Colour, float Energy, bool Shadows,
    float? Range = null, float? Fade = null, float? Angle = null, string? Thing = null)
{
    internal static SharedLight Read(Light3D light, Transform3D place, string? thing = null)
    {
        var (kind, range, fade, angle) = light switch
        {
            OmniLight3D lamp => ("lamp", lamp.OmniRange, lamp.OmniAttenuation, (float?)null),
            SpotLight3D spot => ("spot", spot.SpotRange, spot.SpotAttenuation, Mathf.DegToRad(spot.SpotAngle)),
            _ => ("sun", (float?)null, (float?)null, (float?)null),
        };
        return new(kind, place.Origin.Row(), place.Basis.GetRotationQuaternion().Row(), light.LightColor.Light(), light.LightEnergy, light.ShadowEnabled, range, fade, angle, thing);
    }
}
