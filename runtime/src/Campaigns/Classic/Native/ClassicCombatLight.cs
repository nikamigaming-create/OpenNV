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

    /// <summary>Penalty at one hex under the map's ambient light and the lamps that reach it.</summary>
    internal static int Resolve(int percent, IEnumerable<ClassicLightSample> lights)
    {
        var intensity = Background;
        foreach (var sample in lights)
        {
            if (sample.Intensity < 0 || sample.Radius < 0 || sample.Distance < 0) throw new InvalidDataException("Negative MAP light input.");
            var radius = Math.Min(8, sample.Radius);
            if (sample.Distance > radius || radius == 0 || sample.Intensity == 0) continue;
            var source = Math.Min(Maximum, sample.Intensity);
            intensity = Math.Min(Maximum, intensity + source - sample.Distance * ((source - Background) / (radius + 1)));
        }
        return Penalty(Math.Max(intensity, Ambient(percent)));
    }

    internal static int PlayerPenalty(ClassicPlayerSession player, int target, Func<int, int, bool> reaches)
    {
        var lights = new List<ClassicLightSample>();
        foreach (var obj in player.Level.Objects.TopLevelObjects)
        {
            if (obj.Elevation != player.Elevation || obj.Tile < 0 || (obj.Flags & 1) != 0) continue;
            var (intensity, radius) = player.Progress.Lights.TryGetValue(player.MapPath + ":" + obj.Serial, out var set)
                ? (Maximum * set[0] / 100, set[1]) : (obj.Flags & 0x20) != 0 ? (obj.LightIntensity, obj.LightRadius) : (0, 0);
            if (radius == 0 || intensity == 0) continue;
            var tile = obj.Prototype.ObjectType == 1 ? player.ActorMotion.CurrentTile(obj) : obj.Tile;
            var distance = ClassicHexGrid.Distance(tile, target);
            if (distance <= 1 || distance <= Math.Min(8, radius) && reaches(tile, target)) lights.Add(new(intensity, radius, distance));
        }
        return Resolve(player.CampaignEvents.AmbientPercent ?? 100, lights);
    }
}
