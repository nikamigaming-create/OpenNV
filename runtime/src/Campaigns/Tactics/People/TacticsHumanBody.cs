using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>A person with the body of the later game: their clothes, their face and what they hold.</summary>
internal sealed partial class TacticsHumanBody : TacticsBody
{
    // The numbers the old games give what a body does. Our own bodies go by them.
    private const int FallBack = 20, FallForward = 21, HitInFront = 14, Reach = 11, Punch = 16, Swing = 18, Shoot = 45, Burst = 46;

    private readonly ClassicPlayerBody _body;
    private readonly ClassicOwnedWorldAssets _assets;
    private readonly TacticsCast _cast;
    private readonly bool _fallsForward;
    private TacticsStance _stance;
    private string _held = "";

    internal TacticsHumanBody(ClassicPlayerBody body, ClassicOwnedWorldAssets assets, TacticsCast cast, bool fallsForward)
    {
        (_body, _assets, _cast, _fallsForward) = (body, assets, cast, fallsForward);
        AddChild(body);
    }

    internal override void Hold(TacticsGear? weapon)
    {
        var name = weapon?.Kind.Name ?? "";
        if (name == _held) return;
        _held = name;
        _body.EmptyHands();
        if (weapon is { Kind.Weapon: { } arms } && _cast.Held(name, arms.Family) is { } item) _body.BindHeldItem(_assets.NewVegas, item, _assets.OwnWeapon);
    }

    internal override void Show(in TacticsPose pose, double delta, bool near)
    {
        if (!near && !pose.Moves && pose.Act == TacticsAct.None && pose.Stance == _stance)
        {
            _body.Wait(delta);
            return;
        }
        if (pose.Stance != _stance) _body.Hold(pose.Stance == TacticsStance.Prone ? "prone" : null);
        _stance = pose.Stance;
        _body.Gait = pose.Stance switch
        {
            TacticsStance.Crouch => ClassicGait.Crouch,
            TacticsStance.Stand when pose.Runs => ClassicGait.Run,
            _ => ClassicGait.Walk,
        };
        _body.Act(NumberOf(pose), pose.Share);
        _body.Publish(pose.Moves, pose.MetresGone / _body.Strides[_body.Gait], pose.Ahead);
    }

    private int? NumberOf(in TacticsPose pose)
    {
        if (pose.Act == TacticsAct.Fall) return _fallsForward || pose.Stance == TacticsStance.Prone ? FallForward : FallBack;
        // These begin and end standing upright.
        if (pose.Stance != TacticsStance.Stand) return null;
        return pose.Act switch
        {
            TacticsAct.Hit => HitInFront,
            TacticsAct.Reach or TacticsAct.Reload => Reach,
            TacticsAct.Attack => pose.Blow?.Movement switch
            {
                "Single" => Shoot,
                "Burst" => Burst,
                "Swing" or "Slash" or "Throw" => Swing,
                _ => Punch,
            },
            _ => null,
        };
    }
}
