using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The table between somebody of the squad and a trader, with what both lay on it.</summary>
internal sealed partial class TacticsTable : TacticsPane
{
    private readonly TacticsTrade _trade;
    private readonly TacticsLine _worth, _price;

    /// <param name="agreed">The trader took the offer, or did not.</param>
    internal TacticsTable(TacticsPieces pieces, TacticsHaul haul, TacticsTrade trade, Action<bool> agreed, Action done) : base(pieces, "back/Barter", 189, 180, done)
    {
        _trade = trade;
        Put(new TacticsPack(pieces, haul, trade.GivenShelf, new(18, 26, 110, 148), _ => { }, _ => { }));
        Put(new TacticsPack(pieces, haul, trade.WantedShelf, new(305, 26, 110, 148), _ => { }, _ => { }));
        var type = pieces.Art.Type(TacticsFace.Monitor);
        _worth = Put(new TacticsLine(type, new(21, 200, 110, 10), TacticsInks.Screen));
        _price = Put(new TacticsLine(type, new(301, 200, 110, 10), TacticsInks.Screen));
        Put(pieces.Knob("med", 12, 256, pieces.Text("barterGUI_offer"), () => agreed(trade.Offer())));
        Put(pieces.Knob("med", 252, 256, pieces.Text("genericGui_cancel"), done));
    }

    // The game writes no more than these two letters behind a price.
    public override void _Process(double delta) => (_worth.Text, _price.Text) = ($"{_trade.Worth}rp", $"{_trade.Price}rp");
}
