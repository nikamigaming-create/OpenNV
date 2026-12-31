using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>Counts what friends do to each other by mistake, and tells when it is one too many.</summary>
internal sealed class FalloutFriendlyHits(FalloutPluginStack records)
{
    private const int Allies = 2, Friends = 3;
    private readonly Dictionary<(FalloutFormKey Victim, FalloutFormKey Attacker), (int Count, double First, double Last)> _hits = [];
    private double _now;

    internal void Advance(double seconds) => _now += seconds;

    private float Lasting => records.NumericSettings.Float("fFriendHitTimer");

    /// <summary>How often somebody was struck by one of their own lately; by anybody of them when none is named.</summary>
    internal int Count(FalloutFormKey victim, FalloutFormKey? attacker = null) => _hits.Where(hit => hit.Key.Victim == victim && (attacker is null || hit.Key.Attacker == attacker) &&
        _now - hit.Value.First <= Lasting).Sum(hit => hit.Value.Count);

    /// <summary>Notes a hit and says whether it is let go. The pellets of one shot land in one moment and are one hit.</summary>
    internal bool Forgives(FalloutFormKey victim, FalloutFormKey attacker, uint relation, bool inCombat)
    {
        if (relation is not (Allies or Friends)) return false;
        var kept = _hits.GetValueOrDefault((victim, attacker));
        if (kept.Count == 0 || _now - kept.First > Lasting) kept = (1, _now, _now);
        else if (kept.Last != _now) kept = (kept.Count + 1, kept.First, _now);
        _hits[(victim, attacker)] = kept;
        var allowed = unchecked((int)records.NumericSettings.IntegerBits(relation == Allies ? inCombat ? "iAllyHitCombatAllowed" : "iAllyHitNonCombatAllowed" :
            inCombat ? "iFriendHitCombatAllowed" : "iFriendHitNonCombatAllowed"));
        return kept.Count <= allowed;
    }
}
