namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Height of the portrait relative to an ordinary face, offsets in metres and the camera angle from the listener, in degrees.</summary>
/// <param name="FaceHeight">For a fixed head, height of the neck joint above the base, independent of the hands' pose.</param>
internal sealed record ClassicFraming(float Scale = 1, float Right = 0, float Up = 0, float Yaw = 0, float? FaceHeight = null);

/// <summary>
/// One of the lamps that light a portrait, as whoever looks at it sees them: At is so many metres to the right, up and
/// toward the eye from the middle of the face, for somebody of ordinary size.
/// </summary>
internal sealed record ClassicLamp(float[] At, string Color, float Energy)
{
    /// <summary>A hard warm lamp from one side and a cold one behind the other shoulder.</summary>
    internal static readonly ClassicLamp[] Ordinary = [new([-1.05f, .6f, .37f], "ffcb8e", 15), new([.75f, .35f, -.63f], "6f90dc", 6)];
}
