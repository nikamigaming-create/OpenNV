using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>How much of a place on the world map the squad knows.</summary>
internal enum TacticsKnown { Covered, Uncovered, Visited }

/// <summary>What is written down of a journey.</summary>
/// <param name="Reserve">Those of the squad who stayed at a bunker.</param>
/// <param name="Newcomers">Those who have been taken on and join the squad when it leaves.</param>
/// <param name="Fallen">The names of all who have died.</param>
/// <param name="Wares">What the traders of the bunkers have to sell, by the mission and their number in it.</param>
/// <param name="Heard">Which goods have come in, by the bunker and their tag.</param>
/// <param name="Coming">The tags of goods that wait for the next bunker the squad comes to.</param>
/// <param name="Offers">Which recruits have come in, by their tag.</param>
internal sealed record TacticsSavedJourney(TacticsPlaceOnMap Place, IReadOnlyDictionary<string, TacticsKnown> Known, IReadOnlyCollection<string> Completed, IReadOnlyDictionary<string, string> Variables,
    IReadOnlyList<TacticsTraveller> Squad, IReadOnlyList<TacticsTraveller> Reserve, IReadOnlyList<TacticsTraveller> Newcomers, IReadOnlyCollection<string> Fallen, IReadOnlyDictionary<string, IReadOnlyList<TacticsLuggage>> Wares,
    IReadOnlyCollection<string> Heard, IReadOnlyCollection<string> Coming, IReadOnlyCollection<string> Offers, IReadOnlyDictionary<string, bool> Forces, IReadOnlyCollection<int> Seen, int Experience, int Reputation, TacticsFightMode FightMode)
{
    /// <summary>The films that have been shown. Older saves do not have them.</summary>
    public IReadOnlyList<string> Films { get; init; } = [];
    public TacticsTrip? Trip { get; init; }
}

/// <summary>The campaign between its missions: who is in the squad, where they can go, and what the world remembers of them.</summary>
internal sealed partial class TacticsJourney
{
    /// <summary>As many as the game lets come along.</summary>
    internal const int MostInSquad = 6;

    private static readonly StringComparer AnyCase = StringComparer.OrdinalIgnoreCase;

    private readonly TacticsCampaignContent _campaign;
    private readonly TacticsOutfitter _outfitter;
    private readonly Dictionary<string, TacticsKnown> _known;
    private readonly HashSet<string> _completed = new(AnyCase), _heard = new(AnyCase), _coming = new(AnyCase), _offers = new(AnyCase), _fallen = new(AnyCase);
    private readonly Dictionary<string, string> _variables = new(AnyCase);
    private readonly Dictionary<string, bool> _forces = new(AnyCase);
    private readonly Dictionary<string, IReadOnlyList<TacticsLuggage>> _wares = new(AnyCase);
    private readonly HashSet<int> _seen = [];
    private readonly List<TacticsTraveller> _squad = [], _reserve = [], _newcomers = [];

    internal TacticsJourney(TacticsCampaignContent campaign, TacticsOutfitter outfitter)
    {
        (_campaign, _outfitter) = (campaign, outfitter);
        _known = Places.ToDictionary(place => place.Name!, place => Enum.TryParse<TacticsKnown>(place.State, true, out var known) ? known : TacticsKnown.Covered, AnyCase);
        Place = campaign.File.Start.Squad;
        Look();
    }

    internal TacticsCampaign Map => _campaign.File;
    internal IReadOnlyList<TacticsTraveller> Squad => _squad;
    internal IReadOnlyList<TacticsTraveller> Newcomers => _newcomers;
    internal TacticsPlaceOnMap Place { get; private set; }
    internal int Experience { get; private set; }
    internal int Reputation { get; private set; }

    /// <summary>How the player wants to fight, in this mission and in those to come.</summary>
    internal TacticsFightMode FightMode { get; set; }

    /// <summary>The files of the films that have been shown, in the order in which they were.</summary>
    internal List<string> Films { get; } = [];

    /// <summary>The squares of the map the squad has seen.</summary>
    internal IReadOnlySet<int> Seen => _seen;

    /// <summary>Where a mission sent the squad by itself, if one did.</summary>
    internal TacticsNode? Next { get; private set; }

    private IEnumerable<TacticsNode> Places => _campaign.Nodes.Concat(_campaign.Specials).Where(place => place.Name is not null);

    /// <summary>Where the squad can go now. A mission that is done stays behind, and bunkers can always be come back to.</summary>
    internal IReadOnlyList<TacticsNode> Open => [.. _campaign.Nodes.Where(place => place is { Name: { } name, Place: not null } && _known[name] != TacticsKnown.Covered && (place.IsBunker || !_completed.Contains(name)))];

    internal IReadOnlyList<TacticsNode> Done => [.. _campaign.Nodes.Where(place => place is { Name: { } name, Place: not null } && !place.IsBunker && _completed.Contains(name))];

    internal bool IsPartOf(string mission) => _campaign.Nodes.Concat(_campaign.Specials).Any(place => AnyCase.Equals(place.File, mission));

    /// <summary>Who can be taken on. Whoever is dead or comes along already cannot.</summary>
    internal IReadOnlyList<TacticsTraveller> Recruits(TacticsPlay play)
    {
        var taken = play.Squad.Where(soldier => soldier.IsHere).Select(soldier => soldier.Sheet.Name).Concat(_newcomers.Concat(_reserve).Select(member => member.Sheet.Name)).Concat(_fallen).ToHashSet(AnyCase);
        var offered = Map.Offers.Where(offer => _offers.Contains(offer.Tag)).Select(offer => offer.Entity).Distinct(AnyCase).Select(_outfitter.Recruit);
        return [.. _reserve, .. offered.Where(recruit => !taken.Contains(recruit.Sheet.Name))];
    }

    internal bool HasRoom(TacticsPlay play) => play.Squad.Count(soldier => soldier.IsHere) + _newcomers.Count < MostInSquad;

    /// <summary>Takes somebody on. They join the others when the squad leaves the bunker.</summary>
    internal void Enlist(TacticsTraveller recruit)
    {
        _reserve.Remove(recruit);
        _newcomers.Add(recruit);
    }

    /// <summary>Sends a newcomer back again.</summary>
    internal void Refuse(TacticsTraveller recruit)
    {
        _newcomers.Remove(recruit);
        _reserve.Add(recruit);
    }

    /// <summary>Leaves a member of the squad at the bunker with all they have. Somebody has to go on.</summary>
    internal bool Leave(TacticsPlay play, TacticsSoldier member)
    {
        if (play.Squad.Count(soldier => soldier.IsHere) < 2) return false;
        _reserve.Add(TacticsTraveller.Of(member));
        member.TakeUp(null);
        member.IsAway = true;
        return true;
    }

    internal TacticsTrade Trade(TacticsPlay play, TacticsSoldier buyer, TacticsSoldier trader) =>
        new(play, buyer, trader, _outfitter.Money(trader.Sheet.PaysInScrip), _outfitter.Money(!trader.Sheet.PaysInScrip));

    /// <summary>For whoever begins without a mission that came before.</summary>
    internal void Begin(IEnumerable<string> companions) => _squad.AddRange(companions.Select(_outfitter.Recruit));

    /// <summary>Goes to a place on the map. Nobody sees it on the way there.</summary>
    internal void MoveTo(TacticsPlaceOnMap place)
    {
        Place = place;
        Look();
    }

    /// <summary>The squad sees the squares around it.</summary>
    private void Look()
    {
        const int Around = 2;
        var (column, row) = ((int)(Place.X / Map.SquareSide), (int)(Place.Y / Map.SquareSide));
        for (var y = Math.Max(0, row - Around); y <= Math.Min(Map.Rows - 1, row + Around); y++)
            for (var x = Math.Max(0, column - Around); x <= Math.Min(Map.Columns - 1, column + Around); x++) _seen.Add(y * Map.Columns + x);
    }

    /// <summary>Lets a mission that has just been set up know what the others left behind, and gives its traders the goods they had.</summary>
    internal void Arrive(TacticsPlay play, string mission)
    {
        foreach (var (name, value) in _variables) play.Story.CampaignVariables[name] = value;
        foreach (var trader in play.Soldiers.Where(IsTrader))
        {
            if (!_wares.TryGetValue(ShopOf(mission, trader), out var wares)) continue;
            trader.Pack.Clear();
            trader.Pack.AddRange(wares.Select(play.Bring));
        }
        if (QuartermasterOf(play) is not { } quartermaster) return;
        foreach (var tag in _coming) Receive(play, quartermaster, mission, tag);
        _coming.Clear();
    }

    private static TacticsSoldier? QuartermasterOf(TacticsPlay play) => play.Soldiers.FirstOrDefault(soldier => soldier.Sheet.Duty == TacticsDuty.Quartermaster);

    private static bool IsTrader(TacticsSoldier soldier) => soldier.Sheet.Trades && soldier.Sheet.Player != TacticsPlay.Human;

    private static string ShopOf(string mission, TacticsSoldier trader) => $"{mission} {trader.Slot}";

    /// <summary>Does what the triggers of a mission have asked of the world outside since the last time.</summary>
    internal void Listen(TacticsPlay play, string mission)
    {
        foreach (var news in play.Story.ForCampaign) Hear(news, play, mission);
        play.Story.ForCampaign.Clear();
    }

    private void Hear(TacticsNews news, TacticsPlay play, string mission)
    {
        switch (news.Kind)
        {
            case TacticsNewsKind.Go: Next = Places.FirstOrDefault(place => AnyCase.Equals(news.Name, place.Name)); break;
            case TacticsNewsKind.Complete: _completed.Add(news.Name); break;
            case TacticsNewsKind.Open:
                // The bunkers say again and again that a mission is open, also when it has been done long since.
                if (_known.GetValueOrDefault(news.Name) == TacticsKnown.Covered) _known[news.Name] = TacticsKnown.Uncovered;
                break;
            case TacticsNewsKind.State when Enum.TryParse<TacticsKnown>(news.Value, true, out var state): _known[news.Name] = state; break;
            case TacticsNewsKind.Force: _forces[news.Name] = news.Value.Length > 0; break;
            case TacticsNewsKind.Offers: _offers.Add(news.Name); break;
            case TacticsNewsKind.Supplies when QuartermasterOf(play) is { } quartermaster: Receive(play, quartermaster, mission, news.Name); break;
            // Goods that come in while the squad is out wait for it. That they come to the bunker it goes to next is our own reading.
            case TacticsNewsKind.Supplies: _coming.Add(news.Name); break;
            default: play.Story.Unsupported.Add($"the news {news}"); break;
        }
    }

    private void Receive(TacticsPlay play, TacticsSoldier quartermaster, string mission, string tag)
    {
        if (_heard.Add($"{mission} {tag}")) Supply(play, quartermaster, tag);
    }

    /// <summary>Goods come in. Some lists also say that something is not to be had any more.</summary>
    private void Supply(TacticsPlay play, TacticsSoldier quartermaster, string tag)
    {
        foreach (var supply in Map.Supplies.Where(supply => AnyCase.Equals(supply.Tag, tag)))
        {
            if (!_outfitter.Has(supply.Entity))
            {
                play.Story.Unsupported.Add($"the goods {supply.Entity}, which the game itself does not have");
                continue;
            }
            if (supply.Count > 0)
            {
                foreach (var luggage in _outfitter.Goods(supply.Entity, supply.Count)) quartermaster.Stow(play.Bring(luggage));
                continue;
            }
            var gone = _outfitter.Goods(supply.Entity, 1).First().Kind.Name;
            quartermaster.Pack.RemoveAll(gear => gear.Kind.Name == gone);
        }
    }

    /// <summary>Takes up what became of a mission the squad has come back from.</summary>
    internal void Return(TacticsPlay play, string mission)
    {
        Next = null;
        Listen(play, mission);
        _fallen.UnionWith(play.Squad.Where(soldier => soldier.IsDead).Select(soldier => soldier.Sheet.Name));
        _squad.Clear();
        _squad.AddRange(play.Squad.Where(soldier => soldier.IsHere).OrderBy(soldier => soldier.Slot).Select(TacticsTraveller.Of));
        _squad.AddRange(_newcomers);
        _newcomers.Clear();
        foreach (var trader in play.Soldiers.Where(IsTrader)) _wares[ShopOf(mission, trader)] = [.. trader.Pack.Select(TacticsLuggage.Of)];
        foreach (var (name, value) in play.Story.CampaignVariables) _variables[name] = value;
        Experience += play.Story.Experience;
        Reputation += play.Story.Reputation;
    }

    internal TacticsSavedJourney Save() => new(Place, new Dictionary<string, TacticsKnown>(_known), [.. _completed], new Dictionary<string, string>(_variables), [.. _squad], [.. _reserve], [.. _newcomers], [.. _fallen],
        new Dictionary<string, IReadOnlyList<TacticsLuggage>>(_wares), [.. _heard], [.. _coming], [.. _offers], new Dictionary<string, bool>(_forces), [.. _seen], Experience, Reputation, FightMode)
    { Films = [.. Films], Trip = _trip };

    /// <summary>Goes on with a journey that was written down, and forgets this one.</summary>
    internal void Restore(TacticsSavedJourney saved)
    {
        Fill(_known, saved.Known);
        Fill(_variables, saved.Variables);
        Fill(_wares, saved.Wares);
        Fill(_forces, saved.Forces);
        Fill(_completed, saved.Completed);
        Fill(_fallen, saved.Fallen);
        Fill(_heard, saved.Heard);
        Fill(_coming, saved.Coming);
        Fill(_offers, saved.Offers);
        Fill(_seen, saved.Seen);
        Fill(Films, saved.Films);
        Fill(_squad, saved.Squad);
        Fill(_reserve, saved.Reserve);
        _trip = saved.Trip;
        HeadingFor = _trip is null ? null : Open.SingleOrDefault(place => AnyCase.Equals(place.File, _trip.Destination))
            ?? throw new InvalidDataException("The saved journey has an unknown destination.");
        Fill(_newcomers, saved.Newcomers);
        (Place, Experience, Reputation, FightMode, Next) = (saved.Place, saved.Experience, saved.Reputation, saved.FightMode, null);
    }

    private static void Fill<T>(ICollection<T> mine, IEnumerable<T> saved)
    {
        mine.Clear();
        foreach (var one in saved) mine.Add(one);
    }
}
