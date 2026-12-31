using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal sealed record FalloutPlayerCaravanCardsSnapshot(IReadOnlyList<FalloutFormKey> First,
    IReadOnlyList<FalloutFormKey> Second, bool Known = true, IReadOnlyList<FalloutFormKey>? Deck = null, FalloutCaravanPurse? Purse = null);

// Collection identity is independent from inventory instances and match cards.
// The selected executable's add command searches both source lists and inserts
// an absent CCRD at the head of the first. List roles, UI transfers and cold
// campaign integration need separate evidence and owners.
internal sealed class FalloutPlayerCaravanCards(FalloutPluginStack records)
{
    private readonly List<FalloutFormKey> _first = [];
    private readonly List<FalloutFormKey> _second = [];
    private FalloutFormKey[] _deck = [];
    /// <summary>The deck that was last played with, in the order it was put together.</summary>
    internal IReadOnlyList<FalloutFormKey> Deck => _deck;
    internal FalloutCaravanPurse Purse { get; private set; } = new();
    internal bool Known { get; private set; } = true;
    internal long Revision { get; private set; }

    internal IReadOnlyList<FalloutFormKey> First
    {
        get
        {
            RequireKnown();
            return _first.ToArray();
        }
    }
    internal IReadOnlyList<FalloutFormKey> Second
    {
        get
        {
            RequireKnown();
            return _second.ToArray();
        }
    }

    // The selected executable counts both collection lists before opening the
    // match interface. Message, opponent and menu ownership remain separate.
    internal bool MeetsMatchMinimum()
    {
        RequireKnown();
        return (long)_first.Count + _second.Count >= 30;
    }

    internal bool Add(FalloutFormKey card)
    {
        RequireKnown();
        var key = Canonical(card);
        if (_first.Contains(key) || _second.Contains(key)) return false;
        _first.Insert(0, key);
        ++Revision;
        return true;
    }

    internal void Remember(IEnumerable<FalloutFormKey> deck)
    {
        RequireKnown();
        var cards = deck.Select(Canonical).ToArray();
        if (cards.Distinct().Count() != cards.Length || cards.Any(card => !_first.Contains(card) && !_second.Contains(card)))
            throw new InvalidOperationException("A Caravan deck to remember holds a card twice or one that the player has not.");
        if (cards.SequenceEqual(_deck)) return;
        _deck = cards;
        ++Revision;
    }
    internal void Account(int stake, bool won)
    {
        Purse = Purse.After(stake, won);
        ++Revision;
    }

    internal FalloutPlayerCaravanCardsSnapshot Capture() => new(_first.ToArray(), _second.ToArray(), Known, _deck.Length == 0 ? null : [.. _deck],
        Purse == new FalloutCaravanPurse() ? null : Purse);

    // Prepare replacement without publishing; rollback restores the precise
    // collection revision as well as membership.
    internal FalloutInventoryChangeLease PrepareReplacement(FalloutPlayerCaravanCardsSnapshot replacement)
    {
        var staged = new FalloutPlayerCaravanCards(records);
        staged.Restore(replacement);
        var before = Capture();
        var after = staged.Capture();
        var revision = Revision;
        var changed = before.Known != after.Known || !before.First.SequenceEqual(after.First) ||
            !before.Second.SequenceEqual(after.Second) || !(before.Deck ?? []).SequenceEqual(after.Deck ?? []) || before.Purse != after.Purse;
        if (changed) _ = checked(revision + 1);
        void Apply(FalloutPlayerCaravanCardsSnapshot value, long version)
        {
            _first.Clear();
            _first.AddRange(value.First);
            _second.Clear();
            _second.AddRange(value.Second);
            Known = value.Known;
            _deck = [.. value.Deck ?? []];
            Purse = value.Purse ?? new();
            Revision = version;
        }
        var applied = false;
        return new(() =>
        {
            if (Revision != revision) throw new InvalidOperationException("Caravan collection changed during prepared pickup.");
            if (changed)
            {
                Apply(after, revision + 1);
                applied = true;
            }
        }, () =>
        {
            if (applied) Apply(before, revision);
        });
    }

    internal void Restore(FalloutPlayerCaravanCardsSnapshot? snapshot)
    {
        if (snapshot is null)
        {
            _first.Clear();
            _second.Clear();
            _deck = [];
            Purse = new();
            Known = false;
            ++Revision;
            return;
        }
        if (snapshot.First is null || snapshot.Second is null ||
            !snapshot.Known && (snapshot.First.Count != 0 || snapshot.Second.Count != 0))
            throw new InvalidDataException("Caravan collection snapshot is absent or has unknown retained identities.");
        // Preserve source order and any retained duplicates; the add command's
        // deduplication does not prove that all loaded histories are unique.
        var first = snapshot.First.Select(Canonical).ToArray();
        var second = snapshot.Second.Select(Canonical).ToArray();
        // A deck is only a choice among the cards: what is no longer there is left out of it, and the collection stays whole.
        var deck = (snapshot.Deck ?? []).Distinct().Where(card => first.Contains(card) || second.Contains(card)).ToArray();
        snapshot.Purse?.Validate();
        _first.Clear();
        _first.AddRange(first);
        _second.Clear();
        _second.AddRange(second);
        _deck = deck;
        Purse = snapshot.Purse ?? new();
        Known = snapshot.Known;
        ++Revision;
    }

    private FalloutFormKey Canonical(FalloutFormKey card)
    {
        var source = records.GetEffective(card);
        if (source.Signature != "CCRD") throw new InvalidDataException("Caravan collection item is not a card record.");
        return source.FormKey;
    }
    private void RequireKnown()
    {
        if (!Known) throw new NotSupportedException("Caravan collection history is unknown.");
    }
}
