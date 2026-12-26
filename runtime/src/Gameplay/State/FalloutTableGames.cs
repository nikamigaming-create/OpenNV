using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>
/// How far luck bends chance: now and then something is drawn twice, and the better of the two counts for somebody lucky, the worse for somebody unlucky.
/// The games say that they do this and tell the player so. How often is our own choice.
/// </summary>
internal sealed class FalloutFortune(int luck, Func<double> next)
{
    private const double PerPoint = .06;
    /// <summary>Whether luck, good or bad, had a hand in anything since the last round began.</summary>
    internal int Felt { get; private set; }
    internal void Begin() => Felt = 0;
    internal int Whole(int below) => Math.Min((int)(next() * below), below - 1);
    internal T Choose<T>(Func<T> draw, Func<T, double> worth, int strength = 1)
    {
        var first = draw();
        var lean = luck - 5;
        if (lean == 0 || next() >= Math.Abs(lean) * PerPoint * strength) return first;
        var second = draw();
        var better = worth(second) - worth(first);
        if (better == 0 || better > 0 != lean > 0) return first;
        Felt = Math.Sign(lean);
        return second;
    }
}

internal enum FalloutTableResult { Lose, Even, Win }

/// <summary>One seat at a blackjack table, for one round after another from the same shoe.</summary>
internal sealed class FalloutBlackjack(FalloutCasino casino, FalloutFortune fortune)
{
    private readonly List<FalloutPlayingCard> _shoe = [];
    private readonly List<FalloutPlayingCard>[] _hands = [[], []];
    private readonly List<FalloutPlayingCard> _dealer = [];
    private readonly int[] _bets = new int[2];
    private readonly bool[] _stands = new bool[2];
    internal IReadOnlyList<FalloutPlayingCard> Dealer => _dealer;
    internal IReadOnlyList<FalloutPlayingCard> Hand(int index) => _hands[index];
    internal int Bet(int index) => _bets[index];
    internal int Hands { get; private set; }
    internal int Active { get; private set; }
    internal bool Playing { get; private set; }
    internal bool Shuffled { get; private set; }
    /// <summary>What the player gets back, with the bets in it. The bets were taken when they were made.</summary>
    internal int Returned { get; private set; }
    internal int Staked { get; private set; }
    internal FalloutTableResult Result => Returned > Staked ? FalloutTableResult.Win : Returned == Staked ? FalloutTableResult.Even : FalloutTableResult.Lose;

    internal static (int Total, bool Soft) Count(IEnumerable<FalloutPlayingCard> cards)
    {
        var total = 0;
        var ace = false;
        foreach (var card in cards)
        {
            total += card.Worth;
            ace |= card.Rank == 1;
        }
        return ace && total <= 11 ? (total + 10, true) : (total, false);
    }
    private static bool Natural(List<FalloutPlayingCard> hand) => hand.Count == 2 && Count(hand).Total == 21;

    internal bool CanSplit => Playing && Hands == 1 && _hands[0].Count == 2 && _hands[0][0].Worth == _hands[0][1].Worth;
    internal bool CanDouble => Playing && _hands[Active].Count == 2;
    internal bool CanSurrender => Playing && Hands == 1 && _hands[0].Count == 2;
    internal bool CanSwitch => Playing && Hands == 2 && !_stands[1 - Active];

    internal void Deal(int bet)
    {
        if (Playing || bet < 1) throw new InvalidOperationException("A round cannot begin now.");
        var whole = casino.Decks * 52;
        Shuffled = false;
        if (_shoe.Count == 0 || _shoe.Count <= Math.Max(whole * casino.ShuffleAt, 20))
        {
            _shoe.Clear();
            Shuffled = true;
            for (var deck = 0; deck < casino.Decks; deck++) for (var suit = 0; suit < 4; suit++) for (var rank = 1; rank <= 13; rank++) _shoe.Add(new(suit, rank));
        }
        fortune.Begin();
        _dealer.Clear();
        foreach (var hand in _hands) hand.Clear();
        _bets[0] = bet;
        _bets[1] = 0;
        _stands[0] = _stands[1] = false;
        Hands = 1;
        Active = 0;
        Staked = bet;
        Returned = 0;
        Playing = true;
        for (var card = 0; card < 2; card++)
        {
            Take(_hands[0], true);
            Take(_dealer, false);
        }
        if (Natural(_hands[0]) || Natural(_dealer)) Finish();
    }

    internal void Hit()
    {
        Require(Playing);
        Take(_hands[Active], true);
        // Seven cards are all that the table has room for, and seven that hold are as good as it gets.
        if (Count(_hands[Active]).Total >= 21 || _hands[Active].Count == 7) Stay();
    }
    internal void Stay()
    {
        Require(Playing);
        _stands[Active] = true;
        if (Hands == 2 && !_stands[1 - Active]) Active = 1 - Active; else Finish();
    }
    internal void Switch()
    {
        Require(CanSwitch);
        Active = 1 - Active;
    }
    internal void Double()
    {
        Require(CanDouble);
        Staked += _bets[Active];
        _bets[Active] *= 2;
        Take(_hands[Active], true);
        Stay();
    }
    internal void Split()
    {
        Require(CanSplit);
        Hands = 2;
        _bets[1] = _bets[0];
        Staked += _bets[1];
        _hands[1].Add(_hands[0][1]);
        _hands[0].RemoveAt(1);
        Take(_hands[0], true);
        Take(_hands[1], true);
        for (var hand = 0; hand < 2; hand++) _stands[hand] = Count(_hands[hand]).Total == 21;
        if (_stands[0] && _stands[1]) Finish(); else if (_stands[0]) Active = 1;
    }
    internal void Surrender()
    {
        Require(CanSurrender);
        Playing = false;
        Returned = _bets[0] / 2;
    }
    private static void Require(bool may)
    {
        if (!may) throw new InvalidOperationException("The table does not allow this now.");
    }

    // A card is worth the more to whoever gets it the nearer it brings them to 21 without going over.
    private void Take(List<FalloutPlayingCard> hand, bool player)
    {
        var at = fortune.Choose(() => fortune.Whole(_shoe.Count), index =>
        {
            var total = Count([.. hand, _shoe[index]]).Total;
            var good = total > 21 ? -1 : total;
            return player ? good : -good;
        });
        hand.Add(_shoe[at]);
        _shoe.RemoveAt(at);
    }

    private void Finish()
    {
        Playing = false;
        var split = Hands == 2;
        var naturals = Enumerable.Range(0, Hands).Select(hand => !split && Natural(_hands[hand])).ToArray();
        // Once everybody is out or has a natural there is nothing left for the dealer to play for.
        if (Enumerable.Range(0, Hands).Any(hand => Count(_hands[hand]).Total <= 21 && !naturals[hand]))
            while (_dealer.Count < 7 && Count(_dealer) is var (total, soft) && (total < 17 || total == 17 && soft && !casino.DealerStaysOnSoft17)) Take(_dealer, false);
        var house = Count(_dealer).Total;
        var houseNatural = Natural(_dealer);
        for (var hand = 0; hand < Hands; hand++)
        {
            var total = Count(_hands[hand]).Total;
            if (total > 21) continue;
            if (naturals[hand] && !houseNatural) Returned += _bets[hand] + (int)(_bets[hand] * casino.BlackjackPays);
            else if (houseNatural && !naturals[hand]) continue;
            else if (house > 21 || total > house) Returned += _bets[hand] * 2;
            else if (total == house) Returned += _bets[hand];
        }
    }
}

/// <summary>A place on the roulette cloth where chips may lie: which numbers it covers, and what it pays for each chip.</summary>
internal sealed record FalloutRouletteSpot(string Name, IReadOnlyList<int> Numbers)
{
    // One of 36 is what every bet pays, except that the five numbers around the zeros pay six.
    internal int Pays => Numbers.Count == 5 ? 6 : 36 / Numbers.Count - 1;
}

internal static class FalloutRoulette
{
    /// <summary>The double zero is number 37.</summary>
    internal const int DoubleZero = 37, Pockets = 38;
    /// <summary>The pockets as they follow one another on the wheel that the games draw.</summary>
    internal static readonly IReadOnlyList<int> Wheel = [35, 23, 4, 16, 33, 21, 6, 18, 31, 19, 8, 12, 29, 25, 10, 27, DoubleZero, 1, 13,
        36, 24, 3, 15, 34, 22, 5, 17, 32, 20, 7, 11, 30, 26, 9, 28, 0, 2, 14];
    private static readonly HashSet<int> Reds = [1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36];
    internal static bool Red(int number) => Reds.Contains(number);
    internal static string Name(int number) => number == DoubleZero ? "00" : number.ToString(System.Globalization.CultureInfo.InvariantCulture);
    internal static readonly IReadOnlyDictionary<string, FalloutRouletteSpot> Spots = Build().ToDictionary(spot => spot.Name);

    // The cloth is marked with a letter for every line across it, from the outer edge of the lowest row to the middle of the highest,
    // and a number for every line along it, from the edge beside the zeros to the middle of the last street.
    private static IEnumerable<FalloutRouletteSpot> Build()
    {
        for (var across = 0; across < 6; across++)
            for (var along = 1; along <= 24; along++)
            {
                var street = along / 2;
                var between = along % 2 == 1;
                var row = (across - 1) / 2;
                var numbers = new List<int>();
                int[] rows = across == 0 ? [0, 1, 2] : across % 2 == 1 ? [row] : [row, row + 1];
                if (between && street == 0)
                    numbers.AddRange(across switch { 0 => [0, DoubleZero, 1, 2, 3], 1 => [0, 1], 2 => [0, 1, 2], 3 => [0, DoubleZero, 2], 4 => [DoubleZero, 2, 3], _ => [DoubleZero, 3] });
                else
                    foreach (var column in between ? new[] { street - 1, street } : [street - 1]) numbers.AddRange(rows.Select(value => column * 3 + value + 1));
                yield return new($"{(char)('A' + across)}{along:00}", numbers);
            }
        var all = Enumerable.Range(1, 36).ToArray();
        yield return new("S01", [DoubleZero]);
        yield return new("S02", [0, DoubleZero]);
        yield return new("S03", [0]);
        yield return new("S04", all[..12]);
        yield return new("S07", all[12..24]);
        yield return new("S10", all[24..]);
        yield return new("S05", all[..18]);
        yield return new("S06", [.. all.Where(number => number % 2 == 0)]);
        yield return new("S08", [.. all.Where(Red)]);
        yield return new("S09", [.. all.Where(number => !Red(number))]);
        yield return new("S11", [.. all.Where(number => number % 2 == 1)]);
        yield return new("S12", all[18..]);
        for (var row = 0; row < 3; row++) yield return new($"S{13 + row}", [.. all.Where(number => (number - 1) % 3 == row)]);
    }

    /// <summary>What comes back for all the bets that lie on the cloth, with the winning chips in it.</summary>
    internal static int Returned(IReadOnlyDictionary<string, int> bets, int number) =>
        bets.Where(bet => Spots[bet.Key].Numbers.Contains(number)).Sum(bet => checked(bet.Value * (Spots[bet.Key].Pays + 1)));

    internal static int Spin(FalloutFortune fortune, IReadOnlyDictionary<string, int> bets)
    {
        fortune.Begin();
        return fortune.Choose(() => fortune.Whole(Pockets), number => Returned(bets, number));
    }
}

internal static class FalloutSlotMachine
{
    internal const int Blank = -1, Wild = 6;
    // Read off the board that the machines show: three alike in the order of the casino's own pictures, and the seventh picture for one, two or three.
    private static readonly int[] Three = [10, 20, 30, 40, 60, 100], Seventh = [0, 2, 5, 10];

    /// <summary>How many times the bet comes back.</summary>
    internal static int Pays(IReadOnlyList<int> reels)
    {
        if (reels.Count != 3) throw new InvalidDataException("A slot machine has three reels.");
        return reels[0] is >= 0 and < Wild && reels[0] == reels[1] && reels[1] == reels[2] ? Three[reels[0]] : Seventh[reels.Count(symbol => symbol == Wild)];
    }

    // Every picture has a blank beside it on the reel, and the reel stops at either.
    internal static int[] Spin(FalloutCasino casino, FalloutFortune fortune)
    {
        fortune.Begin();
        // The machines keep nearly half of what is put in, so luck has to weigh more here before somebody lucky gets ahead.
        return fortune.Choose(() => new[] { Reel(), Reel(), Reel() }, reels => Pays(reels), 3);
        int Reel()
        {
            var at = fortune.Whole(FalloutCasino.Stops * 2);
            if (at % 2 == 1) return Blank;
            at /= 2;
            for (var symbol = 0; symbol < 7; symbol++) if ((at -= casino.ReelStops[symbol]) < 0) return symbol;
            return Blank;
        }
    }
}
