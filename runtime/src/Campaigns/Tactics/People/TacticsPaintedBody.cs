using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>Somebody who is still shown by the pictures the game painted of them.</summary>
internal sealed partial class TacticsPaintedBody : TacticsBody
{
    private readonly TacticsPainter _painter;
    private readonly TacticsPaintedLook _look;
    private readonly MeshInstance3D _card = new();
    private string _family = "";
    private TacticsPaintedCard? _shown;

    internal TacticsPaintedBody(TacticsPainter painter, TacticsPaintedLook look)
    {
        (_painter, _look) = (painter, look);
        AddChild(_card);
    }

    internal override void Hold(TacticsGear? weapon) => _family = weapon?.Kind.Weapon?.Family ?? "";

    internal override void Show(in TacticsPose pose, double delta, bool near)
    {
        if (_painter.Card(_look, NamesOf(pose)) is { } card && card != _shown)
        {
            _shown = card;
            (_card.Mesh, _card.ExtraCullMargin) = (card.Mesh, card.Height);
        }
        if (_shown is null) return;
        TacticsFigures.Pose(_card, pose.Ahead, pose.Act == TacticsAct.None ? -1 : MathF.Min(pose.Share * _shown.Steps, _shown.Steps - 1));
    }

    /// <summary>What the sprite may call this movement, the best name first.</summary>
    private string[] NamesOf(in TacticsPose pose)
    {
        var stance = pose.Stance.ToString();
        return pose.Act switch
        {
            TacticsAct.Attack => [$"{stance}Attack{_family}{pose.Blow?.Movement}", $"{stance}Attack{_family}*", $"{stance}Attack*", "StandAttack*"],
            TacticsAct.Hit => [$"{stance}Recoil", "StandRecoil"],
            TacticsAct.Fall => [$"{stance}Death", "Death", "StandDeath", "Death*", $"{stance}Fallback", "StandFallback"],
            TacticsAct.Reach or TacticsAct.Reload => [$"{stance}Magiclow", "StandPickup", "StandMagiclow"],
            _ when pose is { Moves: true, Runs: true } => ["StandRun", "StandWalk"],
            _ when pose.Moves => [$"{stance}Walk{_family}", $"{stance}Walk", "StandWalk"],
            _ => [$"{stance}Breathe{_family}", $"{stance}Breathe", "StandBreathe"],
        };
    }
}
