using System.Buffers.Binary;
using System.Text;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using Card = OpenNV.Runtime.Gameplay.State.FalloutCaravanMatch.Card;
using Kind = OpenNV.Runtime.Gameplay.State.FalloutCaravanMatch.Kind;

/// <summary>What happens around a game of Caravan: the bids, the building of a deck, who opens and how, and what is remembered afterwards.</summary>
internal static class CaravanTableContracts
{
    internal static void Run()
    {
        Bids();
        Decks();
        Opening();
        Remembered();
        Console.WriteLine("OPENNV_CARAVAN_TABLE_CONTRACT_PASS bids deck opening no-discard room remembered-deck purse session");
    }

    private static void Bids()
    {
        var bids = new FalloutCaravanBetting(200, _ => true);
        Require(bids is { Offered: 100, Own: 0, CanMatch: true, CanAccept: false, CanRaise: true }, "The other one does not bid first, or the player may go on without an answer.");
        bids.Match();
        Require(bids is { Own: 100, CanMatch: false, CanAccept: true }, "Matching a bid does not name the same stake.");
        bids.Raise();
        Require(bids.Own == 125 && bids.CanAccept, "A raise does not go above the bid by the size of the stake.");
        for (var turn = 0; turn < 20; turn++) bids.Raise();
        Require(bids is { Own: 200, CanRaise: false }, "The stake can go above the most that is allowed.");
        var raised = new FalloutCaravanBetting(10, _ => true);
        raised.Raise();
        Require(raised.Own == raised.Offered + 1, "A raise without matching first does not start from the bid.");
        // Somebody who only carries fives can only bid by fives.
        var fives = new FalloutCaravanBetting(32, sum => sum % 5 == 0);
        Require(fives.Offered == 15, "A bid was named that cannot be paid.");
        fives.Raise();
        Require(fives.Own == 20, "A raise was named that cannot be paid.");
        for (var turn = 0; turn < 9; turn++) fives.Raise();
        Require(fives is { Own: 30, CanRaise: false }, "The highest stake that can be paid cannot be reached.");
        Require(new FalloutCaravanBetting(0, _ => true) is { Offered: 0, CanAccept: true, CanMatch: false, CanRaise: false }, "Two who have nothing to lose cannot play for nothing.");
        Require(new FalloutCaravanBetting(50, _ => false) is { Offered: 0, CanRaise: false }, "Money that cannot be paid out was bid.");
    }

    private static Card Make(int form, Kind kind = Kind.Number, int number = 0, long instance = 0) => new(new(new FalloutFormKey("Cards.esm", (uint)(0x100 + form)), instance), kind,
        kind == Kind.Joker ? null : FalloutCaravanRules.Suit.Hearts, kind == Kind.Number ? number == 0 ? 1 + form % 10 : number : 0);

    private static void Decks()
    {
        Card[] cards = [.. Enumerable.Range(0, 40).Select(index => Make(index, index < 6 ? Kind.Number : Kind.King))];
        Require(FalloutCaravanDeckRules.Allowed(cards[..30]) && !FalloutCaravanDeckRules.Allowed(cards[..29]), "Thirty cards are not what a deck needs.");
        Require(!FalloutCaravanDeckRules.Allowed(cards[4..34]) && FalloutCaravanDeckRules.Allowed(cards[3..33]), "A deck that cannot open three caravans is allowed, or one that can is not.");
        Card[] doubled = [.. cards[..30], cards[0] with { Identity = new(cards[0].Identity.Form, 7) }];
        Require(!FalloutCaravanDeckRules.Allowed(doubled) && !FalloutCaravanDeckRules.MayAdd(cards[..30], doubled[^1]) && FalloutCaravanDeckRules.MayAdd(cards[..30], cards[30]), "One card of one set may be in a deck twice.");
        for (var seed = 0; seed < 50; seed++)
        {
            var random = new Random(seed);
            var deck = FalloutCaravanDeckRules.Random([.. cards, doubled[^1]], random.Next);
            Require(deck.Count == 30 && FalloutCaravanDeckRules.Allowed(deck), "A deck by chance is not one to play with.");
        }
        Require(FalloutCaravanDeckRules.Random(cards[..20], new Random(1).Next).Count == 0, "A deck was made of too few cards.");
        Require(FalloutCaravanDeckRules.Remembered(cards, [cards[3].Identity.Form, new("Gone.esm", 5), cards[1].Identity.Form, cards[3].Identity.Form]).SequenceEqual([cards[3], cards[1]]), "The deck of last time lost its order or kept a card that is gone.");
    }

    private static void Opening()
    {
        // The other one holds only one number at first, and the next is the second card of their stock.
        Card[] first = [.. Enumerable.Range(0, 30).Select(index => Make(index))];
        Card[] second = [.. Enumerable.Range(0, 30).Select(index => Make(100 + index, index is 0 or 9 or 10 ? Kind.Number : Kind.Queen, index is 0 or 9 or 10 ? 5 : 0))];
        var match = new FalloutCaravanMatch(first, second, firstPlayer: 1, drawDuringOpening: false);
        Require(match.CurrentPlayer == 1 && !match.MayDiscard, "The other one does not lay first, or may throw a card away while they hold a number.");
        Refuse(() => match.Discard(second[1].Identity));
        match.PlayNumber(second[0].Identity, 1);
        Require(match.Hand(1).Count == 7 && match.Remaining(1) == 22, "A card was drawn while the caravans are being opened.");
        Refuse(() => match.Discard(first[0].Identity));
        Refuse(() => match.PlayModifier(first[0].Identity, 1, 1, 0));
        match.PlayNumber(first[0].Identity, 0);
        Refuse(() => match.PlayNumber(second[1].Identity, 0));
        // Without a number there would be no way on, so then, and only until one comes, cards are changed.
        Require(match.MayDiscard, "Somebody without a number card is stuck.");
        match.Discard(second[1].Identity);
        Require(match.CurrentPlayer == 1 && match.Hand(1).Count == 7 && match.MayDiscard, "A changed card ended the turn or was not replaced.");
        match.Discard(second[2].Identity);
        Require(!match.MayDiscard, "Cards can still be changed after a number came.");
        match.PlayNumber(second[9].Identity, 0);
        Refuse(() => match.PlayNumber(first[1].Identity, 0));
        match.PlayNumber(first[1].Identity, 1);
        match.Discard(second[3].Identity);
        match.PlayNumber(second[10].Identity, 2);
        match.PlayNumber(first[2].Identity, 2);
        Require(match.CurrentPhase == FalloutCaravanMatch.Phase.Playing && match.CurrentPlayer == 1 && match.MayDiscard && match.Hand(0).Count == 5, "Six opened caravans do not begin the game with five cards in hand.");
        for (var card = 4; card < 7; card++)
        {
            match.PlayModifier(second[card].Identity, 1, 0, 0);
            match.Discard(match.Hand(0)[0].Identity);
        }
        Refuse(() => match.PlayModifier(second[7].Identity, 1, 0, 0));
        Require(!match.HasRoom(Kind.King, 1, 0, 0) && match.HasRoom(Kind.Jack, 1, 0, 0) && match.HasRoom(Kind.King, 1, 1, 0), "A number card has not room for three picture cards, or a jack needs some.");
    }

    private static void Remembered()
    {
        Require(new FalloutCaravanPurse().After(20, true).After(50, false).After(5, true) == new FalloutCaravanPurse(25, 50, 40), "The biggest pot that was won counts a game that was lost, or only one stake.");
        var directory = Path.Combine(Path.GetTempPath(), "opennv-caravan-table-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            byte[] Source(int index) => Record("CCRD", (uint)(0x900 + index), Field("EDID", Text("Card" + index)), Field("OBND", new byte[12]), Field("FULL", Text("Card")), Field("MODL", Text("card.nif")), Field("ICON", Text("card.dds")),
                Field("SCRI", BitConverter.GetBytes(0x801)), Field("TX00", Text("face.dds")), Field("TX01", Text("back.dds")), Field("INTV", BitConverter.GetBytes(1 + index % 4)), Field("INTV", BitConverter.GetBytes(1 + index % 10)), Field("DATA", new byte[4]));
            File.WriteAllBytes(Path.Combine(directory, "Cards.esm"), [.. Record("TES4", 0, Field("HEDR", [.. BitConverter.GetBytes(1.34f), .. new byte[8]])), .. Record("SCPT", 0x801, Field("EDID", Text("CardScript"))),
                .. Record("MISC", 0x802, Field("EDID", Text("Caps001")), Field("FULL", Text("Cap")), Field("DATA", [.. BitConverter.GetBytes(1), .. new byte[4]])), .. Record("ACHR", 0x803, Field("NAME", BitConverter.GetBytes(0x801))),
                .. Enumerable.Range(0, 35).SelectMany(Source), .. Record("CDCK", 0x804, [Field("EDID", Text("Deck")), Field("FULL", Text("Deck")), .. Enumerable.Range(0, 32).Select(index => Field("CARD", BitConverter.GetBytes(0x900 + index))), Field("DATA", new byte[4])])]);
            using var records = FalloutPluginStack.Load(directory, ["Cards.esm"]);
            FalloutFormKey Key(int id) => new("Cards.esm", (uint)id);
            var cards = new FalloutPlayerCaravanCards(records);
            for (var index = 0; index < 34; index++) cards.Add(Key(0x900 + index));
            Require(cards.Capture() is { Deck: null, Purse: null }, "Somebody who never played has a deck to remember.");
            FalloutPlayerInventory player = new(), other = new();
            player.Add(records, Key(0x802), 100, 1, true, null);
            other.Add(records, Key(0x802), 80, 1, true, null);
            var won = new List<bool>();
            var request = new FalloutCaravanCommandRequest(Key(0x803), FalloutCaravanDeck.Read(records, records.GetEffective(Key(0x804))), 2, .5f);
            FalloutCaravanSession Sit() => new(records, cards, request, player, other, Key(0x802), completed: won.Add);
            var game = Sit();
            Require(game.Betting is { Maximum: 40, Offered: 20 } && game.FirstDeck().Count == 34 && game.RandomDeck().Count == 30, "A game does not begin with a bid out of the other one's purse and a deck of all cards.");
            Refuse(() => game.Start([.. game.Collection.Take(29).Select(card => card.Identity)], 20));
            Require(game.Match is null && cards.Deck.Count == 0, "A deck that is too small was played with or remembered.");
            game.Betting.Match();
            FalloutCaravanBoard.CardIdentity[] chosen = [.. game.Collection.Skip(3).Reverse().Take(30).Select(card => card.Identity)];
            game.Start(chosen, game.Betting.Own);
            Require(game.Match is { CurrentPlayer: 1 }, "The other one does not lay the first card.");
            game.PlayOpponent();
            Require(game.LastMove is { Player: 1, Move.Kind: FalloutCaravanSession.ActionKind.Number } && game.LegalMoves().All(move => move.Kind == FalloutCaravanSession.ActionKind.Number), "Something else than opening caravans is offered at first.");
            for (var turn = 0; turn < 2000 && !game.Finished; turn++)
                if (game.Match!.CurrentPlayer == 1) game.PlayOpponent(); else game.Play(game.LegalMoves()[turn % game.LegalMoves().Count]);
            Require(game.Finished && won.Count == 1 && won[0] == game.PlayerWon, "A game does not come to its end, or tells it more than once.");
            var purse = cards.Purse;
            Require((won[0] ? purse is { Winnings: 20, Losses: 0, LargestPot: 40 } : purse is { Winnings: 0, Losses: 20, LargestPot: 0 }) && player.Item(Key(0x802))!.Count == (won[0] ? 120 : 80), "The stake was not paid or not kept count of.");

            var again = Sit();
            again.Start([.. again.FirstDeck().Select(card => card.Identity)], 5);
            again.Forfeit();
            Require(again.Finished && !again.PlayerWon && cards.Purse.Losses == purse.Losses + 5 && cards.Deck.SequenceEqual(chosen.Select(card => card.Form)), "Giving up costs nothing, or the deck of last time was not taken up again.");
            var saved = JsonSerializer.Serialize(cards.Capture());
            var cold = new FalloutPlayerCaravanCards(records);
            cold.Restore(JsonSerializer.Deserialize<FalloutPlayerCaravanCardsSnapshot>(saved));
            Require(cold.Deck.SequenceEqual(cards.Deck) && cold.Purse == cards.Purse, "The deck or the winnings do not come back from a saved game.");
            cold.Restore(new([Key(0x900)], [], Deck: [Key(0x900), Key(0x901), Key(0x900)]));
            Require(cold.Deck.SequenceEqual([Key(0x900)]) && cold.Purse == new FalloutCaravanPurse(), "A remembered deck keeps a card that is no longer there.");
            Refuse(() => cold.Restore(new([Key(0x900)], [], Purse: new(-1))));
            Refuse(() => cold.Remember([Key(0x902)]));
            // Picking up another card must not make the player forget.
            var more = cards.Capture();
            var lease = cards.PrepareReplacement(more with { First = [.. more.First, Key(0x922)] });
            Require(cards.Deck.Count == 30 && lease is not null, "A card picked up loses the deck.");
        }
        finally { Directory.Delete(directory, recursive: true); }
    }

    private static byte[] Text(string value) => Encoding.ASCII.GetBytes(value + '\0');

    private static byte[] Field(string signature, byte[] data)
    {
        var result = new byte[6 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteUInt16LittleEndian(result.AsSpan(4), checked((ushort)data.Length));
        data.CopyTo(result, 6);
        return result;
    }

    private static byte[] Record(string signature, uint id, params byte[][] fields)
    {
        byte[] data = [.. fields.SelectMany(field => field)];
        var result = new byte[24 + data.Length];
        Encoding.ASCII.GetBytes(signature, result);
        BinaryPrimitives.WriteInt32LittleEndian(result.AsSpan(4), data.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(12), id);
        data.CopyTo(result, 24);
        return result;
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    private static void Refuse(Action action)
    {
        try { action(); } catch (Exception error) when (error is InvalidOperationException or InvalidDataException) { return; }
        throw new InvalidDataException("Something against the rules of Caravan was done.");
    }
}
