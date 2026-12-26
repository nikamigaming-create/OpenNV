using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.People;

/// <summary>Shows somebody as they are at this moment: where they stand between two steps of the mission, and what they are in the middle of.</summary>
internal sealed class TacticsPerson(TacticsBody body, TacticsSoldier soldier)
{
    // How quickly somebody turns, as a share of what is left of the turn in a second.
    private const float Turning = 12;
    // Less than this in one step is standing.
    private const float Still = .02f;

    private Vector3 _ahead = soldier.Ahead.Way();
    private float _metresGone;
    private TacticsAct _act = soldier.IsDead ? TacticsAct.Fall : TacticsAct.None;
    private TacticsArmsMode? _blow;
    private float _share = 1;

    internal TacticsBody Body => body;
    internal TacticsSoldier Soldier => soldier;

    internal void Begin(TacticsAct act, TacticsArmsMode? blow = null)
    {
        // Nothing comes after a fall, and nobody flinches in the middle of a blow of their own.
        if (_act == TacticsAct.Fall || act == TacticsAct.Hit && _act == TacticsAct.Attack) return;
        (_act, _blow, _share) = (act, blow, 0);
    }

    /// <param name="between">How far time is between the last step of the mission and the next.</param>
    internal void Show(double delta, float between, bool near)
    {
        body.Hold(soldier.IsDead ? null : soldier.Weapon == soldier.Fist ? null : soldier.Weapon);
        var (from, to) = (soldier.Before.Metres(), soldier.Spot.Metres());
        var place = from.Lerp(to, between);
        _metresGone += body.Position.DistanceTo(place) is < 1 and var gone ? gone : 0;
        body.Position = place;
        var turned = _ahead.Lerp(soldier.Ahead.Way(), Math.Min(1, Turning * (float)delta));
        // Halfway between two opposite ways there is none.
        _ahead = turned.LengthSquared() < .01f ? soldier.Ahead.Way() : turned.Normalized();
        if (_act != TacticsAct.None) _share = Math.Min(1, _share + (float)delta / body.SecondsFor(_act));
        if (_share >= 1 && _act != TacticsAct.Fall) _act = TacticsAct.None;
        var step = soldier.Spot - soldier.Before;
        body.Show(new(soldier.Stance, soldier.IsHere && step.Flat > Still, RunsAt(step), _metresGone, _ahead, _act, _share, _blow), delta, near);
    }

    private static bool RunsAt(TacticsSpot step) => step.Flat * Formats.Tactics.TacticsPoint.Metres / TacticsPlay.Tick > (TacticsBearing.RunMetresPerSecond + TacticsBearing.Of(TacticsStance.Stand).MetresPerSecond) / 2;
}
