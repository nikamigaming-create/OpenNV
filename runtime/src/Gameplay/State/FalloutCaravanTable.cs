using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>
/// The bidding before a game of Caravan. The other one names a stake first; the player matches it or goes above it, and the other one goes along
/// with whatever the player settles on. Only sums that both can really pay with the money they carry can be named.
/// </summary>
internal sealed class FalloutCaravanBetting
{
    // The files do not say how much of the most they may lose somebody asks for at first.
    private const double OpeningShare = .5;
    private readonly Func<int, bool> _payable;
    internal int Maximum { get; }
    internal int Offered { get; }
    internal int Own { get; private set; }

    internal FalloutCaravanBetting(int maximum, Func<int, bool> payable)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(maximum);
        _payable = payable;
        Maximum = maximum;
        var wish = Math.Min(maximum, Math.Max(1, (int)(maximum * OpeningShare)));
        for (var sum = wish; sum > 0 && Offered == 0; sum--) if (payable(sum)) Offered = sum;
        for (var sum = wish + 1; sum <= maximum && Offered == 0; sum++) if (payable(sum)) Offered = sum;
    }

    internal bool CanMatch => Own < Offered;
    internal bool CanRaise => Next is not null;
    internal bool CanAccept => Own >= Offered;
    internal void Match()
    {
        if (CanMatch) Own = Offered;
    }
    internal void Raise()
    {
        if (Next is { } next) Own = next;
    }

    // Small sums rise by single caps and larger ones by the sizes that bills and chips come in, so that a rich table is not a thousand key presses.
    private int? Next
    {
        get
        {
            var from = Math.Max(Own, Offered);
            if (from >= Maximum) return null;
            var step = from switch { >= 1000 => 100, >= 100 => 25, >= 25 => 5, _ => 1 };
            for (var sum = Math.Min(Maximum, from + step); sum <= Maximum; sum++) if (_payable(sum)) return sum;
            for (var sum = Math.Min(Maximum, from + step) - 1; sum > from; sum--) if (_payable(sum)) return sum;
            return null;
        }
    }
}

/// <summary>What a deck must be before anybody plays with it: at least thirty cards, no card of one set twice, and numbers enough to open with.</summary>
internal static class FalloutCaravanDeckRules
{
    internal const int Least = 30;
    internal const int LeastNumbers = 3;

    internal static bool MayAdd(IEnumerable<FalloutCaravanMatch.Card> deck, FalloutCaravanMatch.Card card) => deck.All(other => other.Identity.Form != card.Identity.Form);

    /// <summary>Whether the deck may be played with.</summary>
    internal static bool Allowed(IReadOnlyCollection<FalloutCaravanMatch.Card> deck) => deck.Count >= Least &&
        deck.Count(card => card.Kind == FalloutCaravanMatch.Kind.Number) >= LeastNumbers && deck.Select(card => card.Identity.Form).Distinct().Count() == deck.Count;

    /// <summary>Thirty cards by chance out of all that somebody has. Empty when no deck can be made of them.</summary>
    internal static IReadOnlyList<FalloutCaravanMatch.Card> Random(IReadOnlyList<FalloutCaravanMatch.Card> collection, Func<int, int> below)
    {
        var cards = collection.DistinctBy(card => card.Identity.Form).ToArray();
        for (var index = cards.Length - 1; index > 0; index--)
        {
            var other = below(index + 1);
            (cards[index], cards[other]) = (cards[other], cards[index]);
        }
        var opening = cards.Where(card => card.Kind == FalloutCaravanMatch.Kind.Number).Take(LeastNumbers).ToArray();
        IReadOnlyList<FalloutCaravanMatch.Card> deck = [.. opening, .. cards.Except(opening).Take(Least - opening.Length)];
        return Allowed(deck) ? deck : [];
    }

    /// <summary>The deck of last time, as far as its cards are still there.</summary>
    internal static IReadOnlyList<FalloutCaravanMatch.Card> Remembered(IReadOnlyList<FalloutCaravanMatch.Card> collection, IReadOnlyList<FalloutFormKey> deck) =>
        [.. deck.Distinct().Select(form => collection.FirstOrDefault(card => card.Identity.Form == form)).OfType<FalloutCaravanMatch.Card>()];
}

/// <summary>What the player has won and lost at Caravan so far, and the biggest pot, both stakes together, that they won.</summary>
internal sealed record FalloutCaravanPurse(int Winnings = 0, int Losses = 0, int LargestPot = 0)
{
    internal FalloutCaravanPurse After(int stake, bool won)
    {
        int Plus(int sum) => (int)Math.Min(int.MaxValue, (long)sum + stake);
        return new(won ? Plus(Winnings) : Winnings, won ? Losses : Plus(Losses), won ? Math.Max(LargestPot, (int)Math.Min(int.MaxValue, 2L * stake)) : LargestPot);
    }
    internal void Validate()
    {
        if (Winnings < 0 || Losses < 0 || LargestPot < 0) throw new InvalidDataException("Saved Caravan winnings are negative.");
    }
}
