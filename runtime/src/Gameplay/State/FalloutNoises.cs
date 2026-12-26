using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>A shot, a blast or something a script lets be heard. The position is in game units; without a cell it is where the player is.</summary>
internal sealed record FalloutNoise(FalloutFormKey Maker, float X, float Y, float Z, int Level, double Made, long Order, bool AtMaker, FalloutFormKey? Cell = null);

/// <summary>What has just been heard. Each maker's last noise counts, and only for a few seconds.</summary>
internal sealed class FalloutNoises
{
    private readonly Dictionary<(FalloutFormKey Maker, bool AtMaker), FalloutNoise> _noises = [];
    private double _now;
    internal long Order { get; private set; }

    /// <summary>The game's own coding of how loud a weapon or a blast is: 0 loud, 1 normal, 2 silent.</summary>
    internal static int Loudness(FalloutPluginStack records, uint kind) => unchecked((int)records.NumericSettings.IntegerBits(kind switch
    {
        0 => "iSoundLevelLoud",
        1 => "iSoundLevelNormal",
        2 => "iSoundLevelSilent",
        _ => throw new InvalidDataException($"Sound level {kind} is unknown."),
    }));

    internal void Make(FalloutFormKey maker, float x, float y, float z, int level, bool atMaker, FalloutFormKey? cell = null)
    {
        if (level <= 0 || !float.IsFinite(x) || !float.IsFinite(y) || !float.IsFinite(z)) return;
        _noises[(maker, atMaker)] = new(maker, x, y, z, level, _now, ++Order, atMaker, cell);
    }

    internal void Advance(double seconds, double lasting)
    {
        _now += seconds;
        if (_noises.Count == 0) return;
        foreach (var (key, noise) in _noises.ToArray()) if (_now - noise.Made > lasting) _noises.Remove(key);
    }

    /// <summary>Whatever was made after the last one somebody took note of, loudest first.</summary>
    internal IEnumerable<FalloutNoise> Since(long order) => _noises.Values.Where(noise => noise.Order > order).OrderByDescending(noise => noise.Level).ThenByDescending(noise => noise.Order);

    /// <summary>How loud somebody has been themselves just now.</summary>
    internal int LevelOf(FalloutFormKey maker, double within) => _noises.TryGetValue((maker, true), out var noise) && _now - noise.Made <= within ? noise.Level : 0;
}
