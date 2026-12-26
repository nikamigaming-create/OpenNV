using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>What somebody does besides standing and going.</summary>
internal enum TacticsAct { None, Attack, Hit, Fall, Reach, Reload }

/// <summary>How somebody is to be seen at this moment.</summary>
/// <param name="MetresGone">How far they have gone in all, by which their feet know where they are.</param>
/// <param name="Act">What they do, and <paramref name="Share"/> how much of it is done.</param>
/// <param name="Blow">The way of using a weapon, while they attack.</param>
internal readonly record struct TacticsPose(TacticsStance Stance, bool Moves, bool Runs, float MetresGone, Vector3 Ahead, TacticsAct Act, float Share, TacticsArmsMode? Blow);

/// <summary>Somebody's body: solid, or painted for as long as nobody has made a solid one.</summary>
internal abstract partial class TacticsBody : Node3D
{
    /// <param name="near">Whether anybody could see them breathe.</param>
    internal abstract void Show(in TacticsPose pose, double delta, bool near);

    /// <summary>Puts something into their hands, or empties them.</summary>
    internal virtual void Hold(TacticsGear? weapon)
    {
    }

    /// <summary>How long they take for something, in seconds.</summary>
    internal virtual float SecondsFor(TacticsAct act) => act switch
    {
        TacticsAct.Attack => .6f,
        TacticsAct.Hit => .45f,
        TacticsAct.Fall => .9f,
        TacticsAct.Reload => 1.2f,
        _ => .7f,
    };
}

/// <summary>Something that cannot move, such as a target.</summary>
internal sealed partial class TacticsStillBody : TacticsBody
{
    internal TacticsStillBody(Node3D model) => AddChild(model);

    internal override void Show(in TacticsPose pose, double delta, bool near)
    {
        const float Over = 1.45f;
        var fallen = pose.Act == TacticsAct.Fall ? pose.Share * pose.Share * Over : 0;
        Basis = Basis.LookingAt(pose.Ahead, Vector3.Up) * new Basis(Vector3.Right, fallen);
    }
}
