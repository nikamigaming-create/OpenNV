namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Height of the portrait relative to an ordinary face, offsets in metres and the camera angle from the listener, in degrees.</summary>
/// <param name="FaceHeight">For a fixed head, height of the neck joint above the base, independent of the hands' pose.</param>
/// <param name="Elevation">Angle in degrees from the speaker up to the lens. Does not move the listener.</param>
internal sealed record ClassicFraming(float Scale = 1, float Right = 0, float Up = 0, float Yaw = 0, float? FaceHeight = null, float Elevation = 0,
    ClassicPortraitPose? Pose = null, float BrowDepth = .115f, ClassicPortraitTake[]? Takes = null)
{
    // The same speaker may have a different performance in another script branch.
    // An exact head and room pair takes precedence over a head alone.
    internal ClassicPortraitTake? Select(string? head, string? room)
    {
        if (Takes is null || head is null) return null;
        var matches = Takes.Where(t => t.Head.Equals(head, StringComparison.OrdinalIgnoreCase));
        return (room is null ? null : matches.SingleOrDefault(t => string.Equals(t.Room, room, StringComparison.OrdinalIgnoreCase)))
            ?? matches.SingleOrDefault(t => t.Room is null);
    }
}

/// <summary>One appearance of the same speaker, indexed by the head and background chosen by the dialogue script.</summary>
internal sealed record ClassicPortraitTake(string Head, ClassicFraming Camera, string? Room = null,
    ClassicLamp[]? Lamps = null, string[]? Doff = null, string? Scene = null, bool Embedded = false);

/// <summary>
/// Rest attitude of a speaker in a framed conversation. Degrees down, toward picture right and clockwise,
/// independent of where the lens is. The shoulder girdle has its own heading and roll.
/// NeckBend flexes the cervical chain below the skull. Shrug elevates the outer ends of both clavicles.
/// </summary>
internal sealed record ClassicPortraitPose(float Nod = 0, float Turn = 0, float Roll = 0, float Chest = 0, float Bank = 0,
    float Bend = 0, float ArmSpread = 0, float NeckBend = 0, float Shrug = 0)
{
    internal void Validate()
    {
        if (!(Math.Abs(Nod) < 90 && Math.Abs(Turn) < 90 && Math.Abs(Roll) < 90 && Math.Abs(Chest) < 90 && Math.Abs(Bank) < 90 &&
            Math.Abs(Bend) < 90 && ArmSpread is >= 0 and <= 1 && Math.Abs(NeckBend) < 90 && Math.Abs(Shrug) < 90))
            throw new InvalidDataException("Invalid dialogue attitude.");
    }
}

/// <summary>
/// One of the lamps that light a portrait, as whoever looks at it sees them: At is so many metres to the right, up and
/// toward the eye from the middle of the face, for somebody of ordinary size.
/// </summary>
internal sealed record ClassicLamp(float[] At, string Color, float Energy, float Specular = .34f,
    float Radius = 0, float[]? Target = null, float Cone = 35)
{
    internal void Validate()
    {
        if (At is not { Length: 3 } || !At.All(float.IsFinite) || (At[0] == 0 && At[2] == 0) ||
            !float.IsFinite(Energy) || Energy < 0 || !float.IsFinite(Specular) || Specular < 0 ||
            !float.IsFinite(Radius) || Radius < 0 || !(Cone is > 0 and < 90) ||
            Target is not null && (Target.Length != 3 || !Target.All(float.IsFinite) || Target[0] == At[0] && Target[2] == At[2]) ||
            Color is not { Length: 6 } || !Color.All(Uri.IsHexDigit))
            throw new InvalidDataException("Invalid portrait light.");
    }

    /// <summary>A hard warm lamp from one side and a cold one behind the other shoulder.</summary>
    internal static readonly ClassicLamp[] Ordinary = [new([-1.05f, .6f, .37f], "ffcb8e", 15), new([.75f, .35f, -.63f], "6f90dc", 6)];
}
