using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>What one of the squad has to sell, and beside it what a trader has.</summary>
internal sealed partial class TacticsShop(TacticsTrade trade, TacticsSoldier buyer, Func<string, string> nameOf, Action close) : TacticsColumns(nameOf, close)
{
    protected override void Fill()
    {
        var own = Column($"{NameOf(buyer.Sheet)}   {trade.Purse} to spend");
        foreach (var gear in trade.Offered) own.AddChild(Row(Told(gear), ($"Sell {Lot(gear)}for {trade.WorthOf(gear)}", () => trade.Sell(gear))));
        var theirs = Column(NameOf(trade.Trader.Sheet));
        foreach (var gear in trade.Wares) theirs.AddChild(Row(Told(gear), ($"Buy {Lot(gear)}for {trade.CostOf(gear)}", () => trade.Buy(gear))));
    }

    private static string Lot(TacticsGear gear) => TacticsTrade.Lot(gear) is > 1 and var lot ? $"{lot} " : "";
}
