using System.ComponentModel;
using Godot;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("A lamp or the sun. It shines along the -Z of its turn.")]
internal sealed record SharedLight(
    [property: Description("\"lamp\" shines to all sides, \"spot\" into a cone, \"sun\" everywhere alike.")] string Kind,
    float[] At,
    float[] Turn,
    [property: Description("Amounts of red, green and blue light.")] float[] Colour,
    [property: Description("What the colour is multiplied by. A white surface that a sun of 1 falls on squarely is shown white.")] float Energy,
    bool Shadows,
    [property: Description("Metres to where the light ends.")] float? Range = null,
    [property: Description("At the share d of the range is left (1 - d^4)^2 x (distance in metres)^-Fade of a lamp's light.")] float? Fade = null,
    [property: Description("From the middle of a spot's cone to its edge.")] float? Angle = null,
    [property: Description("The placed thing that shines.")] string? Thing = null)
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
