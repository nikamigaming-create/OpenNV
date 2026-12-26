using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The right half of the screen: what a chest, a body or a trader has.</summary>
internal sealed partial class TacticsLoot : TacticsPane
{
    private const float Left = 399;
    /// <summary>How much farther to the right everything lies than in the left half.</summary>
    private static readonly Vector2 Across = new(200, 0);

    private readonly TacticsSoldier? _body;
    private readonly TacticsLine _weight;

    /// <param name="body">Whose things they are. Null for a chest.</param>
    /// <param name="takeAll">Takes everything that is there. Null where that is not to be had.</param>
    internal TacticsLoot(TacticsPieces pieces, TacticsHaul haul, TacticsShelf shelf, TacticsSoldier? body, Action? takeAll, Action done) : base(pieces, "back/rloot", Left, 0, done)
    {
        _body = body;
        Put(new TacticsPack(pieces, haul, shelf, new(TacticsInventory.Field.Position + Across, TacticsInventory.Field.Size), _ => { }, _ => { }));
        _weight = Put(new TacticsLine(pieces.Art.Type(TacticsFace.Monitor), new(TacticsInventory.WeightField.Position + Across, TacticsInventory.WeightField.Size), TacticsInks.Screen));
        if (body is not null) Put(new TacticsDoll(pieces.Art, new(102, 126))).Show(body.Sheet.Sprite);
        if (takeAll is not null) Put(pieces.Knob("med", 28, 190, pieces.Text("equipMenu_takeAll"), takeAll));
    }

    public override void _Process(double delta) => _weight.Text = _body is null ? "" : TacticsInventory.WeightOf(Pieces, _body);
}
