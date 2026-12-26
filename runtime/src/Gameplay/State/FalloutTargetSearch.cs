using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>How long somebody goes on looking for a foe they no longer notice.</summary>
internal readonly record struct FalloutSearchPatience(float Lost, float NeverSeen, float Away)
{
    // A little of their own for everybody, so that a whole camp does not give up in the same moment.
    private const float LeastMore = 5, MostMore = 8;

    internal static FalloutSearchPatience Read(FalloutPluginStack records) => new(records.NumericSettings.Float("fCombatDetectionLostTime"),
        records.NumericSettings.Float("fCombatSearchTargetHiddenRemoveTime"), records.NumericSettings.Float("fCombatTargetLostRemoveTime"));

    internal double For(bool found, bool ordered, Func<float> random) => ordered ? Away : found ? Lost + LeastMore + (MostMore - LeastMore) * Math.Clamp(random(), 0, 1) : NeverSeen;
}

/// <summary>What somebody in a fight knows of where their foe is: found once or never, for how long unseen, and where they take them to be.</summary>
internal sealed record FalloutTargetSearch(bool Found = false, double UnseenSeconds = 0, double Patience = 0, IReadOnlyList<float>? Believed = null, bool Ordered = false)
{
    internal bool Lost => UnseenSeconds > 0;

    internal void Validate()
    {
        if (!double.IsFinite(UnseenSeconds) || UnseenSeconds < 0 || !double.IsFinite(Patience) || Patience < 0 ||
            Believed is not null && (Believed.Count != 3 || Believed.Any(value => !float.IsFinite(value))))
            throw new InvalidDataException("Saved search for a foe is invalid.");
    }

    internal FalloutTargetSearch Finds() => this with { Found = true, UnseenSeconds = 0, Patience = 0, Believed = null };

    /// <summary>A noise tells where to look, and that there still is somebody to look for.</summary>
    internal FalloutTargetSearch Hears(IReadOnlyList<float> place) => this with { UnseenSeconds = double.Epsilon, Patience = 0, Believed = place };

    /// <summary>Another moment without noticing them. The place they were last at stays what it was.</summary>
    internal (FalloutTargetSearch State, bool GivesUp) Misses(double delta, IReadOnlyList<float> lastPlace, bool resident, FalloutSearchPatience patience, Func<float> random)
    {
        if (!double.IsFinite(delta) || delta < 0) throw new InvalidDataException("A search goes forward in time.");
        var limit = Lost && Patience > 0 ? Patience : patience.For(Found, Ordered, random);
        var next = this with { UnseenSeconds = Math.Max(double.Epsilon, UnseenSeconds + delta), Patience = limit, Believed = Believed ?? lastPlace };
        return (next, next.UnseenSeconds >= limit && !(Ordered && resident));
    }
}
