using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal enum FalloutClaimOutcome { Follows, Reaches, GivesUp }

/// <summary>Somebody who saw their things being taken goes after the thief to have them back, for as long as their patience lasts.</summary>
internal sealed record FalloutTheftClaim(FalloutFormKey Owner, double Seconds = 0)
{
    internal const double Patience = 20;

    internal (FalloutTheftClaim State, FalloutClaimOutcome Outcome) Advance(double delta, float distance, float reach)
    {
        if (!double.IsFinite(delta) || delta < 0 || !float.IsFinite(distance) || distance < 0) throw new InvalidDataException("A claim's time or distance is invalid.");
        var next = this with { Seconds = Seconds + delta };
        return (next, distance <= reach ? FalloutClaimOutcome.Reaches : next.Seconds >= Patience ? FalloutClaimOutcome.GivesUp : FalloutClaimOutcome.Follows);
    }
}
