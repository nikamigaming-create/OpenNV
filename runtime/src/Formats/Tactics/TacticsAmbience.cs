namespace OpenNV.Runtime.Formats.Tactics;

internal enum TacticsTimeOfDay
{
    Always = 0,
    Day = 1,
    Dawn = 2,
    Dusk = 3,
    Night = 4,
}

/// <summary>A sound that belongs to a place and not to a thing.</summary>
/// <param name="Shuffled">The files are played in any order.</param>
/// <param name="InRadius">It is heard around its place, and not everywhere.</param>
/// <param name="Least">The shortest pause between two of them, and <paramref name="Most"/> the longest.</param>
/// <param name="Except">It is heard at any time but the named one.</param>
/// <param name="Zone">It is heard only by somebody in this zone, if one is named.</param>
/// <param name="Silent">The zones in which it is not heard.</param>
internal sealed record TacticsAmbience(string Name, int Number, bool Shuffled, IReadOnlyList<string> Files, bool InRadius, TacticsPoint Place,
    int Near, int Far, int Volume, float VolumeSpread, float PitchSpread, bool Looping, int Least, int Most, TacticsTimeOfDay Time, bool Except, string Zone, IReadOnlyList<string> Silent)
{
    internal static TacticsAmbience Read(TacticsReader reader)
    {
        if (reader.Part("<ambientSound>") != 3) throw reader.Wrong("the sound has an unknown version");
        var name = reader.Text();
        var number = reader.Int();
        var shuffled = reader.Switch();
        var files = reader.List(4, reader.Text);
        var inRadius = reader.Switch();
        var place = reader.Point();
        var (near, far, volume) = (reader.Int(), reader.Int(), reader.Int());
        var (volumeSpread, pitchSpread) = (reader.Float(), reader.Float());
        var looping = reader.Switch();
        var (least, most) = (reader.Int(), reader.Int());
        var time = (TacticsTimeOfDay)reader.Int();
        if (!Enum.IsDefined(time)) throw reader.Wrong("the time of day is unknown");
        reader.Nothing(17);
        var except = reader.Switch();
        return new(name, number, shuffled, files, inRadius, place, near, far, volume, volumeSpread, pitchSpread, looping, least, most, time, except, reader.Text(), reader.List(4, reader.Text));
    }
}
