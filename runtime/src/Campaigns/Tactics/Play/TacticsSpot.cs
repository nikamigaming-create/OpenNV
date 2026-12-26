using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A place in a mission in the game's units of 25 centimetres. Y points up.</summary>
internal readonly record struct TacticsSpot(float X, float Y, float Z)
{
    internal static TacticsSpot OfMetres((float X, float Y, float Z) place) =>
        new(place.X / TacticsPoint.Metres, place.Y / TacticsPoint.Metres, place.Z / TacticsPoint.Metres);

    public static TacticsSpot operator +(TacticsSpot a, TacticsSpot b) => new(a.X + b.X, a.Y + b.Y, a.Z + b.Z);
    public static TacticsSpot operator -(TacticsSpot a, TacticsSpot b) => new(a.X - b.X, a.Y - b.Y, a.Z - b.Z);
    public static TacticsSpot operator *(TacticsSpot a, float times) => new(a.X * times, a.Y * times, a.Z * times);

    internal float Length => MathF.Sqrt(X * X + Y * Y + Z * Z);
    internal float Flat => MathF.Sqrt(X * X + Z * Z);

    /// <summary>How far away another place is, in metres.</summary>
    internal float MetresTo(TacticsSpot other) => (other - this).Length * TacticsPoint.Metres;

    internal TacticsSpot Above(float height) => this with { Y = Y + height };
}
