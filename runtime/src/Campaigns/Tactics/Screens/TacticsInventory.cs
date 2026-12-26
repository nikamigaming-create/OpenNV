using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The left half of the screen: what whoever is chosen carries and wears, and how they are.</summary>
internal sealed partial class TacticsInventory : TacticsPane
{
    /// <summary>Where the things lie. On the other side of the screen it is as far from the place of the weight.</summary>
    internal static readonly Rect2 Field = new(27, 41, 150, 370);
    internal static readonly Rect2 WeightField = new(29, 424, 150, 10);

    private readonly TacticsPlay _play;
    private readonly TacticsPack _pack;
    private readonly TacticsStatistics _statistics;
    private readonly TacticsWorn _worn;
    private readonly TacticsLine _weight;

    internal TacticsSoldier Soldier { get; private set; }

    /// <summary>Somebody else was chosen, whose things are seen now.</summary>
    internal event Action<TacticsSoldier>? Changed;

    /// <param name="owner">Whose things they stay. Null where they may be given away.</param>
    internal TacticsInventory(TacticsPieces pieces, TacticsHaul haul, TacticsPlay play, TacticsSoldier soldier, TacticsSoldier? owner, Func<string, string> nameOf, Action done) : base(pieces, "back/lequip", 0, 0, done)
    {
        (_play, Soldier) = (play, soldier);
        _statistics = Put(new TacticsStatistics(pieces, soldier, nameOf));
        _pack = Put(new TacticsPack(pieces, haul, new TacticsPackShelf(play, soldier) { Owner = owner }, Field, _statistics.Describe, Use));
        _weight = Put(new TacticsLine(pieces.Art.Type(TacticsFace.Monitor), WeightField, TacticsInks.Screen));
        Put(new TacticsLine(pieces.Art.Type(TacticsFace.Large), new(226, 302, 130, 28), TacticsInks.Plate, HorizontalAlignment.Center) { Text = pieces.Text("equipMenu_armor") });
        _worn = Put(new TacticsWorn(pieces, haul) { Shelf = new TacticsArmourShelf(soldier) { Owner = owner } });
        Put(pieces.Knob("small", 220, 432, pieces.Text("genericGui_done"), done));
    }

    public override void _Process(double delta)
    {
        // A shop is only open for whoever came to it.
        if (_pack.Shelf.Owner is null && _play.Command.Chosen is [var first, ..] && first != Soldier) Turn(first);
        _weight.Text = WeightOf(Pieces, Soldier);
    }

    internal static string WeightOf(TacticsPieces pieces, TacticsSoldier soldier) => $"{pieces.Text("equipMenu_weight")} {soldier.Weight:0}/{soldier.MostWeight:0}";

    private void Turn(TacticsSoldier soldier)
    {
        (Soldier, _statistics.Soldier) = (soldier, soldier);
        (_pack.Shelf, _worn.Shelf) = (new TacticsPackShelf(_play, soldier), new TacticsArmourShelf(soldier));
        _statistics.ShowSoldier();
        Changed?.Invoke(soldier);
    }

    /// <summary>Uses something as a double click does: wears it, holds it or swallows it.</summary>
    private void Use(TacticsGear gear)
    {
        _statistics.ShowSoldier();
        if (gear.Kind.Remedy is not null) _play.Handwork.Swallow(Soldier, gear);
        else if (gear.Kind.Ammunition is null) TacticsHandwork.Equip(Soldier, gear);
    }
}
