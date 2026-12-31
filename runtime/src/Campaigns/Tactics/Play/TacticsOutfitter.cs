using OpenNV.Runtime.Campaigns.Tactics.Content;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Reads recruits and goods from the files of the installed game, when a bunker gets them.</summary>
internal sealed class TacticsOutfitter(TacticsContent content)
{
    private const string Scrip = "entities/items/money/scripbos.ent", Tabs = "entities/items/money/pulltabs.ent";

    private readonly TacticsRecruiter _recruiter = new(content.Item(TacticsMuster.PlainPunch));
    private readonly Dictionary<bool, TacticsGearKind> _money = [];

    internal TacticsTraveller Recruit(string entity) => _recruiter.Traveller(content.Actor(entity), entity);

    /// <summary>Whether the installed game has a thing at all. Its lists name a few that it has not.</summary>
    internal bool Has(string entity) => content.Install.Has(entity);

    internal IEnumerable<TacticsLuggage> Goods(string entity, int count)
    {
        var item = content.Item(entity);
        var one = TacticsLuggage.Of(new TacticsGearReader().Gear(item)!);
        return one.Kind.IsHeaped ? [one with { Count = count }] : Enumerable.Repeat(one, count);
    }

    internal TacticsGearKind Money(bool scrip)
    {
        if (!_money.TryGetValue(scrip, out var kind)) _money[scrip] = kind = Goods(scrip ? Scrip : Tabs, 1).First().Kind;
        return kind;
    }
}
