namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal readonly record struct ClassicLightSample(int Intensity, int Radius, int Distance);

/// <summary>
/// Combat reads campaign and MAP lighting, independent of Godot exposure,
/// shadow quality or the camera. Only the player's attack uses this penalty.
/// </summary>
internal static class ClassicCombatLight
{
    private const int Maximum = 65536;
    private const int Background = 655;

    internal static int Ambient(int percentage) => percentage switch
    {
        < 0 or > 100 => throw new InvalidDataException("Invalid source ambient percentage."),
        < 50 => 16384 + 24576 * percentage / 100,
        50 => 40960,
        _ => 40960 + 24576 * percentage / 100
    };

    internal static int Penalty(int intensity) => intensity switch
    {
        < 0 or > Maximum => throw new InvalidDataException("Invalid source light intensity."),
        <= 26214 => 40,
        <= 39321 => 25,
        <= 52428 => 10,
        _ => 0
    };

    internal static int Resolve(int percent, IEnumerable<ClassicLightSample> lights)
    {
        var ambient = Ambient(percent);
        if (Penalty(ambient) == 0) return 0;
        var minimum = Background;
        var maximum = Background;
        foreach (var sample in lights)
        {
            if (sample.Intensity < 0 || sample.Radius < 0 || sample.Distance < 0)
                throw new InvalidDataException("Negative MAP light input.");
            var radius = Math.Min(8, sample.Radius);
            if (sample.Distance > radius || radius == 0 || sample.Intensity == 0) continue;
            var intensity = Math.Min(Maximum, sample.Intensity);
            var decrement = (intensity - Background) / (radius + 1);
            var contribution = intensity - sample.Distance * decrement;
            maximum = Math.Min(Maximum, maximum + contribution);
            // No intervening hex can occlude the source or its first ring.
            // Beyond that, use both bounds until the engine's propagation
            // masks are implemented. Never choose between different roll bands.
            if (sample.Distance <= 1) minimum = Math.Min(Maximum, minimum + contribution);
        }
        var penalty = Penalty(Math.Max(minimum, ambient));
        if (penalty != Penalty(Math.Max(maximum, ambient)))
            throw new NotSupportedException("Attack needs the occluded tile-light propagation mask.");
        return penalty;
    }

    internal static int PlayerPenalty(ClassicPlayerSession player, int target)
    {
        var percent = player.CampaignEvents.AmbientPercent ??
            throw new NotSupportedException("No source ambient light is available for the attack.");
        IEnumerable<ClassicLightSample> Samples()
        {
            foreach (var obj in player.Level.Objects.TopLevelObjects)
            {
                if (obj.Elevation != player.Elevation || obj.Tile < 0 || (obj.Flags & 0x21) != 0x20 ||
                    obj.LightRadius == 0 || obj.LightIntensity == 0) continue;
                if (obj.Prototype.ObjectType is 0 or 1)
                    throw new NotSupportedException("Moving light needs a live emitter location.");
                yield return new(obj.LightIntensity, obj.LightRadius, ClassicHexGrid.Distance(obj.Tile, target));
            }
        }
        return Resolve(percent, Samples());
    }
}
