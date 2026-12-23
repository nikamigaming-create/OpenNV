using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutCasinoWinningsSnapshot(IReadOnlyDictionary<string, int> Earned);

/// <summary>What the player has won or lost at each casino. A casino takes notice at every quarter of the most that it can bear, and shows the player the door at the last.</summary>
internal sealed class FalloutCasinoWinnings
{
    internal const int Banned = 4;
    private readonly Dictionary<FalloutFormKey, int> _earned = [];
    internal int Earned(FalloutFormKey casino) => _earned.GetValueOrDefault(casino);
    internal int Level(FalloutCasino casino) => casino.MostWinnings <= 0 ? 0 : (int)Math.Clamp((long)Earned(casino.Form) * Banned / casino.MostWinnings, 0, Banned);
    internal void Earn(FalloutCasino casino, int chips) => _earned[casino.Form] = (int)Math.Clamp((long)Earned(casino.Form) + chips, -1_000_000_000, 1_000_000_000);
    internal void SetLevel(FalloutCasino casino, int level) => _earned[casino.Form] = (int)((long)casino.MostWinnings * Math.Clamp(level, 0, Banned) / Banned);

    internal FalloutCasinoWinningsSnapshot? Capture() => _earned.Count == 0 ? null :
        new(_earned.OrderBy(entry => entry.Key.ToString(), StringComparer.Ordinal).ToDictionary(entry => $"{entry.Key.OwnerPlugin}:{entry.Key.ObjectId:x6}", entry => entry.Value));
    internal void Restore(FalloutCasinoWinningsSnapshot? snapshot)
    {
        _earned.Clear();
        foreach (var (key, value) in snapshot?.Earned ?? new Dictionary<string, int>())
        {
            var at = key.LastIndexOf(':');
            if (at <= 0 || !uint.TryParse(key.AsSpan(at + 1), System.Globalization.NumberStyles.HexNumber, null, out var id)) throw new InvalidDataException("Saved casino winnings name no casino.");
            _earned.Add(new(key[..at], id), value);
        }
    }
}
