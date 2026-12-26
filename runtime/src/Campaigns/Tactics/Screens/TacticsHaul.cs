using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Something the mouse carries from one place to another.</summary>
internal sealed partial class TacticsLoad(TacticsShelf from, TacticsGear gear) : RefCounted
{
    internal TacticsShelf From => from;
    internal TacticsGear Gear => gear;

    /// <summary>What the mouse carries now, if it carries anything.</summary>
    internal static TacticsLoad? In(Viewport viewport) => viewport.GuiIsDragging() ? viewport.GuiGetDragData().AsGodotObject() as TacticsLoad : null;
}

/// <summary>Moves things between the places the player drags them from and to.</summary>
/// <param name="refuse">Hears why something stays where it is.</param>
/// <param name="ask">Asks how many of a heap are meant, and goes on with that number.</param>
internal sealed class TacticsHaul(Func<TacticsPlay> play, Action<TacticsRefusal> refuse, Action<TacticsGear, Action<int>> ask)
{
    internal void Move(TacticsLoad load, TacticsShelf to)
    {
        var (from, gear) = (load.From, load.Gear);
        if (!from.Things.Contains(gear)) return;
        // Whoever takes something in their hand takes all of it, and a gun takes what fits.
        if (gear.Count > 1 && to is not TacticsHandShelf) ask(gear, count => Move(from, to, gear, count));
        else Move(from, to, gear, gear.Count);
    }

    private void Move(TacticsShelf from, TacticsShelf to, TacticsGear gear, int count)
    {
        if (count == 0) return;
        if (to.WhyNot(gear, count, from) is { } why)
        {
            refuse(why);
            return;
        }
        if (count < gear.Count) gear = play().Split(gear, count);
        else from.Remove(gear);
        to.Put(gear);
    }
}
