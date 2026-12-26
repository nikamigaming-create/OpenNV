using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

internal static class CasinoContracts
{
    private static readonly FalloutFormKey House = new("Casino.esm", 0x100);

    private static FalloutCasino Casino(bool soft17 = true, int decks = 2) => new(House, "House", .3f, 1.5f, [2, 2, 2, 2, 2, 2, 2], decks, 1000, new("Casino.esm", 0x101), null,
        soft17, [], "", "", "", [], @"interface\cards\DeckB\CardB_Back.dds");

    internal static void Run()
    {
        Winnings();
        Roulette();
        Slots();
        Counting();
        Blackjack();
        Require(Casino().Card(new(3, 13)) == @"interface\cards\DeckB\CardB_s13.dds", "A card was looked for in another deck.");
        Console.WriteLine("OPENNV_CASINO_CONTRACT_PASS levels save roulette-cloth roulette-returns slot-returns blackjack-rounds shoe luck");
    }

    private static void Winnings()
    {
        var casino = Casino();
        var winnings = new FalloutCasinoWinnings();
        Require(winnings.Capture() is null && winnings.Level(casino) == 0, "A casino began with winnings.");
        foreach (var (won, level) in new[] { (-500, 0), (749, 0), (1, 1), (250, 2), (250, 3), (249, 3), (1, 4), (5000, 4) })
        {
            winnings.Earn(casino, won);
            Require(winnings.Level(casino) == level, $"Winnings of {winnings.Earned(House)} are not level {level}.");
        }
        var cold = new FalloutCasinoWinnings();
        cold.Restore(JsonSerializer.Deserialize<FalloutCasinoWinningsSnapshot>(JsonSerializer.Serialize(winnings.Capture())));
        Require(cold.Earned(House) == winnings.Earned(House) && cold.Level(casino) == FalloutCasinoWinnings.Banned, "Winnings were lost on the way through a save.");
        for (var level = 0; level <= 4; level++)
        {
            cold.SetLevel(casino, level);
            Require(cold.Level(casino) == level, "A level that was set is not the level.");
        }
    }

    // Every place on the cloth against every pocket, so nothing is left to chance.
    private static void Roulette()
    {
        var spots = FalloutRoulette.Spots;
        Require(spots.Count == 159 && FalloutRoulette.Wheel.Order().SequenceEqual(Enumerable.Range(0, FalloutRoulette.Pockets)), "The cloth or the wheel is incomplete.");
        foreach (var spot in spots.Values)
        {
            Require(spot.Numbers.Distinct().Count() == spot.Numbers.Count && spot.Numbers.All(number => number is >= 0 and < FalloutRoulette.Pockets), $"{spot.Name} covers a number twice or none.");
            var bets = new Dictionary<string, int> { [spot.Name] = 1 };
            var back = Enumerable.Range(0, FalloutRoulette.Pockets).Sum(number => FalloutRoulette.Returned(bets, number));
            Require(back == (spot.Numbers.Count == 5 ? 35 : 36), $"{spot.Name} pays {back} chips over a whole wheel.");
        }
        Require(spots["B02"].Numbers.SequenceEqual([1]) && spots["F24"].Numbers.SequenceEqual([36]) && spots["D12"].Numbers.SequenceEqual([17]) && spots["C03"].Numbers.Order().SequenceEqual([1, 2, 4, 5]) &&
            spots["A02"].Numbers.SequenceEqual([1, 2, 3]) && spots["A03"].Numbers.Order().SequenceEqual([1, 2, 3, 4, 5, 6]) && spots["E24"].Numbers.SequenceEqual([35, 36]) && spots["S15"].Numbers[0] == 3,
            "A place on the cloth covers the wrong numbers.");
        for (var number = 1; number <= 36; number++)
            Require(spots.Values.Count(spot => spot.Numbers.Count == 1 && spot.Numbers[0] == number) == 1, $"{number} has no place of its own.");
        Require(FalloutRoulette.Spots["S08"].Numbers.Count == 18 && FalloutRoulette.Spots["S09"].Numbers.Count == 18, "Red and black are not even.");
    }

    private static void Slots()
    {
        // Every stop of every reel once.
        var casino = Casino();
        long back = 0;
        var steps = new int[3];
        var at = 0;
        const int stops = FalloutCasino.Stops * 2;
        var fortune = new FalloutFortune(5, () => (steps[at++ % 3] + .5) / stops);
        for (steps[0] = 0; steps[0] < stops; steps[0]++) for (steps[1] = 0; steps[1] < stops; steps[1]++) for (steps[2] = 0; steps[2] < stops; steps[2]++)
        {
            at = 0;
            back += FalloutSlotMachine.Pays(FalloutSlotMachine.Spin(casino, fortune));
        }
        // Three alike: 8 ways each of 10+20+30+40+60+100. The seventh picture: 3·2·26·26·2, 3·2·2·26·5 and 8·10.
        Require(back == 8 * 260 + 3 * 2 * 26 * 26 * 2 + 3 * 4 * 26 * 5 + 80, $"The slot machine gives back {back} over all its stops.");
        Require(FalloutSlotMachine.Pays([-1, -1, -1]) == 0 && FalloutSlotMachine.Pays([5, 5, 5]) == 100 && FalloutSlotMachine.Pays([5, 5, 6]) == 2, "The board pays the wrong prize.");
        double[] luck = [.. new[] { 1, 5, 10 }.Select(value =>
        {
            var random = new Random(7);
            var with = new FalloutFortune(value, random.NextDouble);
            return Enumerable.Range(0, 200_000).Average(_ => FalloutSlotMachine.Pays(FalloutSlotMachine.Spin(casino, with)));
        })];
        Require(luck[0] < luck[1] && luck[1] < luck[2], "Luck does not help at the slot machine.");
        Console.WriteLine($"  slots return luck1={luck[0]:f3} luck5={luck[1]:f3} luck10={luck[2]:f3}");
    }

    private static void Counting()
    {
        static (int, bool) Count(params int[] ranks) => FalloutBlackjack.Count(ranks.Select(rank => new FalloutPlayingCard(0, rank)));
        Require(Count(1, 13) == (21, true) && Count(1, 1) == (12, true) && Count(1, 1, 9) == (21, true) && Count(1, 9, 5) == (15, false) && Count(10, 11, 12) == (30, false), "A hand was counted wrongly.");
    }

    private static void Blackjack()
    {
        double Play(int luck, bool soft17, int seed, int rounds)
        {
            var random = new Random(seed);
            var casino = Casino(soft17);
            var game = new FalloutBlackjack(casino, new(luck, random.NextDouble));
            long staked = 0, returned = 0;
            var gone = new Dictionary<FalloutPlayingCard, int>();
            for (var round = 0; round < rounds; round++)
            {
                var bet = 2 * random.Next(1, 50);
                game.Deal(bet);
                if (game.Shuffled) gone.Clear();
                var surrendered = false;
                while (game.Playing)
                {
                    var (total, soft) = FalloutBlackjack.Count(game.Hand(game.Active));
                    var up = game.Dealer[1].Worth;
                    if (game.CanSplit && game.Hand(0)[0].Worth is 1 or 8 && game.CanSplit) game.Split();
                    else if (game.CanSurrender && total == 16 && up == 10)
                    {
                        game.Surrender();
                        surrendered = true;
                    }
                    else if (game.CanDouble && !soft && total is 10 or 11 && game.CanDouble && up is > 1 and < 10) game.Double();
                    else if (total < 12 || soft && total < 18 || total < 17 && up is 1 or > 6 && total < 17) game.Hit();
                    else game.Stay();
                }
                // What came back is worked out here a second time from nothing but the cards that lie there.
                var expected = 0;
                var (house, houseSoft) = FalloutBlackjack.Count(game.Dealer);
                var houseNatural = house == 21 && game.Dealer.Count == 2;
                var bets = 0;
                var open = false;
                for (var hand = 0; hand < game.Hands; hand++)
                {
                    var total = FalloutBlackjack.Count(game.Hand(hand)).Total;
                    var natural = game.Hands == 1 && total == 21 && game.Hand(hand).Count == 2;
                    bets += game.Bet(hand);
                    open |= total <= 21 && !natural;
                    if (total > 21) continue;
                    expected += natural && !houseNatural ? game.Bet(hand) * 5 / 2 : houseNatural && !natural ? 0 : house > 21 || total > house ? game.Bet(hand) * 2 : total == house ? game.Bet(hand) : 0;
                }
                if (surrendered) expected = bet / 2;
                Require(expected == game.Returned && bets == game.Staked, $"Round {round} returned {game.Returned} of {game.Staked}, not {expected} of {bets}.");
                if (open && !surrendered) Require(game.Dealer.Count == 7 || house > 17 || house == 17 && (soft17 || !houseSoft), "The dealer stopped too early.");
                foreach (var card in game.Dealer.Concat(game.Hand(0)).Concat(game.Hand(1))) Require((gone[card] = gone.GetValueOrDefault(card) + 1) <= casino.Decks, "The shoe holds a card too often.");
                staked += game.Staked;
                returned += game.Returned;
            }
            return (double)returned / staked;
        }
        double[] returns = [Play(1, true, 1, 60_000), Play(5, true, 2, 60_000), Play(10, true, 3, 60_000), Play(5, false, 4, 60_000)];
        Require(returns[0] < returns[1] && returns[1] < returns[2] && returns[1] is > .95 and < 1.02, $"Blackjack returns {string.Join(' ', returns)}.");
        Console.WriteLine($"  blackjack return luck1={returns[0]:f3} luck5={returns[1]:f3} luck10={returns[2]:f3} soft17={returns[3]:f3}");
        var idle = new FalloutBlackjack(Casino(), new(5, () => .5));
        Reject(idle.Hit);
        Reject(idle.Split);
        Reject(() => idle.Deal(0));
    }

    /// <summary>Every casino of an owned game, with all that its tables are made of.</summary>
    internal static void Owned(FalloutPluginStack records, RuntimeLiveContentSource content)
    {
        var casinos = records.EffectiveRecords("CSNO").Select(FalloutCasino.Read).ToArray();
        var missing = new List<string>();
        void Need(string path)
        {
            if (!content.TryRead(path.Replace('\\', '/'), null, out _, out _)) missing.Add(path);
        }
        foreach (var casino in casinos)
        {
            foreach (var model in casino.Chips.Take(7).Concat([casino.SlotMachine, casino.BlackjackTable, casino.RouletteTable])) Need("meshes/" + model);
            foreach (var symbol in casino.Symbols) Need("textures/" + symbol);
            Need("textures/" + casino.CardBack);
            for (var suit = 0; suit < 4; suit++) for (var rank = 1; rank <= 13; rank++) Need("textures/" + casino.Card(new(suit, rank)));
            Require(records.GetEffective(casino.Chip).Signature == "CHIP", $"The chips of {casino.Name} are no chips.");
            Console.WriteLine($"  casino {casino.Form} \"{casino.Name}\" decks={casino.Decks} blackjack={casino.BlackjackPays} most={casino.MostWinnings} soft17={casino.DealerStaysOnSoft17} quest={casino.WinningsQuest}");
        }
        Require(casinos.Length > 0 && missing.Count == 0, "Missing for the casinos: " + string.Join(", ", missing.Distinct()));
        Console.WriteLine($"OPENNV_OWNED_CASINO_PASS casinos={casinos.Length}");
    }

    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }
    private static void Reject(Action action)
    {
        try { action(); } catch (InvalidOperationException) { return; }
        throw new InvalidOperationException("The table allowed what it must not.");
    }
}
