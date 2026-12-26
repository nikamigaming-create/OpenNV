namespace OpenNV.Runtime.Campaigns.Tactics.Play;

internal enum TacticsTarget { Nothing, Ground, Person, Gate, Store, Switch }

/// <summary>What the player points at.</summary>
/// <param name="Slot">The number of its entity, when it has one.</param>
/// <param name="Spot">The very spot the line met.</param>
/// <param name="Part">Which part of the body, when it is somebody.</param>
internal readonly record struct TacticsPointed(TacticsTarget Target, int Slot, TacticsSpot Spot, TacticsBodyPart Part);

/// <summary>Finds what lies under a mouse or in front of somebody's eyes: the first thing a line meets.</summary>
internal sealed class TacticsPointer(TacticsPlay play)
{
    // Small things are easier to point at than they are large, in units.
    private const float Around = 2, Tall = 4;
    // Parts of a body by their height, as shares of it, and how far from its middle the arms are, in units.
    private const float Head = .84f, Hips = .5f, Groin = .42f, Arms = .8f;

    /// <param name="isShown">Who can be pointed at.</param>
    /// <param name="ceiling">The scenery above this height is cut away.</param>
    internal TacticsPointed At(TacticsSpot from, TacticsSpot to, Func<TacticsSoldier, bool> isShown, float ceiling = float.PositiveInfinity)
    {
        var share = play.Board.Strike(from, to, looks: true, ceiling);
        var found = share < 1 ? new TacticsPointed(TacticsTarget.Ground, 0, from + (to - from) * share, default) : default;
        void Meet(TacticsBox box, TacticsTarget target, int slot)
        {
            if (box.Meets(from, to) is not { } met || met >= share) return;
            share = met;
            found = new(target, slot, from + (to - from) * met, default);
        }
        foreach (var gate in play.Board.Gates) Meet(gate.Box, TacticsTarget.Gate, gate.Slot);
        foreach (var store in play.Stores) Meet(Small(store.Spot), TacticsTarget.Store, store.Slot);
        foreach (var thing in play.Things)
            if (thing.Lever is not null) Meet(Small(thing.Spot), TacticsTarget.Switch, thing.Slot);
        foreach (var soldier in play.Soldiers)
            if (!soldier.IsAway && isShown(soldier)) Meet(soldier.IsDead ? Small(soldier.Spot) : soldier.Body, TacticsTarget.Person, soldier.Slot);
        return found.Target == TacticsTarget.Person ? found with { Part = PartOf(play.Soldier(found.Slot)!, found.Spot) } : found;
    }

    private static TacticsBox Small(TacticsSpot spot) => new(spot - new TacticsSpot(Around, 0, Around), spot + new TacticsSpot(Around, Tall, Around));

    /// <summary>Which part of somebody lies at a spot. Whoever lies flat is hit where they are hit.</summary>
    private static TacticsBodyPart PartOf(TacticsSoldier soldier, TacticsSpot spot)
    {
        if (soldier.Stance == TacticsStance.Prone) return TacticsBodyPart.Torso;
        var way = spot - soldier.Spot;
        var height = way.Y / soldier.Bearing.Height;
        // Their right hand lies to the right of where they look.
        var right = way.X * soldier.Ahead.Z - way.Z * soldier.Ahead.X;
        if (height >= Head) return TacticsBodyPart.Head;
        if (height < Groin) return right > 0 ? TacticsBodyPart.RightLeg : TacticsBodyPart.LeftLeg;
        if (Math.Abs(right) > Arms) return right > 0 ? TacticsBodyPart.RightArm : TacticsBodyPart.LeftArm;
        return height < Hips ? TacticsBodyPart.Groin : TacticsBodyPart.Torso;
    }
}
